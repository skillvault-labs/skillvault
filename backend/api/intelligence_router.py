"""FastAPI router for SkillVault intelligence endpoints.

Provides API endpoints for repository import and analysis status checking.
"""

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
import uuid
import asyncio
import logging

from backend.repositories.github_client import GitHubClient, parse_github_url
from backend.agents.strands_supervisor import SupervisorAgent
from backend.agents.bedrock_client import BedrockClient

router = APIRouter(prefix="/api/v1", tags=["intelligence"])

# Job state store - in production this would be backed by Redis/DynamoDB
JOBS_DB: Dict[str, Dict[str, Any]] = {}

logger = logging.getLogger(__name__)


class ImportRepoRequest(BaseModel):
    repository_url: str = Field(..., description="Canonical GitHub repository URL")

class AnalysisJobResponse(BaseModel):
    job_id: str = Field(..., description="Unique identifier for the analysis job")
    repository_id: str = Field(..., description="Internal identifier for the repository")
    job_status: str = Field(..., description="Current status of the analysis job")

class AnalysisStatusResponse(BaseModel):
    job_id: str
    status: str
    repository_id: str
    completed_competencies: int = 0
    overall_score: float = 0.0


@router.post("/repositories/import", response_model=AnalysisJobResponse)
def import_repository(payload: ImportRepoRequest, background_tasks: BackgroundTasks):
    """Start asynchronous analysis of a GitHub repository."""
    if not payload.repository_url:
        raise HTTPException(status_code=400, detail="Repository URL is required")

    # Validate GitHub repository URL format
    owner, repo = None, None
    try:
        if "github.com" in payload.repository_url:
            url_parts = payload.repository_url.rstrip("/").split("/")
            if len(url_parts) >= 2:
                owner = url_parts[-2]
                repo = url_parts[-1].split(".git")[0] if url_parts[-1].endswith(".git") else url_parts[-1]
            if not owner or not repo:
                raise ValueError("Invalid repository URL format")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid repository URL format")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid repository URL format")

    job_id = str(uuid.uuid4())
    repository_id = str(uuid.uuid4())

    JOBS_DB[job_id] = {
        "job_id": job_id,
        "repository_id": repository_id,
        "repository_url": payload.repository_url,
        "owner": owner,
        "repo": repo,
        "status": "queued",
        "started_at": None,
        "completed_at": None,
        "competencies": 0,
        "overall_score": 0.0,
        "error": None,
    }

    # Start the background analysis task (now truly async, non-blocking)
    background_tasks.add_task(
        _start_analysis_job,
        job_id=job_id,
        repository_id=repository_id,
        repository_url=payload.repository_url,
        owner=owner,
        repo=repo,
    )

    return AnalysisJobResponse(
        job_id=job_id,
        repository_id=repository_id,
        job_status="queued"
    )


@router.get("/analysis/{job_id}", response_model=AnalysisStatusResponse)
def get_analysis_status(job_id: str):
    """Check the status of an analysis job."""
    if job_id not in JOBS_DB:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    job_data = JOBS_DB[job_id]
    return AnalysisStatusResponse(
        job_id=job_id,
        status=job_data["status"],
        repository_id=job_data["repository_id"],
        completed_competencies=job_data["competencies"],
        overall_score=job_data["overall_score"],
    )


@router.get("/jobs/{job_id}")
def get_job_details(job_id: str):
    """Get detailed job information including errors."""
    if job_id not in JOBS_DB:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    return JOBS_DB[job_id]


async def _start_analysis_job(
    job_id: str,
    repository_id: str,
    repository_url: str,
    owner: str,
    repo: str,
):
    """Background task that performs the actual repository analysis.

    Fully async: uses non-blocking GitHub API calls and async Bedrock inference.
    """
    import time

    try:
        # Mark as running
        JOBS_DB[job_id]["status"] = "running"
        JOBS_DB[job_id]["started_at"] = time.time()

        # Step 1: Initialize GitHub client
        github_client = GitHubClient()

        # Step 2: Fetch repository metadata to get default branch and commit SHA
        metadata = await github_client.get_repository_metadata(owner, repo)
        default_branch = metadata.get("default_branch", "main")
        commit_sha = metadata.get("default_branch_sha", "unknown")

        # Step 3: Fetch repository files
        repo_files = await github_client.get_repository_files(owner, repo)

        # Step 4: Build file contents dict (text files only, size-limited)
        file_contents: Dict[str, str] = {}
        for file_item in repo_files[:50]:  # Limit to 50 files for MVP
            path = file_item.get("path", "")
            if file_item.get("type") != "file":
                continue
            # Skip binary/generated files
            if any(skip in path.lower() for skip in [".git/", "node_modules/", "dist/", "build/", ".pyc"]):
                continue
            try:
                content = await github_client.get_file_content(owner, repo, path)
                # Limit file size to prevent excessive token usage
                if len(content) > 5000:
                    content = content[:5000] + "... [truncated]"
                file_contents[path] = content
            except Exception as e:
                logger.warning("Failed to fetch file %s: %s", path, e)
                continue

        # Step 5: Run supervisor agent with async Bedrock inference
        supervisor = SupervisorAgent()
        analysis_report = await supervisor.analyze_repository_async(
            repository_id=repository_id,
            commit_sha=commit_sha,
            file_contents=file_contents,
        )

        # Step 6: Update job state with results
        JOBS_DB[job_id]["status"] = "succeeded"
        JOBS_DB[job_id]["completed_at"] = time.time()
        JOBS_DB[job_id]["competencies"] = len(analysis_report.competencies)
        JOBS_DB[job_id]["overall_score"] = analysis_report.overall_score
        JOBS_DB[job_id]["analysis_report"] = {
            "repository_id": analysis_report.repository_id,
            "commit_sha": analysis_report.commit_sha,
            "competencies": [c.model_dump() for c in analysis_report.competencies],
            "overall_score": analysis_report.overall_score,
            "overall_proficiency": analysis_report.overall_proficiency,
        }

        logger.info(
            "Completed analysis job %s: %d competencies, score=%.1f",
            job_id,
            len(analysis_report.competencies),
            analysis_report.overall_score,
        )

    except Exception as e:
        logger.error("Analysis job %s failed: %s", job_id, e)
        JOBS_DB[job_id]["status"] = "failed"
        JOBS_DB[job_id]["completed_at"] = time.time()
        JOBS_DB[job_id]["error"] = str(e)
        JOBS_DB[job_id]["overall_score"] = 0.0
        JOBS_DB[job_id]["competencies"] = 0

# Health check endpoint
@router.get("/health")
def health_check():
    return {"status": "healthy", "service": "skillvault-ai-intelligence"}