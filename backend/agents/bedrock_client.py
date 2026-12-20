"""Amazon Bedrock client wrapper with structured model output validation.

Provides async (non-blocking) and sync (blocking) model invocation paths.
The configured Bedrock model ID or inference profile is used unchanged.
"""

import os
import json
import asyncio
import boto3
from typing import Type, TypeVar
from pydantic import BaseModel
from botocore.config import Config

T = TypeVar("T", bound=BaseModel)


class BedrockClient:
    """Wrapper for Amazon Bedrock Runtime that provides structured model output.

    Provides async (non-blocking) and sync (blocking) model invocation paths.
    The configured Bedrock model ID or inference profile is used unchanged.
    """

    def __init__(self, region_name: str | None = None, model_id: str | None = None, *, runtime_client=None):
        # No model probe or permission-dependent fallback during construction.
        self.region_name = region_name or os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1"
        self.model_id = model_id or os.getenv("BEDROCK_MODEL_ID") or "amazon.nova-micro-v1:0"
        self._client = runtime_client

    @property
    def client(self):
        """Resolve AWS credentials only when the runtime is actually needed."""
        if self._client is None:
            self._client = boto3.client(
                "bedrock-runtime", region_name=self.region_name,
                config=Config(connect_timeout=10, read_timeout=60,
                              retries={"mode": "standard", "total_max_attempts": 3}),
            )
        return self._client

    def _invoke_sync(self, prompt: str, system_prompt: str | None = None, max_tokens: int = 4096, temperature: float = 0.1) -> dict:
        """Use Bedrock Converse for supported text models, not a Claude-only payload."""
        request = {
            "modelId": self.model_id,
            "messages": [{"role": "user", "content": [{"text": prompt}]}],
            "inferenceConfig": {"maxTokens": max_tokens, "temperature": temperature},
        }
        if system_prompt:
            request["system"] = [{"text": system_prompt}]

        # AWS errors propagate; do not fabricate results or retry a different model.
        response = self.client.converse(**request)
        if response.get("stopReason") not in ("end_turn", "stop_sequence"):
            raise ValueError(f"Bedrock response incomplete or blocked: {response.get('stopReason')}")
        # Retain the wrapper's existing content interface for callers.
        blocks = response.get("output", {}).get("message", {}).get("content", [])
        texts = [block["text"] for block in blocks if isinstance(block.get("text"), str)]
        if not texts:
            raise ValueError("Bedrock returned no text content")
        return {
            "content": [{"text": "".join(texts)}],
            "stop_reason": response["stopReason"],
            "usage": response.get("usage", {}),
            "_latency_ms": response.get("metrics", {}).get("latencyMs"),
        }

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
            raise ValueError("Model response was not valid JSON") from None

    def invoke_structured(self, prompt: str, response_model: Type[T], system_prompt: str | None = None) -> T:
        """Synchronous structured invocation (for contexts without event loop)."""
        response = self._invoke_sync(prompt, system_prompt)
        content = response["content"][0]["text"]
        data = self._parse_model_content(content)
        return response_model(**data)

    # Keep the existing synchronous wrapper for callers.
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
