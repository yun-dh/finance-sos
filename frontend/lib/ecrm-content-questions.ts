// Generated snapshot of backend/data/ecrm_content_questions.json; parity is tested.
import catalog from './ecrm-content-questions.json' with { type: 'json' }

export interface EcrmContentQuestion {
  id: string
  label: string
  manual: boolean
  required: boolean
  placeholder: string
}

export function getEcrmContentQuestions(detailType: string | null): EcrmContentQuestion[] {
  const types: Record<string, Array<Omit<EcrmContentQuestion, 'placeholder'>>> = catalog.types
  return (detailType ? types[detailType] ?? [] : []).map(question => ({
    ...question,
    placeholder: question.manual ? '본인이 직접 확인하고 답해주세요.' : '자료에서 확인되지 않은 내용은 비워두세요.',
  }))
}
