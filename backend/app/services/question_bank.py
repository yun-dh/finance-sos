from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.services.case_profile import CASE_PROFILE_FIELDS, CaseProfile
from app.services.ocr import mask_sensitive_data


DEFAULT_QUESTION_BANK_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "questions" / "question_bank.json"
)


@dataclass(frozen=True)
class QuestionOptionDefinition:
    id: str
    label: str
    profile_updates: dict[str, tuple[str, ...]]
    visible: bool = True


@dataclass(frozen=True)
class QuestionDefinition:
    id: str
    text: str
    options: tuple[QuestionOptionDefinition, ...]
    multi: bool
    helper: str | None
    priority: int
    active: bool
    confirmation_required: bool
    situations: tuple[str, ...]
    conditions: dict[str, Any]
    target_fields: tuple[str, ...]
    profile_evidence: dict[str, tuple[str, ...]]

    @property
    def options_by_id(self) -> dict[str, QuestionOptionDefinition]:
        return {option.id: option for option in self.options}


@dataclass(frozen=True)
class QuestionSelection:
    question: QuestionDefinition | None
    profile: CaseProfile
    triage_complete: bool
    remaining_question_count: int


def _as_string_tuple(value: Any, *, field: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ValueError(f"question bank field '{field}' must be a list")
    values: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"question bank field '{field}' contains an invalid value")
        cleaned = item.strip()
        if cleaned not in values:
            values.append(cleaned)
    return tuple(values)


def _parse_profile_updates(raw: Any) -> dict[str, tuple[str, ...]]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("question option profile_updates must be an object")
    unknown_fields = set(raw).difference(CASE_PROFILE_FIELDS)
    if unknown_fields:
        fields = ", ".join(sorted(unknown_fields))
        raise ValueError(f"question bank contains unknown profile fields: {fields}")
    return {
        field: _as_string_tuple(values, field=field)
        for field, values in raw.items()
    }


def _load_question_definitions(path: str | Path) -> tuple[QuestionDefinition, ...]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("questions"), list):
        raise ValueError("question bank must contain a questions list")

    definitions: list[QuestionDefinition] = []
    seen_ids: set[str] = set()
    for item in raw["questions"]:
        if not isinstance(item, dict):
            raise ValueError("question bank question must be an object")
        question_id = str(item.get("id", "")).strip()
        if not question_id or question_id in seen_ids:
            raise ValueError(f"question bank contains duplicate or empty id: {question_id}")
        seen_ids.add(question_id)

        raw_options = item.get("options", [])
        if not isinstance(raw_options, list) or not raw_options:
            raise ValueError(f"question '{question_id}' must contain options")
        options: list[QuestionOptionDefinition] = []
        seen_option_ids: set[str] = set()
        for raw_option in raw_options:
            if not isinstance(raw_option, dict):
                raise ValueError(f"question '{question_id}' option must be an object")
            option_id = str(raw_option.get("id", "")).strip()
            label = str(raw_option.get("label", "")).strip()
            if not option_id or not label or option_id in seen_option_ids:
                raise ValueError(f"question '{question_id}' contains an invalid option")
            seen_option_ids.add(option_id)
            options.append(
                QuestionOptionDefinition(
                    id=option_id,
                    label=label,
                    profile_updates=_parse_profile_updates(raw_option.get("profile_updates", {})),
                    visible=bool(raw_option.get("visible", True)),
                )
            )

        # Every question must have a safe escape hatch for cases that do not
        # fit the reviewed choices. Notes are carried separately from profile
        # updates, so free text never becomes an unverified taxonomy value.
        existing_ids = {option.id for option in options}
        for option_id, label in (
            ("unknown", "잘 모르겠어요"),
            ("free_description", "직접 설명하기"),
        ):
            if option_id not in existing_ids:
                options.append(
                    QuestionOptionDefinition(
                        id=option_id,
                        label=label,
                        profile_updates={},
                )
            )

        # Some legacy questions contain a visible alias such as ``not_sure``
        # alongside the shared ``unknown`` option. Keep the first visible
        # wording only; both IDs remain in the definition for old answers.
        visible_labels: set[str] = set()
        normalized_options: list[QuestionOptionDefinition] = []
        for option in options:
            if option.visible and option.label in visible_labels:
                normalized_options.append(
                    QuestionOptionDefinition(
                        id=option.id,
                        label=option.label,
                        profile_updates=option.profile_updates,
                        visible=False,
                    )
                )
                continue
            if option.visible:
                visible_labels.add(option.label)
            normalized_options.append(option)
        options = normalized_options

        target_fields = _as_string_tuple(item.get("target_fields", []), field="target_fields")
        unknown_targets = set(target_fields).difference(CASE_PROFILE_FIELDS)
        if unknown_targets:
            fields = ", ".join(sorted(unknown_targets))
            raise ValueError(f"question '{question_id}' has unknown target fields: {fields}")

        raw_evidence = item.get("profile_evidence", {})
        if not isinstance(raw_evidence, dict):
            raise ValueError(f"question '{question_id}' profile_evidence must be an object")
        evidence = {
            field: _as_string_tuple(values, field=f"profile_evidence.{field}")
            for field, values in raw_evidence.items()
        }
        unknown_evidence = set(evidence).difference(CASE_PROFILE_FIELDS)
        if unknown_evidence:
            fields = ", ".join(sorted(unknown_evidence))
            raise ValueError(f"question '{question_id}' has unknown evidence fields: {fields}")

        definitions.append(
            QuestionDefinition(
                id=question_id,
                text=str(item.get("text", "")).strip(),
                options=tuple(options),
                multi=bool(item.get("multi", False)),
                helper=str(item["helper"]).strip() if item.get("helper") else None,
                priority=int(item.get("priority", 0)),
                active=bool(item.get("active", True)),
                confirmation_required=bool(item.get("confirmation_required", False)),
                situations=_as_string_tuple(item.get("situations", []), field="situations"),
                conditions=item.get("conditions", {}) if isinstance(item.get("conditions", {}), dict) else {},
                target_fields=target_fields,
                profile_evidence=evidence,
            )
        )

    return tuple(definitions)


