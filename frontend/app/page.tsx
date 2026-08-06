'use client'

import { useState, useEffect, useRef } from 'react'
import type { CSSProperties, ReactNode } from 'react'
import { requestAnalysis, type AnalysisResult } from '../lib/api'

type Screen = 'home' | 'upload' | 'questions' | 'analyzing' | 'results'
type SituationType = 'suspicious' | 'victimized'

interface Question {
  id: string
  text: string
  options: string[]
}

const QUESTIONS_SUSPICIOUS: Question[] = [
  {
    id: 'link',
    text: '링크를 클릭하거나 앱을 설치했나요?',
    options: ['네, 했어요', '아니요, 안 했어요', '잘 모르겠어요'],
  },
  {
    id: 'personal_info',
    text: '상대방이 개인정보나 금융 정보를 요구했나요?',
    options: ['네, 요구했어요', '아니요, 요구하지 않았어요', '잘 모르겠어요'],
  },
  {
    id: 'impersonation',
    text: '상대방이 은행, 경찰, 검찰 같은 기관을 사칭했나요?',
    options: ['네, 그런 것 같아요', '아니요, 그렇지 않아요', '잘 모르겠어요'],
  },
  {
    id: 'contact',
    text: '지금도 상대방과 연락 중인가요?',
    options: ['네, 연락 중이에요', '아니요, 연락이 끊겼어요'],
  },
]

const QUESTIONS_VICTIMIZED: Question[] = [
  {
    id: 'transfer',
    text: '돈을 보냈나요?',
    options: ['네, 보냈어요', '아니요, 안 보냈어요'],
  },
  {
    id: 'personal_info',
    text: '개인정보나 금융 비밀번호를 입력했나요?',
    options: ['네, 입력했어요', '아니요, 안 했어요'],
  },
  {
    id: 'app_install',
    text: '상대방이 특정 앱 설치를 요구했나요?',
    options: ['네, 설치했어요', '아니요, 안 했어요'],
  },
  {
    id: 'contact',
    text: '지금도 상대방과 연락 중인가요?',
    options: ['네, 아직 연락 중이에요', '아니요, 연락이 끊겼어요'],
  },
]

const ANALYSIS_STEPS = [
  '입력 자료 정리 중',
  '의심 신호 확인 중',
  '유사 사례 비교 중',
  '대응 방법 정리 중',
]

