from typing import Literal, get_args

from pydantic import BaseModel, Field


SituationType = Literal["suspicious", "victimized"]
ChannelType = Literal[
    "message",
    "phone",
    "email",
    "web_qr",
    "app",
    "social_trade",
    "other",
]
RiskLevel = Literal["urgent", "caution", "unclear"]
AnswerValue = str | list[str]

ActionId = Literal[
    "isolate_compromised_device",
    "request_transfer_stop",
    "block_card_payment",
    "stop_cash_or_asset_handoff",
    "protect_credentials",
    "prevent_identity_misuse",
    "protect_credentials_and_identity",
    "secure_multiple_financial_channels",
    "preserve_evidence_and_report",
    "handle_online_trade_case",
    "stop_suspicious_link_or_app",
    "verify_impersonated_entity",
    "stop_suspicious_payment_request",
    "general_safe_verification",
]
ALLOWED_ACTION_IDS = frozenset(get_args(ActionId))


class AnalyzeRequest(BaseModel):
    situation: SituationType
    channel: ChannelType | None = None
    channels: list[ChannelType] = Field(default_factory=list)
    answers: dict[str, AnswerValue] = Field(default_factory=dict)
    answer_notes: dict[str, str] = Field(default_factory=dict)
    additional_info: dict[str, str] = Field(default_factory=dict)
    has_attachment: bool = False
    attachment_count: int = Field(default=0, ge=0)
    external_lookup_consent: bool = False
    ocr_text: str = Field(default="", max_length=20000)


class TriageNextRequest(BaseModel):
    """Inputs used to choose the next adaptive intake question."""

    situation: SituationType
    channel: ChannelType | None = None
    channels: list[ChannelType] = Field(default_factory=list)
    answers: dict[str, AnswerValue] = Field(default_factory=dict)
    answer_notes: dict[str, str] = Field(default_factory=dict)
    additional_info: dict[str, str] = Field(default_factory=dict)
    ocr_text: str = Field(default="", max_length=20000)
    asked_question_ids: list[str] = Field(default_factory=list)


class Signal(BaseModel):
    title: str
    description: str


class GuidanceSource(BaseModel):
    document_id: str
    chunk_id: str
    action_topics: list[str] = Field(default_factory=list)
    title: str
    description: str
    source_url: str
    institution: str
    published_at: str = ""
    similarity: float = Field(default=0, ge=0, le=1)


class SimilarCase(BaseModel):
    title: str
    description: str
    case_id: str | None = None
    flow: list[str] = Field(default_factory=list)
    matched_features: list[str] = Field(default_factory=list)
    source_type: str | None = None
    source_url: str | None = None
    institution: str | None = None
    published_at: str | None = None
    similarity: float | None = Field(default=None, ge=0, le=1)
    origin: Literal["internal_catalog", "external_official_search"] = "internal_catalog"
    verification_status: str | None = None


ExternalURLStatus = Literal["detected", "not_detected", "unavailable"]
ExternalPhoneStatus = Literal[
    "official_match",
    "mentions_found",
    "no_public_mentions",
    "unavailable",
]
PhoneVerificationMethod = Literal["local_registry", "naver_official_domain"]


class ExternalURLResult(BaseModel):
    display_value: str
    status: ExternalURLStatus
    threat_types: list[str] = Field(default_factory=list)
    provider: str


class ExternalPhoneItem(BaseModel):
    title: str
    link: str
    description: str
    source_domain: str = ""


class ExternalPhoneResult(BaseModel):
    display_value: str
    status: ExternalPhoneStatus
    total: int = Field(default=0, ge=0)
    items: list[ExternalPhoneItem] = Field(default_factory=list)
    provider: str
    organization: str | None = None
    verification_url: str | None = None
    verification_method: PhoneVerificationMethod | None = None


class ExternalLookup(BaseModel):
    consented: bool = False
    urls: list[ExternalURLResult] = Field(default_factory=list)
    phones: list[ExternalPhoneResult] = Field(default_factory=list)


