from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from app.services.knowledge_catalog import ALLOWED_OFFICIAL_SOURCE_HOSTS


CASES_DIR = Path(__file__).resolve().parents[1] / "data" / "cases"
PROFILE_FIELDS = (
    "contact_channels",
    "impersonated_entities",
    "lures",
    "requested_actions",
    "outcomes",
)


def validate() -> tuple[int, int]:
    cases: list[dict] = []
    for path in sorted(CASES_DIR.glob("*.json")):
        source = json.loads(path.read_text(encoding="utf-8"))
        entries = source.get("cases", []) if isinstance(source, dict) else []
        if not isinstance(entries, list):
            raise ValueError(f"{path.name}: cases must be a list")
        cases.extend(entries)

    case_ids: set[str] = set()
    source_urls: set[str] = set()
    for item in cases:
        case_id = str(item.get("case_id", "")).strip()
        if not case_id or case_id in case_ids:
            raise ValueError(f"duplicate or missing case_id: {case_id}")
        case_ids.add(case_id)

        for field in ("title", "case_summary", "institution", "source_type"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise ValueError(f"{case_id}: missing {field}")
        for field in ("flow", "features"):
            values = item.get(field)
            if not isinstance(values, list) or not values or not all(isinstance(value, str) and value.strip() for value in values):
                raise ValueError(f"{case_id}: invalid {field}")

        source_url = str(item.get("source_url", ""))
        parsed = urlsplit(source_url)
        if (
            parsed.scheme != "https"
            or parsed.hostname not in ALLOWED_OFFICIAL_SOURCE_HOSTS
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise ValueError(f"{case_id}: untrusted source_url")
        source_urls.add(source_url)

        verified_at = item.get("verified_at")
        try:
            date.fromisoformat(verified_at)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{case_id}: invalid verified_at") from exc
        published_at = item.get("published_at", "")
        if published_at:
            try:
                date.fromisoformat(published_at)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{case_id}: invalid published_at") from exc

        profile = item.get("profile")
        if not isinstance(profile, dict) or set(profile) != set(PROFILE_FIELDS):
            raise ValueError(f"{case_id}: incomplete profile")
        for field in PROFILE_FIELDS:
            values = profile[field]
            if not isinstance(values, list) or not all(isinstance(value, str) and value.strip() for value in values):
                raise ValueError(f"{case_id}: invalid profile.{field}")
        if not any(profile[field] for field in PROFILE_FIELDS):
            raise ValueError(f"{case_id}: empty profile")

    return len(cases), len(source_urls)


if __name__ == "__main__":
    case_count, source_count = validate()
    print(f"validated {case_count} cases from {source_count} official source URLs")
