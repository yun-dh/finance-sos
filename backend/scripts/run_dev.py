"""Run the local API with both backend and repository environment files."""

from __future__ import annotations

import sys
from pathlib import Path

import uvicorn


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.environment import load_server_environment  # noqa: E402


def main() -> None:
    load_server_environment()
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        reload_dirs=[str(BACKEND_ROOT)],
    )


if __name__ == "__main__":
    main()