class QuestionBank:
    def __init__(self, path: str | Path = DEFAULT_QUESTION_BANK_PATH) -> None:
        self.path = Path(path)
        self.questions = _load_question_definitions(self.path)
        self._questions_by_id = {question.id: question for question in self.questions}

    def get(self, question_id: str) -> QuestionDefinition | None:
        return self._questions_by_id.get(question_id)


QUESTION_BANK = QuestionBank()


CHANNEL_PROFILE_VALUES: dict[str, tuple[str, ...]] = {
    "phone": ("phone",),
    "message": ("sms", "messenger"),
    "email": ("email",),
    "web_qr": ("web_qr",),
    "app": ("app",),
    "social_trade": ("social", "marketplace"),
}


def _answer_values(value: Any) -> tuple[str, ...]:
    if isinstance(value, list):
        return tuple(str(item) for item in value)
    if value is None:
        return ()
    return (str(value),)


def _profile_accumulator() -> dict[str, set[str]]:
    return {field: set() for field in CASE_PROFILE_FIELDS}


def _add(accumulator: dict[str, set[str]], field: str, values: tuple[str, ...] | list[str]) -> None:
    if field in accumulator:
        accumulator[field].update(value for value in values if value)


def _apply_updates(
    accumulator: dict[str, set[str]],
    updates: dict[str, tuple[str, ...]],
) -> None:
    for field, values in updates.items():
        _add(accumulator, field, values)


def _add_explicit_legacy_answers(
    accumulator: dict[str, set[str]],
    answers: dict[str, Any],
) -> None:
    if answers.get("transfer") == "네, 보냈어요":
        _apply_updates(
            accumulator,
            {
                "victim_actions": ("transfer_completed",),
                "compromise_states": ("financial_loss",),
                "payment_methods": ("bank_transfer",),
                "target_assets": ("money", "bank_account"),
            },
        )
    if answers.get("personal_info") == "네, 입력했어요":
        _apply_updates(
            accumulator,
            {
                "victim_actions": ("credentials_shared",),
                "compromise_states": ("financial_info_exposed",),
                "target_assets": ("credentials",),
            },
        )
    if answers.get("link") == "네, 했어요":
        _apply_updates(
            accumulator,
            {
                "victim_actions": ("link_clicked",),
                "attack_techniques": ("phishing_link",),
            },
        )


