'use client'

import { useState } from 'react'
import styles from './design-preview.module.css'

type Tab = 'summary' | 'actions' | 'report'

const actions = [
  { title: '거래 금융회사에 즉시 연락하세요', detail: '송금·결제가 있었다면 지급정지 가능 여부를 먼저 확인하세요.', tone: 'urgent' },
  { title: '상대방과의 연락을 멈추세요', detail: '추가 송금, 앱 설치, 인증번호 전달을 요구받아도 응하지 마세요.', tone: 'normal' },
  { title: '증거를 보관하세요', detail: '대화 화면, 전화번호, 계좌번호, URL, 이체 내역을 캡처해 두세요.', tone: 'normal' },
]

export default function DesignPreviewPage() {
  const [tab, setTab] = useState<Tab>('summary')
  const [checked, setChecked] = useState<string[]>([])

  const toggleCheck = (title: string) => {
    setChecked(current => current.includes(title) ? current.filter(item => item !== title) : [...current, title])
  }

  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <a className={styles.brand} href="#top" aria-label="금융 SOS 홈">
          <span className={styles.brandMark}>S</span>
          <span>금융 <em>SOS</em></span>
        </a>
        <div className={styles.headerRight}>
          <span className={styles.previewBadge}>DESIGN PREVIEW</span>
          <button className={styles.homeButton} type="button">새로운 분석</button>
        </div>
      </header>

      <div className={styles.progressTrack}><span /></div>

      <section className={styles.hero} id="top">
        <div>
          <p className={styles.eyebrow}>분석이 완료됐어요 · 2026. 09. 04</p>
          <h1>지금은 <strong>빠른 대응</strong>이<br />가장 중요한 상황이에요.</h1>
          <p className={styles.heroCopy}>입력한 내용을 공식 사례와 대응 자료에 비교해 정리했어요.<br />아래 순서대로 하나씩 확인해 보세요.</p>
        </div>
        <div className={styles.scoreCard} aria-label="위험도 주의">
          <div className={styles.scoreRing}><span>주의</span><strong>72</strong><small>/ 100</small></div>
          <div><p>현재 위험도</p><span>추가 피해로 이어질 가능성이 있어요</span></div>
        </div>
      </section>

      <nav className={styles.tabs} aria-label="결과 보기">
        <button className={tab === 'summary' ? styles.activeTab : ''} onClick={() => setTab('summary')} type="button">한눈에 보기</button>
        <button className={tab === 'actions' ? styles.activeTab : ''} onClick={() => setTab('actions')} type="button">지금 할 일 <b>3</b></button>
        <button className={tab === 'report' ? styles.activeTab : ''} onClick={() => setTab('report')} type="button">신고 도우미</button>
      </nav>

      {tab === 'summary' && (
        <div className={styles.grid}>
          <section className={`${styles.panel} ${styles.actionPanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>01 · PRIORITY ACTIONS</span><h2>가장 먼저 할 일</h2></div><span className={styles.timeBadge}>지금 바로</span></div>
            <div className={styles.actionList}>
              {actions.map((action, index) => <button key={action.title} type="button" className={styles.actionRow} onClick={() => toggleCheck(action.title)}>
                <span className={`${styles.number} ${action.tone === 'urgent' ? styles.urgentNumber : ''}`}>{checked.includes(action.title) ? '✓' : `0${index + 1}`}</span>
                <span className={styles.actionText}><strong className={checked.includes(action.title) ? styles.done : ''}>{action.title}</strong><small>{action.detail}</small></span>
                <span className={styles.chevron}>›</span>
              </button>)}
            </div>
            <p className={styles.panelHint}>완료한 항목을 눌러 체크해 보세요.</p>
          </section>

          <section className={`${styles.panel} ${styles.signalPanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>02 · WHY THIS RESULT</span><h2>확인된 위험 신호</h2></div><span className={styles.signalCount}>4개</span></div>
            <div className={styles.signalCloud}><span>기관 사칭</span><span>송금 요구</span><span>통화 유지</span><span>인증번호 요구</span></div>
            <div className={styles.signalNote}><span className={styles.infoIcon}>i</span><p>한 가지 신호만으로 사기 여부를 확정하지 않아요. 여러 행동이 함께 나타난 점을 근거로 주의 단계로 안내하고 있어요.</p></div>
          </section>

          <section className={`${styles.panel} ${styles.casePanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>03 · OFFICIAL CASES</span><h2>비슷한 공식 사례</h2></div><span className={styles.sourceBadge}>공식 자료</span></div>
            <article className={styles.caseCard}><div className={styles.caseTop}><span>금융기관 사칭형</span><small>유사도 86%</small></div><h3>“안전계좌로 옮겨야 한다”는 말에 속아 송금</h3><p>검찰·금융기관을 사칭해 범죄 연루를 이유로 송금을 요구한 사례예요.</p><div className={styles.caseMeta}><span>금융감독원</span><span>2025. 11.</span><span>자세히 보기 ›</span></div></article>
          </section>

          <section className={`${styles.panel} ${styles.routePanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>04 · YOUR SITUATION</span><h2>입력 내용 요약</h2></div><button className={styles.editButton} type="button">수정</button></div>
            <div className={styles.summaryRows}><div><span>연락 경로</span><strong>전화</strong></div><div><span>상대방 주장</span><strong>검찰·금융감독원</strong></div><div><span>실제 행동</span><strong>계좌이체 · 인증번호 전달</strong></div></div>
          </section>
        </div>
      )}

      {tab === 'actions' && <section className={`${styles.panel} ${styles.fullPanel}`}><div className={styles.panelHeading}><div><span className={styles.sectionKicker}>PRIORITY ACTIONS</span><h2>대응 체크리스트</h2></div><span className={styles.timeBadge}>{checked.length} / 3 완료</span></div><div className={styles.actionList}>{actions.map((action, index) => <button key={action.title} type="button" className={styles.actionRow} onClick={() => toggleCheck(action.title)}><span className={`${styles.number} ${action.tone === 'urgent' ? styles.urgentNumber : ''}`}>{checked.includes(action.title) ? '✓' : `0${index + 1}`}</span><span className={styles.actionText}><strong className={checked.includes(action.title) ? styles.done : ''}>{action.title}</strong><small>{action.detail}</small></span><span className={styles.chevron}>›</span></button>)}</div><div className={styles.disclaimer}>피해가 발생했다면 서비스 결과를 기다리지 말고 거래 금융회사와 경찰에 바로 연락하세요.</div></section>}

      {tab === 'report' && <section className={`${styles.panel} ${styles.fullPanel}`}><div className={styles.panelHeading}><div><span className={styles.sectionKicker}>REPORT ASSISTANT</span><h2>신고 내용 초안</h2></div><button className={styles.copyButton} type="button">내용 복사</button></div><div className={styles.reportBox}>2026년 9월 4일, 검찰·금융감독원을 사칭한 상대방으로부터 전화를 받았습니다. 범죄 연루를 이유로 안전계좌로 이체하라는 요구를 받았고, 인증번호를 전달했습니다. 이후 추가 피해가 우려되어 금융회사에 지급정지 가능 여부를 문의하고자 합니다.</div><div className={styles.reportFooter}><span>개인정보는 견본 화면에서 제외했어요.</span><button className={styles.primaryButton} type="button">신고 기관 안내 보기 →</button></div></section>}

      <footer className={styles.footer}><span>금융 SOS</span><p>이 결과는 참고용 안내이며, 최종 판단은 반드시 공식 기관에 확인하세요.</p><a href="#top">맨 위로 ↑</a></footer>
    </main>
  )
}
