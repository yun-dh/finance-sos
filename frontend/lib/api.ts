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
    matched_profile?: string[];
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
  ocr_url_candidates?: string[];
  ocr_phone_candidates?: string[];
  external_checks?: Array<{
    kind: "url_reputation" | "phone_mentions";
    target_label: string;
    status: "dangerous" | "not_flagged" | "suspicious_mentions" | "mentions_found" | "no_mentions" | "unavailable";
    title: string;
    description: string;
    provider: string;
    checked_at: string;
    target_source?: "direct_input" | "ocr";
    matched_keywords?: string[];
    references?: Array<{ title: string; domain: string }>;
  }>;
}

export interface AnalysisIntake {
  channels: string[];
  additionalInfo: Record<string, string>;
  hasAttachment: boolean;
  attachmentCount: number;
  files: File[];
}

export type AnalysisAnswer = string | string[];
export const ANALYSIS_TIMEOUT_MS = 15_000;
export const ATTACHMENT_ANALYSIS_TIMEOUT_MS = 45_000;

export function createAnalysisTimeout(
  schedule: typeof globalThis.setTimeout = globalThis.setTimeout,
  cancel: typeof globalThis.clearTimeout = globalThis.clearTimeout,
  delayMs = ANALYSIS_TIMEOUT_MS,
) {
  const controller = new AbortController();
  const timeoutId = schedule(() => controller.abort(), delayMs);
  return {
    signal: controller.signal,
    cancel: () => cancel(timeoutId),
  };
}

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
    perform_external_checks: Boolean(
      intake.additionalInfo.url || intake.additionalInfo.phone || intake.files.length > 0
    ),
  };
  const timeout = createAnalysisTimeout(
    globalThis.setTimeout,
    globalThis.clearTimeout,
    intake.files.length > 0 ? ATTACHMENT_ANALYSIS_TIMEOUT_MS : ANALYSIS_TIMEOUT_MS,
  );

  try {
    const response = intake.files.length > 0
      ? await fetchWithAttachments(baseUrl, payload, intake.files, timeout.signal)
      : await fetch(`${baseUrl}/api/analyze`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
          signal: timeout.signal,
        });

    if (!response.ok) return null;
    return (await response.json()) as AnalysisResult;
  } catch {
    // The UI can still be demonstrated with its deterministic local fallback
    // while the backend is not running.
    return null;
  } finally {
    timeout.cancel();
  }
}

async function fetchWithAttachments(
  baseUrl: string,
  payload: Record<string, unknown>,
  files: File[],
  signal: AbortSignal,
): Promise<Response> {
  const formData = new FormData();
  formData.append("payload", JSON.stringify(payload));
  files.forEach(file => formData.append("files", file, file.name));

  return fetch(`${baseUrl}/api/analyze-with-attachments`, {
    method: "POST",
    body: formData,
    signal,
  });
}
