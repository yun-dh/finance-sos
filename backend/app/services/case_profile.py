from __future__ import annotations

from dataclasses import dataclass
from typing import Any


CASE_PROFILE_FIELDS = (
    "fraud_family",
    "impersonated_entity",
    "lure",
    "contact_channels",
    "requested_actions",
    "attack_techniques",
    "target_assets",
    "payment_methods",
    "victim_actions",
    "compromise_states",
    "urgency_tactics",
)


def _as_values(value: Any, field: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ValueError(f"case profile field '{field}' must be a list")

    values: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"case profile field '{field}' contains an invalid value")
        cleaned = item.strip()
        if cleaned not in values:
            values.append(cleaned)
    return tuple(values)


@dataclass(frozen=True)
class CaseProfile:
    fraud_family: tuple[str, ...] = ()
    impersonated_entity: tuple[str, ...] = ()
    lure: tuple[str, ...] = ()
    contact_channels: tuple[str, ...] = ()
    requested_actions: tuple[str, ...] = ()
    attack_techniques: tuple[str, ...] = ()
    target_assets: tuple[str, ...] = ()
    payment_methods: tuple[str, ...] = ()
    victim_actions: tuple[str, ...] = ()
    compromise_states: tuple[str, ...] = ()
    urgency_tactics: tuple[str, ...] = ()

    @classmethod
    def from_raw(
        cls,
        raw: Any,
        *,
        require_all_fields: bool = False,
    ) -> "CaseProfile":
        if not isinstance(raw, dict):
            if raw is None and not require_all_fields:
                raw = {}
            else:
                raise ValueError("case profile must be an object")

        unknown_fields = set(raw).difference(CASE_PROFILE_FIELDS)
        if unknown_fields:
            fields = ", ".join(sorted(unknown_fields))
            raise ValueError(f"unknown case profile fields: {fields}")

        if require_all_fields:
            missing_fields = set(CASE_PROFILE_FIELDS).difference(raw)
            if missing_fields:
                fields = ", ".join(sorted(missing_fields))
                raise ValueError(f"missing case profile fields: {fields}")

        values = {
            field: _as_values(raw.get(field), field)
            for field in CASE_PROFILE_FIELDS
        }
        return cls(**values)

    def as_dict(self) -> dict[str, tuple[str, ...]]:
        return {
            field: tuple(getattr(self, field))
            for field in CASE_PROFILE_FIELDS
        }

    def tokens(self) -> tuple[str, ...]:
        return tuple(
            f"{field}:{value}"
            for field in CASE_PROFILE_FIELDS
            for value in getattr(self, field)
        )
