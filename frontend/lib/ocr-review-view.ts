export type OCRReviewFactKind = 'phone' | 'account' | 'url' | 'email' | 'amount' | 'date' | 'other'

export interface OCRReviewFact {
  kind: OCRReviewFactKind
  label: string
  value: string
  needs_review: boolean
}

export interface OCRReviewSection {
  title: string
  text: string
}

export interface OCRStructuredReview {
  summary: string
  facts: OCRReviewFact[]
  sections: OCRReviewSection[]
  needs_review: string[]
  discarded_count: number
}

export interface OCRReviewView {
  summary: string
  facts: OCRReviewFact[]
  sections: OCRReviewSection[]
  needsReview: string[]
  editableText: string
}

export function buildOCRReviewView(
  structured: OCRStructuredReview | undefined,
  fallbackText: string,
): OCRReviewView {
  const sections = structured?.sections.filter(section => section.text.trim()) ?? []
  return {
    summary: structured?.summary.trim() || '이미지에서 확인된 내용을 정리했어요.',
    facts: structured?.facts ?? [],
    sections,
    needsReview: structured?.needs_review ?? [],
    editableText: sections.map(section => section.text.trim()).filter(Boolean).join('\n\n') || fallbackText,
  }
}
