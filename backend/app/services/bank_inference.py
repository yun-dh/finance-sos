"""Conservative bank candidates from an account-number format.

An account number is never proof of the receiving bank.  This module only
returns review candidates and sends a masked format signature to OpenAI, not
the complete account number.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

from app.schemas import BankCandidate
from app.services.llm_case_profile import (
    HTTP_TIMEOUT_SECONDS,
    LUNA_MODEL,
    OPENAI_RESPONSES_URL,
    response_output_text,
)


SUPPORTED_BANKS: tuple[str, ...] = (
    "KB국민은행",
    "신한은행",
    "우리은행",
    "하나은행",
    "NH농협은행",
    "IBK기업은행",
    "SC제일은행",
    "한국씨티은행",
    "케이뱅크",
    "카카오뱅크",
    "토스뱅크",
    "새마을금고",
    "신협",
    "Sh수협은행",
    "BNK부산은행",
    "BNK경남은행",
    "iM뱅크",
    "광주은행",
    "전북은행",
    "제주은행",
    "우체국",
    "저축은행",
)

# These are weak format signals only.  They intentionally return more than
# one candidate and keep the confidence low because Korean account formats
# overlap between institutions and can change over time.
ACCOUNT_PREFIX_HINTS: dict[str, tuple[str, ...]] = {
    "001": ("KB국민은행", "신한은행", "우리은행"),
    "003": ("IBK기업은행", "NH농협은행", "신한은행"),
    "100": ("우리은행", "하나은행", "신한은행"),
    "101": ("하나은행", "우리은행", "신한은행"),
    "110": ("신한은행", "KB국민은행", "우리은행"),
    "312": ("NH농협은행", "신한은행", "우리은행"),
    "333": ("카카오뱅크", "토스뱅크", "케이뱅크"),
    "464": ("토스뱅크", "카카오뱅크", "케이뱅크"),
}


def _account_signature(account: str) -> dict[str, Any]:
    groups = tuple(group for group in re.split(r"[-\s]+", account.strip()) if group)
    digits = re.sub(r"\D", "", account)
    return {
        "digit_count": len(digits),
        "group_lengths": [len(group) for group in groups],
        "has_separator": bool(re.search(r"[-\s]", account)),
        # The prefix is limited to three digits; the complete account number
        # is deliberately never included in the model request.
        "prefix": digits[:3],
    }


def fallback_bank_candidates(account: str, *, parsed_bank: str | None = None) -> list[BankCandidate]:
    """Return low-confidence candidates when the model is unavailable."""

    if parsed_bank and parsed_bank in SUPPORTED_BANKS:
        names = (parsed_bank, *ACCOUNT_PREFIX_HINTS.get(_account_signature(account)["prefix"], ()))
        source = "ocr"
        first_confidence = 0.99
        first_reason = "OCR에서 금융회사명이 함께 확인된 값입니다. 원본과 대조해주세요."
    else:
        names = ACCOUNT_PREFIX_HINTS.get(
            _account_signature(account)["prefix"],
            ("KB국민은행", "신한은행", "우리은행"),
        )
        source = "account_format"
        first_confidence = 0.42
        first_reason = "계좌번호 형식과 앞자리만 참고한 후보이며, 계좌번호만으로 은행을 확정할 수 없습니다."

    candidates: list[BankCandidate] = []
    for index, name in enumerate(dict.fromkeys(names)):
        candidates.append(
            BankCandidate(
                bank=name,
                confidence=first_confidence if index == 0 else max(0.2, first_confidence - index * 0.08),
                reason=first_reason if index == 0 else "계좌번호 형식과 앞자리에서 함께 검토할 수 있는 후보입니다.",
                source=source,
            )
        )
    return candidates[:3]


def infer_bank_candidates(
    account: str,
    *,
    parsed_bank: str | None = None,
    client: httpx.Client | None = None,
) -> list[BankCandidate]:
    """Ask OpenAI for conservative bank candidates, with a deterministic fallback."""

    fallback = fallback_bank_candidates(account, parsed_bank=parsed_bank)
    if parsed_bank:
        return fallback

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key or not account.strip():
        return fallback

    signature = _account_signature(account)
    payload = {
        "model": LUNA_MODEL,
        "input": [
            {
                "role": "system",
                "content": (
                    "한국 계좌번호 형식에서 검토 가능한 은행 후보를 최대 3개 제시하세요. "
                    "계좌번호만으로 은행을 확정하지 말고 confidence를 낮게 유지하세요. "
                    f"은행명은 다음 목록에서만 선택하세요: {', '.join(SUPPORTED_BANKS)}. "
                    "후보가 없으면 빈 배열을 반환하세요."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(signature, ensure_ascii=False),
            },
        ],
        "text": {
            "format": {
                "type": "json_schema",
                "name": "finance_sos_bank_candidates",
                "strict": True,
                "schema": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "candidates": {
                            "type": "array",
                            "maxItems": 3,
                            "items": {
                                "type": "object",
                                "additionalProperties": False,
                                "properties": {
                                    "bank": {"type": "string", "enum": list(SUPPORTED_BANKS)},
                                    "confidence": {"type": "number", "minimum": 0, "maximum": 0.75},
                                    "reason": {"type": "string", "maxLength": 180},
                                },
                                "required": ["bank", "confidence", "reason"],
                            },
                        }
                    },
                    "required": ["candidates"],
                },
            }
        },
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    owns_client = client is None
    http_client = client or httpx.Client(timeout=HTTP_TIMEOUT_SECONDS)
    try:
        response = http_client.post(  # type: ignore[attr-defined]
            OPENAI_RESPONSES_URL,
            headers=headers,
            json=payload,
            timeout=HTTP_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        parsed = json.loads(response_output_text(response.json()))  # type: ignore[attr-defined]
        candidates = parsed.get("candidates", []) if isinstance(parsed, dict) else []
        validated: list[BankCandidate] = []
        for item in candidates:
            if not isinstance(item, dict) or item.get("bank") not in SUPPORTED_BANKS:
                continue
            confidence = item.get("confidence")
            if not isinstance(confidence, (int, float)):
                continue
            validated.append(
                BankCandidate(
                    bank=item["bank"],
                    confidence=min(0.75, max(0, float(confidence))),
                    reason=str(item.get("reason") or "계좌번호 형식 기반 후보입니다. 원본 또는 금융회사 공식 채널에서 확인해주세요.")[:180],
                    source="openai",
                )
            )
        if validated:
            return validated
    except (httpx.HTTPError, ValueError, TypeError, json.JSONDecodeError):
        pass
    finally:
        if owns_client:
            http_client.close()  # type: ignore[attr-defined]
    return fallback
