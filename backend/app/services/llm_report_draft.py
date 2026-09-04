"""Evidence-bound ECRM draft sections powered by the Responses API.

The model receives masked fact atoms and may only choose their IDs for each
section. The server renders the final Korean sentences from those exact atoms,
so an invented account, amount, date, name, or event cannot enter the draft.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass

import httpx

from app.schemas import (
    DamageReportDraftRequest,
    DamageReportDraftResponse,
    DamageReportDraftSections,
)
from app.services.llm_case_profile import (
    HTTP_TIMEOUT_SECONDS,
    LUNA_MODEL,
    OPENAI_RESPONSES_URL,
    response_output_text,
)
from app.services.ocr import mask_sensitive_data


SECTION_NAMES = (
    "damage_details",
    "incident_narrative",
    "current_situation",
)
CHANNEL_LABELS = {
    "message": "문자·메신저",
    "phone": "전화",
    "email": "이메일",
    "web_qr": "웹사이트·QR코드",
    "app": "앱",
    "social_trade": "SNS·온라인 거래",
    "other": "기타 경로",
}
ANSWER_FACTS: dict[str, dict[str, tuple[str, tuple[str, ...]]]] = {
    "financial_loss": {
        "none": ("금전 피해는 아직 발생하지 않았다고 답했습니다.", ("damage_details",)),
        "transfer": ("계좌이체 또는 송금을 했다고 답했습니다.", ("damage_details", "incident_narrative")),
        "payment": ("카드·간편결제·소액결제가 발생했다고 답했습니다.", ("damage_details", "incident_narrative")),
        "cash_or_asset": ("현금·상품권·가상자산을 전달했다고 답했습니다.", ("damage_details", "incident_narrative")),
    },
    "requested_action": {
        "transfer_or_withdrawal": ("상대방은 송금·계좌이체 또는 현금 인출을 요구했습니다.", ("incident_narrative",)),
        "loan_repayment": ("상대방은 대출금 상환을 요구했습니다.", ("incident_narrative",)),
        "upfront_fee": ("상대방은 공탁금·보증금·수수료 또는 선입금을 요구했습니다.", ("incident_narrative",)),
        "info_or_code": ("상대방은 개인정보 또는 인증번호 입력을 요구했습니다.", ("incident_narrative",)),
        "app_or_remote": ("상대방은 앱 설치·삭제 또는 원격제어를 요구했습니다.", ("incident_narrative",)),
        "secrecy_or_isolation": ("상대방은 통화를 유지하거나 주변에 알리지 말라고 요구했습니다.", ("incident_narrative",)),
        "none": ("상대방의 특별한 요구는 없었다고 답했습니다.", ("incident_narrative",)),
    },
    "exposed_info": {
        "contact_basic": ("이름·연락처·주소를 전달했다고 답했습니다.", ("damage_details", "incident_narrative")),
        "identity_document": ("신분증·운전면허증·여권 사진을 전달했다고 답했습니다.", ("damage_details", "incident_narrative")),
        "card_details": ("카드번호·CVC를 전달했다고 답했습니다.", ("damage_details", "incident_narrative")),
        "account_number": ("계좌번호를 전달했다고 답했습니다.", ("damage_details", "incident_narrative")),
        "credentials": ("비밀번호 또는 금융앱 로그인 정보를 전달했다고 답했습니다.", ("damage_details", "incident_narrative")),
        "verification_code": ("인증번호·OTP·보안카드 정보를 전달했다고 답했습니다.", ("damage_details", "incident_narrative")),
        "none": ("상대방에게 정보를 전달하지 않았다고 답했습니다.", ("incident_narrative",)),
    },
    "transaction_timing": {
        "today": ("금전 피해는 오늘 또는 24시간 이내에 발생했다고 답했습니다.", ("incident_narrative",)),
        "within_week": ("금전 피해는 일주일 이내에 발생했다고 답했습니다.", ("incident_narrative",)),
        "earlier": ("금전 피해는 일주일보다 이전에 발생했다고 답했습니다.", ("incident_narrative",)),
        "multiple": ("금전 피해가 여러 차례 발생했다고 답했습니다.", ("incident_narrative", "damage_details")),
    },
    "additional_demand": {
        "yes": ("상대방의 추가 송금 또는 추가 행동 요구가 있었습니다.", ("current_situation",)),
        "no": ("상대방의 추가 요구는 없었다고 답했습니다.", ("current_situation",)),
    },
    "digital_action": {
        "link_clicked": ("상대방이 보낸 링크를 눌렀다고 답했습니다.", ("incident_narrative",)),
        "qr_scanned": ("상대방이 안내한 QR코드를 스캔했다고 답했습니다.", ("incident_narrative",)),
        "attachment_opened": ("상대방이 보낸 첨부파일을 열었다고 답했습니다.", ("incident_narrative",)),
        "app_downloaded": ("상대방이 안내한 앱을 내려받았다고 답했습니다.", ("incident_narrative",)),
        "none": ("링크·QR코드·첨부파일과 관련한 행동은 하지 않았다고 답했습니다.", ("incident_narrative",)),
    },
    "app_action": {
        "installed": ("상대방이 안내한 앱을 설치했다고 답했습니다.", ("incident_narrative",)),
        "permission_allowed": ("설치한 앱에 접근 권한을 허용했다고 답했습니다.", ("incident_narrative", "current_situation")),
        "remote_control": ("원격제어 또는 화면공유를 허용했다고 답했습니다.", ("incident_narrative", "current_situation")),
        "security_app_deleted": ("기존 금융·보안 앱을 삭제했다고 답했습니다.", ("incident_narrative", "current_situation")),
        "not_installed": ("상대방이 안내한 앱은 설치하지 않았다고 답했습니다.", ("incident_narrative",)),
    },
    "trade_status": {
        "payment_sent": ("거래 대금을 보냈다고 답했습니다.", ("damage_details", "incident_narrative")),
        "seller_off_platform": ("상대방이 거래 플랫폼 밖의 결제를 요구했다고 답했습니다.", ("incident_narrative",)),
        "delivery_missing": ("거래한 상품을 받지 못했다고 답했습니다.", ("damage_details", "current_situation")),
        "seller_disappeared": ("상대방과 연락이 끊겼다고 답했습니다.", ("current_situation",)),
        "no_payment": ("아직 거래 대금을 보내지 않았다고 답했습니다.", ("damage_details",)),
    },
}

# The model only chooses fact IDs.  These labels are used when the selected
# facts are rendered into the editable Korean fields so the result stays a
# compact, checkable outline instead of a string of repetitive prose.
ANSWER_DRAFT_LABELS = {
    "financial_loss": "유형",
    "exposed_info": "전달·노출 정보",
    "requested_action": "상대방 요구",
    "transaction_timing": "피해 시점",
    "additional_demand": "추가 요구",
    "digital_action": "디지털 행동",
    "app_action": "앱·기기 행동",
    "trade_status": "거래 상태",
}
ANSWER_DRAFT_VALUES = {
    "financial_loss": {
        "none": "금전 피해 없음",
        "transfer": "계좌이체 및 송금",
        "payment": "카드·간편결제·소액결제",
        "cash_or_asset": "현금·상품권·가상자산 전달",
    },
    "exposed_info": {
        "contact_basic": "이름·연락처·주소 전달",
        "identity_document": "신분증·운전면허증·여권 사진 전달",
        "card_details": "카드번호·CVC 전달",
        "account_number": "계좌번호 전달",
        "credentials": "비밀번호·금융앱 로그인 정보 전달",
        "verification_code": "인증번호·OTP·보안카드 정보 전달",
        "none": "노출한 정보 없음",
    },
    "requested_action": {
        "transfer_or_withdrawal": "송금·계좌이체·현금 인출",
        "loan_repayment": "대출금 상환",
        "upfront_fee": "공탁금·보증금·수수료·선입금",
        "info_or_code": "개인정보·인증번호 입력",
        "app_or_remote": "앱 설치·삭제·원격제어",
        "secrecy_or_isolation": "통화 유지·주변에 알리지 않기",
        "none": "특별한 요구 없음",
    },
    "transaction_timing": {
        "today": "오늘 또는 24시간 이내",
        "within_week": "일주일 이내",
        "earlier": "일주일보다 이전",
        "multiple": "여러 차례 발생",
    },
    "additional_demand": {
        "yes": "추가 연락·추가 송금·행동 요구 있음",
        "no": "추가 요구 없음",
    },
    "digital_action": {
        "link_clicked": "링크를 누름",
        "qr_scanned": "QR코드를 스캔함",
        "attachment_opened": "첨부파일을 엶",
        "app_downloaded": "앱을 내려받음",
        "none": "링크·QR·첨부파일 관련 행동 없음",
    },
    "app_action": {
        "installed": "앱을 설치함",
        "permission_allowed": "앱 접근 권한을 허용함",
        "remote_control": "원격제어·화면공유를 허용함",
        "security_app_deleted": "기존 금융·보안 앱을 삭제함",
        "not_installed": "상대방 안내 앱을 설치하지 않음",
    },
    "trade_status": {
        "payment_sent": "거래 대금을 보냄",
        "seller_off_platform": "플랫폼 밖 결제를 요구받음",
        "delivery_missing": "상품을 받지 못함",
        "seller_disappeared": "상대방과 연락이 끊김",
        "no_payment": "아직 거래 대금을 보내지 않음",
    },
}


@dataclass(frozen=True)
class FactAtom:
    id: str
    prompt_text: str
    output_text: str
    sections: tuple[str, ...]


def _sentence(value: str) -> str:
    compact = re.sub(r"\s+", " ", value).strip()
    if compact and ":" not in compact and compact[-1] not in ".!?":
        compact += "."
    return compact


def _display_datetime(value: str) -> str:
    match = re.fullmatch(
        r"(?P<year>20\d{2})-(?P<month>\d{2})-(?P<day>\d{2})T(?P<hour>\d{2}):(?P<minute>\d{2})",
        value.strip(),
    )
    if not match:
        return value.strip()
    return (
        f"{int(match.group('year'))}년 {int(match.group('month'))}월 "
        f"{int(match.group('day'))}일 {int(match.group('hour'))}시 "
        f"{int(match.group('minute'))}분"
    )


def _answer_values(request: DamageReportDraftRequest, key: str) -> list[str]:
    value = request.answers.get(key)
    return value if isinstance(value, list) else [value] if value else []


def _answer_draft_output(key: str, value: str, fallback: str) -> str:
    label = ANSWER_DRAFT_LABELS.get(key)
    value_text = ANSWER_DRAFT_VALUES.get(key, {}).get(value)
    if not label or not value_text:
        return fallback
    return f"{label}: {value_text}"


def build_fact_atoms(request: DamageReportDraftRequest) -> list[FactAtom]:
    atoms: list[FactAtom] = []

    def add(prompt_text: str, output_text: str, sections: tuple[str, ...]) -> None:
        rendered = _sentence(output_text)
        if not rendered:
            return
        atom_id = f"F{len(atoms) + 1}"
        atoms.append(
            FactAtom(
                id=atom_id,
                prompt_text=_sentence(mask_sensitive_data(prompt_text)),
                output_text=rendered,
                sections=sections,
            )
        )

    channel_labels = [CHANNEL_LABELS[channel] for channel in request.channels if channel in CHANNEL_LABELS]
    if channel_labels:
        channel_text = "·".join(dict.fromkeys(channel_labels))
        add(
            f"상대방과의 접촉 경로는 {channel_text}입니다.",
            f"상대방과의 접촉 경로는 {channel_text}였습니다.",
            ("incident_narrative",),
        )

    for key, value_map in ANSWER_FACTS.items():
        for value in _answer_values(request, key):
            fact = value_map.get(value)
            if fact:
                text, sections = fact
                add(text, _answer_draft_output(key, value, text), sections)

    for key, value in request.answer_notes.items():
        if isinstance(value, str) and value.strip():
            add(f"사용자 설명({key}): {value}", value, ("incident_narrative", "damage_details"))

    description = request.additional_info.get("description", "").strip()
    if description:
        add(f"사용자가 추가로 설명한 내용: {description}", description, ("incident_narrative", "damage_details"))

    facts = request.facts
    displayed_datetime = _display_datetime(facts.occurred_at)
    direct_atoms = (
        (facts.amount, "선택한 이체 내역에서 피해금액 <피해금액>을 확인했습니다.", f"피해 금액: {facts.amount}", ("damage_details", "incident_narrative")),
        (facts.occurred_at, "선택한 이체 내역에서 피해 일시 <피해일시>를 확인했습니다.", f"피해 일시: {displayed_datetime}", ("incident_narrative",)),
        (facts.service_or_place, "거래 또는 연락이 이루어진 곳은 <서비스>입니다.", f"거래·연락 경로: {facts.service_or_place}", ("incident_narrative",)),
        (facts.counterparty_identity, "상대방으로 확인한 이름·닉네임·아이디는 <상대방>입니다.", f"상대방 이름·닉네임·아이디: {facts.counterparty_identity}", ("incident_narrative",)),
        (facts.bank, "선택한 이체 내역의 은행명은 <은행명>입니다.", f"은행명: {facts.bank}", ("incident_narrative",)),
        (facts.account, "선택한 이체 내역의 상대방 계좌번호는 <계좌번호>입니다.", f"상대방 계좌번호: {facts.account}", ("incident_narrative",)),
        (facts.damage_details, "사용자가 작성한 구체적인 피해 내역: <사용자작성피해내역>", f"손실 내용: {facts.damage_details}", ("damage_details",)),
        (facts.incident_narrative, "사용자가 작성한 사건 경위: <사용자작성사건경위>", f"피해 발생·진행 경위: {facts.incident_narrative}", ("incident_narrative",)),
        (facts.current_situation, "사용자가 작성한 현재 상황: <사용자작성현재상황>", f"현재 상황: {facts.current_situation}", ("current_situation",)),
    )
    for value, prompt_text, output_text, sections in direct_atoms:
        if value.strip():
            add(prompt_text, output_text, sections)

    return atoms


def _fallback_selection(atoms: list[FactAtom]) -> dict[str, list[str]]:
    return {
        section: [atom.id for atom in atoms if section in atom.sections][:12]
        for section in SECTION_NAMES
    }


def _validated_selection(raw: object, atoms: list[FactAtom]) -> dict[str, list[str]]:
    allowed = {atom.id: atom for atom in atoms}
    fallback = _fallback_selection(atoms)
    payload = raw.get("sections", {}) if isinstance(raw, dict) else {}
    if not isinstance(payload, dict):
        return fallback

    selected: dict[str, list[str]] = {}
    for section in SECTION_NAMES:
        raw_ids = payload.get(section, [])
        if not isinstance(raw_ids, list):
            selected[section] = fallback[section]
            continue
        valid_ids = []
        for raw_id in raw_ids:
            atom = allowed.get(str(raw_id))
            if atom and section in atom.sections and atom.id not in valid_ids:
                valid_ids.append(atom.id)
        selected[section] = [
            *valid_ids,
            *(atom_id for atom_id in fallback[section] if atom_id not in valid_ids),
        ][:12]
    return selected


def _compact_outline_lines(lines: list[str]) -> list[str]:
    """Deduplicate facts and combine repeated ``label: value`` lines.

    A multi-select answer such as exposed information creates one fact atom per
    selected value. Rendering those atoms with the same label on separate lines
    is noisy and makes the report look duplicated, so values are grouped while
    their original order is retained.
    """

    unique_lines = list(dict.fromkeys(line.strip() for line in lines if line.strip()))
    rendered: list[str] = []
    grouped_indexes: dict[str, int] = {}
    for line in unique_lines:
        label, separator, value = line.partition(":")
        normalized_label = label.strip()
        normalized_value = value.strip()
        if separator and normalized_label and normalized_value and len(normalized_label) <= 40:
            index = grouped_indexes.get(normalized_label)
            if index is not None:
                existing_label, _, existing_value = rendered[index].partition(":")
                values = [item.strip() for item in existing_value.split(" · ") if item.strip()]
                if normalized_value not in values:
                    rendered[index] = f"{existing_label}: {' · '.join([*values, normalized_value])}"
                continue
            grouped_indexes[normalized_label] = len(rendered)
        rendered.append(line)
    return rendered


def _render_sections(selection: dict[str, list[str]], atoms: list[FactAtom]) -> DamageReportDraftSections:
    by_id = {atom.id: atom for atom in atoms}
    rendered = {
        section: "\n".join(
            _compact_outline_lines([
                by_id[atom_id].output_text
                for atom_id in selection.get(section, [])
                if atom_id in by_id and by_id[atom_id].output_text
            ])
        )
        for section in SECTION_NAMES
    }
    return DamageReportDraftSections(**rendered)


class LunaReportDraftGenerator:
    def __init__(self, *, client: httpx.Client | None = None) -> None:
        self.client = client

    def generate(self, request: DamageReportDraftRequest) -> DamageReportDraftResponse:
        atoms = build_fact_atoms(request)
        fallback = _fallback_selection(atoms)
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            return DamageReportDraftResponse(
                sections=_render_sections(fallback, atoms),
                generation_mode="fallback",
                notice="AI 연결을 사용할 수 없어 확인된 정보만 규칙에 따라 정리했습니다.",
            )

        try:
            response = self._post(api_key, atoms)
            response.raise_for_status()
            parsed = json.loads(response_output_text(response.json()))
            selection = _validated_selection(parsed, atoms)
        except (httpx.HTTPError, ValueError, TypeError, json.JSONDecodeError):
            return DamageReportDraftResponse(
                sections=_render_sections(fallback, atoms),
                generation_mode="fallback",
                notice="AI 초안 생성이 지연되어 확인된 정보만 규칙에 따라 정리했습니다. 모든 문장은 직접 수정할 수 있습니다.",
            )

        return DamageReportDraftResponse(
            sections=_render_sections(selection, atoms),
            generation_mode="ai",
            notice="AI가 확인된 사실 항목만 골라 개괄식으로 정리했습니다. 원본과 대조한 뒤 수정해주세요.",
        )

    def _post(self, api_key: str, atoms: list[FactAtom]) -> httpx.Response:
        fact_payload = [
            {"id": atom.id, "text": atom.prompt_text, "allowed_sections": list(atom.sections)}
            for atom in atoms
        ]
        payload = {
            "model": LUNA_MODEL,
            "input": [
                {
                    "role": "system",
                    "content": (
                        "You organize fact-bound Korean ECRM report material. Return JSON only with a sections object "
                        "containing damage_details, incident_narrative, and current_situation arrays. "
                        "Each array may contain only supplied fact IDs whose allowed_sections includes that section. "
                        "Order useful facts naturally, remove redundancy, and never write prose, values, or new IDs."
                    ),
                },
                {"role": "user", "content": json.dumps(fact_payload, ensure_ascii=False)},
            ],
            "text": {"format": {"type": "json_object"}},
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        if self.client is not None:
            return self.client.post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=HTTP_TIMEOUT_SECONDS)
        with httpx.Client() as client:
            return client.post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=HTTP_TIMEOUT_SECONDS)
