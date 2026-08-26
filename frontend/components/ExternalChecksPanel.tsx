'use client'

import type { AnalysisResult } from '../lib/api'
import styles from './ExternalChecksPanel.module.css'


type ExternalCheck = NonNullable<AnalysisResult['external_checks']>[number]

const STATUS_LABELS: Record<ExternalCheck['status'], string> = {
  dangerous: '위험 목록 일치',
  not_flagged: '현재 목록 미일치',
  suspicious_mentions: '사기 관련 문맥 있음',
  mentions_found: '웹 언급 있음',
  no_mentions: '웹 언급 없음',
  unavailable: '조회 불가',
}

export default function ExternalChecksPanel({ checks }: { checks: ExternalCheck[] }) {
  if (checks.length === 0) return null

  return (
    <section className={styles.section} aria-labelledby="external-checks-title">
      <div className={styles.heading}>
        <div>
          <p className={styles.eyebrow}>실시간 보조 조회</p>
          <h3 id="external-checks-title">입력·사진에서 확인한 URL·전화번호 외부 조회</h3>
        </div>
        <span className={styles.caution}>종류별 최대 3개 조회 · 결과만으로 안전을 확정하지 않아요</span>
      </div>
      <div className={styles.grid}>
        {checks.map((check, index) => (
          <article
            key={`${check.kind}-${check.target_label}-${index}`}
            className={`${styles.card} ${styles[check.status]}`}
          >
            <div className={styles.cardTop}>
              <span className={styles.kind}>
                {check.kind === 'url_reputation' ? 'URL 위험 목록' : '전화번호 공개 웹 검색'}
              </span>
              <span className={styles.status}>{STATUS_LABELS[check.status]}</span>
            </div>
            <p className={styles.target}>
              <span>{check.target_source === 'ocr' ? '사진 OCR에서 추출' : '직접 입력'}</span>
              {check.target_label}
            </p>
            <h4>{check.title}</h4>
            <p className={styles.description}>{check.description}</p>
            {(check.matched_keywords?.length ?? 0) > 0 && (
              <div className={styles.keywords} aria-label="검색 문서에서 찾은 사기 관련 표현">
                {check.matched_keywords?.map(keyword => (
                  <span key={`${check.target_label}-${keyword}`}>{keyword}</span>
                ))}
              </div>
            )}
            {(check.references?.length ?? 0) > 0 && (
              <ul className={styles.references}>
                {check.references?.map(reference => (
                  <li key={`${reference.domain}-${reference.title}`}>
                    <strong>{reference.title}</strong>
                    <span>{reference.domain}</span>
                  </li>
                ))}
              </ul>
            )}
            <p className={styles.meta}>
              {check.provider} · {new Date(check.checked_at).toLocaleString('ko-KR')}
            </p>
          </article>
        ))}
      </div>
    </section>
  )
}
