'use client'

import { useState, useEffect, useRef } from 'react'
import type { CSSProperties, KeyboardEvent, ReactNode } from 'react'
import ImagePreviewGallery from '../components/ImagePreviewGallery'
import RegistrationPanel from '../components/RegistrationPanel'
import RouteRegistrationPanel from '../components/RouteRegistrationPanel'
import RoutingPanel from '../components/RoutingPanel'
import { prepareIntakeForQuestions, requestAnalysis, requestNextQuestion, type AnalysisAction, type AnalysisResult, type RouteId, type TriageQuestion as ApiTriageQuestion } from '../lib/api'
import {
  ANALYSIS_FAILURE_GUIDANCE,
  getContactHref,
  groupActionsByPriority,
} from '../lib/action-plan'
import {
  getExternalLookupTargets,
  getExternalLookupStatusLabel,
  getExternalLookupViewMessage,
  getExternalLookupViewState,
  getRemainingAnalysisDelay,
  getAnalysisResultState,
  getSimilarCaseDisplayState,
  type ExternalLookupTargets,
} from '../lib/analysis-flow'
import { getFallbackQuestionBranches } from '../lib/question-flow'
import { createInitialIntake, getInitialChannels, getInitialUploadStep } from '../lib/intake-flow'
import { resetScrollForUploadStep, scrollToPageTop } from '../lib/navigation'

type Screen = 'home' | 'upload' | 'questions' | 'external-consent' | 'analyzing' | 'results'
type SituationType = 'suspicious' | 'victimized'
type IntakeChannel = 'message' | 'phone' | 'email' | 'web_qr' | 'app' | 'social_trade' | 'other'
type IntakeStep = 'channels' | 'materials'
type ResultTab = 'analysis' | 'registration'

interface IntakeData {
  channels: IntakeChannel[]
  additionalInfo: Record<string, string>
  hasAttachment: boolean
  attachmentCount: number
  files: File[]
  externalLookupConsent: boolean
  ocrText: string
}

interface QuestionOption {
  id: string
  label: string
}

type AnswerValue = string | string[]
type Answers = Record<string, AnswerValue>
type AnswerNotes = Record<string, string>

interface Question {
  id: string
  text: string
  options: QuestionOption[]
  multi?: boolean
  helper?: string
  targetFields?: string[]
}

function toUiQuestion(question: ApiTriageQuestion): Question {
  return {
    id: question.id,
    text: question.text,
    options: question.options,
    multi: question.multi,
    helper: question.helper ?? undefined,
    targetFields: question.target_fields,
  }
}

const COMMON_QUESTIONS: Question[] = [
  {
    id: 'financial_loss',
    text: '돈이 빠져나갔거나 결제된 일이 있나요?',
    options: [
      { id: 'none', label: '아직 없어요' },
      { id: 'transfer', label: '계좌이체·송금을 했어요' },
      { id: 'payment', label: '카드·간편결제·소액결제가 발생했어요' },
      { id: 'cash_or_asset', label: '현금·상품권·가상자산을 전달했어요' },
      { id: 'unknown', label: '잘 모르겠어요' },
    ],
  },
  {
    id: 'exposed_info',
    text: '상대방에게 어떤 정보를 전달했나요?',
    helper: '비밀번호나 인증번호 자체는 입력하지 말고, 전달 여부만 선택해주세요.',
    multi: true,
    options: [
      { id: 'contact_basic', label: '이름·연락처·주소' },
      { id: 'identity_document', label: '신분증·운전면허증·여권 사진' },
      { id: 'card_details', label: '카드번호·CVC' },
      { id: 'account_number', label: '계좌번호' },
      { id: 'credentials', label: '비밀번호·금융앱 로그인 정보' },
      { id: 'verification_code', label: '인증번호·OTP·보안카드' },
      { id: 'none', label: '아무것도 전달하지 않았어요' },
      { id: 'unknown', label: '잘 모르겠어요' },
    ],
  },
  {
    id: 'requested_action',
    text: '상대방은 무엇을 하라고 했나요?',
    multi: true,
    options: [
      { id: 'transfer_or_withdrawal', label: '송금·계좌이체·현금 인출' },
      { id: 'loan_repayment', label: '대출금 상환' },
      { id: 'upfront_fee', label: '공탁금·보증금·수수료·선입금' },
      { id: 'info_or_code', label: '개인정보·인증번호 입력' },
      { id: 'app_or_remote', label: '앱 설치·삭제·원격제어' },
      { id: 'secrecy_or_isolation', label: '통화를 유지하거나 주변에 알리지 않기' },
      { id: 'none', label: '특별한 요구는 없었어요' },
      { id: 'unknown', label: '잘 모르겠어요' },
    ],
  },
]

const DIGITAL_QUESTION: Question = {
  id: 'digital_action',
  text: '링크·QR코드·첨부파일과 관련해 무엇을 했나요?',
  multi: true,
  options: [
    { id: 'link_clicked', label: '링크를 눌렀어요' },
    { id: 'qr_scanned', label: 'QR코드를 스캔했어요' },
    { id: 'attachment_opened', label: '첨부파일을 열었어요' },
    { id: 'app_downloaded', label: '앱을 내려받았어요' },
    { id: 'none', label: '아무것도 하지 않았어요' },
    { id: 'unknown', label: '잘 모르겠어요' },
  ],
}

const PHONE_QUESTION: Question = {
  id: 'caller_claim',
  text: '상대방은 누구라고 소개했나요?',
  options: [
    { id: 'financial_institution', label: '은행·카드사·금융기관' },
    { id: 'law_enforcement', label: '경찰·검찰·금융감독원·법원' },
    { id: 'delivery_or_public', label: '택배회사·우체국·공공기관' },
    { id: 'family_or_friend', label: '가족·친구·지인' },
    { id: 'loan_or_investment', label: '대출·투자 상담원' },
    { id: 'trade_seller', label: '중고거래·쇼핑몰 판매자' },
    { id: 'unknown', label: '잘 모르겠어요' },
  ],
}

const APP_QUESTION: Question = {
  id: 'app_action',
  text: '앱과 관련해 어떤 행동을 했나요?',
  multi: true,
  options: [
    { id: 'installed', label: '앱을 설치했어요' },
    { id: 'permission_allowed', label: '접근 권한을 허용했어요' },
    { id: 'remote_control', label: '원격제어·화면공유를 허용했어요' },
    { id: 'security_app_deleted', label: '기존 금융·보안 앱을 삭제했어요' },
    { id: 'not_installed', label: '설치하지 않았어요' },
    { id: 'unknown', label: '잘 모르겠어요' },
  ],
}

const TRADE_QUESTION: Question = {
  id: 'trade_status',
  text: '온라인 거래는 지금 어떤 상태인가요?',
  multi: true,
  options: [
    { id: 'payment_sent', label: '대금을 보냈어요' },
    { id: 'seller_off_platform', label: '플랫폼 밖 결제를 요구받았어요' },
    { id: 'delivery_missing', label: '상품을 받지 못했어요' },
    { id: 'seller_disappeared', label: '판매자가 연락을 끊었어요' },
    { id: 'no_payment', label: '아직 결제하지 않았어요' },
    { id: 'unknown', label: '잘 모르겠어요' },
  ],
}

const CONDITIONAL_QUESTIONS = {
  transactionTiming: {
    id: 'transaction_timing',
    text: '금전 피해는 언제 발생했나요?',
    options: [
      { id: 'today', label: '오늘 또는 24시간 이내' },
      { id: 'within_week', label: '일주일 이내' },
      { id: 'earlier', label: '그보다 이전' },
      { id: 'multiple', label: '여러 번 발생했어요' },
      { id: 'unknown', label: '잘 모르겠어요' },
    ],
  },
  infoDelivery: {
    id: 'info_delivery',
    text: '민감한 정보는 어떤 방식으로 전달했나요?',
    options: [
      { id: 'entered_on_link', label: '링크나 웹사이트에 입력했어요' },
      { id: 'photo_sent', label: '사진이나 파일로 보냈어요' },
      { id: 'said_aloud', label: '전화로 읽어줬어요' },
      { id: 'not_sure', label: '잘 모르겠어요' },
    ],
  },
  deviceStatus: {
    id: 'device_status',
    text: '앱이나 링크를 사용한 뒤 휴대폰 상태는 어떤가요?',
    options: [
      { id: 'app_still_present', label: '앱이 아직 설치되어 있어요' },
      { id: 'phone_abnormal', label: '전화·문자·금융앱에 이상이 있어요' },
      { id: 'no_abnormality', label: '특별한 이상은 없어요' },
      { id: 'not_sure', label: '잘 모르겠어요' },
    ],
  },
  additionalDemand: {
    id: 'additional_demand',
    text: '상대방이 추가 송금이나 행동을 더 요구했나요?',
    options: [
      { id: 'yes', label: '네, 추가 요구가 있었어요' },
      { id: 'no', label: '아니요, 없었어요' },
      { id: 'unknown', label: '잘 모르겠어요' },
    ],
  },
} satisfies Record<string, Question>

function answerValues(answers: Answers, key: string): string[] {
  const value = answers[key]
  return Array.isArray(value) ? value : value ? [value] : []
}

function hasAnswer(answers: Answers, key: string, ...expected: string[]): boolean {
  return answerValues(answers, key).some(value => expected.includes(value))
}

function hasMeaningfulSelection(answers: Answers, key: string): boolean {
  return answerValues(answers, key).some(value => !['none', 'unknown', 'no_payment', 'not_installed'].includes(value))
}

function hasSensitiveInfoExposure(answers: Answers): boolean {
  return hasAnswer(
    answers,
    'exposed_info',
    'identity_document',
    'card_details',
    'account_number',
    'credentials',
    'verification_code',
  )
}

function hasDeviceCompromise(answers: Answers): boolean {
  return hasAnswer(
    answers,
    'app_action',
    'permission_allowed',
    'remote_control',
    'security_app_deleted',
  ) || hasAnswer(
    answers,
    'device_status',
    'app_still_present',
    'phone_abnormal',
  )
}

function getQuestions(situation: SituationType, intake: IntakeData, answers: Answers): Question[] {
  const questions = [...COMMON_QUESTIONS]
  const branches = getFallbackQuestionBranches({
    channels: intake.channels,
    additionalInfo: intake.additionalInfo,
    ocrText: intake.ocrText,
    answers,
  })

  if (branches.digitalAction) questions.push(DIGITAL_QUESTION)
  if (branches.callerClaim) questions.push(PHONE_QUESTION)
  if (branches.appAction) questions.push(APP_QUESTION)
  if (branches.tradeStatus) questions.push(TRADE_QUESTION)

  const hasFinancialLoss = hasAnswer(answers, 'financial_loss', 'transfer', 'payment', 'cash_or_asset')
  const hasSensitiveExposure = hasSensitiveInfoExposure(answers)
  const hasRiskyDigitalAction = hasAnswer(
    answers,
    'digital_action',
    'link_clicked',
    'qr_scanned',
    'attachment_opened',
    'app_downloaded',
  ) || hasAnswer(answers, 'app_action', 'installed', 'permission_allowed', 'remote_control')
  const hasRiskyRequest = hasMeaningfulSelection(answers, 'requested_action')

  if (hasFinancialLoss) questions.push(CONDITIONAL_QUESTIONS.transactionTiming)
  if (hasSensitiveExposure) questions.push(CONDITIONAL_QUESTIONS.infoDelivery)
  if (hasRiskyDigitalAction) questions.push(CONDITIONAL_QUESTIONS.deviceStatus)
  if (hasFinancialLoss || hasRiskyRequest) questions.push(CONDITIONAL_QUESTIONS.additionalDemand)

  return questions
}

function deriveResult(situation: SituationType, answers: Answers): 'urgent' | 'caution' | 'unclear' {
  const hasFinancialLoss = hasAnswer(answers, 'financial_loss', 'transfer', 'payment', 'cash_or_asset')
  const hasSensitiveExposure = hasSensitiveInfoExposure(answers)
  const hasRiskyDigitalAction = hasAnswer(
    answers,
    'digital_action',
    'link_clicked',
    'qr_scanned',
    'attachment_opened',
    'app_downloaded',
  ) || hasAnswer(answers, 'app_action', 'installed', 'permission_allowed', 'remote_control')
  const hasRiskyRequest = hasMeaningfulSelection(answers, 'requested_action')
  const hasVictimizedDeviceCompromise = hasDeviceCompromise(answers)
  const hasLegacyVictim = answers['transfer'] === '네, 보냈어요' || answers['personal_info'] === '네, 입력했어요'
  const hasLegacySuspicion = answers['link'] === '네, 했어요'
    || answers['personal_info'] === '네, 요구했어요'
    || answers['impersonation'] === '네, 그런 것 같아요'

  if (hasFinancialLoss || hasSensitiveExposure || (situation === 'victimized' && (hasVictimizedDeviceCompromise || hasLegacyVictim))) return 'urgent'
  if ([hasRiskyDigitalAction, hasRiskyRequest, hasLegacySuspicion].filter(Boolean).length >= 2) return 'caution'
  return 'unclear'
}

