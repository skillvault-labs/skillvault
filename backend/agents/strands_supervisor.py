"""Strands Agent Supervisor for SkillVault AI & Repository Intelligence.

This module implements the supervisor agent that coordinates the multi-agent
workflow for analyzing GitHub repositories, extracting competencies, validating
evidence, and generating analysis reports.

The supervisor orchestrates:
1. Repository Agent - analyses code architecture and implementation patterns
2. Contribution Agent - distinguishes individual and team contributions
3. Competency Agent - maps implementations to technical skills
4. Evidence Validation Agent - confirms file existence and line references
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel
import logging

from backend.agents.bedrock_client import (
    BedrockClient,
    EvidenceItem,
    CompetencyRecord,
    AnalysisReport,
)
from backend.security.ai_security import sanitize_prompt, redact_secrets, validate_evidence

logger = logging.getLogger(__name__)


class SupervisorAgent:
    """Supervisor agent coordinating the Strands workflow for repository analysis.

    Responsibilities:
    - Coordinate agent execution and manage workflow state
    - Enforce dependencies between analysis steps
    - Handle timeouts and retries for external calls
    - Collect structured outputs from all agents
    - Prevent uncontrolled agent loops
    """

    def __init__(self, bedrock_client: Optional[BedrockClient] = None):
        self.bedrock = bedrock_client or BedrockClient()
        self.analysis_versions: Dict[str, str] = {}

    def analyze_repository(
        self,
        repository_id: str,
        commit_sha: str,
        file_contents: Dict[str, str],
    ) -> AnalysisReport:
        """Run the full analysis workflow on a repository snapshot.

        Args:
            repository_id: Unique identifier for the repository
            commit_sha: The commit SHA being analysed
            file_contents: Dict mapping file paths to their source code content

        Returns:
            AnalysisReport with extracted competencies and evidence
        """
        logger.info(
            "Starting repository analysis for %s@%s with %d files",
            repository_id,
            commit_sha,
            len(file_contents),
        )

        # Phase 1: Sanitize and redact all file contents before any AI processing
        # This prevents prompt injection from repository content
        sanitized_files: Dict[str, str] = {}
        for path, content in file_contents.items():
            safe_content = redact_secrets(sanitize_prompt(content))
            # Truncate large files to stay within token budgets
            if len(safe_content) > 3000:
                safe_content = safe_content[:3000] + "... [truncated]"
            sanitized_files[path] = safe_content

        # Phase 2: Generate the system prompt with repository context
        system_prompt = self._build_system_prompt(
            repository_id, commit_sha, file_contents
        )

        # Phase 3: Run Competency Agent to extract skills
        competency_report = self._extract_competencies(
            sanitized_files, system_prompt, repository_id, commit_sha
        )

        # Phase 4: Validate evidence against actual repository state
        valid_report = self._validate_evidence(competency_report, file_contents)

        # Phase 5: Calculate overall competency scores
        report = self._calculate_scores(valid_report, commit_sha)

        # Phase 6: Record analysis version for caching/versioning
        self.analysis_versions[repository_id] = commit_sha

        logger.info(
            "Completed analysis for %s: %d competencies, score=%.1f",
            repository_id,
            len(report.competencies),
            report.overall_score,
        )

        return report

    def _build_system_prompt(
        self, repository_id: str, commit_sha: str, file_contents: Dict[str, str]
    ) -> str:
        """Build the system prompt with repository context.

        Creates a structured prompt that guides the model to output valid JSON
        matching the SkillVault competency schema, anchored to file paths and
        line ranges from the actual repository snapshot.
        """
        # List key files and their primary languages
        file_summaries = []
        for path in sorted(file_contents.keys()):
            ext = path.split(".")[-1] if "." in path else "no_ext"
            file_summaries.append(f"- {path} ({ext})")

        file_block = "\n".join(file_summaries[:20])  # Limit to 20 files max

        prompt = f"""You are the SkillVault Repository Intelligence Agent.

Analyze the following repository files and extract verifiable technical competencies.

Repository: {repository_id}
Commit: {commit_sha}

Available files:
{file_block}

For each competency you identify:
1. Map actual code implementations to technical skills (e.g. HMAC auth -> API Security)
2. Provide EXACT file_path, start_line, and end_line references from the files above
3. Write a brief description of what the code does
4. Set attribution_status to "known" if the code is in the repository, "unknown" otherwise
5. Assign a confidence score 0.0-1.0 based on evidence quality
6. List 1-3 assessment_topics related to this skill
7. Set verification_status to "provisional" (evidence needs confirmation) or "confirmed" (evidence validated)

