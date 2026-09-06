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
    "secure_exposed_card",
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

RouteId = Literal[
    "ECRM",
    "KISA_PRIVACY",
    "KISA_SECURITY",
    "KISA_CALLER_ID_SPOOFING",
    "KISA_SPAM",
    "VOICE_PHISHING_1394",
    "FINANCIAL_PAYMENT_STOP",
]
ALLOWED_ROUTE_IDS = frozenset(get_args(RouteId))
RouteUrgency = Literal["critical", "high", "normal", "low"]
RoutingAnalysisMode = Literal["ai", "rules"]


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
    case_facts: "CaseFacts" = Field(default_factory=lambda: CaseFacts())
    routing_analysis: "RoutingAnalysis" = Field(default_factory=lambda: RoutingAnalysis())
    route_drafts: list["RouteDraft"] = Field(default_factory=list)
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


class EcrmCrimeTypeCatalogEntry(BaseModel):
    category: str = Field(min_length=1, max_length=80)
    detail_type: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=2000)


class EcrmCrimeTypeRequest(AnalyzeRequest):
    catalog: list[EcrmCrimeTypeCatalogEntry] = Field(min_length=1, max_length=40)


class EcrmCrimeTypeResponse(BaseModel):
    status: Literal["ai", "no_match", "unavailable"]
    detail_type: str | None = None
    category: str | None = None
    reason: str
    evidence: list[str] = Field(default_factory=list)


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
    bank_candidates: list["BankCandidate"] = Field(default_factory=list)
    institution_contact: "InstitutionContact | None" = None


class BankCandidate(BaseModel):
    bank: str
    confidence: float = Field(ge=0, le=1)
    reason: str = ""
    source: Literal["openai", "account_format", "ocr"] = "account_format"


class InstitutionPhone(BaseModel):
    number: str
    href: str
    source_url: str | None = None


class InstitutionContact(BaseModel):
    organization: str
    status: Literal["official_registry", "naver_api", "unavailable"]
    phone_numbers: list[InstitutionPhone] = Field(default_factory=list)
    provider: str
    notice: str = ""


class BankCandidatesRequest(BaseModel):
    account: str = Field(min_length=1, max_length=80)


class BankCandidatesResponse(BaseModel):
    candidates: list[BankCandidate] = Field(default_factory=list)


class InstitutionContactRequest(BaseModel):
    organization: str = Field(min_length=1, max_length=80)


class OCRReviewFact(BaseModel):
    kind: Literal["phone", "account", "url", "email", "amount", "date", "other"]
    label: str
    value: str
    needs_review: bool = False


class OCRReviewSection(BaseModel):
    title: str
    text: str


class OCRStructuredReview(BaseModel):
    summary: str = ""
    facts: list[OCRReviewFact] = Field(default_factory=list)
    sections: list[OCRReviewSection] = Field(default_factory=list)
    needs_review: list[str] = Field(default_factory=list)
    discarded_count: int = Field(default=0, ge=0)


class OCRResponse(BaseModel):
    documents: list[OCRDocument]
    combined_text: str
    review_text: str = ""
    structured_review: OCRStructuredReview | None = None
    refinement_status: str = "not_requested"
    refinement_message: str = ""
    transfer_candidates: list[TransferCandidate] = Field(default_factory=list)
    case_facts: "CaseFacts" = Field(default_factory=lambda: CaseFacts())


class CaseFactValue(BaseModel):
    """A reviewable value with provenance and OCR uncertainty preserved."""

    source_evidence_id: str
    confidence: float = Field(ge=0, le=1)
    raw_value: str = ""
    normalized_value: str = ""


class NormalizedEvidence(BaseModel):
    evidence_id: str
    filename: str
    evidence_type: Literal[
        "call_log",
        "message",
        "transfer",
        "consumer_transaction",
        "security_incident",
        "web_or_url",
        "other",
    ] = "other"
    text: str = ""
    confidence: float = Field(default=0, ge=0, le=1)


class NormalizedTransaction(BaseModel):
    source_evidence_id: str
    transaction_type: Literal["transfer", "payment", "unknown"] = "unknown"
    occurred_at: CaseFactValue | None = None
    amount: CaseFactValue | None = None
    sending_financial_company: CaseFactValue | None = None
    receiving_financial_company: CaseFactValue | None = None
    counterparty: CaseFactValue | None = None
    account: CaseFactValue | None = None
    memo: CaseFactValue | None = None
    status: CaseFactValue | None = None
    confidence: float = Field(default=0, ge=0, le=1)


