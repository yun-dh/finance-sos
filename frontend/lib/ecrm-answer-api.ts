import type { ReportDraftFacts, SituationType } from './api'

export async function requestEcrmAnswers(input: {
  situation: SituationType; channels: string[]; answers: Record<string, string | string[]>
  answerNotes: Record<string, string>; additionalInfo: Record<string, string>
  facts: ReportDraftFacts; detailType: string; ocrText: string
}): Promise<{ status: string; notice: string; answers: Record<string, {text: string; evidence_ids: string[]}> }> {
  const base = process.env.NEXT_PUBLIC_API_BASE_URL ?? 'http://localhost:8000'
  const response = await fetch(`${base}/api/ecrm-answers`, {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({situation: input.situation, channels: input.channels,
      answers: input.answers, answer_notes: input.answerNotes, additional_info: input.additionalInfo,
      facts: input.facts, detail_type: input.detailType, ocr_text: input.ocrText}),
  })
  if (!response.ok) throw new Error('답변 초안을 불러오지 못했어요. 잠시 후 다시 시도해주세요.')
  return response.json()
}
