"""Free Render preview: supervise the real API and SQS worker together.

The queue remains durable in AWS; a sleeping free instance cannot consume it.
Both children are terminated if either exits. Never run multiple API workers here.
"""

import os
import signal
import subprocess
import sys
import time


REQUIRED = (
    "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_BEARER_TOKEN_BEDROCK",
    "COGNITO_USER_POOL_ID", "COGNITO_APP_CLIENT_ID", "DYNAMODB_TABLE_NAME",
    "SQS_JOB_QUEUE_URL", "SQS_DLQ_URL", "S3_ARTIFACTS_BUCKET",
)


def main() -> int:
    missing = [key for key in REQUIRED if not os.environ.get(key)]
    if missing:
        print("Missing required runtime configuration: " + ", ".join(missing), file=sys.stderr)
        return 78
    if os.environ.get("ENVIRONMENT") != "production" or os.environ.get("AUTH_MODE") != "cognito":
        print("Hosted preview requires production Cognito authentication", file=sys.stderr)
        return 78
    children: list[subprocess.Popen] = []
    stopping = False

    def stop(*_: object) -> None:
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        children.append(subprocess.Popen([
            sys.executable, "-m", "uvicorn", "--factory", "backend.app:get_default_app",
            "--host", "0.0.0.0", "--port", os.environ.get("PORT", "10000"), "--workers", "1",
        ]))
        children.append(subprocess.Popen([sys.executable, "-m", "backend.jobs.run_worker"]))
        while not stopping:
            for child in children:
                if child.poll() is not None:
                    print("A SkillVault process exited; shutting down the preview", file=sys.stderr)
                    return child.returncode or 1
            time.sleep(0.5)
        return 0
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        deadline = time.monotonic() + 20
        for child in children:
            try:
                child.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    sys.exit(main())
