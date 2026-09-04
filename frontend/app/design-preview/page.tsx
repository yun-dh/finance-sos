'use client'

import { useState } from 'react'
import { createEcrmDraftImages, ECRM_IMAGE_MAX_BYTES, localDateStamp, triggerDownload } from '../../lib/ecrm-draft-files'
import styles from './design-preview.module.css'

type Tab = 'summary' | 'actions' | 'report'

const actions = [
  { title: '거래 금융회사에 즉시 연락하세요', detail: '송금·결제가 있었다면 지급정지 가능 여부를 먼저 확인하세요.' },
  { title: '상대방과의 연락을 멈추세요', detail: '추가 송금, 앱 설치, 인증번호 전달을 요구받아도 응하지 마세요.' },
  { title: '증거를 보관하세요', detail: '대화 화면, 전화번호, 계좌번호, URL, 이체 내역을 캡처해 두세요.' },
]

const sampleDraftFields = {
  '피해 일시': '2026-09-04 14:20',
  '피해 금액': '1,400,000원',
  '피해 장소·경로': '전화 · 상대방이 안내한 웹페이지',
  '상대방 정보': '검찰 사칭 · 010-1234-5678',
  '피해 내역': '범죄 연루를 이유로 안전계좌 이체와 인증번호 전달을 요구받음',
}