def _add_text_profile(accumulator: dict[str, set[str]], text: str) -> None:
    normalized = mask_sensitive_data(text).casefold()
    if not normalized.strip():
        return

    def has(*terms: str) -> bool:
        return any(term.casefold() in normalized for term in terms)

    if has("경찰", "검찰", "법원"):
        _add(accumulator, "impersonated_entity", ("law_enforcement",))
        _add(accumulator, "fraud_family", ("institution_impersonation",))
        _add(accumulator, "attack_techniques", ("impersonation",))
    if has("금융감독원", "정부기관", "공공기관"):
        _add(accumulator, "impersonated_entity", ("public_agency",))
        _add(accumulator, "fraud_family", ("institution_impersonation",))
        _add(accumulator, "attack_techniques", ("impersonation",))
    if has("은행", "금융기관"):
        _add(accumulator, "impersonated_entity", ("financial_institution",))
        _add(accumulator, "fraud_family", ("institution_impersonation",))
        _add(accumulator, "attack_techniques", ("impersonation",))
    if has("카드사", "카드회사"):
        _add(accumulator, "impersonated_entity", ("card_company",))
        _add(accumulator, "fraud_family", ("payment_fraud",))
        _add(accumulator, "attack_techniques", ("impersonation",))
    if has("택배", "배송조회", "우체국"):
        _add(accumulator, "impersonated_entity", ("delivery_company",))
        _add(accumulator, "fraud_family", ("delivery_scam",))
        _add(accumulator, "lure", ("delivery_notice",))
    if has("가족", "엄마", "아빠", "아들", "딸", "지인"):
        _add(accumulator, "impersonated_entity", ("family_or_friend",))
        _add(accumulator, "fraud_family", ("family_impersonation",))
        _add(accumulator, "lure", ("family_emergency",))
    if has("대출"):
        _add(accumulator, "impersonated_entity", ("loan_provider",))
        _add(accumulator, "fraud_family", ("loan_fraud",))
    if has("투자", "리딩방", "주식"):
        _add(accumulator, "impersonated_entity", ("investment_company",))
        _add(accumulator, "fraud_family", ("investment_fraud",))
    if has("중고거래", "쇼핑몰", "판매자"):
        _add(accumulator, "impersonated_entity", ("seller",))
        _add(accumulator, "fraud_family", ("online_trade_fraud",))

    if has("문자", "sms") and has("링크", "url"):
        _add(accumulator, "contact_channels", ("sms",))
        _add(accumulator, "attack_techniques", ("smishing",))
    if has("카카오톡", "텔레그램", "메신저", "오픈채팅"):
        _add(accumulator, "contact_channels", ("messenger",))
    if has("큐알", "qr코드", "qr"):
        _add(accumulator, "attack_techniques", ("quishing",))
    if has("링크", "http://", "https://", "url"):
        _add(accumulator, "attack_techniques", ("phishing_link", "fake_website"))
    if has("앱 설치", "앱을 설치", "악성 앱"):
        _add(accumulator, "requested_actions", ("install_app",))
        _add(accumulator, "attack_techniques", ("malicious_app",))
        _add(accumulator, "target_assets", ("mobile_device",))
    if has("원격제어", "원격 지원", "화면공유"):
        _add(accumulator, "requested_actions", ("remote_control",))
        _add(accumulator, "attack_techniques", ("remote_control",))
        _add(accumulator, "target_assets", ("mobile_device",))
    if has("송금", "이체", "입금", "안전계좌"):
        _add(accumulator, "requested_actions", ("transfer_money",))
        _add(accumulator, "target_assets", ("money", "bank_account"))
    if has("현금"):
        _add(accumulator, "requested_actions", ("cash_delivery",))
    if has("상품권", "핀번호"):
        _add(accumulator, "requested_actions", ("voucher_pin",))
    if has("카드번호", "cvc"):
        _add(accumulator, "requested_actions", ("card_details",))
        _add(accumulator, "target_assets", ("card",))
    if has("신분증", "운전면허증", "여권"):
        _add(accumulator, "requested_actions", ("identity_document",))
        _add(accumulator, "target_assets", ("identity",))
    if has("비밀번호", "금융앱 로그인", "로그인 정보"):
        _add(accumulator, "requested_actions", ("credentials",))
        _add(accumulator, "target_assets", ("credentials",))
    if has("인증번호", "otp", "보안카드"):
        _add(accumulator, "requested_actions", ("verification_code",))
        _add(accumulator, "target_assets", ("credentials",))
    if has("링크를 눌", "링크를 클릭", "링크 클릭"):
        _add(accumulator, "requested_actions", ("click_link",))
    if has("qr을 스캔", "qr코드를 스캔", "큐알을 스캔"):
        _add(accumulator, "requested_actions", ("scan_qr",))
    if has("권한 허용", "접근 권한"):
        _add(accumulator, "requested_actions", ("allow_permission",))
    if has("대출금 상환", "대출 상환"):
        _add(accumulator, "requested_actions", ("repay_loan",))
        _add(accumulator, "target_assets", ("loan_account",))
    if has("보증금", "수수료", "선입금"):
        _add(accumulator, "requested_actions", ("pay_fee",))
    if has("가상자산", "코인", "비트코인"):
        _add(accumulator, "requested_actions", ("crypto_transfer",))
        _add(accumulator, "target_assets", ("crypto_asset",))

    if has("배송", "택배"):
        _add(accumulator, "lure", ("delivery_notice",))
    if has("범죄 연루", "수사 협조", "수사"):
        _add(accumulator, "lure", ("criminal_involvement",))
    if has("안전계좌", "자산 보호"):
        _add(accumulator, "lure", ("asset_protection",))
    if has("대출 승인"):
        _add(accumulator, "lure", ("loan_approval",))
    if has("저금리"):
        _add(accumulator, "lure", ("low_interest_loan",))
    if has("고수익", "원금보장"):
        _add(accumulator, "lure", ("high_return",))
    if has("손실보상", "손실 복구", "투자복구"):
        _add(accumulator, "lure", ("loss_recovery",))
    if has("결제 승인", "해외결제"):
        _add(accumulator, "lure", ("payment_alert",))
    if has("청첩장", "초대장"):
        _add(accumulator, "lure", ("invitation",))
    if has("지원금", "정부정책"):
        _add(accumulator, "lure", ("government_policy",))
    if has("환급", "보상"):
        _add(accumulator, "lure", ("compensation",))
    if has("상품 판매", "상품 주문"):
        _add(accumulator, "lure", ("product_sale",))
    if has("본인 확인", "본인인증"):
        _add(accumulator, "lure", ("identity_verification",))

    if has("긴급", "즉시", "지금 당장", "오늘 안"):
        _add(accumulator, "urgency_tactics", ("time_pressure",))
    if has("구속", "처벌", "불이익", "고발"):
        _add(accumulator, "urgency_tactics", ("threat",))
    if has("비밀", "알리지 마", "주변에 알리지"):
        _add(accumulator, "urgency_tactics", ("secrecy",))
    if has("경찰", "검찰", "법원", "금융감독원", "은행"):
        _add(accumulator, "urgency_tactics", ("authority_pressure",))
    if has("납치", "사고가 났", "가족에 문제가"):
        _add(accumulator, "urgency_tactics", ("fear",))
    if has("고수익", "원금보장"):
        _add(accumulator, "urgency_tactics", ("high_return",))
    if has("연체", "수수료", "대출"):
        _add(accumulator, "urgency_tactics", ("financial_pressure",))


