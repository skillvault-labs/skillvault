"""Real botocore clients with stubbed responses for offline unit tests."""
import boto3
import pytest
from botocore.stub import Stubber

from backend.agents.bedrock_client import BedrockClient


@pytest.fixture
def runtime_stub():
    # Deliberately fake credentials only for botocore's local request validator.
    runtime = boto3.client(
        "bedrock-runtime", region_name="us-east-1",
        aws_access_key_id="unit-test", aws_secret_access_key="unit-test",
    )
    with Stubber(runtime) as stub:
        yield BedrockClient(model_id="amazon.nova-micro-v1:0", runtime_client=runtime), stub
        stub.assert_no_pending_responses()


def converse_response(text, *, stop_reason="end_turn"):
    return {
        "output": {"message": {"role": "assistant", "content": [{"text": text}]}},
        "stopReason": stop_reason,
        "usage": {"inputTokens": 10, "outputTokens": 20, "totalTokens": 30},
        "metrics": {"latencyMs": 25},
    }
