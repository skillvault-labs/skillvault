"""Amazon Bedrock client wrapper with structured model output validation."""

import os
import json
import boto3
from typing import Type, TypeVar, Dict, Any
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class BedrockClient:
    """Wrapper for Amazon Bedrock Runtime that provides structured model output."""

    def __init__(self, region_name: str | None = None, model_id: str = "anthropic.claude-sonnet-5-5"):
        self.region_name = region_name or os.getenv("AWS_REGION", "us-east-1")
        # Use the most capable available Claude model from this account
        model_id_map = {
            "anthropic.claude-fable-5-1": "anthropic.claude-fable-5-1",
            "anthropic.claude-sonnet-4-6": "anthropic.claude-sonnet-4-6",
            "anthropic.claude-sonnet-4-5-20250929-v1:0": "anthropic.claude-sonnet-5-5",
            "anthropic.claude-sonnet-5-5": "anthropic.claude-sonnet-5-5",
            "anthropic.claude-sonnet-5": "anthropic.claude-sonnet-5-5",
            "anthropic.claude-opus-4-5-20251101-v1:0": "anthropic.claude-opus-4-5-20251101-v1:0",
            "anthropic.claude-opus-5-5": "anthropic.claude-opus-5-5",
            "anthropic.claude-haiku-4-5-20251001-v1:0": "anthropic.claude-haiku-4-5-20251001-v1:0",
            "anthropic.claude-haiku-5-5": "anthropic.claude-haiku-5-5",
            "default": "anthropic.claude-sonnet-5-5",
        }
        actual_model_id = model_id_map.get(model_id, model_id_map["default"])
        self.model_id = actual_model_id
        self.client = boto3.client("bedrock-runtime", region_name=self.region_name)

    def invoke_structured(self, prompt: str, response_model: Type[T], system_prompt: str | None = None) -> T:
        """Invoke Bedrock model and parse output into a validated Pydantic model.

        Args:
            prompt: User prompt text to send to the model
            response_model: Pydantic BaseModel subclass to parse the response into
            system_prompt: Optional system prompt to prepend to the conversation

        Returns:
            Parsed and validated Pydantic model instance

        Raises:
            ValueError: If the model response is not valid JSON
        """
        messages = [{"role": "user", "content": prompt}]
        body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 4096,
            "messages": messages,
            "temperature": 0.1
        }
        if system_prompt:
            body["system"] = system_prompt

        response = self.client.invoke_model(
            modelId=self.model_id,
            body=json.dumps(body),
            contentType="application/json",
            accept="application/json"
        )
        response_body = json.loads(response["body"].read())
        content = response_body["content"][0]["text"]

        # Parse JSON output from content
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            # Fallback extract JSON block if wrapped in markdown
            if "```json" in content:
                json_str = content.split("```json")[1].split("```")[0].strip()
                data = json.loads(json_str)
            else:
                raise ValueError(f"Model response was not valid JSON: {content}")

        return response_model(**data)


class MagicMockReader:
    """Helper for test mocks that need a file-like read() method."""

    def __init__(self, data):
        self._data = data

    def read(self):
        return self._data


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