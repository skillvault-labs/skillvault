"""Text-only Strands model adapter over the existing AWS Bedrock client.

Each agent has exactly one bounded model turn, no tools, and no server-side
conversation state. The SDK orchestrates the turn, while the application
validates JSON and evidence independently.
"""
from typing import Any

from strands import Agent
from strands.models.model import Model


class SkillVaultBedrockModel(Model):
    def __init__(self, client, max_tokens: int):
        self.client = client
        self._config = {"model_id": client.model_id, "max_tokens": max_tokens}
        self._used = False

    def get_config(self):
        return dict(self._config)

    def update_config(self, **model_config: Any):
        if set(model_config) - {"max_tokens"}:
            raise ValueError("Only the token budget may be updated")
        self._config.update(model_config)

    async def structured_output(self, output_model, prompt, system_prompt=None, **kwargs):
        # The supervisor validates JSON itself; no implicit structured tool calls.
        raise NotImplementedError("Use the supervisor's explicit schema validation")
        yield  # pragma: no cover

    async def stream(self, messages, tool_specs=None, system_prompt=None, *,
                     tool_choice=None, system_prompt_content=None, **kwargs):
        if self._used or tool_specs or tool_choice:
            raise ValueError("SkillVault agents allow one text-only inference turn")
        if len(messages) != 1 or messages[0].get("role") != "user":
            raise ValueError("Expected one user message")
        blocks = messages[0].get("content", [])
        if not blocks or any(set(block) != {"text"} for block in blocks):
            raise ValueError("Only text input is supported")
        if system_prompt_content:
            if any(set(block) != {"text"} for block in system_prompt_content):
                raise ValueError("Only text system prompts are supported")
            system_prompt = "\n".join(block["text"] for block in system_prompt_content)
        self._used = True
        result = await self.client.invoke_model_async(
            "\n".join(block["text"] for block in blocks), system_prompt,
            max_tokens=self._config["max_tokens"],
        )
        text = result["content"][0]["text"]
        usage = result.get("usage", {})
        yield {"messageStart": {"role": "assistant"}}
        yield {"contentBlockStart": {"start": {}, "contentBlockIndex": 0}}
        yield {"contentBlockDelta": {"delta": {"text": text}, "contentBlockIndex": 0}}
        yield {"contentBlockStop": {"contentBlockIndex": 0}}
        yield {"messageStop": {"stopReason": "end_turn"}}
        yield {"metadata": {"usage": {
            "inputTokens": usage.get("inputTokens", usage.get("input_tokens", 0)),
            "outputTokens": usage.get("outputTokens", usage.get("output_tokens", 0)),
            "totalTokens": usage.get("totalTokens", usage.get("total_tokens", 0)),
        }, "metrics": {"latencyMs": int(result.get("_latency_ms") or 0)}}}


async def run_agent(client, name: str, prompt: str, instructions: str, max_tokens: int) -> str:
    agent = Agent(model=SkillVaultBedrockModel(client, max_tokens), name=name,
                  system_prompt=instructions, callback_handler=None, tools=[],
                  load_tools_from_directory=False, context_manager=False)
    result = await agent.invoke_async(prompt)
    if result.stop_reason != "end_turn":
        raise ValueError("Strands agent did not complete")
    text = "".join(block["text"] for block in result.message["content"] if "text" in block)
    if not text.strip():
        raise ValueError("Strands agent returned no text")
    return text