function deriveResult(situation: SituationType, answers: Record<string, string>) {
  if (situation === 'victimized') {
    const transferred = answers['transfer'] === '네, 보냈어요'
    const infoLeaked = answers['personal_info'] === '네, 입력했어요'
    if (transferred || infoLeaked) {
      return 'urgent'
    }
    return 'caution'
  } else {
    const linkClicked = answers['link'] === '네, 했어요'
    const infoRequested = answers['personal_info'] === '네, 요구했어요'
    const impersonated = answers['impersonation'] === '네, 그런 것 같아요'
    const score = [linkClicked, infoRequested, impersonated].filter(Boolean).length
    if (score >= 2) return 'caution'
    if (score === 1) return 'unclear'
    return 'unclear'
  }
}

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
  onContinue,
  onBack,
  onHome,
}: {
  situation: SituationType
  onContinue: () => void
  onBack: () => void
  onHome: () => void
}) {
  const [hasFile, setHasFile] = useState(false)
  const [showExtra, setShowExtra] = useState(false)
  const [extraUrl, setExtraUrl] = useState('')
  const [extraPhone, setExtraPhone] = useState('')
  const [extraApp, setExtraApp] = useState('')
  const [extraText, setExtraText] = useState('')
  const fileInputRef = useRef<HTMLInputElement>(null)

  const uploadPrompt = situation === 'suspicious'
    ? '의심스러운 문자나 카카오톡 캡처를 올려주세요.'
    : '이체 완료 화면이나 거래 내역을 올려주세요.'

  const uploadSub = situation === 'suspicious'
    ? '받은 메시지 화면을 캡처해서 올려주시면 돼요.'
    : '은행 앱의 이체 확인 화면 또는 거래 내역을 캡처해 올려주세요.'

  return (
    <PageShell showBack onBack={onBack} onHome={onHome}>
      <div style={{ maxWidth: 640, margin: '0 auto', paddingTop: 72, paddingBottom: 80 }}>

        {/* Step indicator */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 40 }}>
          {['자료 입력', '확인 질문', '결과 안내'].map((label, i) => (
            <div key={label} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <div style={{
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                fontSize: 14,
                fontWeight: i === 0 ? 700 : 400,
                color: i === 0 ? '#1B4FD8' : '#94A3B8',
              }}>
                <div style={{
                  width: 24,
                  height: 24,
                  borderRadius: '50%',
                  backgroundColor: i === 0 ? '#1B4FD8' : '#E2E8F0',
                  color: i === 0 ? '#fff' : '#94A3B8',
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

        {/* Upload area */}
        <div
          onClick={() => fileInputRef.current?.click()}
          style={{
            border: `2px dashed ${hasFile ? '#1B4FD8' : '#CBD5E1'}`,
            borderRadius: 14,
            padding: '48px 32px',
            textAlign: 'center',
            cursor: 'pointer',
            backgroundColor: hasFile ? '#EEF3FF' : '#FAFBFC',
            transition: 'all 0.15s',
            marginBottom: 16,
          }}
          onMouseEnter={e => {
            if (!hasFile) (e.currentTarget as HTMLDivElement).style.borderColor = '#93C5FD'
          }}
          onMouseLeave={e => {
            if (!hasFile) (e.currentTarget as HTMLDivElement).style.borderColor = '#CBD5E1'
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            style={{ display: 'none' }}
            onChange={e => setHasFile(!!e.target.files?.length)}
          />
          {hasFile ? (
            <>
              <div style={{ fontSize: 32, marginBottom: 8 }}>✅</div>
              <p style={{ margin: 0, fontSize: 17, fontWeight: 600, color: '#1B4FD8' }}>파일이 선택되었어요</p>
              <p style={{ margin: '4px 0 0', fontSize: 14, color: '#64748B' }}>다른 파일로 바꾸려면 다시 클릭하세요</p>
            </>
          ) : (
            <>
              <div style={{ fontSize: 36, marginBottom: 12 }}>📷</div>
              <p style={{ margin: 0, fontSize: 18, fontWeight: 600, color: '#334155' }}>
                이미지를 클릭해서 올려주세요
              </p>
              <p style={{ margin: '6px 0 0', fontSize: 14, color: '#94A3B8' }}>
                JPG, PNG, GIF 파일 지원
              </p>
            </>
          )}
        </div>

        {/* Skip */}
        <button
          onClick={onContinue}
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
              {[
                { label: 'URL (링크 주소)', value: extraUrl, set: setExtraUrl, placeholder: 'https://...' },
                { label: '전화번호', value: extraPhone, set: setExtraPhone, placeholder: '010-0000-0000' },
                { label: '앱 이름', value: extraApp, set: setExtraApp, placeholder: '설치 요구받은 앱 이름' },
              ].map(({ label, value, set, placeholder }) => (
                <div key={label}>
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
                  직접 입력
                </label>
                <textarea
                  value={extraText}
                  onChange={e => setExtraText(e.target.value)}
                  placeholder="상황을 직접 설명해주세요"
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
          onClick={onContinue}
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
      </div>
    </PageShell>
  )
}

// ─── Question Screen ──────────────────────────────────────────────────────────
function QuestionScreen({
  question,
  index,
  total,
  onAnswer,
  onBack,
  onHome,
}: {
  question: Question
  index: number
  total: number
  onAnswer: (a: string) => void
  onBack: () => void
  onHome: () => void
}) {
  const progress = ((index) / total) * 100

  return (
    <PageShell showBack onBack={onBack} onHome={onHome}>
      <div style={{ maxWidth: 560, margin: '0 auto', paddingTop: 72, paddingBottom: 80 }}>

        {/* Progress */}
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
              {Math.round(((index + 1) / total) * 100)}%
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
              width: `${((index + 1) / total) * 100}%`,
              transition: 'width 0.4s ease',
            }} />
          </div>
        </div>

        {/* Question */}
        <h2 style={{
          fontSize: 34,
          fontWeight: 800,
          color: '#0F1923',
          lineHeight: 1.3,
          letterSpacing: '-0.5px',
          marginBottom: 48,
        }}>
          {question.text}
        </h2>

        {/* Options */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          {question.options.map((opt) => (
            <button
              key={opt}
              onClick={() => onAnswer(opt)}
              style={{
                width: '100%',
                minHeight: 64,
                backgroundColor: '#FFFFFF',
                color: '#0F1923',
                border: '2px solid #E2E8F0',
                borderRadius: 12,
                padding: '0 24px',
                fontSize: 18,
                fontWeight: 500,
                cursor: 'pointer',
                textAlign: 'left',
                fontFamily: "'Noto Sans KR', sans-serif",
                transition: 'border-color 0.15s, background-color 0.15s',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
              }}
              onMouseEnter={e => {
                const btn = e.currentTarget as HTMLButtonElement
                btn.style.borderColor = '#1B4FD8'
                btn.style.backgroundColor = '#EEF3FF'
              }}
              onMouseLeave={e => {
                const btn = e.currentTarget as HTMLButtonElement
                btn.style.borderColor = '#E2E8F0'
                btn.style.backgroundColor = '#FFFFFF'
              }}
            >
              <span>{opt}</span>
              <svg width="18" height="18" viewBox="0 0 18 18" fill="none">
                <path d="M6 4l5 5-5 5" stroke="#CBD5E1" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
            </button>
          ))}
        </div>
      </div>
    </PageShell>
  )
}

// ─── Analyzing Screen ─────────────────────────────────────────────────────────
function AnalyzingScreen({ step }: { step: number }) {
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

        {/* Steps */}
        <div style={{
          textAlign: 'left',
          display: 'flex',
          flexDirection: 'column',
          gap: 0,
          border: '1px solid #E2E8F0',
          borderRadius: 14,
          overflow: 'hidden',
          backgroundColor: '#FFFFFF',
        }}>
          {ANALYSIS_STEPS.map((s, i) => {
            const done = i < step
            const active = i === step
            return (
              <div
                key={s}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 16,
                  padding: '18px 24px',
                  borderBottom: i < ANALYSIS_STEPS.length - 1 ? '1px solid #F1F5F9' : 'none',
                  backgroundColor: active ? '#F0F7FF' : '#FFFFFF',
                  transition: 'background-color 0.3s',
                }}
              >
                <div style={{
                  width: 32,
                  height: 32,
                  borderRadius: '50%',
                  flexShrink: 0,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  backgroundColor: done ? '#1B4FD8' : active ? '#EEF3FF' : '#F8FAFC',
                  border: active ? '2px solid #1B4FD8' : done ? 'none' : '2px solid #E2E8F0',
                  transition: 'all 0.3s',
                }}>
                  {done ? (
                    <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                      <path d="M3 8l4 4 6-7" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
                    </svg>
                  ) : active ? (
                    <div style={{
                      width: 10,
                      height: 10,
                      borderRadius: '50%',
                      backgroundColor: '#1B4FD8',
                      animation: 'pulse 1s ease-in-out infinite',
                    }} />
                  ) : (
                    <div style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: '#CBD5E1' }} />
                  )}
                </div>
                <span style={{
                  fontSize: 16,
                  fontWeight: active ? 600 : done ? 500 : 400,
                  color: done ? '#1B4FD8' : active ? '#0F1923' : '#94A3B8',
                  transition: 'color 0.3s',
                }}>
                  {s}
                </span>
                {done && (
                  <span style={{ marginLeft: 'auto', fontSize: 13, color: '#1B4FD8', fontWeight: 500 }}>완료</span>
                )}
              </div>
            )
          })}
        </div>

        <style>{`@keyframes pulse { 0%,100% { opacity:1; } 50% { opacity:0.4; } }`}</style>
      </div>
    </PageShell>
  )
}

// ─── Results Screen ───────────────────────────────────────────────────────────
function ResultsScreen({
  situation,
  answers,
  analysis,
  onRestart,
  onHome,
}: {
  situation: SituationType
  answers: Record<string, string>
  analysis: AnalysisResult | null
  onRestart: () => void
  onHome: () => void
}) {
  const level = analysis?.risk_level ?? deriveResult(situation, answers)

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

  const signalsMap: Record<string, string[]> = {
    suspicious: [
      answers['link'] === '네, 했어요' ? '링크 클릭 또는 앱 설치 이력이 있어요' : '',
      answers['personal_info'] === '네, 요구했어요' ? '상대방이 개인정보나 금융 정보를 요구했어요' : '',
      answers['impersonation'] === '네, 그런 것 같아요' ? '공공·금융기관 사칭 정황이 있어요' : '',
      answers['contact'] === '네, 연락 중이에요' ? '현재 상대방과 연락이 유지되고 있어요' : '',
    ].filter(Boolean),
    victimized: [
      answers['transfer'] === '네, 보냈어요' ? '금전 이체 피해가 발생했어요' : '',
      answers['personal_info'] === '네, 입력했어요' ? '개인정보·금융 비밀번호가 노출되었을 수 있어요' : '',
      answers['app_install'] === '네, 설치했어요' ? '악성 앱 설치 위험이 있어요' : '',
      answers['contact'] === '네, 아직 연락 중이에요' ? '현재 상대방과 연락이 유지되고 있어요' : '',
    ].filter(Boolean),
  }

  const signals = analysis?.signals.map(signal => signal.title) ?? signalsMap[situation]

  const similarCases = analysis?.similar_cases.map(item => ({ title: item.title, desc: item.description })) ?? (situation === 'victimized'
    ? [
        { title: '메신저 피싱', desc: '가족·지인을 사칭해 급하게 송금을 요청하는 수법이에요.' },
        { title: '보이스 피싱', desc: '검찰·경찰을 사칭해 계좌 이동을 요구하는 수법이에요.' },
      ]
    : [
        { title: '스미싱', desc: '택배·공공기관 문자로 악성 링크를 클릭하게 유도해요.' },
        { title: '파밍', desc: '가짜 사이트로 유도해 금융 정보를 빼가는 수법이에요.' },
      ])

  const actions = analysis?.actions.map((action, index) => ({
    priority: index + 1,
    label: action.title,
    desc: action.description,
    contact: null,
    urgent: action.priority === 'now' && level === 'urgent',
  })) ?? [
    {
      priority: 1,
      label: '금융회사에 연락하기',
      desc: '거래한 은행 고객센터에 상황을 알리고 계좌 보호를 요청하세요.',
      contact: '금융감독원 1332',
      urgent: level === 'urgent',
    },
    {
      priority: 2,
      label: '지급정지 가능 여부 확인하기',
      desc: '송금 직후라면 지급정지를 신청할 수 있어요. 빠를수록 좋아요.',
      contact: null,
      urgent: false,
    },
    {
      priority: 3,
      label: '경찰 신고 안내 확인하기',
      desc: '피해가 발생한 경우 경찰청 사이버범죄신고시스템에 신고할 수 있어요.',
      contact: '경찰청 182',
      urgent: false,
    },
    {
      priority: 4,
      label: '관련 상담기관 확인하기',
      desc: '금융감독원, 소비자원에서 무료 상담을 받을 수 있어요.',
      contact: '소비자원 1372',
      urgent: false,
    },
  ]

  return (
    <PageShell onHome={onHome}>
      <div style={{ maxWidth: 720, margin: '0 auto', paddingTop: 64, paddingBottom: 100 }}>

        {/* Summary banner */}
        <div style={{
          backgroundColor: colors.bg,
          border: `1.5px solid ${colors.border}`,
          borderRadius: 16,
          padding: '32px 36px',
          marginBottom: 48,
          display: 'flex',
          alignItems: 'flex-start',
          gap: 16,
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
              <svg width="22" height="22" viewBox="0 0 22 22" fill="none">
                <path d="M11 7v5M11 15h.01M9.34 3h3.32L21 9.34v3.32L15.66 19H6.34L1 12.66V9.34L6.34 3z"
                  stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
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
          <div>
            <p style={{ margin: '0 0 4px', fontSize: 13, fontWeight: 600, color: colors.text, opacity: 0.7 }}>
              분석 결과
            </p>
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

        {/* Section 1: Signals */}
        {signals.length > 0 && (
          <section style={{ marginBottom: 48 }}>
            <h3 style={sectionTitle}>확인된 의심 신호</h3>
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
          </section>
        )}

        {/* Section 2: Similar cases */}
        <section style={{ marginBottom: 48 }}>
          <h3 style={sectionTitle}>비슷한 사례</h3>
          <div style={{ display: 'flex', gap: 16 }}>
            {similarCases.map(c => (
              <div key={c.title} style={{
                flex: 1,
                padding: '20px 22px',
                backgroundColor: '#FFFFFF',
                border: '1px solid #E2E8F0',
                borderRadius: 12,
              }}>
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
                <p style={{ margin: 0, fontSize: 16, color: '#334155', lineHeight: 1.65 }}>{c.desc}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Section 3: Urgent action (single emphasis button) */}
        {level === 'urgent' && (
          <div style={{
            backgroundColor: '#EF4444',
            borderRadius: 14,
            padding: '28px 32px',
            marginBottom: 48,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 24,
          }}>
            <div>
              <p style={{ margin: '0 0 4px', fontSize: 14, color: 'rgba(255,255,255,0.8)', fontWeight: 500 }}>
                지금 즉시
              </p>
              <p style={{ margin: 0, fontSize: 20, fontWeight: 800, color: '#FFFFFF' }}>
                금융감독원 · 은행에 연락하세요
              </p>
              <p style={{ margin: '6px 0 0', fontSize: 15, color: 'rgba(255,255,255,0.85)' }}>
                금전 피해 직후일수록 지급정지 가능성이 높아요.
              </p>
            </div>
            <a
              href="tel:1332"
              style={{
                flexShrink: 0,
                height: 56,
                padding: '0 28px',
                backgroundColor: '#FFFFFF',
                color: '#EF4444',
                border: 'none',
                borderRadius: 10,
                fontSize: 17,
                fontWeight: 800,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                textDecoration: 'none',
                whiteSpace: 'nowrap',
              }}
            >
              1332 전화하기
            </a>
          </div>
        )}

        {/* Section 3: Actions */}
        <section style={{ marginBottom: 48 }}>
          <h3 style={sectionTitle}>지금 먼저 해야 할 일</h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {actions.map((action, i) => (
              <div key={action.label} style={{
                display: 'flex',
                gap: 16,
                padding: '20px 22px',
                backgroundColor: '#FFFFFF',
                border: '1px solid #E2E8F0',
                borderRadius: 12,
                alignItems: 'flex-start',
              }}>
                <div style={{
                  width: 32,
                  height: 32,
                  borderRadius: '50%',
                  backgroundColor: '#EEF3FF',
                  color: '#1B4FD8',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: 14,
                  fontWeight: 800,
                  flexShrink: 0,
                }}>
                  {action.priority}
                </div>
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 17, fontWeight: 700, color: '#0F1923', marginBottom: 4 }}>
                    {action.label}
                  </div>
                  <div style={{ fontSize: 15, color: '#475569', lineHeight: 1.6 }}>
                    {action.desc}
                  </div>
                  {action.contact && (
                    <div style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 6,
                      marginTop: 8,
                      fontSize: 14,
                      fontWeight: 600,
                      color: '#1B4FD8',
                    }}>
                      📞 {action.contact}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Section 4: Additional checks */}
        <section style={{
          padding: '24px 28px',
          backgroundColor: '#F8FAFC',
          border: '1px solid #E2E8F0',
          borderRadius: 12,
          marginBottom: 48,
        }}>
          <h3 style={{ margin: '0 0 14px', fontSize: 17, fontWeight: 700, color: '#334155' }}>
            추가로 확인할 사항
          </h3>
          <ul style={{ margin: 0, padding: '0 0 0 20px', display: 'flex', flexDirection: 'column', gap: 8 }}>
            {[
              '거래 은행 앱에서 최근 이체 내역을 확인하세요.',
              situation === 'victimized'
                ? '비밀번호를 요구받은 경우 즉시 변경하세요.'
                : '링크를 클릭했다면 해당 기기를 바이러스 검사하세요.',
              '주변에 믿을 수 있는 사람과 함께 진행하세요.',
            ].map(item => (
              <li key={item} style={{ fontSize: 16, color: '#475569', lineHeight: 1.6 }}>
                {item}
              </li>
            ))}
          </ul>
        </section>

        {/* Disclaimer */}
        <div style={{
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

        {/* Restart */}
        <div style={{ display: 'flex', gap: 12 }}>
          <button
            onClick={onRestart}
            style={{
              flex: 1,
              height: 56,
              backgroundColor: '#FFFFFF',
              color: '#334155',
              border: '1.5px solid #E2E8F0',
              borderRadius: 12,
              fontSize: 16,
              fontWeight: 600,
              cursor: 'pointer',
              fontFamily: "'Noto Sans KR', sans-serif",
              transition: 'border-color 0.15s',
            }}
            onMouseEnter={e => (e.currentTarget as HTMLButtonElement).style.borderColor = '#94A3B8'}
            onMouseLeave={e => (e.currentTarget as HTMLButtonElement).style.borderColor = '#E2E8F0'}
          >
            처음부터 다시하기
          </button>
          <button
            onClick={onRestart}
            style={{
              flex: 1,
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

// ─── Root ─────────────────────────────────────────────────────────────────────
export default function App() {
  const [screen, setScreen] = useState<Screen>('home')
  const [situation, setSituation] = useState<SituationType>('suspicious')
  const [questionIndex, setQuestionIndex] = useState(0)
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [analysisStep, setAnalysisStep] = useState(0)
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null)

  const questions = situation === 'suspicious' ? QUESTIONS_SUSPICIOUS : QUESTIONS_VICTIMIZED

  const goHome = () => {
    setScreen('home')
    setSituation('suspicious')
    setQuestionIndex(0)
    setAnswers({})
    setAnalysisStep(0)
    setAnalysis(null)
  }

  const handleSituationSelect = (type: SituationType) => {
    setSituation(type)
    setScreen('upload')
  }

  const handleUploadContinue = () => {
    setQuestionIndex(0)
    setAnswers({})
    setAnalysis(null)
    setScreen('questions')
  }

  const handleAnswer = (answer: string) => {
    const q = questions[questionIndex]
    const newAnswers = { ...answers, [q.id]: answer }
    setAnswers(newAnswers)
    if (questionIndex < questions.length - 1) {
      setQuestionIndex(questionIndex + 1)
    } else {
      setScreen('analyzing')
      setAnalysisStep(0)
      void requestAnalysis(situation, newAnswers).then(setAnalysis)
    }
  }

  const handleBack = () => {
    if (screen === 'upload') {
      setScreen('home')
    } else if (screen === 'questions') {
      if (questionIndex === 0) {
        setScreen('upload')
      } else {
        setQuestionIndex(questionIndex - 1)
      }
    }
  }

  useEffect(() => {
    if (screen !== 'analyzing') return
    setAnalysisStep(0)
    let current = 0
    const id = setInterval(() => {
      current += 1
      setAnalysisStep(current)
      if (current >= ANALYSIS_STEPS.length) {
        clearInterval(id)
        setTimeout(() => setScreen('results'), 600)
      }
    }, 900)
    return () => clearInterval(id)
  }, [screen])

  if (screen === 'home') return <HomeScreen onSelect={handleSituationSelect} />
  if (screen === 'upload') return (
    <UploadScreen
      situation={situation}
      onContinue={handleUploadContinue}
      onBack={handleBack}
      onHome={goHome}
    />
  )
  if (screen === 'questions') return (
    <QuestionScreen
      question={questions[questionIndex]}
      index={questionIndex}
      total={questions.length}
      onAnswer={handleAnswer}
      onBack={handleBack}
      onHome={goHome}
    />
  )
  if (screen === 'analyzing') return <AnalyzingScreen step={analysisStep} />
  if (screen === 'results') return (
    <ResultsScreen
      situation={situation}
      answers={answers}
      analysis={analysis}
      onRestart={goHome}
      onHome={goHome}
    />
  )
  return null
}
