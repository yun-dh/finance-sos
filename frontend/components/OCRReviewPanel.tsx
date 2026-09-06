'use client'

import styles from './OCRReviewPanel.module.css'
import { buildOCRReviewView, type OCRStructuredReview } from '../lib/ocr-review-view'

interface Props {
  text: string
  original: string
  message: string
  structuredReview?: OCRStructuredReview
  loading: boolean
  ready: boolean
  onChange: (text: string) => void
  onRetry: () => void
}

export default function OCRReviewPanel({ text, original, message, structuredReview, loading, ready, onChange, onRetry }: Props) {
  const view = buildOCRReviewView(structuredReview, text)
  return (
    <section className={styles.panel} aria-labelledby="ocr-review-title" aria-busy={loading || !ready}>
      <h3 id="ocr-review-title">이미지에서 읽은 내용을 확인해주세요</h3>
      {loading || !ready ? (
        <p role="status">이미지의 글자를 읽고 AI로 정리하고 있어요. 잠시만 기다려주세요.</p>
      ) : (
        <>
          <p role="status">{message}</p>
          {view.summary && <p className={styles.summary}>{view.summary}</p>}
          {view.facts.length > 0 && (
            <section className={styles.facts} aria-label="이미지에서 확인된 주요 정보">
              <h4>확인된 주요 정보</h4>
              <dl>
                {view.facts.map((fact, index) => (
                  <div className={fact.needs_review ? styles.factNeedsReview : ''} key={`${fact.kind}-${fact.value}-${index}`}>
                    <dt>{fact.label}</dt>
                    <dd>{fact.value}{fact.needs_review ? <span>원본 확인</span> : null}</dd>
                  </div>
                ))}
              </dl>
            </section>
          )}
          {view.needsReview.length > 0 && (
            <section className={styles.needsReview} aria-label="원본 확인이 필요한 내용">
              <h4>원본 확인이 필요해요</h4>
              <ul>{view.needsReview.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}</ul>
            </section>
          )}
          <label htmlFor="ocr-review-text">내용 정리 · 직접 수정할 수 있어요</label>
          <textarea
            id="ocr-review-text"
            value={text}
            onChange={event => onChange(event.target.value)}
            maxLength={20000}
            rows={10}
            placeholder="읽히지 않은 내용은 이미지를 보고 직접 입력해주세요."
            aria-describedby="ocr-review-help"
          />
          <p id="ocr-review-help" className={styles.help}>
            이 내용과 주요 정보를 이후 질문과 분석에 사용해요. 전화번호·계좌번호·링크는 원본 이미지와 대조해주세요.
          </p>
          <div className={styles.actions}>
            <span>{text.length.toLocaleString()} / 20,000자</span>
            <button type="button" onClick={onRetry}>이미지 다시 읽고 정리하기</button>
          </div>
          {original && (
            <details className={styles.original}>
              <summary>정리 전 OCR 내용과 비교하기</summary>
              <p>{original}</p>
            </details>
          )}
        </>
      )}
    </section>
  )
}
