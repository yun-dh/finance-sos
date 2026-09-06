'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import { convertDocxToPdf, requestReportDraft, type AnalysisResult, type RouteDraft, type RouteRecommendation } from '../lib/api'
import styles from './RouteRegistrationPanel.module.css'

type SixW = {
  who: string
  when: string
  where: string
  harm: string
  request: string
  reason: string
}

type FormState = {
  complainantName: string
  complainantPhone: string
  complainantEmail: string
  delegated: boolean
  delegateName: string
  delegatePhone: string
  delegateBirth: string
  delegateRelation: string
  delegateAddress: string
  respondentName: string
  respondentRepresentative: string
  respondentPhone: string
  respondentEmail: string
  sixW: SixW
  respondentResponse: string
  priorReport: boolean
  priorInstitution: string
  priorDate: string
  priorResult: string
  signatureName: string
}

const EMPTY_SIX_W: SixW = { who: '', when: '', where: '', harm: '', request: '', reason: '' }

function factText(value: { raw_value?: string; normalized_value?: string } | null | undefined): string {
  return value?.raw_value?.trim() || value?.normalized_value?.trim() || ''
}

function initialState(draft: RouteDraft | undefined, analysis: AnalysisResult | null): FormState {
  const facts = analysis?.case_facts
  const party = draft?.fields['유출 주체·상대방'] || factText(facts?.suspected_organizations?.[0]) || factText(facts?.counterparties?.[0])
  const occurred = draft?.fields['발생 일시'] || factText(facts?.incident_dates?.[0])
  const incident = draft?.fields['침해·유출 내용'] || ''
  return {
    complainantName: '', complainantPhone: '', complainantEmail: '', delegated: false,
    delegateName: '', delegatePhone: '', delegateBirth: '', delegateRelation: '', delegateAddress: '',
    respondentName: party, respondentRepresentative: '', respondentPhone: factText(facts?.phone_numbers?.[0]), respondentEmail: '',
    sixW: { ...EMPTY_SIX_W, when: occurred, who: party, reason: incident },
    respondentResponse: '', priorReport: false, priorInstitution: '', priorDate: '', priorResult: '',
    signatureName: '',
  }
}

function linesFor(state: FormState): string {
  const six = state.sixW
  return [
    '개인정보침해 신고서 입력 내용',
    `신고인: ${state.complainantName || '확인 필요'} / ${state.complainantPhone || '확인 필요'} / ${state.complainantEmail || '확인 필요'}`,
    `피신고인: ${state.respondentName || '확인 필요'} / 대표자 ${state.respondentRepresentative || '확인 필요'} / ${state.respondentPhone || '확인 필요'} / ${state.respondentEmail || '확인 필요'}`,
    '', '신고 사유(육하원칙)', `누구: ${six.who || '확인 필요'}`, `언제: ${six.when || '확인 필요'}`,
    `어디서: ${six.where || '확인 필요'}`, `어떤 권리·이익: ${six.harm || '확인 필요'}`,
    `어떻게 요구: ${six.request || '확인 필요'}`, `신고 경위: ${six.reason || '확인 필요'}`,
    `피신고인 대응: ${state.respondentResponse || '없음 또는 확인 필요'}`,
    `타기관 신고: ${state.priorReport ? `${state.priorInstitution || '확인 필요'} / ${state.priorDate || '확인 필요'} / ${state.priorResult || '확인 필요'}` : '없음'}`,
    `신고인: ${state.signatureName || state.complainantName || '확인 필요'}`,
  ].join('\n')
}