class ActionContact(BaseModel):
    contact_id: str
    kind: Literal["phone", "web", "institution"]
    label: str
    value: str
    role: str
    href: str | None = None


class Action(BaseModel):
    action_id: ActionId
    title: str
    description: str
    priority: Literal["now", "next", "check"]
    contact: str | None = None
    contacts: list[ActionContact] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    sources: list[GuidanceSource] = Field(default_factory=list)


class AnalyzeResponse(BaseModel):
    risk_level: RiskLevel
    summary: str
    situation_summary: str = ""
    signals: list[Signal]
    similar_cases: list[SimilarCase]
    actions: list[Action]
    disclaimer: str
    ocr_text: str = ""
    display_ocr_text: str = ""
    ocr_documents: list["OCRDocument"] = Field(default_factory=list)
    transfer_candidates: list["TransferCandidate"] = Field(default_factory=list)
    external_lookup: ExternalLookup = Field(default_factory=ExternalLookup)


class TriageQuestionOption(BaseModel):
    id: str
    label: str


class TriageQuestion(BaseModel):
    id: str
    text: str
    options: list[TriageQuestionOption] = Field(default_factory=list)
    multi: bool = False
    helper: str | None = None
    target_fields: list[str] = Field(default_factory=list)


class TriageNextResponse(BaseModel):
    profile: dict[str, list[str]] = Field(default_factory=dict)
    next_question: TriageQuestion | None = None
    triage_complete: bool = False
    remaining_question_count: int = Field(default=0, ge=0)


class OCRDocument(BaseModel):
    filename: str
    text: str = ""
    status: Literal["success", "error"] = "success"
    error: str | None = None


class TransferCandidate(BaseModel):
    id: str
    source_filename: str
    bank: str | None = None
    account: str | None = None
    amount: str | None = None
    occurred_at: str | None = None
    counterparty: str | None = None
    counterparty_kind: Literal["person", "known_business", "unverified_business"] | None = None
    counterparty_verification: Literal[
        "not_checked",
        "confirmed_official",
        "unverified",
        "unavailable",
    ] = "not_checked"
    evidence_lines: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)


class OCRResponse(BaseModel):
    documents: list[OCRDocument]
    combined_text: str
    transfer_candidates: list[TransferCandidate] = Field(default_factory=list)


class DamageReportFacts(BaseModel):
    phone: str = Field(default="", max_length=80)
    email: str = Field(default="", max_length=320)
    account: str = Field(default="", max_length=80)
    bank: str = Field(default="", max_length=80)
    amount: str = Field(default="", max_length=80)
    occurred_at: str = Field(default="", max_length=80)
    service_or_place: str = Field(default="", max_length=200)
    counterparty_identity: str = Field(default="", max_length=120)
    damage_details: str = Field(default="", max_length=600)
    incident_narrative: str = Field(default="", max_length=1500)
    current_situation: str = Field(default="", max_length=600)
    report_reason: str = Field(default="", max_length=600)
    evidence_materials: list[str] = Field(default_factory=list, max_length=20)


class DamageReportDraftRequest(BaseModel):
    situation: SituationType = "victimized"
    channels: list[ChannelType] = Field(default_factory=list)
    answers: dict[str, AnswerValue] = Field(default_factory=dict)
    answer_notes: dict[str, str] = Field(default_factory=dict)
    additional_info: dict[str, str] = Field(default_factory=dict)
    facts: DamageReportFacts = Field(default_factory=DamageReportFacts)


class DamageReportDraftSections(BaseModel):
    damage_details: str = ""
    incident_narrative: str = ""
    current_situation: str = ""
    report_reason: str = ""


class DamageReportDraftResponse(BaseModel):
    sections: DamageReportDraftSections = Field(default_factory=DamageReportDraftSections)
    generation_mode: Literal["ai", "fallback"] = "fallback"
    notice: str = ""