def build_profile_for_request(request: Any, bank: QuestionBank = QUESTION_BANK) -> CaseProfile:
    accumulator = _profile_accumulator()
    selected_channels: list[str] = list(getattr(request, "channels", []) or [])
    channel = getattr(request, "channel", None)
    if channel and channel not in selected_channels:
        selected_channels.append(channel)
    for selected_channel in selected_channels:
        _add(accumulator, "contact_channels", CHANNEL_PROFILE_VALUES.get(selected_channel, ()))

    answers = getattr(request, "answers", {}) or {}
    for question_id, raw_answer in answers.items():
        question = bank.get(question_id)
        if question is None:
            continue
        options_by_id = question.options_by_id
        for answer in _answer_values(raw_answer):
            option = options_by_id.get(answer)
            if option:
                _apply_updates(accumulator, option.profile_updates)
    _add_explicit_legacy_answers(accumulator, answers)

    free_text = "\n".join(
        str(value)
        for value in (getattr(request, "additional_info", {}) or {}).values()
        if value
    )
    free_text += f"\n{getattr(request, 'ocr_text', '') or ''}"
    _add_text_profile(accumulator, free_text)

    return CaseProfile.from_raw(
        {field: sorted(values) for field, values in accumulator.items()}
    )


def _matches_profile_values(
    profile: CaseProfile,
    conditions: dict[str, list[str] | tuple[str, ...]],
) -> bool:
    for field, expected_values in conditions.items():
        actual_values = getattr(profile, field, ())
        if "*" in expected_values and actual_values:
            return True
        if set(actual_values).intersection(expected_values):
            return True
    return False