async function createEditableDocx(state: FormState): Promise<Blob> {
  const [{ default: Docxtemplater }, { default: PizZip }] = await Promise.all([
    import('docxtemplater'),
    import('pizzip'),
  ])
  const response = await fetch('/forms/kisa-privacy-complaint-template.docx')
  if (!response.ok) throw new Error('Official KISA DOCX template unavailable')
  const zip = new PizZip(await response.arrayBuffer())
  const document = new Docxtemplater(zip, { paragraphLoop: true, linebreaks: true })
  const today = new Date()
  document.render({
    complainantName: state.complainantName,
    complainantPhone: state.complainantPhone,
    complainantEmail: state.complainantEmail,
    delegateName: state.delegated ? state.delegateName : '',
    delegatePhone: state.delegated ? state.delegatePhone : '',
    delegateBirth: state.delegated ? state.delegateBirth : '',
    delegateRelation: state.delegated ? state.delegateRelation : '',
    delegateAddress: state.delegated ? state.delegateAddress : '',
    respondentName: state.respondentName,
    respondentRepresentative: state.respondentRepresentative,
    respondentPhone: state.respondentPhone,
    respondentEmail: state.respondentEmail,
    who: state.sixW.who,
    when: state.sixW.when,
    where: state.sixW.where,
    harm: state.sixW.harm,
    request: state.sixW.request,
    reason: state.sixW.reason,
    respondentResponse: state.respondentResponse,
    priorMark: state.priorReport ? '✓' : ' ',
    priorInstitution: state.priorReport ? state.priorInstitution : '',
    priorDate: state.priorReport ? state.priorDate : '',
    priorResult: state.priorReport ? state.priorResult : '',
    signatureName: state.signatureName || state.complainantName,
    year: today.getFullYear(),
    month: today.getMonth() + 1,
    day: today.getDate(),
  })
  return document.getZip().generate({
    type: 'blob',
    mimeType: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  })
}