class NormalizedMessage(BaseModel):
    source_evidence_id: str
    sender: CaseFactValue | None = None
    phone_number: CaseFactValue | None = None
    occurred_at: CaseFactValue | None = None
    content: CaseFactValue | None = None
    urls: list[CaseFactValue] = Field(default_factory=list)
    account_numbers: list[CaseFactValue] = Field(default_factory=list)
    confidence: float = Field(default=0, ge=0, le=1)


class NormalizedConsumerTransaction(BaseModel):
    source_evidence_id: str
    business: CaseFactValue | None = None
    product_or_service: CaseFactValue | None = None
    occurred_at: CaseFactValue | None = None
    amount: CaseFactValue | None = None
    order_number: CaseFactValue | None = None
    contract_details: CaseFactValue | None = None
    dispute: CaseFactValue | None = None
    confidence: float = Field(default=0, ge=0, le=1)


class CaseFacts(BaseModel):
    """Single source of truth shared by routing and report-draft builders."""

    evidence: list[NormalizedEvidence] = Field(default_factory=list)
    incident_dates: list[CaseFactValue] = Field(default_factory=list)
    people: list[CaseFactValue] = Field(default_factory=list)
    counterparties: list[CaseFactValue] = Field(default_factory=list)
    phone_numbers: list[CaseFactValue] = Field(default_factory=list)
    urls: list[CaseFactValue] = Field(default_factory=list)
    bank_accounts: list[CaseFactValue] = Field(default_factory=list)
    transactions: list[NormalizedTransaction] = Field(default_factory=list)
    messages: list[NormalizedMessage] = Field(default_factory=list)
    consumer_transactions: list[NormalizedConsumerTransaction] = Field(default_factory=list)
    security_indicators: list[CaseFactValue] = Field(default_factory=list)
    privacy_indicators: list[CaseFactValue] = Field(default_factory=list)
    suspected_organizations: list[CaseFactValue] = Field(default_factory=list)
    extracted_facts: list[CaseFactValue] = Field(default_factory=list)
    unknown_fields: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0, ge=0, le=1)


class RouteRecommendation(BaseModel):
    route_id: RouteId
    label: str
    applicable: bool = False
    confidence: float = Field(default=0, ge=0, le=1)
    urgency: RouteUrgency = "normal"
    reasons: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    official_url: str | None = None
    source_url: str
    contact: str | None = None
    subtype: str | None = None


class RoutingAnalysis(BaseModel):
    incident_types: list[str] = Field(default_factory=list)
    summary: str = ""
    routes: list[RouteRecommendation] = Field(default_factory=list)
    unknown_fields: list[str] = Field(default_factory=list)
    overall_confidence: float = Field(default=0, ge=0, le=1)
    analysis_mode: RoutingAnalysisMode = "rules"


class RouteDraft(BaseModel):
    route_id: RouteId
    title: str
    fields: dict[str, str] = Field(default_factory=dict)
    missing_fields: list[str] = Field(default_factory=list)
    copy_text: str = ""


AnalyzeResponse.model_rebuild()
OCRResponse.model_rebuild()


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
    evidence_materials: list[str] = Field(default_factory=list, max_length=20)


class DamageReportDraftRequest(BaseModel):
    situation: SituationType = "victimized"
    channels: list[ChannelType] = Field(default_factory=list)
    answers: dict[str, AnswerValue] = Field(default_factory=dict)
    answer_notes: dict[str, str] = Field(default_factory=dict)
    additional_info: dict[str, str] = Field(default_factory=dict)
    analysis_summary: str = Field(default="", max_length=1200)
    recommended_actions: list[str] = Field(default_factory=list, max_length=10)
    facts: DamageReportFacts = Field(default_factory=DamageReportFacts)


class DamageReportDraftSections(BaseModel):
    damage_details: str = ""
    incident_narrative: str = ""
    current_situation: str = ""


class DamageReportDraftResponse(BaseModel):
    sections: DamageReportDraftSections = Field(default_factory=DamageReportDraftSections)
    generation_mode: Literal["ai", "fallback"] = "fallback"
    notice: str = ""
