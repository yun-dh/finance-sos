from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from app.schemas import ActionContact


DEFAULT_CONTACTS_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "official_response_contacts.json"
)
PHONE_PATTERN = re.compile(r"^\d{3,4}$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ALLOWED_WEB_HOSTS = {
    "www.counterscam112.go.kr",
    "ecrm.police.go.kr",
    "fine.fss.or.kr",
    "payinfo.or.kr",
    "www.payinfo.or.kr",
    "www.msafer.or.kr",
}
REQUIRED_FIELDS = {
    "contact_id",
    "kind",
    "label",
    "value",
    "role",
    "href",
    "source_url",
    "verified_at",
}


class ContactRegistryValidationError(ValueError):
    pass


@dataclass(frozen=True)
class OfficialContactRecord:
    contact_id: str
    kind: str
    label: str
    value: str
    role: str
    href: str | None
    source_url: str
    verified_at: str

    def as_action_contact(self) -> ActionContact:
        return ActionContact(
            contact_id=self.contact_id,
            kind=self.kind,
            label=self.label,
            value=self.value,
            role=self.role,
            href=self.href,
        )


def _require_https(value: object, *, code: str) -> str:
    if not isinstance(value, str):
        raise ContactRegistryValidationError(code)
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ContactRegistryValidationError(code)
    return value


def _validate_record(raw: object, *, index: int) -> OfficialContactRecord:
    if not isinstance(raw, dict):
        raise ContactRegistryValidationError(f"invalid_record:{index}")

    missing = REQUIRED_FIELDS.difference(raw)
    if missing:
        raise ContactRegistryValidationError(
            f"missing_field:{index}:{sorted(missing)[0]}"
        )

    for field in REQUIRED_FIELDS.difference({"href"}):
        value = raw[field]
        if not isinstance(value, str) or not value.strip():
            raise ContactRegistryValidationError(f"blank_field:{index}:{field}")

    contact_id = raw["contact_id"].strip()
    kind = raw["kind"].strip()
    label = raw["label"].strip()
    value = raw["value"].strip()
    role = raw["role"].strip()
    href = raw["href"]
    source_url = _require_https(raw["source_url"], code="invalid_source_url")
    verified_at = raw["verified_at"].strip()

    if kind not in {"phone", "web", "institution"}:
        raise ContactRegistryValidationError("invalid_contact_kind")

    if not DATE_PATTERN.fullmatch(verified_at):
        raise ContactRegistryValidationError("invalid_verified_at")
    try:
        date.fromisoformat(verified_at)
    except ValueError as exc:
        raise ContactRegistryValidationError("invalid_verified_at") from exc

    if kind == "phone":
        if not PHONE_PATTERN.fullmatch(value):
            raise ContactRegistryValidationError("invalid_phone_value")
        if href != f"tel:{value}":
            raise ContactRegistryValidationError("phone_href_mismatch")
    elif kind == "web":
        web_href = _require_https(href, code="invalid_web_href")
        if urlparse(web_href).hostname not in ALLOWED_WEB_HOSTS:
            raise ContactRegistryValidationError("unapproved_web_host")
    elif href is not None:
        raise ContactRegistryValidationError("institution_href_must_be_null")

    return OfficialContactRecord(
        contact_id=contact_id,
        kind=kind,
        label=label,
        value=value,
        role=role,
        href=href,
        source_url=source_url,
        verified_at=verified_at,
    )


def load_official_contacts(
    path: Path = DEFAULT_CONTACTS_PATH,
) -> dict[str, OfficialContactRecord]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ContactRegistryValidationError("invalid_contact_registry") from exc

    if not isinstance(document, list):
        raise ContactRegistryValidationError("registry_root_must_be_array")

    records: dict[str, OfficialContactRecord] = {}
    for index, raw in enumerate(document):
        record = _validate_record(raw, index=index)
        if record.contact_id in records:
            raise ContactRegistryValidationError(
                f"duplicate_contact_id:{record.contact_id}"
            )
        records[record.contact_id] = record
    return records


def contacts_for(contact_ids: tuple[str, ...]) -> list[ActionContact]:
    records = load_official_contacts()
    contacts: list[ActionContact] = []
    for contact_id in contact_ids:
        try:
            record = records[contact_id]
        except KeyError as exc:
            raise ContactRegistryValidationError(
                f"unknown_contact_id:{contact_id}"
            ) from exc
        contacts.append(record.as_action_contact())
    return contacts
