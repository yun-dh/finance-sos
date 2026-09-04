import type { RouteId, RouteRecommendation } from '../lib/api'
import styles from './RouteEvidenceDisclosure.module.css'

const OFFICIAL_ACTION_LABELS: Partial<Record<RouteId, string>> = {
  ECRM: 'ECRM 신고 화면 열기',
  KISA_PRIVACY: 'KISA 공식 신고 화면 열기',
  KISA_SECURITY: 'KISA 공식 신고 화면 열기',
  KISA_CALLER_ID_SPOOFING: 'KISA 공식 신고 화면 열기',
  KISA_SPAM: 'KISA 공식 신고 화면 열기',
  VOICE_PHISHING_1394: '1394 신고 화면 열기',
}

export function officialActionLabel(routeId: RouteId): string {
  return OFFICIAL_ACTION_LABELS[routeId] ?? '공식 안내 화면 열기'
}

function uniqueItems(items: string[]): string[] {
  return [...new Set(items.map(item => item.trim()).filter(Boolean))]
}

export default function RouteEvidenceDisclosure({ route }: { route: RouteRecommendation }) {
  const reasons = uniqueItems(route.reasons)
  const missingFields = uniqueItems(route.missing_fields)

  return (
    <details className={styles.disclosure}>
      <summary>근거 확인</summary>
      <div className={styles.body}>
        <strong>{route.label}로 연결한 이유</strong>
        {reasons.length > 0 ? (
          <ul>
            {reasons.map(reason => <li key={reason}>{reason}</li>)}
          </ul>
        ) : (
          <p>현재 자료만으로는 우선 추천하지 않았지만, 필요한 경우 직접 선택할 수 있는 공식 경로입니다.</p>
        )}
        {route.recommended_actions.length > 0 && (
          <div className={styles.nextAction}>
            <span>확인할 다음 행동</span>
            <ul>
              {uniqueItems(route.recommended_actions).map(action => <li key={action}>{action}</li>)}
            </ul>
          </div>
        )}
        {missingFields.length > 0 && (
          <div className={styles.missing}>
            <span>아직 확인하지 않은 항목</span>
            <div className={styles.chips}>
              {missingFields.map(field => <span key={field}>{field}</span>)}
            </div>
          </div>
        )}
        <div className={styles.footer}>
          <span>기관 기준 출처</span>
          <a href={route.source_url} target="_blank" rel="noreferrer">원문 열기 ↗</a>
        </div>
      </div>
    </details>
  )
}