export default function DesignPreviewPage() {
  const [tab, setTab] = useState<Tab>('summary')
  const [checked, setChecked] = useState<string[]>([])
  const [prepared, setPrepared] = useState<string[]>([])
  const [draftFields, setDraftFields] = useState(sampleDraftFields)
  const [draftPreviewConfirmed, setDraftPreviewConfirmed] = useState(false)
  const [draftDownloadState, setDraftDownloadState] = useState<'idle' | 'loading' | 'success' | 'error'>('idle')

  const toggleCheck = (title: string) => {
    setChecked(current => current.includes(title) ? current.filter(item => item !== title) : [...current, title])
  }

  const downloadSampleJpg = async () => {
    if (!draftPreviewConfirmed) return
    setDraftDownloadState('loading')
    try {
      const text = Object.entries(draftFields).map(([label, value]) => `${label}: ${value}`).join('\n')
      const blobs = await createEcrmDraftImages(text)
      const dateStamp = localDateStamp(new Date())
      blobs.forEach((blob, pageIndex) => triggerDownload(blob, `금융SOS_ECRM_기타첨부_피해진술초안_${dateStamp}${blobs.length > 1 ? `_${pageIndex + 1}` : ''}.jpg`))
      setDraftDownloadState('success')
    } catch {
      setDraftDownloadState('error')
    }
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
        <button className={tab === 'actions' ? styles.activeTab : ''} onClick={() => setTab('actions')} type="button">대응 방안 <b>3</b></button>
        <button className={tab === 'report' ? styles.activeTab : ''} onClick={() => setTab('report')} type="button">신고 도우미</button>
      </nav>

      {tab === 'summary' && (
        <div className={styles.grid}>
          <section className={`${styles.panel} ${styles.actionPanel}`}>
            <div className={styles.panelHeading}><div><span className={styles.sectionKicker}>01 · RESPONSE PLAN</span><h2>대응 방안</h2></div><span className={styles.timeBadge}>순서대로</span></div>
            <div className={styles.actionList}>
              {actions.map((action, index) => <button key={action.title} type="button" className={styles.actionRow} onClick={() => toggleCheck(action.title)}>
                <span className={`${styles.number} ${checked.includes(action.title) ? styles.completedNumber : index === actions.findIndex(item => !checked.includes(item.title)) ? styles.currentNumber : ''}`}>{checked.includes(action.title) ? '✓' : `0${index + 1}`}</span>
                <span className={styles.actionText}><strong className={checked.includes(action.title) ? styles.done : ''}>{action.title}</strong><small>{action.detail}</small></span>
                <span className={styles.chevron}>›</span>
              </button>)}
            </div>
            <p className={styles.panelHint}>완료한 항목을 누르면 다음 단계가 주황색으로 표시돼요.</p>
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

      {tab === 'actions' && <section className={`${styles.panel} ${styles.fullPanel}`}><div className={styles.panelHeading}><div><span className={styles.sectionKicker}>RESPONSE PLAN</span><h2>대응 방안</h2></div><span className={styles.timeBadge}>{checked.length} / 3 완료</span></div><div className={styles.actionList}>{actions.map((action, index) => <button key={action.title} type="button" className={styles.actionRow} onClick={() => toggleCheck(action.title)}><span className={`${styles.number} ${checked.includes(action.title) ? styles.completedNumber : index === actions.findIndex(item => !checked.includes(item.title)) ? styles.currentNumber : ''}`}>{checked.includes(action.title) ? '✓' : `0${index + 1}`}</span><span className={styles.actionText}><strong className={checked.includes(action.title) ? styles.done : ''}>{action.title}</strong><small>{action.detail}</small></span><span className={styles.chevron}>›</span></button>)}</div><div className={styles.preparationBox}><div><span className={styles.sectionKicker}>NEXT · REPORT PREPARATION</span><h3>준비물을 확인한 후 신고 도우미로 이동하세요</h3><p>필요한 자료를 준비하면 기관별 신고 초안을 더 정확하게 완성할 수 있어요.</p></div><div className={styles.preparationList}>{['피해 일시·금액을 원본 자료와 확인했어요', '상대방 연락처·계좌번호를 확인했어요', '대화·통화·이체 내역 등 증거를 준비했어요'].map(item => <label key={item} className={prepared.includes(item) ? styles.preparationChecked : ''}><input type="checkbox" checked={prepared.includes(item)} onChange={() => setPrepared(current => current.includes(item) ? current.filter(value => value !== item) : [...current, item])} /><span>{item}</span></label>)}</div><button className={styles.primaryButton} type="button" disabled={prepared.length !== 3} onClick={() => setTab('report')}>준비 완료 · 신고 도우미로 이동 →</button></div><div className={styles.disclaimer}>피해가 발생했다면 서비스 결과를 기다리지 말고 거래 금융회사와 경찰에 바로 연락하세요.</div></section>}

      {tab === 'report' && <section className={`${styles.panel} ${styles.fullPanel}`}><div className={styles.panelHeading}><div><span className={styles.sectionKicker}>REPORT ASSISTANT · PREVIEW</span><h2>분석 결과와 연결된 신고 초안</h2></div><span className={styles.sourceBadge}>경찰청 ECRM</span></div><div className={styles.draftTabs}><button className={styles.draftTabActive} type="button">경찰청 ECRM</button><button className={styles.draftTab} type="button">KISA 개인정보 침해·유출</button><button className={styles.draftTab} type="button">거래 금융회사 지급정지</button></div><div className={styles.liveDraft}><div className={styles.liveDraftHeader}><div><span className={styles.routeLabel}>선택한 경로 신고 자료 · 직접 수정 가능</span><h3>경찰청 ECRM <span className={styles.aiBadge}>AI 보조</span></h3></div><div className={styles.draftActions}><button className={styles.aiButton} type="button" onClick={() => setDraftFields(current => ({ ...current, '피해 내역': `${current['피해 내역']} (AI 정리 예시)` }))}>AI로 초안 정리</button><button className={styles.copyButton} type="button">수정 내용 복사</button><button className={styles.editDraftButton} type="button">초안 편집 →</button><a className={styles.primaryButton} href="https://ecrm.police.go.kr/minwon/main" target="_blank" rel="noreferrer">상세 작성 · 기관 신고 ↗</a></div></div><p className={styles.draftIntro}>각 항목을 직접 수정하거나 AI로 문장을 정리한 뒤, 공식 기관 화면에 제출하기 전에 사실관계를 다시 확인하세요.</p><details className={styles.requirementCard} open><summary><span>이 기관 신고에 필요한 자료</span><b>3개 핵심 확인</b></summary><p>ECRM에서 요구하는 입력란을 직접 작성하고, 추가 자료는 증거자료의 기타 첨부에 올립니다.</p><div className={styles.requirementColumns}><div><h4>기본 확인</h4><ul><li>본인 확인용 신분증</li><li>피해 일시·금액·장소</li><li>상대방 정보와 피해 경위</li></ul></div><div><h4>있으면 좋은 자료</h4><ul><li>이체확인증·계좌번호·대화·통화 기록</li><li>초안 내용을 만든 ECRM 첨부용 JPG</li></ul></div></div></details><div className={styles.editableDraftFields}>{Object.entries(draftFields).map(([label, value]) => <label key={label}><span>{label}</span><textarea value={value} onChange={event => { setDraftFields(current => ({ ...current, [label]: event.target.value })); setDraftDownloadState('idle'); setDraftPreviewConfirmed(false) }} rows={value.length > 90 ? 4 : 2} /></label>)}</div><details className={styles.ecrmAttachmentCard}><summary><span><strong>ECRM 증거자료 JPG 만들기</strong><small>수정한 초안을 1MB 이하 JPG로 변환해 기타 첨부에 올릴 수 있어요.</small></span><b>{Math.round(ECRM_IMAGE_MAX_BYTES / 1024 / 1024)}MB 이하</b></summary><div className={styles.ecrmAttachmentBody}><ol><li>미리보기에서 사실관계와 누락 항목을 확인합니다.</li><li>확인한 뒤 JPG를 내려받습니다.</li><li>ECRM &gt; 증거자료 &gt; ③ 기타 첨부에 올립니다.</li></ol><pre>{Object.entries(draftFields).map(([label, value]) => `${label}: ${value}`).join('\n')}</pre><label className={styles.reviewCheck}><input type="checkbox" checked={draftPreviewConfirmed} onChange={event => { setDraftPreviewConfirmed(event.target.checked); setDraftDownloadState('idle') }} /><span>미리보기의 사실관계와 누락 항목을 확인했으며 이 내용으로 JPG를 생성합니다.</span></label><button className={styles.primaryButton} type="button" disabled={!draftPreviewConfirmed || draftDownloadState === 'loading'} onClick={() => void downloadSampleJpg()}>{draftDownloadState === 'loading' ? 'JPG 생성 중…' : 'ECRM 첨부용 JPG 다운로드'}</button><p role="status" aria-live="polite" className={styles.copyStatus}>{draftDownloadState === 'success' && 'ECRM 첨부용 JPG를 생성했습니다. 기타 첨부에 올려주세요.'}{draftDownloadState === 'error' && 'JPG를 만들지 못했어요. 내용을 줄이거나 브라우저 설정을 확인해 주세요.'}</p></div></details><label className={styles.reviewCheck}><input type="checkbox" /><span>공식 기관에 제출하기 전 수정한 사실관계와 첨부자료를 다시 확인하겠습니다.</span></label></div></section>}

      <footer className={styles.footer}><span>금융 SOS</span><p>이 결과는 참고용 안내이며, 최종 판단은 반드시 공식 기관에 확인하세요.</p><a href="#top">맨 위로 ↑</a></footer>
    </main>
  )
}