const MAX_UPLOAD_FILES = 5
const ACCEPTED_IMAGE_TYPES = ['image/jpeg', 'image/png']

const CONTACT_CHANNELS: Array<{ id: IntakeChannel; label: string; description: string; icon: string }> = [
  { id: 'message', label: '문자·메신저', description: '문자, 카카오톡, 텔레그램 등', icon: '💬' },
  { id: 'phone', label: '전화', description: '통화로 연락을 받았어요', icon: '📞' },
  { id: 'email', label: '이메일', description: '메일로 안내를 받았어요', icon: '✉️' },
  { id: 'web_qr', label: '웹사이트·QR코드', description: '사이트나 QR로 유도됐어요', icon: '🔗' },
  { id: 'app', label: '앱 설치·앱 화면', description: '앱 설치나 권한을 요구했어요', icon: '📱' },
  { id: 'social_trade', label: 'SNS·온라인 거래', description: 'SNS, 중고거래, 쇼핑몰 등', icon: '🛍️' },
  { id: 'other', label: '기타·잘 모르겠어요', description: '사진, 전단, 우편 또는 자료 없음', icon: '❔' },
]


// ─── Layout wrapper ───────────────────────────────────────────────────────────
function PageShell({ children, showBack, onBack, onHome }: {
  children: ReactNode
  showBack?: boolean
  onBack?: () => void
  onHome?: () => void
}) {
  return (
    <div style={{ minHeight: '100vh', backgroundColor: '#F7F9FC' }}>
      {/* Top bar */}
      <header style={{
        backgroundColor: '#FFFFFF',
        borderBottom: '1px solid #E2E8F0',
        position: 'sticky',
        top: 0,
        zIndex: 50,
      }}>
        <div style={{
          maxWidth: 1120,
          margin: '0 auto',
          padding: '0 40px',
          height: 64,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}>
          <button
            onClick={onHome}
            style={{
              background: 'none',
              border: 'none',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              padding: '4px 0',
            }}
          >
            <span style={{
              fontSize: 20,
              fontWeight: 800,
              color: '#1B4FD8',
              letterSpacing: '-0.5px',
              fontFamily: "'Noto Sans KR', sans-serif",
            }}>금융 SOS</span>
          </button>
          {showBack && onBack && (
            <button
              onClick={onBack}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                background: 'none',
                border: '1px solid #E2E8F0',
                borderRadius: 8,
                padding: '8px 16px',
                fontSize: 15,
                color: '#475569',
                cursor: 'pointer',
                fontFamily: "'Noto Sans KR', sans-serif",
                fontWeight: 500,
              }}
            >
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                <path d="M10 12L6 8l4-4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
              이전 단계
            </button>
          )}
        </div>
      </header>
      {/* Content */}
      <main style={{ maxWidth: 1120, margin: '0 auto', padding: '0 40px' }}>
        {children}
      </main>
    </div>
  )
}

// ─── Home Screen ──────────────────────────────────────────────────────────────
function HomeScreen({ onSelect }: { onSelect: (t: SituationType) => void }) {
  return (
    <PageShell>
      <div style={{
        maxWidth: 640,
        margin: '0 auto',
        paddingTop: 96,
        paddingBottom: 80,
      }}>
        {/* Badge */}
        <div style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 6,
          backgroundColor: '#EEF3FF',
          color: '#1B4FD8',
          borderRadius: 100,
          padding: '6px 14px',
          fontSize: 14,
          fontWeight: 600,
          marginBottom: 32,
          letterSpacing: '0.01em',
        }}>
          <span style={{ fontSize: 16 }}>🔒</span>
          금융사기 대응 안내 서비스
        </div>

        {/* Heading */}
        <h1 style={{
          fontSize: 42,
          fontWeight: 800,
          color: '#0F1923',
          lineHeight: 1.25,
          letterSpacing: '-1px',
          marginBottom: 20,
        }}>
          지금 상황을 차분히 정리하고,<br />
          먼저 해야 할 일을 안내해드려요.
        </h1>

        <p style={{
          fontSize: 18,
          color: '#475569',
          marginBottom: 56,
          lineHeight: 1.7,
        }}>
          복잡한 금융 용어 없이, 현재 상황에 맞는<br />
          대응 방법을 순서대로 알려드립니다.
        </p>

        {/* Two main buttons */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <button
            onClick={() => onSelect('suspicious')}
            style={{
              width: '100%',
              minHeight: 80,
              backgroundColor: '#1B4FD8',
              color: '#FFFFFF',
              border: 'none',
              borderRadius: 14,
              padding: '0 32px',
              cursor: 'pointer',
              textAlign: 'left',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              transition: 'background-color 0.15s, transform 0.1s',
            }}
            onMouseEnter={e => {
              (e.currentTarget as HTMLButtonElement).style.backgroundColor = '#1640B8'
            }}
            onMouseLeave={e => {
              (e.currentTarget as HTMLButtonElement).style.backgroundColor = '#1B4FD8'
            }}
          >
            <div>
              <div style={{ fontSize: 22, fontWeight: 700, marginBottom: 4 }}>
                사기가 의심돼요
              </div>
              <div style={{ fontSize: 15, opacity: 0.8, fontWeight: 400 }}>
                이상한 연락을 받았거나 뭔가 수상해요
              </div>
            </div>
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" style={{ flexShrink: 0 }}>
              <path d="M9 6l6 6-6 6" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
            </svg>
          </button>

          <button
            onClick={() => onSelect('victimized')}
            style={{
              width: '100%',
              minHeight: 80,
              backgroundColor: '#FFFFFF',
              color: '#0F1923',
              border: '2px solid #E2E8F0',
              borderRadius: 14,
              padding: '0 32px',
              cursor: 'pointer',
              textAlign: 'left',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              transition: 'border-color 0.15s, box-shadow 0.15s',
            }}
            onMouseEnter={e => {
              const btn = e.currentTarget as HTMLButtonElement
              btn.style.borderColor = '#1B4FD8'
              btn.style.boxShadow = '0 0 0 3px rgba(27,79,216,0.08)'
            }}
            onMouseLeave={e => {
              const btn = e.currentTarget as HTMLButtonElement
              btn.style.borderColor = '#E2E8F0'
              btn.style.boxShadow = 'none'
            }}
          >
            <div>
              <div style={{ fontSize: 22, fontWeight: 700, marginBottom: 4, color: '#EF4444' }}>
                사기 당했어요
              </div>
              <div style={{ fontSize: 15, color: '#64748B', fontWeight: 400 }}>
                돈을 보냈거나 개인정보를 알려줬어요
              </div>
            </div>
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" style={{ flexShrink: 0 }}>
              <path d="M9 6l6 6-6 6" stroke="#94A3B8" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
            </svg>
          </button>
        </div>

        {/* Clarification */}
        <div style={{
          marginTop: 28,
          padding: '16px 20px',
          backgroundColor: '#F8FAFC',
          borderRadius: 10,
          border: '1px solid #E2E8F0',
        }}>
          <p style={{ margin: 0, fontSize: 15, color: '#64748B', lineHeight: 1.6 }}>
            <strong style={{ color: '#0F1923' }}>어느 쪽인지 모르겠다면</strong> '사기가 의심돼요'를 선택하세요.
            피해 여부는 안내 과정에서 함께 확인합니다.
          </p>
        </div>

        {/* Footer note */}
        <p style={{
          marginTop: 48,
          fontSize: 13,
          color: '#94A3B8',
          textAlign: 'center',
          lineHeight: 1.6,
        }}>
          입력하신 정보는 분석 목적으로만 사용되며 저장되지 않습니다.
        </p>
      </div>
    </PageShell>
  )
}

