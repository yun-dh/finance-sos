"""Local server environment loading without exposing secret values."""

from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv


BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = BACKEND_ROOT.parent


def load_server_environment(
    backend_env: Path | None = None,
    repository_env: Path | None = None,
) -> None:
    """Load local secrets while preserving explicitly exported variables.

    The backend-local file has precedence. The repository-level file only
    fills values that are still missing, which supports the current split
    where OPENAI_API_KEY and NAVER credentials live in different ignored files.
    """

    load_dotenv(backend_env or BACKEND_ROOT / ".env", override=False)
    load_dotenv(repository_env or REPOSITORY_ROOT / ".env", override=False)