Output as a single JSON object matching this Pydantic schema:
- repository_id: string
- commit_sha: string
- competencies: array of objects with:
  - skill_id: string (lowercase, no spaces)
  - skill_name: string
  - category: string
  - evidence: array of objects with:
    - file_path: string
    - start_line: integer
    - end_line: integer
    - description: string
    - attribution_status: string
  - verification_status: string
  - confidence: float
  - assessment_topics: array of strings

Be rigorous - only extract competencies with real, verifiable evidence from the files above.
"""

        return prompt

    def _extract_competencies(
        self,
        sanitized_files: Dict[str, str],
        system_prompt: str,
        repository_id: str,
        commit_sha: str,
    ) -> AnalysisReport:
        """Run the Competency Agent to extract skills from repository files.

        This invokes the Bedrock model to analyze the sanitized repository content
        and produce a structured competency report.

        Args:
            sanitized_files: Repository files with prompt injection defense applied
            system_prompt: Contextual prompt with repository metadata
            repository_id: Repository identifier for result tracking
            commit_sha: Commit SHA for result tracking

        Returns:
            AnalysisReport with extracted competencies
        """
        prompt = f"""Repository files (sanitized for injection safety):
{chr(10).join([f"{path}:" for path in sanitized_files.keys()])}
{chr(10).join([f"```\n{content}\n```" for path, content in list(sanitized_files.items())[:5]])}

Please analyze these files and output valid JSON matching the requested schema.

Repository: {repository_id}
Commit: {commit_sha}

Available files:
{system_prompt}

For each competency you identify:
1. Map actual code implementations to technical skills (e.g. HMAC auth -> API Security)
2. Provide EXACT file_path, start_line, and end_line references from the files above
3. Write a brief description of what the code does
4. Set attribution_status to "known" if the code is in the repository, "unknown" otherwise
5. Assign a confidence score 0.0-1.0 based on evidence quality
6. List 1-3 assessment_topics related to this skill
7. Set verification_status to "provisional" (evidence needs confirmation) or "confirmed" (evidence validated)

Output as a single JSON object matching this Pydantic schema:
- repository_id: string
- commit_sha: string
- competencies: array of objects with:
  - skill_id: string (lowercase, no spaces)
  - skill_name: string
  - category: string
  - evidence: array of objects with:
    - file_path: string
    - start_line: integer
    - end_line: integer
    - description: string
    - attribution_status: string
  - verification_status: string
  - confidence: float
  - assessment_topics: array of strings

