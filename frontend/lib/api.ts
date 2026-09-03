export type SituationType = "suspicious" | "victimized";

export interface GuidanceSource {
  document_id: string;
  chunk_id: string;
  action_topics: string[];
  title: string;
  description: string;
  source_url: string;
  institution: string;
  published_at?: string;
  similarity?: number;
}

export type ActionId =
  | "isolate_compromised_device"
  | "request_transfer_stop"
  | "block_card_payment"
  | "stop_cash_or_asset_handoff"
  | "protect_credentials"
  | "prevent_identity_misuse"
  | "protect_credentials_and_identity"
  | "secure_multiple_financial_channels"
  | "preserve_evidence_and_report"
  | "handle_online_trade_case"
  | "stop_suspicious_link_or_app"
  | "verify_impersonated_entity"
  | "stop_suspicious_payment_request"
  | "general_safe_verification";

export interface ActionContact {
  contact_id: string;
  kind: "phone" | "web" | "institution";
  label: string;
  value: string;
  role: string;
  href?: string | null;
}

export interface AnalysisAction {
  action_id: ActionId;
  title: string;
  description: string;
  priority: "now" | "next" | "check";
  contact?: string | null;
  contacts?: ActionContact[];
  steps?: string[];
  sources?: GuidanceSource[];
}

export type ExternalURLStatus = "detected" | "not_detected" | "unavailable";
export type ExternalPhoneStatus = "official_match" | "mentions_found" | "no_public_mentions" | "unavailable";

export interface ExternalURLResult {
  display_value: string;
  status: ExternalURLStatus;
  threat_types: string[];
  provider: string;
}

export interface ExternalPhoneItem {
  title: string;
  link: string;
  description: string;
  source_domain: string;
}

export interface ExternalPhoneResult {
  display_value: string;
  status: ExternalPhoneStatus;
  total: number;
  items: ExternalPhoneItem[];
  provider: string;
  organization?: string | null;
  verification_url?: string | null;
  verification_method?: "local_registry" | "naver_official_domain" | null;
}

export interface ExternalLookup {
  consented: boolean;
  urls: ExternalURLResult[];
  phones: ExternalPhoneResult[];
}

export interface AnalysisResult {
  risk_level: "urgent" | "caution" | "unclear";
  summary: string;
  situation_summary?: string;
  signals: Array<{ title: string; description: string }>;
  similar_cases: Array<{
    title: string;
    description: string;
    case_id?: string | null;
    flow?: string[];
    matched_features?: string[];
    source_type?: string | null;
    source_url?: string | null;
    institution?: string | null;
    published_at?: string | null;
    similarity?: number | null;
    origin?: "internal_catalog" | "external_official_search";
    verification_status?: string | null;
  }>;
  actions: AnalysisAction[];
  disclaimer: string;
  ocr_text?: string;
  display_ocr_text?: string;
  external_lookup?: ExternalLookup;
}

export interface AnalysisIntake {
  channels: string[];
  additionalInfo: Record<string, string>;
  hasAttachment: boolean;
  attachmentCount: number;
  files: File[];
  externalLookupConsent: boolean;
  ocrText: string;
  ocrReviewed?: boolean;
}

export type AnalysisAnswer = string | string[];

export interface TriageQuestion {
  id: string;
  text: string;
  options: Array<{ id: string; label: string }>;
  multi: boolean;
  helper?: string | null;
  target_fields: string[];
}

export interface TriageResult {
  profile: Record<string, string[]>;
  next_question: TriageQuestion | null;
  triage_complete: boolean;
  remaining_question_count: number;
}

interface OCRResponse {
  combined_text: string;
}

export async function requestOCR(files: File[]): Promise<string | null> {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  if (files.length === 0) return "";

  const formData = new FormData();
  files.forEach(file => formData.append("files", file, file.name));

  try {
    const response = await fetch(`${baseUrl}/api/ocr`, {
      method: "POST",
      body: formData,
    });
    if (!response.ok) return null;
    const result = (await response.json()) as OCRResponse;
    return result.combined_text ?? "";
  } catch {
    return null;
  }
}

export async function prepareIntakeForQuestions<T extends AnalysisIntake>(
  intake: T,
): Promise<T> {
  if (intake.ocrReviewed || intake.files.length === 0 || intake.ocrText) return intake;
  const ocrText = await requestOCR(intake.files);
  return { ...intake, ocrText: ocrText ?? "" } as T;
}

export async function requestNextQuestion(
  situation: SituationType,
  answers: Record<string, AnalysisAnswer>,
  intake: AnalysisIntake,
  askedQuestionIds: string[],
  answerNotes: Record<string, string> = {},
): Promise<TriageResult | null> {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  try {
    const response = await fetch(`${baseUrl}/api/triage/next`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        situation,
        channels: intake.channels,
        answers,
        answer_notes: answerNotes,
        additional_info: intake.additionalInfo,
        asked_question_ids: askedQuestionIds,
        ocr_text: intake.ocrText,
      }),
    });
    if (!response.ok) return null;
    return (await response.json()) as TriageResult;
  } catch {
    return null;
  }
}

export async function requestAnalysis(
  situation: SituationType,
  answers: Record<string, AnalysisAnswer>,
  intake: AnalysisIntake,
  answerNotes: Record<string, string> = {},
): Promise<AnalysisResult | null> {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  const payload = {
    situation,
    channels: intake.channels,
    answers,
    answer_notes: answerNotes,
    additional_info: intake.additionalInfo,
    has_attachment: intake.hasAttachment,
    attachment_count: intake.attachmentCount,
    external_lookup_consent: intake.externalLookupConsent,
    ocr_text: intake.ocrText,
  };

  try {
    const response = intake.files.length > 0 && !intake.ocrReviewed
      ? await fetchWithAttachments(baseUrl, payload, intake.files)
      : await fetch(`${baseUrl}/api/analyze`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });

    if (!response.ok) return null;
    return (await response.json()) as AnalysisResult;
  } catch {
    // The UI can still be demonstrated with its deterministic local fallback
    // while the backend is not running.
    return null;
  }
}

async function fetchWithAttachments(
  baseUrl: string,
  payload: Record<string, unknown>,
  files: File[],
): Promise<Response> {
  const formData = new FormData();
  formData.append("payload", JSON.stringify(payload));
  files.forEach(file => formData.append("files", file, file.name));

  return fetch(`${baseUrl}/api/analyze-with-attachments`, {
    method: "POST",
    body: formData,
  });
}

export interface OCRReviewResponse {
  combined_text: string;
  review_text: string;
  refinement_status: string;
  refinement_message: string;
}

export async function requestOCRReview(files: File[], signal?: AbortSignal): Promise<OCRReviewResponse> {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  const formData = new FormData();
  files.forEach(file => formData.append("files", file, file.name));
  formData.append("refine", "true");
  const response = await fetch(`${baseUrl}/api/ocr`, { method: "POST", body: formData, signal });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : "이미지의 글자를 읽지 못했어요. 다시 시도하거나 직접 입력해주세요.");
  }
  const result = await response.json() as OCRReviewResponse;
  if (typeof result.review_text !== "string" || typeof result.combined_text !== "string") {
    throw new Error("OCR 확인 기능을 불러오지 못했어요. 백엔드를 업데이트하고 다시 시도해주세요.");
  }
  return result;
}