// ─── Upload Screen ─────────────────────────────────────────────────────────────
function UploadScreen({
  situation,
  initialData,
  onContinue,
  onBack,
  onHome,
}: {
  situation: SituationType
  initialData: IntakeData
  onContinue: (data: IntakeData) => void
  onBack: () => void
  onHome: () => void
}) {
  const hasInitialChannels = initialData.channels.length > 0
  const [step, setStep] = useState<IntakeStep>(getInitialUploadStep(situation, initialData.channels))
  const [selectedFiles, setSelectedFiles] = useState<File[]>(initialData.files)
  const [fileError, setFileError] = useState('')
  const [selectedChannels, setSelectedChannels] = useState<IntakeChannel[]>(
    hasInitialChannels ? initialData.channels : getInitialChannels(situation) as IntakeChannel[],
  )
  const [showExtra, setShowExtra] = useState(false)
  const [extraUrl, setExtraUrl] = useState(initialData.additionalInfo.url ?? '')
  const [extraPhone, setExtraPhone] = useState(initialData.additionalInfo.phone ?? '')
  const [extraApp, setExtraApp] = useState(initialData.additionalInfo.app_name ?? '')
  const [extraText, setExtraText] = useState(initialData.additionalInfo.description ?? '')
  const fileInputRef = useRef<HTMLInputElement>(null)
  const attachmentCount = selectedFiles.length
  const hasFile = attachmentCount > 0

  useEffect(() => {
    resetScrollForUploadStep()
  }, [step])

  const selectedChannelItems = CONTACT_CHANNELS.filter(item => selectedChannels.includes(item.id))
  const selectedChannelLabels = selectedChannelItems.map(item => item.label).join(', ')
  const uploadPrompt = step === 'channels'
    ? situation === 'victimized' ? '어떤 방식으로 피해를 입었나요?' : '어떤 방식으로 받았나요?'
    : situation === 'victimized'
      ? '피해와 관련된 자료가 있다면 올려주세요.'
      : '확인하고 싶은 자료가 있다면 올려주세요.'

  const uploadSub = step === 'channels'
    ? '해당하는 항목을 모두 선택해주세요. 여러 개를 골라도 괜찮아요.'
    : situation === 'victimized'
      ? `${selectedChannelLabels}에서 확인한 이체·거래·대화 내역 등 보유한 자료를 올려주세요. 자료가 없다면 건너뛰어도 괜찮아요.`
      : `${selectedChannelLabels}에서 받은 메시지·통화·앱 화면 등 확인하고 싶은 자료를 올려주세요. 자료가 없다면 건너뛰어도 괜찮아요.`

  const needsUrl = situation === 'victimized'
    || selectedChannels.some(item => ['message', 'email', 'web_qr', 'social_trade'].includes(item))
  const needsPhone = situation === 'victimized'
    || selectedChannels.includes('phone')
    || selectedChannels.includes('message')
  const needsApp = situation === 'victimized' || selectedChannels.includes('app')

  const extraFields = [
    ...(needsUrl ? [
      { key: 'url', label: '관련 URL (링크 주소)', value: extraUrl, set: setExtraUrl, placeholder: '링크를 열지 말고 주소를 복사해 넣어주세요' },
    ] : []),
    ...(needsPhone ? [
      { key: 'phone', label: '전화번호', value: extraPhone, set: setExtraPhone, placeholder: '발신번호 또는 통화한 번호' },
    ] : []),
    ...(needsApp ? [
      { key: 'app_name', label: '앱 이름', value: extraApp, set: setExtraApp, placeholder: '설치 요구받은 앱 이름' },
    ] : []),
  ]

  const handleChannelToggle = (nextChannel: IntakeChannel) => {
    setSelectedChannels(current => current.includes(nextChannel)
      ? current.filter(item => item !== nextChannel)
      : [...current, nextChannel])
    setSelectedFiles([])
    setFileError('')
    setShowExtra(false)
    setExtraUrl('')
    setExtraPhone('')
    setExtraApp('')
    setExtraText('')
  }

  const handleChannelConfirm = () => {
    if (selectedChannels.length > 0) setStep('materials')
  }

  const handleMaterialsBack = () => {
    if (step === 'materials') {
      setStep('channels')
      return
    }
    onBack()
  }

  const handleFileChange = (files: FileList | null) => {
    const nextFiles = Array.from(files ?? [])
    if (nextFiles.some(file => !ACCEPTED_IMAGE_TYPES.includes(file.type))) {
      setFileError('JPG 또는 PNG 이미지만 올릴 수 있어요.')
      setSelectedFiles([])
      return
    }
    if (nextFiles.length > MAX_UPLOAD_FILES) {
      setFileError(`이미지는 최대 ${MAX_UPLOAD_FILES}장까지 올릴 수 있어요.`)
      setSelectedFiles([])
      return
    }
    setFileError('')
    setSelectedFiles(nextFiles)
  }

  const handleFileRemove = (index: number) => {
    setSelectedFiles(current => current.filter((_, fileIndex) => fileIndex !== index))
    setFileError('')
  }

  const handleContinue = () => {
    onContinue({
      channels: selectedChannels,
      additionalInfo: {
        ...(extraUrl ? { url: extraUrl } : {}),
        ...(extraPhone ? { phone: extraPhone } : {}),
        ...(extraApp ? { app_name: extraApp } : {}),
        ...(extraText ? { description: extraText } : {}),
      },
      hasAttachment: hasFile,
      attachmentCount,
      files: selectedFiles,
      externalLookupConsent: false,
      ocrText: initialData.ocrText,
    })
  }

  const stepLabels = ['연락·거래 경로 선택', '자료 입력', '확인 질문']
  const activeStepIndex = step === 'channels' ? 0 : 1

  return (
    <PageShell showBack onBack={handleMaterialsBack} onHome={onHome}>
      <div style={{ maxWidth: 640, margin: '0 auto', paddingTop: 72, paddingBottom: 80 }}>

        {/* Step indicator */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 40 }}>
          {stepLabels.map((label, i) => (
            <div key={label} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <div style={{
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                fontSize: 14,
                fontWeight: i === activeStepIndex ? 700 : 400,
                color: i === activeStepIndex ? '#1B4FD8' : '#94A3B8',
              }}>
                <div style={{
                  width: 24,
                  height: 24,
                  borderRadius: '50%',
                  backgroundColor: i === activeStepIndex ? '#1B4FD8' : '#E2E8F0',
                  color: i === activeStepIndex ? '#fff' : '#94A3B8',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: 13,
                  fontWeight: 700,
                  flexShrink: 0,
                }}>{i + 1}</div>
                {label}
              </div>
              {i < 2 && (
                <div style={{ width: 24, height: 1, backgroundColor: '#E2E8F0' }} />
              )}
            </div>
          ))}
        </div>

        <h2 style={{ fontSize: 30, fontWeight: 800, color: '#0F1923', marginBottom: 10, letterSpacing: '-0.5px', lineHeight: 1.3 }}>
          {uploadPrompt}
        </h2>
        <p style={{ fontSize: 17, color: '#475569', marginBottom: 32, lineHeight: 1.7 }}>
          {uploadSub}
        </p>

        {step === 'channels' && (
          <>
            <section style={{ marginBottom: 28 }} aria-labelledby="contact-channel-heading">
              <h3
                id="contact-channel-heading"
                style={{ fontSize: 17, fontWeight: 700, color: '#334155', margin: '0 0 12px' }}
              >
                {situation === 'victimized'
                  ? '피해가 발생한 경로를 모두 선택해주세요'
                  : '연락을 받은 경로를 모두 선택해주세요'}
              </h3>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 10 }}>
                {CONTACT_CHANNELS.map(item => {
                  const selected = selectedChannels.includes(item.id)
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleChannelToggle(item.id)}
                      aria-pressed={selected}
                      style={{
                        minHeight: 88,
                        padding: '14px 16px',
                        textAlign: 'left',
                        border: `2px solid ${selected ? '#1B4FD8' : '#E2E8F0'}`,
                        borderRadius: 12,
                        backgroundColor: selected ? '#EEF3FF' : '#FFFFFF',
                        cursor: 'pointer',
                        fontFamily: "'Noto Sans KR', sans-serif",
                        position: 'relative',
                      }}
                    >
                      <span style={{ fontSize: 22, display: 'block', marginBottom: 4 }}>{item.icon}</span>
                      <span style={{ display: 'block', fontSize: 16, fontWeight: 700, color: '#0F1923' }}>{item.label}</span>
                      <span style={{ display: 'block', fontSize: 13, color: '#64748B', marginTop: 2 }}>{item.description}</span>
                      {selected && <span aria-hidden="true" style={{ position: 'absolute', top: 12, right: 14, color: '#1B4FD8', fontSize: 18 }}>✓</span>}
                    </button>
                  )
                })}
              </div>
            </section>

            <button
              type="button"
              onClick={handleChannelConfirm}
              disabled={selectedChannels.length === 0}
              style={{
                width: '100%',
                height: 60,
                backgroundColor: selectedChannels.length > 0 ? '#1B4FD8' : '#CBD5E1',
                color: '#FFFFFF',
                border: 'none',
                borderRadius: 12,
                fontSize: 18,
                fontWeight: 700,
                cursor: selectedChannels.length > 0 ? 'pointer' : 'not-allowed',
                fontFamily: "'Noto Sans KR', sans-serif",
              }}
            >
              선택 완료 →
            </button>
          </>
        )}

        {step === 'materials' && (
          <>
            {/* Privacy notice */}
            <div style={{
              display: 'flex',
              gap: 10,
              padding: '14px 18px',
              backgroundColor: '#FFFBEB',
              border: '1px solid #FDE68A',
              borderRadius: 10,
              marginBottom: 28,
            }}>
              <span style={{ fontSize: 18, flexShrink: 0 }}>⚠️</span>
              <p style={{ margin: 0, fontSize: 14, color: '#78350F', lineHeight: 1.6 }}>
                업로드 전에 <strong>주민등록번호, 계좌 비밀번호</strong> 등
                민감한 개인정보가 포함되어 있는지 확인해 주세요.
                가능하면 해당 부분을 가리거나 지운 후 올려주세요.
              </p>
            </div>

            <input
              ref={fileInputRef}
              type="file"
              accept="image/jpeg,image/png"
              multiple
              style={{ display: 'none' }}
              onChange={event => {
                handleFileChange(event.currentTarget.files)
                event.currentTarget.value = ''
              }}
            />

            {hasFile ? (
              <ImagePreviewGallery
                files={selectedFiles}
                onRemove={handleFileRemove}
                onReplace={() => fileInputRef.current?.click()}
              />
            ) : (
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                style={{
                  width: '100%',
                  border: '2px dashed #CBD5E1',
                  borderRadius: 14,
                  padding: '48px 32px',
                  textAlign: 'center',
                  cursor: 'pointer',
                  backgroundColor: '#FAFBFC',
                  transition: 'border-color 0.15s',
                  marginBottom: 16,
                  fontFamily: "'Noto Sans KR', sans-serif",
                }}
                onMouseEnter={event => { event.currentTarget.style.borderColor = '#93C5FD' }}
                onMouseLeave={event => { event.currentTarget.style.borderColor = '#CBD5E1' }}
              >
                <span aria-hidden="true" style={{ display: 'block', fontSize: 36, marginBottom: 12 }}>📷</span>
                <span style={{ display: 'block', fontSize: 18, fontWeight: 600, color: '#334155' }}>
                  이미지를 선택해서 올려주세요
                </span>
                <span style={{ display: 'block', marginTop: 6, fontSize: 14, color: '#94A3B8' }}>
                  최대 5장 · JPG, PNG 파일 지원
                </span>
              </button>
            )}

            {fileError && (
              <p role="alert" style={{ margin: '0 0 16px', color: '#B91C1C', fontSize: 14 }}>
                {fileError}
              </p>
            )}

            {/* Skip */}
            <button
              onClick={handleContinue}
              style={{
                background: 'none',
                border: 'none',
                fontSize: 15,
                color: '#64748B',
                cursor: 'pointer',
                textDecoration: 'underline',
                textDecorationColor: '#CBD5E1',
                padding: '4px 0',
                marginBottom: 36,
                fontFamily: "'Noto Sans KR', sans-serif",
              }}
            >
              자료 없이 계속하기
            </button>

            {/* Optional extras */}
            <div style={{ borderTop: '1px solid #E2E8F0', paddingTop: 28 }}>
              <button
                onClick={() => setShowExtra(!showExtra)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                  background: 'none',
                  border: 'none',
                  fontSize: 16,
                  fontWeight: 600,
                  color: '#334155',
                  cursor: 'pointer',
                  padding: 0,
                  fontFamily: "'Noto Sans KR', sans-serif",
                }}
              >
                <svg
                  width="18" height="18" viewBox="0 0 18 18" fill="none"
                  style={{ transform: showExtra ? 'rotate(180deg)' : 'rotate(0deg)', transition: 'transform 0.2s' }}
                >
                  <path d="M4 6l5 5 5-5" stroke="#64748B" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"/>
                </svg>
                추가 정보 입력하기 <span style={{ fontWeight: 400, color: '#94A3B8', fontSize: 14 }}>(선택사항)</span>
              </button>

              {showExtra && (
                <div style={{ marginTop: 20, display: 'flex', flexDirection: 'column', gap: 14 }}>
                  {extraFields.map(({ key, label, value, set, placeholder }) => (
                    <div key={key}>
                      <label style={{ display: 'block', fontSize: 14, fontWeight: 600, color: '#475569', marginBottom: 6 }}>
                        {label}
                      </label>
                      <input
                        type="text"
                        value={value}
                        onChange={e => set(e.target.value)}
                        placeholder={placeholder}
                        style={{
                          width: '100%',
                          height: 48,
                          padding: '0 14px',
                          border: '1px solid #CBD5E1',
                          borderRadius: 8,
                          fontSize: 16,
                          color: '#0F1923',
                          fontFamily: "'Noto Sans KR', sans-serif",
                          outline: 'none',
                          backgroundColor: '#FFFFFF',
                        }}
                      />
                    </div>
                  ))}
                  <div>
                    <label style={{ display: 'block', fontSize: 14, fontWeight: 600, color: '#475569', marginBottom: 6 }}>
                      상황 설명
                    </label>
                    <textarea
                      value={extraText}
                      onChange={e => setExtraText(e.target.value)}
                      placeholder="상대방이 무엇을 요구했는지 간단히 적어주세요"
                      rows={4}
                      style={{
                        width: '100%',
                        padding: '12px 14px',
                        border: '1px solid #CBD5E1',
                        borderRadius: 8,
                        fontSize: 16,
                        color: '#0F1923',
                        fontFamily: "'Noto Sans KR', sans-serif",
                        outline: 'none',
                        resize: 'vertical',
                        backgroundColor: '#FFFFFF',
                        lineHeight: 1.6,
                      }}
                    />
                  </div>
                </div>
              )}
            </div>

            {/* Continue button */}
            <button
              onClick={handleContinue}
              style={{
                width: '100%',
                height: 60,
                backgroundColor: '#1B4FD8',
                color: '#FFFFFF',
                border: 'none',
                borderRadius: 12,
                fontSize: 18,
                fontWeight: 700,
                cursor: 'pointer',
                marginTop: 40,
                fontFamily: "'Noto Sans KR', sans-serif",
                transition: 'background-color 0.15s',
              }}
              onMouseEnter={e => (e.currentTarget as HTMLButtonElement).style.backgroundColor = '#1640B8'}
              onMouseLeave={e => (e.currentTarget as HTMLButtonElement).style.backgroundColor = '#1B4FD8'}
            >
              다음 단계로 →
            </button>
          </>
        )}
      </div>
    </PageShell>
  )
}