def _matches_conditions(
    question: QuestionDefinition,
    request: Any,
    profile: CaseProfile,
) -> bool:
    conditions = question.conditions
    if not conditions:
        return True

    checks: list[bool] = []
    selected_channels = set(getattr(request, "channels", []) or [])
    channel = getattr(request, "channel", None)
    if channel:
        selected_channels.add(channel)
    if "channels_any" in conditions:
        checks.append(bool(selected_channels.intersection(conditions["channels_any"])))

    answers_any = conditions.get("answers_any")
    if isinstance(answers_any, dict):
        checks.append(
            any(
                set(_answer_values((getattr(request, "answers", {}) or {}).get(key))).intersection(values)
                for key, values in answers_any.items()
            )
        )

    profile_any = conditions.get("profile_any")
    if isinstance(profile_any, dict):
        checks.append(_matches_profile_values(profile, profile_any))

    text_any = conditions.get("text_any")
    if isinstance(text_any, list):
        source_text = "\n".join(
            [
                *(
                    str(value)
                    for value in (getattr(request, "additional_info", {}) or {}).values()
                    if value
                ),
                str(getattr(request, "ocr_text", "") or ""),
            ]
        ).casefold()
        checks.append(
            any(
                isinstance(term, str) and term.casefold() in source_text
                for term in text_any
            )
        )

    return any(checks)


def _has_profile_evidence(question: QuestionDefinition, profile: CaseProfile) -> bool:
    if question.confirmation_required:
        return False
    return _matches_profile_values(profile, question.profile_evidence)


def select_next_question(
    request: Any,
    *,
    bank: QuestionBank = QUESTION_BANK,
) -> QuestionSelection:
    profile = build_profile_for_request(request, bank)
    answers = getattr(request, "answers", {}) or {}
    asked_question_ids = set(getattr(request, "asked_question_ids", []) or [])
    answered_question_ids = asked_question_ids.union(answers)
    situation = getattr(request, "situation", None)

    eligible: list[QuestionDefinition] = []
    for question in bank.questions:
        if not question.active:
            continue
        if question.situations and situation not in question.situations:
            continue
        if question.id in answered_question_ids:
            continue
        if _has_profile_evidence(question, profile):
            continue
        if not _matches_conditions(question, request, profile):
            continue
        eligible.append(question)

    eligible.sort(key=lambda question: question.priority, reverse=True)
    next_question = eligible[0] if eligible else None
    return QuestionSelection(
        question=next_question,
        profile=profile,
        triage_complete=next_question is None,
        remaining_question_count=len(eligible),
    )
