"""ETL 路径解析。所有路径可被环境变量覆盖，便于测试与换机复跑。"""

import os
from pathlib import Path

ETL_DIR = Path(__file__).resolve().parent
WORKSPACE_DIR = ETL_DIR.parents[1]
PROJECT_ROOT = WORKSPACE_DIR.parent


def _env_path(name: str, default: Path) -> Path:
    raw = os.environ.get(name)
    return Path(raw).resolve() if raw else default


HOWTOCOOK_DIR = _env_path("W2E_HOWTOCOOK_DIR", PROJECT_ROOT / "prompts" / "temps" / "HowToCook")
SQLITE_PATH = _env_path(
    "W2E_SQLITE_PATH",
    PROJECT_ROOT / "prompts" / "temps" / "recipe-miniprogram" / "server" / "data" / "recipe.sqlite",
)
QUALITY_REPORT_PATH = _env_path(
    "W2E_QUALITY_REPORT",
    PROJECT_ROOT / "prompts" / "temps" / "recipe-miniprogram" / "server" / "data" / "quality-report.json",
)
ARTIFACTS_DIR = _env_path("W2E_ARTIFACTS_DIR", WORKSPACE_DIR / "artifacts")

HOWTOCOOK_COMMIT = os.environ.get("W2E_HOWTOCOOK_COMMIT", "58c1b9a")
