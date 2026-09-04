"""Shared Korean phone-number extraction and normalization helpers.

OCR often inserts spaces or line breaks between individual digits. Keeping the
pattern and validator here prevents the masking, case-facts, transfer parser,
and external lookup paths from disagreeing about the same number.
"""

from __future__ import annotations

import re


_SEPARATOR = r"[\s.()\-\u2010-\u2015]*"

# This deliberately matches only known Korean telephone shapes. The callback
# users still validate the digit count, so a loosely separated OCR sequence
# cannot be promoted to a phone number by accident.
PHONE_PATTERN = re.compile(
    rf"(?<!\d)(?:"
    rf"\+?8{_SEPARATOR}2{_SEPARATOR}1{_SEPARATOR}[016789](?:{_SEPARATOR}\d){{7,8}}"
    rf"|"
    rf"0{_SEPARATOR}1{_SEPARATOR}[016789](?:{_SEPARATOR}\d){{7,8}}"
    rf"|0{_SEPARATOR}7{_SEPARATOR}0(?:{_SEPARATOR}\d){{8}}"
    rf"|0{_SEPARATOR}2(?:{_SEPARATOR}\d){{7,8}}"
    rf"|0{_SEPARATOR}3{_SEPARATOR}[1-3](?:{_SEPARATOR}\d){{7,8}}"
    rf"|0{_SEPARATOR}4{_SEPARATOR}[1-4](?:{_SEPARATOR}\d){{7,8}}"
    rf"|0{_SEPARATOR}5{_SEPARATOR}[1-5](?:{_SEPARATOR}\d){{7,8}}"
    rf"|0{_SEPARATOR}6{_SEPARATOR}[1-4](?:{_SEPARATOR}\d){{7,8}}"
    rf"|0{_SEPARATOR}5{_SEPARATOR}0{_SEPARATOR}[2-8](?:{_SEPARATOR}\d){{7,8}}"
    rf"|0{_SEPARATOR}(?:6{_SEPARATOR}0|8{_SEPARATOR}0)(?:{_SEPARATOR}\d){{7,8}}"
    rf"|1{_SEPARATOR}[568]{_SEPARATOR}\d{{2}}{_SEPARATOR}\d{{4}}"
    rf")(?!\d)"
)


def normalize_phone_number(value: str) -> str | None:
    """Return digits for a supported domestic number, or ``None``."""

    digits = re.sub(r"\D", "", value)
    if digits.startswith("82") and len(digits) in {11, 12}:
        # +82 10-1234-5678 -> 01012345678. The leading + is removed above.
        digits = f"0{digits[2:]}"

    if len(digits) == 8 and digits.startswith(("15", "16", "18")):
        return digits
    if digits.startswith("02"):
        return digits if len(digits) in {9, 10} else None
    if digits.startswith("050"):
        return digits if len(digits) in {11, 12} else None
    if digits.startswith("070"):
        return digits if len(digits) == 11 else None
    if digits.startswith(("060", "080")):
        return digits if len(digits) in {10, 11} else None
    if digits.startswith("0"):
        return digits if len(digits) in {10, 11} else None
    return None


def extract_phone_numbers(text: str) -> list[str]:
    """Extract unique normalized phone digits while preserving source order."""

    numbers: list[str] = []
    seen: set[str] = set()
    for match in PHONE_PATTERN.finditer(text):
        normalized = normalize_phone_number(match.group(0))
        if normalized and normalized not in seen:
            seen.add(normalized)
            numbers.append(normalized)
    return numbers
