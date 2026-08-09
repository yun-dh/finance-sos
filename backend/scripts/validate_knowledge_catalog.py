from __future__ import annotations

import json
import sys
from pathlib import Path

from app.services.knowledge_catalog import CatalogValidationError, validate_knowledge_catalog


def main() -> int:
    knowledge_dir = Path(__file__).resolve().parents[1] / "data" / "knowledge"

    try:
        stats = validate_knowledge_catalog(knowledge_dir)
    except CatalogValidationError as error:
        print(
            json.dumps(
                [
                    {"path": issue.path, "code": issue.code, "message": issue.message}
                    for issue in error.issues
                ],
                ensure_ascii=False,
                indent=2,
            ),
            file=sys.stderr,
        )
        return 1

    print(
        json.dumps(
            {
                "document_count": stats.document_count,
                "chunk_count": stats.chunk_count,
                "chunks_by_topic": stats.chunks_by_topic,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