export default function KisaPrivacyForm({ route, draft, analysis }: { route: RouteRecommendation; draft?: RouteDraft; analysis: AnalysisResult | null }) {
  const formRef = useRef<HTMLElement>(null)
  const [state, setState] = useState<FormState>(() => initialState(draft, analysis))
  const [pdfState, setPdfState] = useState<'idle' | 'loading' | 'success' | 'error'>('idle')
  const [formError, setFormError] = useState('')
  const [aiState, setAiState] = useState<'idle' | 'loading' | 'success' | 'error'>('idle')
  const update = <K extends keyof FormState>(key: K, value: FormState[K]) => setState(current => ({ ...current, [key]: value }))
  const updateSix = (key: keyof SixW, value: string) => setState(current => ({ ...current, sixW: { ...current.sixW, [key]: value } }))
  useEffect(() => {
    let cancelled = false
    setAiState('loading')
    void requestReportDraft({
      situation: 'victimized',
      channels: [],
      answers: {},
      // Never send the OCR transcript as a free-form description.  KISA's
      // official fields should receive only the structured facts below;
      // otherwise menus, phone UI labels, and unrelated OCR lines leak into
      // the generated 신고서.
      additionalInfo: {},
      facts: {
        phone: '', email: '', account: '', bank: '', amount: '',
        occurred_at: factText(analysis?.case_facts?.incident_dates?.[0]),
        service_or_place: '',
        counterparty_identity: factText(analysis?.case_facts?.counterparties?.[0]),
        damage_details: '', incident_narrative: analysis?.situation_summary || '', current_situation: '', evidence_materials: [],
      },
    }).then(result => {
      if (cancelled) return
      if (!result) { setAiState('error'); return }
      setState(current => ({
        ...current,
        sixW: {
          ...current.sixW,
          harm: current.sixW.harm || result.sections.damage_details,
          reason: current.sixW.reason || result.sections.incident_narrative,
        },
        respondentResponse: current.respondentResponse || result.sections.current_situation,
      }))
      setAiState('success')
    }).catch(() => { if (!cancelled) setAiState('error') })
    return () => { cancelled = true }
  }, [analysis])
  useEffect(() => {
    formRef.current?.querySelectorAll<HTMLTextAreaElement>('[data-auto-grow]').forEach(textarea => {
      textarea.style.height = 'auto'
      textarea.style.height = `${textarea.scrollHeight}px`
    })
  }, [aiState])
  const resizeTextarea = (textarea: HTMLTextAreaElement) => {
    textarea.style.height = 'auto'
    textarea.style.height = `${textarea.scrollHeight}px`
  }
  const sixFields = useMemo(() => [
    ['who', '신고하시는 내용과 관련된 피신고인은 누구인가요?'], ['when', '언제 발생한 일인가요?'], ['where', '어디서 발생한 일인가요?'],
    ['harm', '무슨 권리나 이익을 침해받았나요?'], ['request', '피신고인에게 어떻게 요구하였나요?'], ['reason', '신고하게 된 경위는 무엇인가요?'],
  ] as const, [])
  const download = async () => {
    setFormError('')
    setPdfState('loading')
    try {
      const docx = await createEditableDocx(state)
      const pdf = await convertDocxToPdf(docx)
      const url = URL.createObjectURL(pdf); const link = document.createElement('a'); link.href = url
      link.download = `금융SOS_KISA_개인정보침해_신고서_${new Date().toISOString().slice(0, 10)}.pdf`; link.click(); URL.revokeObjectURL(url); setPdfState('success')
    } catch (error) {
      setFormError(error instanceof Error ? error.message : 'Word 문서를 PDF로 변환하지 못했어요.')
      setPdfState('error')
    }
  }
  const downloadEditable = async () => {
    setFormError('')
    setPdfState('loading')
    try {
      const blob = await createEditableDocx(state)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `금융SOS_KISA_개인정보침해_신고서_Word_${new Date().toISOString().slice(0, 10)}.docx`
      link.click()
      URL.revokeObjectURL(url)
      setPdfState('success')
    } catch (error) {
      setFormError(error instanceof Error ? error.message : 'Word 문서를 만들지 못했어요.')
      setPdfState('error')
    }
  }
  return <section ref={formRef} className={styles.specialDraft} aria-labelledby="kisa-official-form-title">
    <div className={styles.routeDraftHeader}><div className={styles.kisaTitleRow}><h3 id="kisa-official-form-title">KISA 신고서 작성</h3><span className={styles.aiDraftBadge}>AI 초안</span></div></div>
    <p className={styles.specialDraftIntro}>공식 신고서의 항목만 입력합니다. 질문·OCR로 확인된 사실을 AI가 빈칸에 초안으로 채우며, 기존에 입력한 내용은 덮어쓰지 않습니다.</p>
    {aiState === 'loading' && <p className={styles.copyStatus}>질문과 첨부자료를 바탕으로 초안을 준비하고 있어요.</p>}
    {aiState === 'error' && <p className={styles.copyStatus}>AI 초안을 불러오지 못했습니다. 빈칸에 직접 입력해주세요.</p>}
    <div className={styles.specialFields}>
      <fieldset className={styles.fieldGroup}><legend>신고인</legend><label className={styles.specialField}><span>신고인 성명</span><input value={state.complainantName} onChange={e => update('complainantName', e.target.value)} /></label><label className={styles.specialField}><span>신고인 전화번호</span><input value={state.complainantPhone} onChange={e => update('complainantPhone', e.target.value)} /></label><label className={styles.specialField}><span>신고인 전자우편</span><input type="email" value={state.complainantEmail} onChange={e => update('complainantEmail', e.target.value)} /></label><label className={styles.checkRow}><span>위임받은 자가 신고</span><input className={styles.checkInput} type="checkbox" checked={state.delegated} onChange={e => update('delegated', e.target.checked)} /></label></fieldset>
      <fieldset className={styles.fieldGroup}><legend>피신고인</legend><label className={styles.specialField}><span>피신고인 성명 또는 기관명</span><input required value={state.respondentName} onChange={e => update('respondentName', e.target.value)} /></label><label className={styles.specialField}><span>피신고인 대표자명</span><input value={state.respondentRepresentative} onChange={e => update('respondentRepresentative', e.target.value)} /></label><label className={styles.specialField}><span>피신고인 전화번호</span><input value={state.respondentPhone} onChange={e => update('respondentPhone', e.target.value)} /></label><label className={styles.specialField}><span>피신고인 전자우편</span><input type="email" value={state.respondentEmail} onChange={e => update('respondentEmail', e.target.value)} /></label></fieldset>
      <fieldset className={styles.fieldGroup}><legend>신고 사유(육하원칙)</legend>{sixFields.map(([key, label]) => <label className={styles.specialField} key={key}><span>{label}</span><textarea data-auto-grow required={key !== 'request'} rows={2} value={state.sixW[key]} onChange={e => { updateSix(key, e.target.value); resizeTextarea(e.currentTarget) }} /></label>)}</fieldset>
      <label className={styles.specialField}><span>피신고인의 대응 또는 조치</span><textarea data-auto-grow rows={3} value={state.respondentResponse} onChange={e => { update('respondentResponse', e.target.value); resizeTextarea(e.currentTarget) }} /></label>
      <fieldset className={styles.fieldGroup}><legend>타기관 신고 또는 신청 여부</legend><label className={styles.checkRow}><span>동일한 내용을 신고·신청한 사실이 있어요</span><input className={styles.checkInput} type="checkbox" checked={state.priorReport} onChange={e => update('priorReport', e.target.checked)} /></label>{state.priorReport && <><input placeholder="신고·신청 기관" value={state.priorInstitution} onChange={e => update('priorInstitution', e.target.value)} /><input type="date" aria-label="신고·신청일" value={state.priorDate} onChange={e => update('priorDate', e.target.value)} /><textarea data-auto-grow rows={2} placeholder="조치 결과" value={state.priorResult} onChange={e => { update('priorResult', e.target.value); resizeTextarea(e.currentTarget) }} /></>}</fieldset>
      <fieldset className={styles.fieldGroup}><legend>작성·서명</legend><label className={styles.specialField}><span>신고인 서명 이름</span><input required value={state.signatureName} onChange={e => update('signatureName', e.target.value)} placeholder="서명 또는 인에 적을 이름" /></label></fieldset>
      {state.delegated && <fieldset className={styles.fieldGroup}><legend>위임장 작성</legend><input aria-label="위임받는 자 성명" placeholder="위임받는 자 성명" value={state.delegateName} onChange={e => update('delegateName', e.target.value)} /><input aria-label="위임받는 자 전화번호" placeholder="위임받는 자 전화번호" value={state.delegatePhone} onChange={e => update('delegatePhone', e.target.value)} /><input aria-label="위임받는 자 생년월일" placeholder="위임받는 자 생년월일" value={state.delegateBirth} onChange={e => update('delegateBirth', e.target.value)} /><input aria-label="정보주체와의 관계" placeholder="정보주체와의 관계" value={state.delegateRelation} onChange={e => update('delegateRelation', e.target.value)} /><input aria-label="위임받는 자 주소" placeholder="위임받는 자 주소" value={state.delegateAddress} onChange={e => update('delegateAddress', e.target.value)} /></fieldset>}
    </div>
    <p className={styles.evidenceGuidance}>증빙자료는 공식 신고 화면 또는 제출 안내에 따라 별도로 첨부하세요. 온라인 신청은 KISA 공식 화면에서 진행하고, PDF는 공식 양식에 입력된 제출용 문서로 저장됩니다.</p>
    <div className={styles.kisaFooterActions}><button type="button" className={`${styles.primaryAction} ${styles.kisaFooterAction}`} onClick={() => void downloadEditable()} disabled={pdfState === 'loading'}>Word로 저장 (.docx)</button><button type="button" className={`${styles.secondaryAction} ${styles.kisaFooterAction}`} onClick={() => void download()} disabled={pdfState === 'loading'}>PDF로 저장</button>{route.official_url && <a href={route.official_url} target="_blank" rel="noreferrer" className={`${styles.officialAction} ${styles.kisaFooterAction}`}>KISA 신고 화면 열기 ↗</a>}</div>
    {formError && <p role="alert" className={styles.uploadError}>{formError}</p>}
    <p role="status" aria-live="polite" className={styles.copyStatus}>{pdfState === 'success' && '문서를 저장했습니다.'}{pdfState === 'error' && '문서를 만들지 못했습니다. 잠시 후 다시 시도해주세요.'}</p>
  </section>
}
