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

export type ExternalURLStatus = "detected" | "not_detected" | "unavailable";
export type ExternalPhoneStatus = "mentions_found" | "no_public_mentions" | "unavailable";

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
}

export interface ExternalPhoneResult {
  display_value: string;
  status: ExternalPhoneStatus;
  total: number;
  items: ExternalPhoneItem[];
  provider: string;
}

export interface ExternalLookup {
  consented: boolean;
  urls: ExternalURLResult[];
  phones: ExternalPhoneResult[];
}

export interface AnalysisResult {
  risk_level: "urgent" | "caution" | "unclear";
  summary: string;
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
  }>;
  actions: Array<{
    title: string;
    description: string;
    priority: "now" | "next" | "check";
    contact?: string | null;
    steps?: string[];
    sources?: GuidanceSource[];
  }>;
  disclaimer: string;
  ocr_text?: string;
  external_lookup?: ExternalLookup;
}

export interface AnalysisIntake {
  channels: string[];
  additionalInfo: Record<string, string>;
  hasAttachment: boolean;
  attachmentCount: number;
  files: File[];
  externalLookupConsent: boolean;
}

export type AnalysisAnswer = string | string[];

export async function requestAnalysis(
  situation: SituationType,
  answers: Record<string, AnalysisAnswer>,
  intake: AnalysisIntake,
): Promise<AnalysisResult | null> {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  const payload = {
    situation,
    channels: intake.channels,
    answers,
    additional_info: intake.additionalInfo,
    has_attachment: intake.hasAttachment,
    attachment_count: intake.attachmentCount,
    external_lookup_consent: intake.externalLookupConsent,
  };

  try {
    const response = intake.files.length > 0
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
