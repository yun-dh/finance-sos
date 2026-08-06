export type SituationType = "suspicious" | "victimized";

export interface AnalysisResult {
  risk_level: "urgent" | "caution" | "unclear";
  summary: string;
  signals: Array<{ title: string; description: string }>;
  similar_cases: Array<{ title: string; description: string }>;
  actions: Array<{
    title: string;
    description: string;
    priority: "now" | "next" | "check";
  }>;
  disclaimer: string;
}

export async function requestAnalysis(
  situation: SituationType,
  answers: Record<string, string>,
): Promise<AnalysisResult | null> {
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

  try {
    const response = await fetch(`${baseUrl}/api/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ situation, answers, has_attachment: false }),
    });

    if (!response.ok) return null;
    return (await response.json()) as AnalysisResult;
  } catch {
    // The UI can still be demonstrated with its deterministic local fallback
    // while the backend is not running.
    return null;
  }
}
