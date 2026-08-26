from typing import Literal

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
ExternalCheckStatus = Literal[
    "dangerous",
    "not_flagged",
    "suspicious_mentions",
    "mentions_found",
    "no_mentions",
    "unavailable",
]


class AnalyzeRequest(BaseModel):
    situation: SituationType
    channel: ChannelType | None = None
    channels: list[ChannelType] = Field(default_factory=list)
    answers: dict[str, AnswerValue] = Field(default_factory=dict)
    additional_info: dict[str, str] = Field(default_factory=dict)
    has_attachment: bool = False
    attachment_count: int = Field(default=0, ge=0)
    ocr_text: str = Field(default="", max_length=20000)
    ocr_url_candidates: list[str] = Field(default_factory=list, max_length=20)
    ocr_phone_candidates: list[str] = Field(default_factory=list, max_length=50)
    perform_external_checks: bool = False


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
    matched_profile: list[str] = Field(default_factory=list)
    source_type: str | None = None
    source_url: str | None = None
    institution: str | None = None
    published_at: str | None = None
    similarity: float | None = Field(default=None, ge=0, le=1)


class ExternalCheckReference(BaseModel):
    title: str
    domain: str


class ExternalCheck(BaseModel):
    kind: Literal["url_reputation", "phone_mentions"]
    target_label: str
    status: ExternalCheckStatus
    title: str
    description: str
    provider: str
    checked_at: str
    target_source: Literal["direct_input", "ocr"] = "direct_input"
    matched_keywords: list[str] = Field(default_factory=list)
    references: list[ExternalCheckReference] = Field(default_factory=list)


class Action(BaseModel):
    title: str
    description: str
    priority: Literal["now", "next", "check"]
    contact: str | None = None
    steps: list[str] = Field(default_factory=list)
    sources: list[GuidanceSource] = Field(default_factory=list)


class AnalyzeResponse(BaseModel):
    risk_level: RiskLevel
    summary: str
    signals: list[Signal]
    similar_cases: list[SimilarCase]
    actions: list[Action]
    disclaimer: str
    ocr_text: str = ""
    ocr_url_candidates: list[str] = Field(default_factory=list)
    ocr_phone_candidates: list[str] = Field(default_factory=list)
    external_checks: list[ExternalCheck] = Field(default_factory=list)


class OCRDocument(BaseModel):
    filename: str
    text: str
    url_candidates: list[str] = Field(default_factory=list)
    phone_candidates: list[str] = Field(default_factory=list)


class OCRResponse(BaseModel):
    documents: list[OCRDocument]
    combined_text: str
    url_candidates: list[str] = Field(default_factory=list)
    phone_candidates: list[str] = Field(default_factory=list)