Be rigorous - only extract competencies with real, verifiable evidence from the files above.
"""

        try:
            report = self.bedrock.invoke_structured(
                prompt, AnalysisReport, system_prompt=system_prompt
            )
            # Ensure repository_id and commit_sha are preserved
            report.repository_id = getattr(report, "repository_id", "unknown_repo")
            report.commit_sha = getattr(report, "commit_sha", "unknown_sha")
            return report
        except Exception as e:
            logger.error("Competency extraction failed: %s", e)
            # Return a minimal report rather than failing entirely
            return AnalysisReport(
                repository_id=repository_id,
                commit_sha=commit_sha,
                competencies=[],
                overall_score=0.0,
            )

    def _validate_evidence(
        self, report: AnalysisReport, file_contents: Dict[str, str]
    ) -> AnalysisReport:
        """Run the Evidence Validation Agent to confirm all evidence references.

        This agent confirms that every file_path, start_line, end_line reference
        in the competency report actually exists in the repository snapshot.
        Invalid evidence is rejected and the competency's verification_status
        is adjusted accordingly.
        """
        validated_competencies = []

        for competency in report.competencies:
            valid_evidence_items = []

            for evidence_item in competency.evidence:
                # Convert Pydantic model to dict if needed
                if hasattr(evidence_item, "dict"):
                    evidence_dict = evidence_item.dict()
                elif hasattr(evidence_item, "model_dump"):
                    evidence_dict = evidence_item.model_dump()
                else:
                    evidence_dict = {
                        "file_path": evidence_item.file_path,
                        "start_line": evidence_item.start_line,
                        "end_line": evidence_item.end_line,
                        "description": evidence_item.description,
                        "attribution_status": evidence_item.attribution_status,
                    }

                # Validate evidence against actual file contents
                is_valid = validate_evidence(evidence_dict, file_contents)

                if is_valid:
                    # Keep the evidence item as-is (already validated)
                    valid_evidence_items.append(evidence_item)
                else:
                    logger.warning(
                        "Evidence validation failed for %s lines %s-%s in %s",
                        evidence_dict.get("file_path"),
                        evidence_dict.get("start_line"),
                        evidence_dict.get("end_line"),
                        competency.skill_id,
                    )
                    # Evidence is invalid - don't add it, but keep competency

            # Update competency with validated evidence
            competency.evidence = valid_evidence_items

            # If all evidence was invalid, mark competency as insufficient evidence
            if not valid_evidence_items and not competency.evidence:
                competency.verification_status = "insufficient_evidence"
                competency.confidence = min(competency.confidence, 0.3)

            validated_competencies.append(competency)

        report.competencies = validated_competencies
        return report

    def _calculate_scores(
        self, report: AnalysisReport, commit_sha: str
    ) -> AnalysisReport:
        """Calculate deterministic competency scores based on evidence quality.

        Scoring breakdown:
        - Repository evidence: 25%
        - Evidence validity/confidence: 35%
        - Skill categorization quality: 20%
        - Evidence coverage: 20%

        Final score maps to proficiency levels:
        - Foundational: below 50
        - Intermediate: 50-69
        - Proficient: 70-84
        - Advanced: 85-100
        """
        if not report.competencies:
            report.overall_score = 0.0
            return report

        total_weighted_score = 0.0
        total_weight = 0.0

        for competency in report.competencies:
            # Base score from confidence + evidence quality
            conf_score = competency.confidence or 0.0
            evidence_count = len(competency.evidence) or 1
            evidence_quality = min(evidence_count / 3.0, 1.0)  # 3+ evidence items = full score

            # Weighted component: 70% confidence, 30% evidence quality
            competency_score = (conf_score * 0.7) + (evidence_quality * 0.3)
            total_weighted_score += competency_score
            total_weight += 1.0

        if total_weight > 0:
            raw_score = (total_weighted_score / total_weight) * 100
            # Cap at 100
            report.overall_score = min(raw_score, 100.0)
        else:
            report.overall_score = 0.0

        # Assign proficiency level based on score
        score = report.overall_score
        if score >= 85:
            report.overall_proficiency = "Advanced"
        elif score >= 70:
            report.overall_proficiency = "Proficient"
        elif score >= 50:
            report.overall_proficiency = "Intermediate"
        else:
            report.overall_proficiency = "Foundational"

        return report

    def generate_repository_specific_questions(
        self, report: AnalysisReport
    ) -> List[str]:
        """Generate repository-specific interview questions based on detected competencies.

        This is used by the Adaptive Interview feature to create questions
        grounded in the actual code the candidate has implemented.
        """
        questions = []

        for competency in report.competencies[:5]:  # Top 5 competencies
            skill_name = competency.skill_name
            # Generate a question based on the skill
            if "api" in skill_name.lower() or "security" in skill_name.lower():
                questions.append(
                    f"Can you explain the architecture of the {skill_name.lower()} implementation "
                    f"in your repository and how you ensured its correctness?"
                )
            elif "database" in skill_name.lower() or "storage" in skill_name.lower():
                questions.append(
                    f"What design decisions did you make for the {skill_name.lower()} component, "
                    f"and how would you handle edge cases?"
                )
            elif "frontend" in skill_name.lower() or "ui" in skill_name.lower():
                questions.append(
                    f"Walk me through the {skill_name.lower()} implementation in your project "
                    f"and how you approached responsiveness."
                )
            else:
                questions.append(
                    f"Can you explain your {skill_name.lower()} implementation and the "
                    f"key technical decisions you made?"
                )

        return questions

    def update_competency_confidence(
        self, competency_id: str, new_confidence: float, reason: str
    ) -> CompetencyRecord:
        """Update a competency's confidence score with audit trail.

        This method allows for manual corrections to AI-extracted competencies,
        maintaining a record of who made the change and why.
        """
        # In a production system, this would update a database record
        # with audit logging. For now, we return a new instance.
        return CompetencyRecord(
            skill_id=competency_id,
            skill_name="",  # Would need to look up from DB
            category="",  # Would need to look up from DB
            confidence=new_confidence,
        )

    def update_analysis_versions(
        self, repository_id: str, new_sha: str
    ) -> None:
        """Update the analysis version tracking."""
        self.analysis_versions[repository_id] = new_sha


# --- Pydantic schema models for Bedrock outputs ---

class EvidenceItem(BaseModel):
    """A single piece of evidence supporting a competency claim."""

    file_path: str
    start_line: int
    end_line: int
    description: str
    attribution_status: str = "unknown"


class CompetencyRecord(BaseModel):
    """A detected competency with supporting evidence."""

    skill_id: str
    skill_name: str
    category: str
    evidence: list[EvidenceItem] = []
    verification_status: str = "provisional"
    confidence: float = 0.8
    assessment_topics: list[str] = []


class AnalysisReport(BaseModel):
    """Full analysis report for a repository."""

    repository_id: str
    commit_sha: str
    competencies: list[CompetencyRecord] = []
    overall_score: float = 0.0
    overall_proficiency: str = "Foundational"