// ─── Question Screen ──────────────────────────────────────────────────────────
function QuestionScreen({
  question,
  index,
  total,
  answers,
  onAnswer,
  answerNotes,
  onAnswerNote,
  onBack,
  onHome,
}: {
  question: Question
  index: number
  total: number
  answers: Answers
  onAnswer: (answer: AnswerValue) => void
  answerNotes: AnswerNotes
  onAnswerNote: (note: string) => void
  onBack: () => void
  onHome: () => void
}) {
  const progress = ((index + 1) / total) * 100
  const [selectedOptions, setSelectedOptions] = useState<string[]>([])
  const [description, setDescription] = useState(answerNotes[question.id] ?? '')

  useEffect(() => {
    setSelectedOptions(answerValues(answers, question.id))
  }, [answers, question.id])

  useEffect(() => {
    setDescription(answerNotes[question.id] ?? '')
  }, [answerNotes, question.id])

  const toggleOption = (optionId: string) => {
    setSelectedOptions(current => {
      if (current.includes(optionId)) {
        return current.filter(id => id !== optionId)
      }
      if (['none', 'unknown', 'no_payment', 'not_installed', 'not_applicable', 'free_description'].includes(optionId)) {
        return [optionId]
      }
      return [...current.filter(id => !['none', 'unknown', 'no_payment', 'not_installed', 'free_description'].includes(id)), optionId]
    })
  }

  return (
    <PageShell showBack onBack={onBack} onHome={onHome}>
      <div style={{ maxWidth: 560, margin: '0 auto', paddingTop: 72, paddingBottom: 80 }}>
        <div style={{ marginBottom: 48 }}>
          <div style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: 10,
          }}>
            <span style={{ fontSize: 14, color: '#64748B', fontWeight: 500 }}>
              확인 질문 {index + 1} / {total}
            </span>
            <span style={{ fontSize: 14, color: '#1B4FD8', fontWeight: 600 }}>
              {Math.round(progress)}%
            </span>
          </div>
          <div style={{
            height: 6,
            backgroundColor: '#E2E8F0',
            borderRadius: 100,
            overflow: 'hidden',
          }}>
            <div style={{
              height: '100%',
              backgroundColor: '#1B4FD8',
              borderRadius: 100,
              width: `${progress}%`,
              transition: 'width 0.4s ease',
            }} />
          </div>
        </div>

        {selectedOptions.includes('free_description') && (
          <textarea
            value={description}
            onChange={event => {
              setDescription(event.target.value)
              onAnswerNote(event.target.value)
            }}
            placeholder="선택지에 없는 상황을 짧게 적어주세요."
            aria-label="상황 직접 설명"
            rows={4}
            style={{ width: '100%', marginTop: 16, padding: 16, border: '1px solid #CBD5E1', borderRadius: 12, fontSize: 16, resize: 'vertical', fontFamily: "'Noto Sans KR', sans-serif" }}
          />
        )}

        <h2 style={{
          fontSize: 34,
          fontWeight: 800,
          color: '#0F1923',
          lineHeight: 1.3,
          letterSpacing: '-0.5px',
          marginBottom: 12,
        }}>
          {question.text}
        </h2>
        {question.helper && (
          <p style={{ margin: '0 0 32px', fontSize: 14, color: '#64748B', lineHeight: 1.6 }}>
            {question.helper}
          </p>
        )}

        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          {question.options.map(option => {
            const selected = selectedOptions.includes(option.id)
            return (
              <button
                key={option.id}
                type="button"
                onClick={() => {
                  if (question.multi) {
                    toggleOption(option.id)
                  } else if (option.id === 'free_description') {
                    setSelectedOptions([option.id])
                  } else {
                    onAnswer(option.id)
                  }
                }}
                aria-pressed={selected}
                style={{
                  width: '100%',
                  minHeight: 64,
                  backgroundColor: selected ? '#EEF3FF' : '#FFFFFF',
                  color: '#0F1923',
                  border: `2px solid ${selected ? '#1B4FD8' : '#E2E8F0'}`,
                  borderRadius: 12,
                  padding: '0 24px',
                  fontSize: 18,
                  fontWeight: selected ? 700 : 500,
                  cursor: 'pointer',
                  textAlign: 'left',
                  fontFamily: "'Noto Sans KR', sans-serif",
                  transition: 'border-color 0.15s, background-color 0.15s',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                }}
              >
                <span>{option.label}</span>
                {selected ? (
                  <span aria-hidden="true" style={{ color: '#1B4FD8', fontSize: 22 }}>✓</span>
                ) : (
                  <svg width="18" height="18" viewBox="0 0 18 18" fill="none">
                    <path d="M6 4l5 5-5 5" stroke="#CBD5E1" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"/>
                  </svg>
                )}
              </button>
            )
          })}
        </div>

        {(question.multi || selectedOptions.includes('free_description')) && (
          <button
            type="button"
            onClick={() => onAnswer(selectedOptions)}
            disabled={selectedOptions.length === 0 || (selectedOptions.includes('free_description') && !description.trim())}
            style={{
              width: '100%',
              height: 60,
              marginTop: 32,
              backgroundColor: selectedOptions.length > 0 ? '#1B4FD8' : '#CBD5E1',
              color: '#FFFFFF',
              border: 'none',
              borderRadius: 12,
              fontSize: 18,
              fontWeight: 700,
              cursor: selectedOptions.length > 0 ? 'pointer' : 'not-allowed',
              fontFamily: "'Noto Sans KR', sans-serif",
            }}
          >
            선택 완료 →
          </button>
        )}
      </div>
    </PageShell>
  )
}


// ─── External Lookup Consent Screen ──────────────────────────────────────────
function ExternalLookupConsentScreen({
  targets,
  onContinue,
  onBack,
  onHome,
}: {
  targets: ExternalLookupTargets
  onContinue: (consented: boolean) => void
  onBack: () => void
  onHome: () => void
}) {
  const [consented, setConsented] = useState(false)
  const lookupRows: Array<{ label: string; provider: string; description: string }> = []

  if (targets.hasUrl) {
    lookupRows.push({
      label: '링크 주소',
      provider: 'Google Web Risk',
      description: '알려진 피싱·악성 URL 목록에 있는지 확인합니다.',
    })
  }
  if (targets.hasPhone) {
    lookupRows.push({
      label: '전화번호',
      provider: 'NAVER 검색 API',
      description: '공개 검색 결과에서 신고·주의 언급을 확인합니다.',
    })
  }
  if (targets.hasAttachment) {
    lookupRows.push({
      label: '업로드 자료',
      provider: 'OCR로 확인한 링크·전화번호·업체명',
      description: '자료에서 발견된 값만 외부 조회 대상으로 사용하며, 업체명은 NAVER 검색 API로 공식 업체인지 확인합니다.',
    })
  }
  lookupRows.push({
    label: '공식기관 사례',
    provider: 'OpenAI Web Search',
    description: '내부 사례에서 충분히 유사한 결과가 없을 때만 공식기관 자료를 추가로 찾습니다.',
  })

  return (
    <PageShell showBack onBack={onBack} onHome={onHome}>
      <div style={{ maxWidth: 600, margin: '0 auto', paddingTop: 80, paddingBottom: 80 }}>
        <div style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 8,
          padding: '7px 12px',
          borderRadius: 100,
          backgroundColor: '#EEF3FF',
          color: '#1B4FD8',
          fontSize: 14,
          fontWeight: 700,
          marginBottom: 24,
        }}>
          외부 위험 정보 확인
        </div>

        <h2 style={{
          margin: '0 0 12px',
          fontSize: 32,
          lineHeight: 1.35,
          fontWeight: 800,
          color: '#0F1923',
          letterSpacing: '-0.5px',
        }}>
          외부 위험 정보와<br />공식 사례를 확인해볼까요?
        </h2>
        <p style={{ margin: '0 0 32px', fontSize: 17, color: '#475569', lineHeight: 1.7 }}>
          입력한 값의 공개 위험 정보와, 필요한 경우 공식기관의 최신 사례를 확인합니다.
          동의하지 않아도 기본 분석은 계속할 수 있어요.
        </p>

        <section
          aria-labelledby="external-lookup-heading"
          style={{
            marginBottom: 20,
            padding: '8px 20px',
            border: '1px solid #E2E8F0',
            borderRadius: 14,
            backgroundColor: '#FFFFFF',
          }}
        >
          <h3 id="external-lookup-heading" style={{ margin: '12px 0 8px', fontSize: 16, color: '#334155' }}>
            조회되는 정보
          </h3>
          {lookupRows.map(row => (
            <div key={`${row.label}-${row.provider}`} style={{
              display: 'flex',
              gap: 14,
              padding: '16px 0',
              borderTop: '1px solid #F1F5F9',
            }}>
              <div style={{
                width: 36,
                height: 36,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
                borderRadius: 10,
                backgroundColor: '#F8FAFC',
                color: '#1B4FD8',
                fontSize: 18,
              }}>
                {row.label === '전화번호' ? '☎' : row.label === '업로드 자료' ? 'OCR' : row.label === '공식기관 사례' ? '✓' : 'URL'}
              </div>
              <div>
                <p style={{ margin: '0 0 3px', fontSize: 16, fontWeight: 700, color: '#1E293B' }}>
                  {row.label} → {row.provider}
                </p>
                <p style={{ margin: 0, fontSize: 14, color: '#64748B', lineHeight: 1.5 }}>
                  {row.description}
                </p>
              </div>
            </div>
          ))}
        </section>

        <label style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: 12,
          padding: '16px 18px',
          border: `2px solid ${consented ? '#1B4FD8' : '#E2E8F0'}`,
          borderRadius: 12,
          backgroundColor: consented ? '#EEF3FF' : '#FFFFFF',
          cursor: 'pointer',
        }}>
          <input
            type="checkbox"
            checked={consented}
            onChange={event => setConsented(event.currentTarget.checked)}
            style={{ width: 20, height: 20, marginTop: 1, accentColor: '#1B4FD8', flexShrink: 0 }}
          />
          <span style={{ fontSize: 15, color: '#334155', lineHeight: 1.6 }}>
            외부 서비스에 입력값을 전송해 위험 정보를 조회하고, 필요한 경우 공식기관 사례를 검색하는 데 동의합니다.
          </span>
        </label>

        <p style={{ margin: '12px 2px 0', fontSize: 13, color: '#94A3B8', lineHeight: 1.6 }}>
          우리 서비스는 원본 자료와 조회 결과를 저장하지 않습니다. 외부 서비스의 처리·로그 정책은 각 서비스 약관을 따릅니다.
        </p>

        <button
          type="button"
          onClick={() => onContinue(true)}
          disabled={!consented}
          style={{
            width: '100%',
            height: 60,
            marginTop: 32,
            border: 'none',
            borderRadius: 12,
            backgroundColor: consented ? '#1B4FD8' : '#CBD5E1',
            color: '#FFFFFF',
            fontSize: 18,
            fontWeight: 700,
            cursor: consented ? 'pointer' : 'not-allowed',
            fontFamily: "'Noto Sans KR', sans-serif",
          }}
        >
          동의하고 위험도 확인하기 →
        </button>
        <button
          type="button"
          onClick={() => onContinue(false)}
          style={{
            display: 'block',
            margin: '18px auto 0',
            padding: '4px 0',
            border: 'none',
            background: 'none',
            color: '#64748B',
            fontSize: 15,
            textDecoration: 'underline',
            textDecorationColor: '#CBD5E1',
            cursor: 'pointer',
            fontFamily: "'Noto Sans KR', sans-serif",
          }}
        >
          외부 조회 없이 기본 분석하기
        </button>
      </div>
    </PageShell>
  )
}


// ─── Analyzing Screen ─────────────────────────────────────────────────────────
function AnalyzingScreen() {
  return (
    <PageShell>
      <div style={{
        maxWidth: 520,
        margin: '0 auto',
        paddingTop: 120,
        paddingBottom: 80,
        textAlign: 'center',
      }}>
        {/* Spinner */}
        <div style={{ marginBottom: 48 }}>
          <svg width="56" height="56" viewBox="0 0 56 56" fill="none" style={{ animation: 'spin 1.2s linear infinite' }}>
            <circle cx="28" cy="28" r="22" stroke="#E2E8F0" strokeWidth="4"/>
            <path d="M28 6a22 22 0 0 1 22 22" stroke="#1B4FD8" strokeWidth="4" strokeLinecap="round"/>
          </svg>
          <style>{`@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }`}</style>
        </div>

        <h2 style={{
          fontSize: 28,
          fontWeight: 800,
          color: '#0F1923',
          marginBottom: 12,
          letterSpacing: '-0.5px',
        }}>
          상황을 정리하고 있어요
        </h2>
        <p style={{ fontSize: 17, color: '#64748B', marginBottom: 56, lineHeight: 1.7 }}>
          잠시만 기다려 주세요.
        </p>


        <style>{`@keyframes pulse { 0%,100% { opacity:1; } 50% { opacity:0.4; } }`}</style>
      </div>
    </PageShell>
  )
}

