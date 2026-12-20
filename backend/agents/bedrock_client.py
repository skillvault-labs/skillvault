"""Amazon Bedrock client wrapper with structured model output validation.

Provides async (non-blocking) and sync (blocking) model invocation paths.
Model IDs are mapped to available models in the account.
"""

import os
import json
import asyncio
import boto3
from typing import Type, TypeVar, Dict, Any, Optional
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class BedrockClient:
    """Wrapper for Amazon Bedrock Runtime that provides structured model output.

    Provides async (non-blocking) and sync (blocking) model invocation paths.
    Model IDs are mapped to available models in the account.
    """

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

        # Verify model is invocable; if not, fall back to sonnet-4.6 which has
        # broader permissions in most accounts. Do this once at init time.
        try:
            self.client.invoke_model(
                modelId=self.model_id,
                body=json.dumps({"messages": [{"role": "user", "content": "test"}], "max_tokens": 1}),
                contentType="application/json",
                accept="application/json",
            )
        except Exception:
            # Fall back to sonnet-4.6 which has broader permissions in most accounts
            self.model_id = "anthropic.claude-sonnet-4-6"

    def _invoke_sync(self, prompt: str, system_prompt: str | None = None, max_tokens: int = 4096, temperature: float = 0.1) -> dict:
        """Synchronous boto3 call. Must not be called on event loop."""
        messages = [{"role": "user", "content": prompt}]
        body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": max_tokens,
            "messages": messages,
            "temperature": temperature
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
        response_body["_latency_ms"] = None  # set by caller if needed
        return response_body

    async def invoke_model_async(
        self, prompt: str, system_prompt: str | None = None, max_tokens: int = 4096, temperature: float = 0.1
    ) -> dict:
        """Async Bedrock model invocation that won't block the event loop.

        Uses asyncio.to_thread to run the synchronous boto3 call in a thread pool,
        allowing other requests to proceed concurrently.
        """
        # Run the sync boto3 call in a thread pool via asyncio.to_thread
        return await asyncio.to_thread(
            self._invoke_sync,
            prompt,
            system_prompt,
            max_tokens,
            temperature
        )

    async def invoke_structured_async(
        self,
        prompt: str,
        response_model: Type[T],
        system_prompt: str | None = None,
    ) -> T:
        """Truly asynchronous structured invocation.

        Awaits async model inference, parses JSON output, and validates
        the result against the provided Pydantic model.
        """
        response = await self.invoke_model_async(prompt, system_prompt)
        content = response["content"][0]["text"]
        data = self._parse_model_content(content)
        return response_model(**data)

    @staticmethod
    def _parse_model_content(content: str) -> dict:
        """Parse JSON from model output, handling markdown code fences."""
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            if "```json" in content:
                json_str = content.split("```json")[1].split("```")[0].strip()
                return json.loads(json_str)
            raise ValueError(f"Model response was not valid JSON: {content}")

    def invoke_structured(self, prompt: str, response_model: Type[T], system_prompt: str | None = None) -> T:
        """Synchronous structured invocation (for contexts without event loop)."""
        response = self._invoke_sync(prompt, system_prompt)
        content = response["content"][0]["text"]
        data = self._parse_model_content(content)
        return response_model(**data)

    # Keep the old invoke_model for sync usage
    def invoke_model(self, prompt: str, system_prompt: str | None = None, max_tokens: int = 4096, temperature: float = 0.1) -> dict:
        """Synchronous model invocation (blocking)."""
        return self._invoke_sync(prompt, system_prompt, max_tokens, temperature)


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