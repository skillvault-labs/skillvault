"""Export canonical OpenAPI 3.1 contract from FastAPI into docs/contracts/openapi.{yaml,json}."""

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app import create_app  # noqa: E402
from backend.core.config import Settings  # noqa: E402


def export_openapi(output_dir: Path | None = None) -> tuple[Path, Path]:
    target = output_dir or (ROOT / "docs" / "contracts")
    target.mkdir(parents=True, exist_ok=True)

    settings = Settings(
        environment="local",
        auth_mode="cognito",
        cognito_user_pool_id="us-east-1_CONTRACT",
        cognito_app_client_id="contract-client-id",
        enable_emf_metrics=False,
    )
    app = create_app(settings=settings)
    schema = app.openapi()

    json_path = target / "openapi.json"
    yaml_path = target / "openapi.yaml"

    json_path.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    yaml_path.write_text(yaml.safe_dump(schema, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return yaml_path, json_path


if __name__ == "__main__":
    yaml_p, json_p = export_openapi()
    print(f"Exported OpenAPI contracts:\n  - {yaml_p}\n  - {json_p}")