// ─── External Lookup Results ─────────────────────────────────────────────────
function ExternalLookupResults({
  lookup,
  requested,
  analysisFailed,
  order,
}: {
  lookup?: AnalysisResult['external_lookup']
  requested: boolean
  analysisFailed: boolean
  order?: number
}) {
  const viewState = getExternalLookupViewState({ requested, analysisFailed, lookup })
  if (viewState === 'hidden') return null
  const viewMessage = getExternalLookupViewMessage(viewState)
  const urls = lookup?.urls ?? []
  const phones = lookup?.phones ?? []

  const statusColors = (status: string, verificationMethod?: string | null) => {
    if (status === 'official_match') {
      if (verificationMethod === 'naver_official_domain') {
        return { backgroundColor: '#FFFBEB', borderColor: '#FDE68A', color: '#78350F' }
      }
      return { backgroundColor: '#F0FDF4', borderColor: '#BBF7D0', color: '#166534' }
    }
    if (status === 'detected') {
      return { backgroundColor: '#FEF2F2', borderColor: '#FECACA', color: '#991B1B' }
    }
    if (status === 'mentions_found') {
      return { backgroundColor: '#FFFBEB', borderColor: '#FDE68A', color: '#78350F' }
    }
    if (status === 'unavailable') {
      return { backgroundColor: '#FFFBEB', borderColor: '#FDE68A', color: '#78350F' }
    }
    return { backgroundColor: '#F8FAFC', borderColor: '#E2E8F0', color: '#475569' }
  }

  const threatLabels: Record<string, string> = {
    SOCIAL_ENGINEERING: '피싱·사회공학',
    MALWARE: '악성코드',
    UNWANTED_SOFTWARE: '원치 않는 소프트웨어',
  }

  return (
    <section style={{ marginBottom: 48, order }}>
      <h3 style={sectionTitle}>외부 안전성 조회</h3>
      <p style={{ margin: '-6px 0 16px', fontSize: 14, color: '#64748B', lineHeight: 1.6 }}>
        외부 서비스의 최신 공개 정보와 위험 목록을 확인한 결과예요. 발견되지 않았다는 결과가 안전을 보장하지는 않아요.
      </p>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {viewMessage && (
          <div
            role="status"
            style={{
              padding: '18px 20px',
              border: `1px solid ${viewState === 'failed' ? '#FDE68A' : '#E2E8F0'}`,
              borderRadius: 12,
              backgroundColor: viewState === 'failed' ? '#FFFBEB' : '#F8FAFC',
            }}
          >
            <p style={{ margin: '0 0 6px', fontSize: 16, fontWeight: 800, color: viewState === 'failed' ? '#78350F' : '#334155' }}>
              {viewMessage.title}
            </p>
            <p style={{ margin: 0, fontSize: 14, lineHeight: 1.6, color: '#64748B' }}>
              {viewMessage.description}
            </p>
          </div>
        )}

        {urls.map((result, index) => {
          const colors = statusColors(result.status)
          return (
            <div
              key={`${result.provider}-${result.display_value}-${index}`}
              style={{
                padding: '18px 20px',
                border: `1px solid ${colors.borderColor}`,
                borderRadius: 12,
                backgroundColor: colors.backgroundColor,
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, alignItems: 'flex-start' }}>
                <div>
                  <p style={{ margin: '0 0 4px', fontSize: 13, fontWeight: 700, color: '#64748B' }}>
                    링크 · {result.provider}
                  </p>
                  <p style={{ margin: 0, fontSize: 16, fontWeight: 700, color: '#1E293B' }}>
                    {result.display_value}
                  </p>
                </div>
                <span style={{ color: colors.color, fontSize: 13, fontWeight: 800, textAlign: 'right' }}>
                  {getExternalLookupStatusLabel(result.status)}
                </span>
              </div>
              {result.threat_types.length > 0 && (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 12 }}>
                  {result.threat_types.map(threatType => (
                    <span
                      key={`${result.display_value}-${threatType}`}
                      style={{
                        padding: '4px 8px',
                        borderRadius: 6,
                        backgroundColor: '#FFFFFF',
                        color: colors.color,
                        fontSize: 12,
                        fontWeight: 700,
                      }}
                    >
                      {threatLabels[threatType] ?? threatType}
                    </span>
                  ))}
                </div>
              )}
            </div>
          )
        })}

        {phones.map((result, index) => {
          const colors = statusColors(result.status, result.verification_method)
          const isLocalOfficialNumber = result.verification_method !== 'naver_official_domain'
          return (
            <div
              key={`${result.provider}-${result.display_value}-${index}`}
              style={{
                padding: '18px 20px',
                border: `1px solid ${colors.borderColor}`,
                borderRadius: 12,
                backgroundColor: colors.backgroundColor,
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, alignItems: 'flex-start' }}>
                <div>
                  <p style={{ margin: '0 0 4px', fontSize: 13, fontWeight: 700, color: '#64748B' }}>
                    전화번호 · {result.provider}
                  </p>
                  <p style={{ margin: 0, fontSize: 16, fontWeight: 700, color: '#1E293B' }}>
                    {result.display_value}
                  </p>
                </div>
                <span style={{ color: colors.color, fontSize: 13, fontWeight: 800, textAlign: 'right' }}>
                  {getExternalLookupStatusLabel(result.status, result.verification_method)}
                </span>
              </div>
              {result.status === 'official_match' && (
                <div style={{ marginTop: 14, paddingTop: 14, borderTop: '1px solid rgba(22, 101, 52, 0.18)' }}>
                  <p style={{ margin: '0 0 5px', fontSize: 14, fontWeight: 700, color: colors.color }}>
                    {isLocalOfficialNumber
                      ? `${result.organization ?? '공식 기관'} 대표번호와 일치합니다.`
                      : `NAVER 검색 결과에서 ${result.organization ?? '공식 기관'}의 공식 도메인을 확인했어요.`}
                  </p>
                  <p style={{ margin: 0, fontSize: 13, lineHeight: 1.55, color: '#475569' }}>
                    {isLocalOfficialNumber
                      ? '번호 자체는 공식 안내와 일치하지만, 발신번호는 위조될 수 있어요. 송금·앱 설치·인증번호를 요구하면 통화를 끊고 공식 앱이나 홈페이지에서 직접 확인하세요.'
                      : '검색 결과만으로 이 번호가 공식 대표번호임을 확정할 수는 없어요. 송금·앱 설치·인증번호를 요구하면 통화를 끊고 공식 홈페이지에서 대표번호를 직접 확인하세요.'}
                  </p>
                  {result.verification_url && (
                    <a
                      href={result.verification_url}
                      target="_blank"
                      rel="noreferrer"
                      style={{ display: 'inline-block', marginTop: 10, color: '#166534', fontSize: 13, fontWeight: 700 }}
                    >
                      공식 번호 안내 확인
                    </a>
                  )}
                </div>
              )}
              {result.status === 'mentions_found' && result.items.length > 0 && (
                <div style={{ marginTop: 14, paddingTop: 14, borderTop: '1px solid rgba(148, 163, 184, 0.3)' }}>
                  <p style={{ margin: '0 0 8px', fontSize: 13, fontWeight: 700, color: '#334155' }}>
                    공개 검색에서 이 번호와 관련된 신고·주의 언급 {result.total}건을 찾았어요
                  </p>
                  <p style={{ margin: '0 0 10px', color: '#64748B', fontSize: 13, lineHeight: 1.55 }}>
                    공개 글만으로 사기 번호라고 확정할 수는 없어요. 상대방 번호로 다시 연락하지 말고 기관 공식 홈페이지에서 대표번호를 직접 확인하세요.
                  </p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    {result.items.map((item, itemIndex) => (
                      <div key={`${item.link}-${itemIndex}`}>
                        <p style={{ margin: '0 0 3px', color: '#64748B', fontSize: 12, fontWeight: 700 }}>
                          출처 · {item.source_domain || '공개 웹 검색'}
                        </p>
                        <a
                          href={item.link}
                          target="_blank"
                          rel="noreferrer"
                          style={{ color: '#1B4FD8', fontSize: 14, fontWeight: 700, lineHeight: 1.5 }}
                        >
                          {item.title || '번호 관련 공개 정보'}
                        </a>
                        <p style={{ margin: '3px 0 0', color: '#64748B', fontSize: 13, lineHeight: 1.5 }}>
                          {item.description}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )
        })}
      </div>
    </section>
  )
}

// ─── Results Screen ───────────────────────────────────────────────────────────
function ResultsScreen({
  situation,
  answers,
  answerNotes,
  channels,
  additionalInfo,
  initialEvidenceFiles,
  analysis,
  analysisError,
  externalLookupRequested,
  onRestart,
  onHome,
}: {
  situation: SituationType
  answers: Answers
  answerNotes: AnswerNotes
  channels: IntakeChannel[]
  additionalInfo: Record<string, string>
  initialEvidenceFiles: File[]
  analysis: AnalysisResult | null
  analysisError: boolean
  externalLookupRequested: boolean
  onRestart: () => void
  onHome: () => void
}) {
  const [activeTab, setActiveTab] = useState<ResultTab>('analysis')
  const [expandedActionIds, setExpandedActionIds] = useState<Set<string>>(new Set())
  const [selectedRouteIds, setSelectedRouteIds] = useState<Set<RouteId>>(new Set())
  const [registrationRouteId, setRegistrationRouteId] = useState<RouteId | null>(null)
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([])
  const resultState = getAnalysisResultState(analysisError)

  useEffect(() => {
    const routes = analysis?.routing_analysis?.routes ?? []
    const applicableRouteIds = routes.filter(route => route.applicable).map(route => route.route_id)
    setSelectedRouteIds(new Set(applicableRouteIds))
    setRegistrationRouteId(applicableRouteIds[0] ?? routes[0]?.route_id ?? null)
  }, [analysis?.routing_analysis])

  const toggleAction = (actionId: string) => {
    setExpandedActionIds(current => {
      const next = new Set(current)
      if (next.has(actionId)) next.delete(actionId)
      else next.add(actionId)
      return next
    })
  }

  const toggleRoute = (routeId: RouteId) => {
    setSelectedRouteIds(current => {
      const next = new Set(current)
      if (next.has(routeId)) next.delete(routeId)
      else next.add(routeId)
      return next
    })
  }

  const openRegistrationRoute = (routeId: RouteId) => {
    setSelectedRouteIds(current => new Set(current).add(routeId))
    setRegistrationRouteId(routeId)
    setActiveTab('registration')
  }

  const selectRegistrationRoute = (routeId: RouteId) => {
    const isCurrentSelection = registrationRouteId === routeId && selectedRouteIds.has(routeId)
    if (isCurrentSelection) {
      setSelectedRouteIds(current => {
        const next = new Set(current)
        next.delete(routeId)
        return next
      })
      setRegistrationRouteId(null)
      return
    }
    setSelectedRouteIds(current => new Set(current).add(routeId))
    setRegistrationRouteId(routeId)
  }

  if (resultState === 'error') {
    return (
      <PageShell onHome={onHome}>
        <div style={{ maxWidth: 620, margin: '0 auto', paddingTop: 72, paddingBottom: 100 }}>
          <div style={{ fontSize: 42, marginBottom: 18, textAlign: 'center' }} aria-hidden="true">⚠️</div>
          <h2 style={{ fontSize: 28, fontWeight: 800, color: '#0F1923', margin: '0 0 12px', textAlign: 'center' }}>
            분석을 완료하지 못했어요
          </h2>
          <p style={{ margin: '0 0 24px', color: '#475569', fontSize: 16, lineHeight: 1.7, textAlign: 'center' }}>
            아래 내용은 개인화된 분석 결과가 아닌 공통 안전 안내예요.
          </p>
          <ol style={{ margin: '0 0 22px', padding: '20px 22px 20px 42px', display: 'flex', flexDirection: 'column', gap: 10, backgroundColor: '#FFFBEB', border: '1px solid #FDE68A', borderRadius: 12, color: '#78350F', lineHeight: 1.65 }}>
            {ANALYSIS_FAILURE_GUIDANCE.steps.map((step, index) => (
              <li key={`failure-guidance-${index}`}>{step}</li>
            ))}
          </ol>
          <div style={{ display: 'flex', justifyContent: 'center', flexWrap: 'wrap', gap: 10, marginBottom: 28 }}>
            {ANALYSIS_FAILURE_GUIDANCE.contacts.map(contact => (
              <a key={contact.href} href={contact.href} style={{ padding: '10px 14px', borderRadius: 9, backgroundColor: '#EEF3FF', color: '#1B4FD8', fontWeight: 700, textDecoration: 'none' }}>
                {contact.label}
              </a>
            ))}
          </div>
          <button
            type="button"
            onClick={onRestart}
            style={{ display: 'block', minWidth: 180, height: 52, margin: '0 auto', padding: '0 22px', border: 'none', borderRadius: 12, backgroundColor: '#1B4FD8', color: '#FFFFFF', fontSize: 16, fontWeight: 700, cursor: 'pointer' }}
          >
            처음부터 다시 하기
          </button>
        </div>
      </PageShell>
    )
  }

  const level = analysis?.risk_level ?? deriveResult(situation, answers)

  const handleTabKeyDown = (event: KeyboardEvent<HTMLButtonElement>, currentIndex: number) => {
    const tabs: ResultTab[] = ['analysis', 'registration']
    let nextIndex = currentIndex

    if (event.key === 'ArrowRight') nextIndex = (currentIndex + 1) % tabs.length
    else if (event.key === 'ArrowLeft') nextIndex = (currentIndex - 1 + tabs.length) % tabs.length
    else if (event.key === 'Home') nextIndex = 0
    else if (event.key === 'End') nextIndex = tabs.length - 1
    else return

    event.preventDefault()
    setActiveTab(tabs[nextIndex])
    tabRefs.current[nextIndex]?.focus()
  }

  const summaryMap = {
    urgent: '즉시 확인이 필요한 상황이에요',
    caution: '주의가 필요한 신호가 있어요',
    unclear: '현재 정보만으로는 판단하기 어려워요',
  }

  const summaryColorMap = {
    urgent: { bg: '#FEF2F2', border: '#FECACA', text: '#991B1B', badge: '#EF4444' },
    caution: { bg: '#FFFBEB', border: '#FDE68A', text: '#78350F', badge: '#F59E0B' },
    unclear: { bg: '#EEF3FF', border: '#BFDBFE', text: '#1E3A8A', badge: '#1B4FD8' },
  }

  const colors = summaryColorMap[level]

  const signals = analysis?.signals.map(signal => signal.title) ?? []

  const similarCases = analysis?.similar_cases.map(item => ({
    caseId: item.case_id,
    title: item.title,
    desc: item.description,
    flow: item.flow ?? [],
    matchedFeatures: item.matched_features ?? [],
    sourceType: item.source_type,
    sourceUrl: item.source_url,
    institution: item.institution,
    publishedAt: item.published_at,
    origin: item.origin ?? 'internal_catalog',
    verificationStatus: item.verification_status,
  })) ?? []
  const similarCaseDisplayState = getSimilarCaseDisplayState(similarCases.length)

  const serverActions = analysis?.actions ?? []
  const actionGroups = groupActionsByPriority(serverActions)
  const primaryAction = actionGroups.primary

  const actionNumber = (action: AnalysisAction) => (
    serverActions.findIndex(item => item.action_id === action.action_id) + 1
  )

  const renderContact = (action: AnalysisAction, compact = false) => {
    const structuredContacts = action.contacts ?? []
    if (structuredContacts.length > 0) {
      const contacts = compact ? structuredContacts.slice(0, 1) : structuredContacts
      return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 7, marginTop: 10 }}>
          {contacts.map(contact => {
            const href = getContactHref(contact)
            const content = (
              <>
                <strong>{contact.label} · {contact.value}</strong>
                {!compact && <span style={{ color: '#64748B', fontWeight: 500 }}> — {contact.role}</span>}
              </>
            )
            return href ? (
              <a
                key={contact.contact_id}
                href={href}
                {...(href.startsWith('https://') ? { target: '_blank', rel: 'noreferrer' } : {})}
                style={{ color: '#1B4FD8', fontSize: 14, lineHeight: 1.5, textDecoration: 'none' }}
              >
                {content}
              </a>
            ) : (
              <div key={contact.contact_id} style={{ color: '#1B4FD8', fontSize: 14, lineHeight: 1.5 }}>
                {content}
              </div>
            )
          })}
        </div>
      )
    }
    return action.contact ? (
      <div style={{ marginTop: 10, color: '#1B4FD8', fontSize: 14, fontWeight: 600 }}>
        {action.contact}
      </div>
    ) : null
  }

  const renderActionDetails = (action: AnalysisAction) => {
    const steps = action.steps ?? []
    const sources = action.sources ?? []
    return (
      <>
        {renderContact(action)}
        {steps.length > 0 && (
          <div style={{ marginTop: 14, paddingTop: 14, borderTop: '1px solid #E2E8F0' }}>
            <div style={{ fontSize: 13, fontWeight: 700, color: '#334155', marginBottom: 8 }}>
              구체적으로 할 일
            </div>
            <ol style={{ margin: 0, paddingLeft: 20, display: 'flex', flexDirection: 'column', gap: 6 }}>
              {steps.map((step, stepIndex) => (
                <li key={`${action.action_id}-step-${stepIndex}`} style={{ fontSize: 14, color: '#475569', lineHeight: 1.55 }}>
                  {step}
                </li>
              ))}
            </ol>
          </div>
        )}
        <div style={{ marginTop: 14, paddingTop: 14, borderTop: '1px solid #E2E8F0' }}>
          <div style={{ fontSize: 13, fontWeight: 700, color: '#334155', marginBottom: 8 }}>
            공식 근거
          </div>
          {sources.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {sources.map(source => (
                <div key={`${action.action_id}-${source.document_id}-${source.chunk_id}`}>
                  <a href={source.source_url} target="_blank" rel="noreferrer" style={{ color: '#1B4FD8', fontSize: 13, lineHeight: 1.5, textDecoration: 'none' }}>
                    {source.institution} · {source.title}
                  </a>
                  <div style={{ marginTop: 2, color: '#64748B', fontSize: 12, lineHeight: 1.45 }}>
                    {source.description}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p style={{ margin: 0, color: '#64748B', fontSize: 13, lineHeight: 1.5 }}>
              공식 근거 링크를 불러오지 못했어요
            </p>
          )}
        </div>
      </>
    )
  }

  return (
    <PageShell onHome={onHome}>
      <div style={{ maxWidth: 720, margin: '0 auto', paddingTop: 64, paddingBottom: 100 }}>

        {situation === 'victimized' && (
          <div
            role="tablist"
            aria-label="피해 분석 결과 메뉴"
            style={{
              display: 'flex',
              gap: 4,
              marginBottom: 28,
              padding: 4,
              backgroundColor: '#E8EEF8',
              borderRadius: 12,
            }}
          >
            {([
              { id: 'analysis', label: '분석 결과' },
              { id: 'registration', label: '피해 등록·신고' },
            ] as Array<{ id: ResultTab; label: string }>).map((tab, index) => {
              const selected = activeTab === tab.id
              return (
                <button
                  key={tab.id}
                  ref={element => { tabRefs.current[index] = element }}
                  id={`result-tab-${tab.id}`}
                  type="button"
                  role="tab"
                  aria-selected={selected}
                  aria-controls={`result-panel-${tab.id}`}
                  tabIndex={selected ? 0 : -1}
                  onClick={() => setActiveTab(tab.id)}
                  onKeyDown={event => handleTabKeyDown(event, index)}
                  style={{
                    flex: 1,
                    minWidth: 0,
                    minHeight: 48,
                    padding: '10px 12px',
                    color: selected ? '#12348F' : '#64748B',
                    backgroundColor: selected ? '#FFFFFF' : 'transparent',
                    border: selected ? '1px solid #D6E1F4' : '1px solid transparent',
                    borderRadius: 9,
                    boxShadow: selected ? '0 2px 8px rgba(15, 25, 35, 0.08)' : 'none',
                    fontFamily: "'Noto Sans KR', sans-serif",
                    fontSize: 16,
                    fontWeight: selected ? 800 : 600,
                    cursor: 'pointer',
                  }}
                >
                  {tab.label}
                </button>
              )
            })}
          </div>
        )}

        <div
          id="result-panel-analysis"
          role={situation === 'victimized' ? 'tabpanel' : undefined}
          aria-labelledby={situation === 'victimized' ? 'result-tab-analysis' : undefined}
          hidden={situation === 'victimized' && activeTab !== 'analysis'}
        >
        <div style={{ display: 'flex', flexDirection: 'column' }}>

        {/* Summary banner */}
        <div style={{
          order: RESULT_SECTION_ORDER.summary,
          backgroundColor: colors.bg,
          border: `1.5px solid ${colors.border}`,
          borderRadius: 16,
          padding: '32px 36px',
          marginBottom: 48,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          textAlign: 'center',
          gap: 12,
        }}>
          <div style={{
            width: 48,
            height: 48,
            borderRadius: '50%',
            backgroundColor: colors.badge,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            flexShrink: 0,
          }}>
            {level === 'urgent' ? (
              <span aria-hidden="true" style={{ color: '#FFFFFF', fontSize: 30, fontWeight: 800, lineHeight: 1 }}>!</span>
            ) : level === 'caution' ? (
              <svg width="22" height="22" viewBox="0 0 22 22" fill="none">
                <path d="M11 9v4M11 15h.01M2.95 18.5h16.1L11 3.5 2.95 18.5z"
                  stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
            ) : (
              <svg width="22" height="22" viewBox="0 0 22 22" fill="none">
                <circle cx="11" cy="11" r="9" stroke="white" strokeWidth="2"/>
                <path d="M11 10v5M11 7h.01" stroke="white" strokeWidth="2" strokeLinecap="round"/>
              </svg>
            )}
          </div>
          <div style={{ textAlign: 'center' }}>
            <h2 style={{
              margin: 0,
              fontSize: 28,
              fontWeight: 800,
              color: colors.text,
              letterSpacing: '-0.5px',
              lineHeight: 1.3,
            }}>
              {analysis?.summary ?? summaryMap[level]}
            </h2>
          </div>
        </div>

        {analysis?.situation_summary && (
          <section style={{ order: RESULT_SECTION_ORDER.response, marginBottom: 32, padding: '22px 24px', backgroundColor: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: 14 }}>
            <h3 style={{ margin: '0 0 9px', fontSize: 16, fontWeight: 800, color: '#334155' }}>현재 상황 요약</h3>
            <p style={{ margin: 0, fontSize: 16, color: '#475569', lineHeight: 1.75, whiteSpace: 'pre-line' }}>
              {analysis.situation_summary}
            </p>
          </section>
        )}

        {/* Section 1: Signals */}
        {signals.length > 0 && (
          <details style={{ order: RESULT_SECTION_ORDER.signals, marginBottom: 24, padding: '16px 18px', backgroundColor: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: 12 }}>
            <summary style={{ cursor: 'pointer', fontSize: 16, fontWeight: 700, color: '#334155' }}>이렇게 판단한 이유 보기</summary>
            <div style={{ marginTop: 16 }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {signals.map(sig => (
                <div key={sig} style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 12,
                  padding: '14px 18px',
                  backgroundColor: '#FFFFFF',
                  border: '1px solid #E2E8F0',
                  borderRadius: 10,
                }}>
                  <div style={{
                    width: 8,
                    height: 8,
                    borderRadius: '50%',
                    backgroundColor: level === 'urgent' ? '#EF4444' : '#F59E0B',
                    flexShrink: 0,
                  }} />
                  <span style={{ fontSize: 17, color: '#1E293B' }}>{sig}</span>
                </div>
              ))}
            </div>
            </div>
          </details>
        )}

        {(analysis?.display_ocr_text || analysis?.ocr_text) && (
          <details style={{ order: RESULT_SECTION_ORDER.ocr, marginBottom: 48, padding: '16px 18px', backgroundColor: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: 12 }}>
            <summary style={{ cursor: 'pointer', fontSize: 16, fontWeight: 700, color: '#334155' }}>첨부자료에서 읽은 내용 보기</summary>
            <div style={{
              marginTop: 16,
              padding: '18px 20px',
              backgroundColor: '#F8FAFC',
              border: '1px solid #E2E8F0',
              borderRadius: 12,
              whiteSpace: 'pre-wrap',
              fontSize: 15,
              color: '#475569',
              lineHeight: 1.7,
            }}>
              {analysis.display_ocr_text || analysis.ocr_text}
              <p style={{ margin: '12px 0 0', fontSize: 13, color: '#94A3B8' }}>
                첨부자료에서 읽은 전체 값이에요. 화면 공유 전 민감정보 노출에 유의하세요. OCR 결과는 참고용이며 원본 자료를 대신하지 않아요.
              </p>
            </div>
          </details>
        )}

        <ExternalLookupResults
          lookup={analysis?.external_lookup}
          requested={externalLookupRequested}
          analysisFailed={analysisError}
          order={RESULT_SECTION_ORDER.externalLookup}
        />

        {/* Section 2: Similar scam patterns and cases */}
        <section style={{ order: RESULT_SECTION_ORDER.similarCases, marginBottom: 48 }}>
          <h3 style={sectionTitle}>비슷한 사기 수법과 사례</h3>
          <p style={{ margin: '-6px 0 16px', fontSize: 14, color: '#64748B', lineHeight: 1.6 }}>
            입력하신 내용과 공식 자료에서 공통으로 발견된 특징을 비교해 보여드려요.
          </p>
          {similarCaseDisplayState === 'empty' ? (
            <div style={{ padding: '20px 22px', backgroundColor: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: 12, color: '#475569', lineHeight: 1.65 }}>
              <strong style={{ display: 'block', color: '#334155', marginBottom: 6 }}>유사한 피해 사례를 찾지 못했어요</strong>
              입력한 정보와 충분히 가까운 공식 사례가 없어요. 그래도 피해가 의심되면 아래 대응 방안을 확인해주세요.
            </div>
          ) : (
            <div style={{
              display: 'flex',
              flexDirection: 'row',
              flexWrap: 'nowrap',
              gap: 16,
              overflowX: 'auto',
              paddingBottom: 8,
            }}>
              {similarCases.map((c, index) => (
              <div key={`${c.caseId ?? c.sourceUrl ?? c.title}-${index}`} style={{
                flex: '0 0 300px',
                minHeight: 300,
                padding: '20px 22px',
                backgroundColor: '#FFFFFF',
                border: '1px solid #E2E8F0',
                borderRadius: 12,
              }}>
                {c.origin === 'external_official_search' && (
                  <p style={{ margin: '0 0 10px', fontSize: 12, color: '#64748B', lineHeight: 1.45 }}>
                    내부 사례에서 충분히 유사한 결과를 찾지 못해 공식기관 웹사이트에서 추가로 찾은 참고 사례예요.
                  </p>
                )}
                <div style={{
                  display: 'inline-block',
                  fontSize: 13,
                  fontWeight: 700,
                  color: '#1B4FD8',
                  backgroundColor: '#EEF3FF',
                  borderRadius: 100,
                  padding: '3px 10px',
                  marginBottom: 10,
                }}>
                  {c.title}
                </div>
                {(c.sourceType || c.institution || c.publishedAt) && (
                  <p style={{ margin: '-2px 0 10px', fontSize: 12, color: '#94A3B8', lineHeight: 1.4 }}>
                    {[c.sourceType, c.institution, c.publishedAt].filter(Boolean).join(' · ')}
                  </p>
                )}
                <p style={{ margin: 0, fontSize: 16, color: '#334155', lineHeight: 1.65 }}>{c.desc}</p>
                {c.matchedFeatures.length > 0 && (
                  <div style={{ marginTop: 16 }}>
                    <p style={{ margin: '0 0 8px', fontSize: 12, fontWeight: 700, color: '#64748B' }}>
                      유사한 이유
                    </p>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                      {c.matchedFeatures.map(feature => (
                        <span key={`${c.caseId ?? c.title}-${feature}`} style={{
                          padding: '4px 8px',
                          borderRadius: 6,
                          backgroundColor: '#F1F5F9',
                          color: '#475569',
                          fontSize: 12,
                          fontWeight: 600,
                        }}>
                          {feature}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
                {c.flow.length > 0 && (
                  <div style={{ marginTop: 16 }}>
                    <p style={{ margin: '0 0 8px', fontSize: 12, fontWeight: 700, color: '#64748B' }}>
                      사건 흐름
                    </p>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                      {c.flow.map((step, stepIndex) => (
                        <div key={`${c.caseId ?? c.title}-step-${stepIndex}`} style={{
                          display: 'flex',
                          alignItems: 'flex-start',
                          gap: 8,
                          fontSize: 13,
                          color: '#475569',
                          lineHeight: 1.4,
                        }}>
                          <span style={{
                            width: 18,
                            height: 18,
                            borderRadius: '50%',
                            flexShrink: 0,
                            display: 'inline-flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                            backgroundColor: '#EEF3FF',
                            color: '#1B4FD8',
                            fontSize: 11,
                            fontWeight: 800,
                          }}>
                            {stepIndex + 1}
                          </span>
                          <span>{step}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
                {c.sourceUrl && (
                  <a
                    href={c.sourceUrl}
                    target="_blank"
                    rel="noreferrer"
                    style={{
                      display: 'inline-block',
                      marginTop: 12,
                      fontSize: 13,
                      color: '#1B4FD8',
                      textDecoration: 'underline',
                    }}
                  >
                    {c.institution ? `${c.institution} 출처 보기` : '공식 출처 보기'}
                  </a>
                )}
              </div>
              ))}
            </div>
          )}
        </section>

        {/* Response details for primary and follow-up actions */}
        <section style={{ order: RESULT_SECTION_ORDER.response, marginBottom: 48 }}>
          <h3 style={sectionTitle}>대응 방안</h3>
          <p style={{ margin: '-6px 0 16px', fontSize: 14, color: '#64748B', lineHeight: 1.6 }}>
            아래 순서대로 추가 피해를 막고 필요한 기관에 확인하세요.
          </p>
          {primaryAction && (
            <div key={primaryAction.action_id} style={{ display: 'flex', gap: 16, padding: '22px 24px', marginBottom: 20, backgroundColor: '#FFFFFF', border: `1.5px solid ${level === 'urgent' && primaryAction.priority === 'now' ? '#FCA5A5' : '#BFDBFE'}`, borderRadius: 14, alignItems: 'flex-start' }}>
              <div style={{ width: 36, height: 36, borderRadius: '50%', backgroundColor: level === 'urgent' && primaryAction.priority === 'now' ? '#EF4444' : '#1B4FD8', color: '#FFFFFF', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 15, fontWeight: 800, flexShrink: 0 }}>
                1
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ marginBottom: 6, color: level === 'urgent' ? '#991B1B' : '#1B4FD8', fontSize: 13, fontWeight: 800 }}>
                  가장 먼저
                </div>
                <div style={{ fontSize: 18, fontWeight: 800, color: '#0F1923', marginBottom: 6 }}>
                  {primaryAction.title}
                </div>
                <div style={{ fontSize: 15, color: '#475569', lineHeight: 1.65 }}>
                  {primaryAction.description}
                </div>
                {renderActionDetails(primaryAction)}
              </div>
            </div>
          )}

          {actionGroups.followUp.length > 0 && (
            <div style={{ marginTop: 20 }}>
              <h4 style={{ margin: '0 0 10px', color: '#334155', fontSize: 16, fontWeight: 800 }}>바로 이어서</h4>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {actionGroups.followUp.map(action => (
                  <div key={action.action_id} style={{ padding: '18px 20px', backgroundColor: '#FFFFFF', border: '1px solid #E2E8F0', borderRadius: 12 }}>
                    <div style={{ display: 'flex', gap: 14, alignItems: 'flex-start' }}>
                      <div style={{ width: 30, height: 30, borderRadius: '50%', backgroundColor: '#EEF3FF', color: '#1B4FD8', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 13, fontWeight: 800, flexShrink: 0 }}>
                        {actionNumber(action)}
                      </div>
                      <div style={{ flex: 1 }}>
                        <div style={{ fontSize: 16, fontWeight: 750, color: '#0F1923', marginBottom: 4 }}>{action.title}</div>
                        <div style={{ fontSize: 14, color: '#64748B', lineHeight: 1.55 }}>{action.description}</div>
                        {renderContact(action, true)}
                        <button
                          type="button"
                          aria-expanded={expandedActionIds.has(action.action_id)}
                          aria-controls={`action-details-${action.action_id}`}
                          onClick={() => toggleAction(action.action_id)}
                          style={{ marginTop: 12, padding: 0, border: 'none', backgroundColor: 'transparent', color: '#1B4FD8', fontSize: 14, fontWeight: 700, cursor: 'pointer' }}
                        >
                          {expandedActionIds.has(action.action_id) ? '접기' : '구체적으로 보기'}
                        </button>
                        <div id={`action-details-${action.action_id}`} hidden={!expandedActionIds.has(action.action_id)}>
                          {renderActionDetails(action)}
                        </div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {actionGroups.check.length > 0 && (
            <div style={{ marginTop: 24 }}>
              <h4 style={{ margin: '0 0 10px', color: '#334155', fontSize: 16, fontWeight: 800 }}>확인·준비</h4>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {actionGroups.check.map(action => (
                  <div key={action.action_id} style={{ padding: '18px 20px', backgroundColor: '#F8FAFC', border: '1px solid #E2E8F0', borderRadius: 12 }}>
                    <div style={{ display: 'flex', gap: 14, alignItems: 'flex-start' }}>
                      <div style={{ width: 30, height: 30, borderRadius: '50%', backgroundColor: '#E2E8F0', color: '#475569', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 13, fontWeight: 800, flexShrink: 0 }}>
                        {actionNumber(action)}
                      </div>
                      <div style={{ flex: 1 }}>
                        <div style={{ fontSize: 16, fontWeight: 750, color: '#0F1923', marginBottom: 4 }}>{action.title}</div>
                        <div style={{ fontSize: 14, color: '#64748B', lineHeight: 1.55 }}>{action.description}</div>
                        {renderContact(action, true)}
                        <button
                          type="button"
                          aria-expanded={expandedActionIds.has(action.action_id)}
                          aria-controls={`action-details-${action.action_id}`}
                          onClick={() => toggleAction(action.action_id)}
                          style={{ marginTop: 12, padding: 0, border: 'none', backgroundColor: 'transparent', color: '#1B4FD8', fontSize: 14, fontWeight: 700, cursor: 'pointer' }}
                        >
                          {expandedActionIds.has(action.action_id) ? '접기' : '구체적으로 보기'}
                        </button>
                        <div id={`action-details-${action.action_id}`} hidden={!expandedActionIds.has(action.action_id)}>
                          {renderActionDetails(action)}
                        </div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>

        {analysis?.routing_analysis && (
          <div style={{ order: RESULT_SECTION_ORDER.routing }}>
            <RoutingPanel
              routing={analysis.routing_analysis}
              drafts={analysis.route_drafts ?? []}
              selectedRouteIds={selectedRouteIds}
              onToggleRoute={toggleRoute}
              onOpenRegistration={openRegistrationRoute}
            />
          </div>
        )}

        {/* Disclaimer */}
        <div style={{
          order: RESULT_SECTION_ORDER.disclaimer,
          padding: '16px 20px',
          backgroundColor: '#F8FAFC',
          borderRadius: 10,
          borderLeft: '3px solid #CBD5E1',
          marginBottom: 40,
        }}>
          <p style={{ margin: 0, fontSize: 14, color: '#64748B', lineHeight: 1.7 }}>
            {analysis?.disclaimer ?? '※ 이 결과는 참고용 안내이며, 최종 판단은 반드시 금융감독원·경찰 등 공식 기관에 확인하세요. 본 서비스는 법적 효력이 없습니다.'}
          </p>
        </div>

        <div style={{ order: RESULT_SECTION_ORDER.home }}>
          <button
            onClick={onHome}
            style={{
              width: '100%',
              height: 56,
              backgroundColor: '#1B4FD8',
              color: '#FFFFFF',
              border: 'none',
              borderRadius: 12,
              fontSize: 16,
              fontWeight: 700,
              cursor: 'pointer',
              fontFamily: "'Noto Sans KR', sans-serif",
              transition: 'background-color 0.15s',
            }}
            onMouseEnter={e => (e.currentTarget as HTMLButtonElement).style.backgroundColor = '#1640B8'}
            onMouseLeave={e => (e.currentTarget as HTMLButtonElement).style.backgroundColor = '#1B4FD8'}
          >
            홈으로 돌아가기
          </button>
        </div>
        </div>
        </div>

        {situation === 'victimized' && (
          <div
            id="result-panel-registration"
            role="tabpanel"
            aria-labelledby="result-tab-registration"
            hidden={activeTab !== 'registration'}
          >
            {analysis?.routing_analysis ? (
              <RouteRegistrationPanel
                analysis={analysis}
                routing={analysis.routing_analysis}
                drafts={analysis.route_drafts ?? []}
                selectedRouteIds={selectedRouteIds}
                activeRouteId={registrationRouteId}
                onSelectRoute={selectRegistrationRoute}
                initialEvidenceFiles={initialEvidenceFiles}
                ecrmContent={(
                  <RegistrationPanel
                    active={activeTab === 'registration' && registrationRouteId === 'ECRM'}
                    situation={situation}
                    channels={channels}
                    answers={answers}
                    answerNotes={answerNotes}
                    additionalInfo={additionalInfo}
                    analysis={analysis}
                  />
                )}
              />
            ) : (
              <RegistrationPanel
                active={activeTab === 'registration'}
                situation={situation}
                channels={channels}
                answers={answers}
                answerNotes={answerNotes}
                additionalInfo={additionalInfo}
                analysis={analysis}
              />
            )}
          </div>
        )}
      </div>
    </PageShell>
  )
}

const sectionTitle: CSSProperties = {
  fontSize: 20,
  fontWeight: 800,
  color: '#0F1923',
  marginBottom: 16,
  letterSpacing: '-0.3px',
}

const RESULT_SECTION_ORDER = {
  summary: 1,
  response: 2,
  routing: 2.5,
  externalLookup: 3,
  similarCases: 4,
  signals: 5,
  ocr: 6,
  disclaimer: 7,
  home: 8,
} as const

// ─── Root ─────────────────────────────────────────────────────────────────────
export default function App() {
  const [screen, setScreen] = useState<Screen>('home')
  const [situation, setSituation] = useState<SituationType>('suspicious')
  const [questionIndex, setQuestionIndex] = useState(0)
  const [answers, setAnswers] = useState<Answers>({})
  const [answerNotes, setAnswerNotes] = useState<AnswerNotes>({})
  const [adaptiveQuestion, setAdaptiveQuestion] = useState<Question | null>(null)
  const [adaptiveQuestionMode, setAdaptiveQuestionMode] = useState(false)
  const [adaptiveQuestionLoading, setAdaptiveQuestionLoading] = useState(false)
  const [adaptiveRemainingCount, setAdaptiveRemainingCount] = useState(0)
  const [askedQuestionIds, setAskedQuestionIds] = useState<string[]>([])
  const [questionHistory, setQuestionHistory] = useState<Question[]>([])
  const [intakeData, setIntakeData] = useState<IntakeData>({
    channels: [],
    additionalInfo: {},
    hasAttachment: false,
    attachmentCount: 0,
    files: [],
    externalLookupConsent: false,
    ocrText: '',
  })
  const [pendingAnalysisAnswers, setPendingAnalysisAnswers] = useState<Answers | null>(null)
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null)
  const [analysisPending, setAnalysisPending] = useState(false)
  const [analysisError, setAnalysisError] = useState(false)

  useEffect(() => {
    scrollToPageTop()
  }, [screen])

  const questions = getQuestions(situation, intakeData, answers)

  const resetQuestionState = () => {
    setQuestionIndex(0)
    setAdaptiveQuestion(null)
    setAdaptiveQuestionMode(false)
    setAdaptiveQuestionLoading(false)
    setAdaptiveRemainingCount(0)
    setAskedQuestionIds([])
    setQuestionHistory([])
  }

  const goHome = () => {
    setScreen('home')
    setSituation('suspicious')
    resetQuestionState()
    setAnswers({})
    setIntakeData({ channels: [], additionalInfo: {}, hasAttachment: false, attachmentCount: 0, files: [], externalLookupConsent: false, ocrText: '' })
    setPendingAnalysisAnswers(null)
    setAnalysis(null)
    setAnalysisPending(false)
    setAnalysisError(false)
  }

  const handleSituationSelect = (type: SituationType) => {
    setSituation(type)
    setIntakeData(createInitialIntake<IntakeChannel>(type))
    setScreen('upload')
  }

  const handleUploadContinue = (data: IntakeData) => {
    const intakeWithoutOcr = { ...data, ocrText: '' }
    setIntakeData(intakeWithoutOcr)
    resetQuestionState()
    setAnswers({})
    setAnswerNotes({})
    setAnalysis(null)
    setAnalysisPending(false)
    setAnalysisError(false)
    setPendingAnalysisAnswers(null)
    setScreen('questions')
    setAdaptiveQuestionLoading(true)
    void prepareIntakeForQuestions(intakeWithoutOcr).then(preparedIntake => {
      setIntakeData(preparedIntake)
      return loadAdaptiveQuestion({}, [], preparedIntake, [])
    })
  }

  const completeQuestionFlow = (analysisAnswers: Answers, intake: IntakeData = intakeData) => {
    const lookupTargets = getExternalLookupTargets(intake)
    if (lookupTargets.required) {
      setPendingAnalysisAnswers(analysisAnswers)
      setScreen('external-consent')
    } else {
      startAnalysis(analysisAnswers, false, intake)
    }
  }

  const startAnalysis = (
    analysisAnswers: Answers,
    externalLookupConsent: boolean,
    sourceIntake: IntakeData = intakeData,
  ) => {
    const startedAt = Date.now()
    const analysisIntake = { ...sourceIntake, externalLookupConsent }
    setIntakeData(analysisIntake)
    setScreen('analyzing')
    setAnalysis(null)
    setAnalysisPending(true)
    setAnalysisError(false)
    void requestAnalysis(situation, analysisAnswers, analysisIntake, answerNotes).then(result => {
      const delay = getRemainingAnalysisDelay(startedAt, Date.now())
      window.setTimeout(() => {
        setAnalysis(result)
        setAnalysisError(result === null)
        setAnalysisPending(false)
      }, delay)
    })
  }

  const loadAdaptiveQuestion = async (
    nextAnswers: Answers,
    nextAskedQuestionIds: string[],
    sourceIntake: IntakeData,
    previousQuestions: Question[],
  ) => {
    setAdaptiveQuestionLoading(true)
    setAdaptiveQuestion(null)
    const result = await requestNextQuestion(
      situation,
      nextAnswers,
      sourceIntake,
      nextAskedQuestionIds,
      answerNotes,
    )

    if (!result) {
      // Keep the existing deterministic flow as a local fallback when the
      // adaptive endpoint is unavailable.
      setAdaptiveQuestionMode(false)
      setAdaptiveQuestionLoading(false)
      const fallbackQuestions = getQuestions(situation, sourceIntake, nextAnswers)
      const nextFallbackIndex = fallbackQuestions.findIndex(question => !Object.prototype.hasOwnProperty.call(nextAnswers, question.id))
      if (nextFallbackIndex >= 0) {
        setQuestionIndex(nextFallbackIndex)
        setScreen('questions')
      } else {
        completeQuestionFlow(nextAnswers, sourceIntake)
      }
      return
    }

    setAdaptiveQuestionMode(true)
    setAskedQuestionIds(nextAskedQuestionIds)
    setAdaptiveRemainingCount(result.remaining_question_count)
    if (result.next_question) {
      const nextQuestion = toUiQuestion(result.next_question)
      const nextHistory = [...previousQuestions, nextQuestion]
      setAdaptiveQuestion(nextQuestion)
      setQuestionHistory(nextHistory)
      setQuestionIndex(nextHistory.length - 1)
      setAdaptiveQuestionLoading(false)
      setScreen('questions')
      return
    }

    setAdaptiveQuestion(null)
    setQuestionHistory(previousQuestions)
    setAdaptiveQuestionLoading(false)
    completeQuestionFlow(nextAnswers, sourceIntake)
  }

  const handleAnswer = (answer: AnswerValue) => {
    const q = adaptiveQuestionMode && adaptiveQuestion
      ? adaptiveQuestion
      : questions[questionIndex]
    if (!q) return
    const newAnswers = { ...answers, [q.id]: answer }
    setAnswers(newAnswers)

    if (adaptiveQuestionMode) {
      const nextAskedQuestionIds = [...askedQuestionIds, q.id]
      void loadAdaptiveQuestion(
        newAnswers,
        nextAskedQuestionIds,
        intakeData,
        questionHistory,
      )
      return
    }

    const nextQuestions = getQuestions(situation, intakeData, newAnswers)
    if (questionIndex < nextQuestions.length - 1) {
      setQuestionIndex(questionIndex + 1)
    } else {
      const lookupTargets = getExternalLookupTargets(intakeData)
      if (lookupTargets.required) {
        setPendingAnalysisAnswers(newAnswers)
        setScreen('external-consent')
      } else {
        startAnalysis(newAnswers, false, intakeData)
      }
    }
  }

  const handleBack = () => {
    if (screen === 'upload') {
      setScreen('home')
    } else if (screen === 'external-consent') {
      if (adaptiveQuestionMode && questionHistory.length > 0) {
        const lastQuestionIndex = questionHistory.length - 1
        setAdaptiveQuestion(questionHistory[lastQuestionIndex])
        setQuestionIndex(lastQuestionIndex)
      }
      setScreen('questions')
    } else if (screen === 'questions') {
      if (adaptiveQuestionMode) {
        if (questionIndex === 0) {
          setScreen('upload')
          return
        }
        const previousIndex = questionIndex - 1
        const previousQuestion = questionHistory[previousIndex]
        if (!previousQuestion) return
        const questionsToRemove = new Set(questionHistory.slice(previousIndex).map(question => question.id))
        setAnswers(current => Object.fromEntries(
          Object.entries(current).filter(([key]) => !questionsToRemove.has(key)),
        ))
        setAskedQuestionIds(current => current.slice(0, previousIndex))
        setQuestionHistory(current => current.slice(0, previousIndex + 1))
        setAdaptiveQuestion(previousQuestion)
        setQuestionIndex(previousIndex)
        setAdaptiveRemainingCount(Math.max(1, adaptiveRemainingCount))
        return
      }
      if (questionIndex === 0) {
        setScreen('upload')
      } else {
        setQuestionIndex(questionIndex - 1)
      }
    }
  }

  useEffect(() => {
    if (screen !== 'analyzing' || analysisPending) return
    const id = setTimeout(() => setScreen('results'), 300)
    return () => clearTimeout(id)
  }, [analysisPending, screen])

  if (screen === 'home') return <HomeScreen onSelect={handleSituationSelect} />
  if (screen === 'upload') return (
    <UploadScreen
      situation={situation}
      initialData={intakeData}
      onContinue={handleUploadContinue}
      onBack={handleBack}
      onHome={goHome}
    />
  )
  if (screen === 'questions') {
    if (adaptiveQuestionLoading && !adaptiveQuestion) {
      return (
        <PageShell showBack onBack={handleBack} onHome={goHome}>
          <div style={{ maxWidth: 560, margin: '0 auto', paddingTop: 120, paddingBottom: 120, textAlign: 'center' }}>
            <div style={{ fontSize: 40, marginBottom: 20 }}>🧭</div>
            <h2 style={{ fontSize: 28, fontWeight: 800, color: '#0F1923', marginBottom: 12 }}>
              상황에 맞는 질문을 준비하고 있어요
            </h2>
            <p style={{ fontSize: 16, color: '#64748B', lineHeight: 1.7, margin: 0 }}>
              이미 확인된 내용은 건너뛰고, 꼭 필요한 것만 골라서 물어볼게요.
            </p>
          </div>
        </PageShell>
      )
    }

    const currentQuestion = adaptiveQuestionMode && adaptiveQuestion
      ? adaptiveQuestion
      : questions[questionIndex]
    if (!currentQuestion) return null

    return (
      <QuestionScreen
        question={currentQuestion}
        index={questionIndex}
        total={adaptiveQuestionMode ? Math.max(questionIndex + adaptiveRemainingCount, questionIndex + 1) : questions.length}
        answers={answers}
        onAnswer={handleAnswer}
        answerNotes={answerNotes}
        onAnswerNote={note => setAnswerNotes(current => ({ ...current, [currentQuestion.id]: note }))}
        onBack={handleBack}
        onHome={goHome}
      />
    )
  }
  if (screen === 'external-consent') {
    const lookupTargets = getExternalLookupTargets(intakeData)
    return (
      <ExternalLookupConsentScreen
        targets={lookupTargets}
        onContinue={consent => {
          const analysisAnswers = pendingAnalysisAnswers ?? answers
          setPendingAnalysisAnswers(null)
          startAnalysis(analysisAnswers, consent)
        }}
        onBack={handleBack}
        onHome={goHome}
      />
    )
  }
      if (screen === 'analyzing') return <AnalyzingScreen />
  if (screen === 'results') return (
    <ResultsScreen
      situation={situation}
      answers={answers}
      answerNotes={answerNotes}
      channels={intakeData.channels}
      additionalInfo={intakeData.additionalInfo}
      initialEvidenceFiles={intakeData.files}
      analysis={analysis}
      analysisError={analysisError}
      externalLookupRequested={
        intakeData.externalLookupConsent
        && (Boolean(intakeData.additionalInfo.url?.trim()) || Boolean(intakeData.additionalInfo.phone?.trim()) || intakeData.hasAttachment)
      }
      onRestart={goHome}
      onHome={goHome}
    />
  )
  return null
}
