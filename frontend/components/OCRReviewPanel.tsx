'use client'

import styles from './OCRReviewPanel.module.css'

interface Props {
  text: string
  original: string
  message: string
  loading: boolean
  ready: boolean
  onChange: (text: string) => void
  onRetry: () => void
}

export default function OCRReviewPanel({ text, original, message, loading, ready, onChange, onRetry }: Props) {
  return (
    <section className={styles.panel} aria-labelledby="ocr-review-title" aria-busy={loading || !ready}>
      <h3 id="ocr-review-title">이미지에서 읽은 내용을 확인해주세요</h3>
      {loading || !ready ? (
        <p role="status">이미지의 글자를 읽고 AI로 정리하고 있어요. 잠시만 기다려주세요.</p>
      ) : (
        <>
          <p role="status">{message}</p>
          <label htmlFor="ocr-review-text">분석에 사용할 내용 · 직접 수정할 수 있어요</label>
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
            이미지와 비교해 틀린 글자나 금액을 수정해주세요. 확인한 내용을 이후 질문과 분석에 사용해요.
            전화번호·계좌번호도 원본과 대조해주세요. AI에는 해당 값을 가려서 보내고, 이 화면에는 이미지에서 읽은 값을 표시해요.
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
