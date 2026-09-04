'use client'

import styles from './OCRReviewPanel.module.css'

interface Props {
  text: string
  cleanedText: string
  original: string
  message: string
  status: string
  loading: boolean
  ready: boolean
  onChange: (text: string) => void
  onRetry: () => void
}

export default function OCRReviewPanel({ text, cleanedText, original, message, status, loading, ready, onChange, onRetry }: Props) {
  const aiReady = status === 'refined'
  const hasText = Boolean(text.trim())

  return (
    <section className={styles.panel} aria-labelledby="ocr-review-title" aria-busy={loading || !ready}>
      <div className={styles.heading}>
        <div>
          <p className={styles.eyebrow}>2단계 · 내용 확인</p>
          <h3 id="ocr-review-title">읽힌 내용을 한 번만 확인해주세요</h3>
        </div>
        {ready && !loading && (
          <span className={`${styles.statusBadge} ${aiReady ? styles.statusBadgeSuccess : styles.statusBadgeWarning}`}>
            {aiReady ? 'AI 정리 완료' : '직접 확인 필요'}
          </span>
        )}
      </div>
      {loading || !ready ? (
        <div className={styles.loading} role="status">
          <span className={styles.loadingDot} aria-hidden="true" />
          <span>이미지의 글자를 읽고 분석용 초안을 만드는 중이에요.</span>
        </div>
      ) : (
        <>
          <p className={styles.message} role="status">{message}</p>
          <div className={styles.primaryInstruction}>
            <strong>다음 단계에 사용할 내용</strong>
            <span>틀린 글자·금액만 이미지와 대조해 고쳐주세요.</span>
          </div>
          <label htmlFor="ocr-review-text">분석에 사용할 개괄식 초안</label>
          <textarea
            id="ocr-review-text"
            value={text}
            onChange={event => onChange(event.target.value)}
            maxLength={20000}
            rows={7}
            placeholder="AI가 정리한 내용이 여기에 표시됩니다. 이미지와 다른 부분은 직접 수정해주세요."
            aria-describedby="ocr-review-help"
          />
          <p id="ocr-review-help" className={styles.help}>
            이 초안이 이후 질문과 분석에 사용됩니다. 전화번호·계좌번호도 원본과 대조해주세요.
          </p>
          <div className={styles.actions}>
            <span>{text.length.toLocaleString()} / 20,000자</span>
            <button type="button" onClick={onRetry}>다시 읽기</button>
          </div>
          <details className={styles.original}>
            <summary>이미지에서 읽은 원문과 비교하기</summary>
            <div className={styles.originalContent}>
              <div>
                <span className={styles.originalLabel}>AI가 정리한 OCR</span>
                <p>{cleanedText || '정리된 OCR 내용이 없습니다.'}</p>
              </div>
              <div>
                <span className={styles.originalLabel}>정리 전 원문</span>
                <p>{original || '읽힌 원문이 없습니다.'}</p>
              </div>
            </div>
          </details>
          {!hasText && (
            <p className={styles.emptyNotice}>읽힌 내용이 없어요. 이미지를 보고 필요한 내용을 직접 입력해주세요.</p>
          )}
        </>
      )}
    </section>
  )
}
