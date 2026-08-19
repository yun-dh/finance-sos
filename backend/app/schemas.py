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


class AnalyzeRequest(BaseModel):
    situation: SituationType
    channel: ChannelType | None = None
    channels: list[ChannelType] = Field(default_factory=list)
    answers: dict[str, AnswerValue] = Field(default_factory=dict)
    additional_info: dict[str, str] = Field(default_factory=dict)
    has_attachment: bool = False
    attachment_count: int = Field(default=0, ge=0)
    external_lookup_consent: bool = False
    ocr_text: str = Field(default="", max_length=20000)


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


ExternalURLStatus = Literal["detected", "not_detected", "unavailable"]
ExternalPhoneStatus = Literal[
    "mentions_found",
    "no_public_mentions",
    "unavailable",
]


class ExternalURLResult(BaseModel):
    display_value: str
    status: ExternalURLStatus
    threat_types: list[str] = Field(default_factory=list)
    provider: str


class ExternalPhoneItem(BaseModel):
    title: str
    link: str
    description: str


class ExternalPhoneResult(BaseModel):
    display_value: str
    status: ExternalPhoneStatus
    total: int = Field(default=0, ge=0)
    items: list[ExternalPhoneItem] = Field(default_factory=list)
    provider: str


class ExternalLookup(BaseModel):
    consented: bool = False
    urls: list[ExternalURLResult] = Field(default_factory=list)
    phones: list[ExternalPhoneResult] = Field(default_factory=list)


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
    external_lookup: ExternalLookup = Field(default_factory=ExternalLookup)


class OCRDocument(BaseModel):
    filename: str
    text: str


class OCRResponse(BaseModel):
    documents: list[OCRDocument]
    combined_text: str
