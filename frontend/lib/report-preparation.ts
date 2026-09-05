import { HIDDEN_REGISTRATION_ROUTE_IDS, type AnalysisAnswer, type AnalysisResult, type RouteDraft, type RouteId, type RouteRecommendation, type SituationType } from './api.ts'
import { recommendEcrmCrimeType, type EcrmCrimeTypeRecommendation, type EcrmDetailType } from './ecrm-crime-type.ts'

export interface ReportPreparationOption {
  id: string
  label: string
  description: string
  questions: string[]
  required: string[]
  recommended: string[]
  signals?: RegExp[]
}

const ECRM_OPTIONS: ReportPreparationOption[] = [
  {
    id: 'direct_trade',
    label: '직거래·중고거래 사기',
    description: '거래 게시물이나 SNS에서 물품·서비스를 약속받고 대금을 보냈지만 미배송·잠적·환불 거부가 이어진 경우예요.',
    signals: [/중고|직거래|당근|번개장터|개인.?거래|판매자/, /송금|입금|못.?받|미배송|환불|연락.?두절|사기/],
    questions: ['거래 게시물·상품 URL은 무엇인가요?', '판매자 아이디·연락처·계좌번호는 무엇인가요?', '대금을 보낸 일시와 금액은 얼마인가요?', '배송·환불 약속과 실제 진행은 어떻게 달랐나요?'],
    required: ['거래 게시물·상품 페이지 URL', '판매자 아이디·연락처·계좌번호', '이체확인증·거래내역', '배송·환불 관련 기록'],
    recommended: ['거래 대화 전체', '판매자 프로필·게시물 캡처', '배송조회·운송장 기록'],
  },
  {
    id: 'shopping_mall',
    label: '쇼핑몰 사기',
    description: '온라인 쇼핑몰에서 상품을 주문·결제했지만 배송·환불이 이루어지지 않거나 사이트가 사라진 경우예요.',
    signals: [/쇼핑몰|온라인몰|주문|상품/, /결제|입금|미배송|배송되지|환불|사기/],
    questions: ['쇼핑몰 이름과 접속 URL은 무엇인가요?', '주문·결제 일시와 금액·수단은 무엇인가요?', '주문·배송·환불 상태는 어떻게 되나요?', '사업자 정보나 고객센터와 주고받은 내용이 있나요?'],
    required: ['쇼핑몰 URL·상호', '주문·결제 내역', '배송·환불 요청 기록', '사업자·고객센터 정보'],
    recommended: ['상품 페이지·주문 화면 캡처', '쇼핑몰 공지·약관', '문의·통화 기록'],
  },
  {
    id: 'game',
    label: '게임 사기',
    description: '게임 계정·아이템·재화를 거래하는 과정에서 대금이나 계정을 넘겼지만 약속이 지켜지지 않은 경우예요.',
    signals: [/게임|아이템|캐릭터/, /거래|사기|입금|송금|계정/],
    questions: ['게임명·서버·캐릭터 또는 계정 정보는 무엇인가요?', '어떤 아이템·계정 거래를 약속했나요?', '대금·계정·아이템을 언제 어떻게 주고받았나요?', '상대방이 계정을 회수하거나 연락을 끊었나요?'],
    required: ['게임명·서버·캐릭터·상대방 ID', '거래 약속이 담긴 대화', '결제·송금 또는 계정 전달 기록', '피해가 발생한 과정'],
    recommended: ['거래 게시글·프로필 캡처', '게임 로그·아이템 이동 기록', '상대방의 추가 연락 기록'],
  },
  {
    id: 'romance_scam',
    label: '온라인 관계형 사기·로맨스스캠',
    description: '온라인에서 관계를 쌓은 상대방이 투자·병원비·항공권 등 명목으로 돈이나 개인정보를 요구한 경우예요.',
    signals: [/로맨스|연애|소개팅|데이트|결혼|사귀/, /송금|입금|돈|금전|투자|병원비|항공권/],
    questions: ['처음 접촉한 경로와 관계가 이어진 기간은 언제인가요?', '상대방 프로필·계정·사용한 연락처는 무엇인가요?', '어떤 명목으로 언제 얼마를 요구했나요?', '송금·정보 전달 뒤 상대방의 반응은 어땠나요?'],
    required: ['시간순 대화 원본', '상대방 프로필·계정·연락처', '송금·결제 내역', '돈을 요구한 명목과 약속 내용'],
    recommended: ['상대방 사진·프로필 변경 기록', '통화·영상통화 기록', '추가 요구·환불 약속 기록'],
  },
  {
    id: 'phishing',
    label: '기관사칭·피싱형 사기',
    description: '경찰·검찰·은행 등 기관을 사칭하거나 전화·문자·메신저로 송금·개인정보·앱 설치를 요구한 경우예요.',
    signals: [/기관|경찰|검찰|은행|금융기관|보이스피싱|스미싱|메신저피싱|대출|인증번호|피싱/, /송금|입금|앱|링크|정보|번호|요구/],
    questions: ['상대방이 사칭한 기관과 연락처는 무엇인가요?', '통화·문자·메신저 흐름을 시간순으로 정리했나요?', '송금·정보 입력·앱 설치 중 실제로 한 행동은 무엇인가요?', '추가 연락·송금 요구나 현재 피해가 더 있나요?'],
    required: ['발신번호·상대방 계정', '통화·문자·메신저 원본', '송금·결제·정보 입력 기록', '앱 설치·원격제어 등 실제 행동'],
    recommended: ['통화 녹음·통화내역', '문자·메신저 캡처', '상대방이 보낸 URL·앱 이름'],
  },
  {
    id: 'hacking',
    label: '계정·기기 침해형 피해',
    description: '악성 앱·링크·원격제어 등으로 계정이나 기기에 접근되었거나 금융·개인정보가 노출된 경우예요.',
    signals: [/앱|원격|악성|해킹|계정.?탈취|피싱사이트|링크/, /설치|실행|접속|로그인|이상|노출/],
    questions: ['의심 링크·앱·첨부파일을 언제 사용했나요?', '어떤 기기·계정·금융앱에 이상이 생겼나요?', '비밀번호·인증번호·신분증 등 전달한 정보가 있나요?', '비밀번호 변경·앱 삭제·기기 점검 등 현재 조치는 무엇인가요?'],
    required: ['의심 URL·앱 이름', '침해가 시작된 시각', '기기·계정 이상 화면', '비밀번호 변경·차단 등 조치 내역'],
    recommended: ['문자·메일 원본', '로그인 알림·거래 알림', '보안 프로그램 검사 결과'],
  },
  {
    id: 'other',
    label: '기타 사이버사기',
    description: '현재 정보만으로 세부 유형을 좁히기 어려워요. 사실관계를 시간순으로 정리한 뒤 ECRM 화면에서 최종 분류를 확인하세요.',
    questions: ['누가 연락했고 어떤 경로였나요?', '무엇을 요구받았고 실제로 무엇을 했나요?', '접촉·행동이 발생한 시각과 금액·장소는 언제인가요?', '대화·거래 등 원본 자료를 무엇을 보관했나요?'],
    required: ['접촉·행동 일시와 경로', '상대방 정보', '피해 또는 의심 경위의 시간순 정리', '대화·거래 등 원본 자료'],
    recommended: ['통화·문자·메신저 기록', 'URL·프로필 캡처', '추가 연락·피해구제 기록'],
  },
]

const ROUTE_OPTIONS: Partial<Record<RouteId, ReportPreparationOption[]>> = {
  ECRM: ECRM_OPTIONS,
  KISA_PRIVACY: [
    {
      id: 'financial_identity',
      label: '금융·인증정보 노출',
      description: '계좌·카드·비밀번호·인증번호 등 금융 관련 정보가 노출되었거나 전달된 경우예요.',
      signals: [/계좌|카드|비밀번호|인증번호|otp|금융앱/i],
      questions: ['어떤 금융·인증정보가 노출 또는 전달됐나요?', '언제 어떤 경로로 노출됐나요?', '누구에게 또는 어떤 서비스에 전달됐나요?', '실제 금융거래나 명의도용 이상을 확인했나요?'],
      required: ['노출된 정보 종류', '노출·전달 시각과 경로', '상대방·서비스 정보', '요청·대화·화면 캡처'],
      recommended: ['금융거래·로그인 알림', '비밀번호 변경·차단 내역', '본인 명의 금융·통신서비스 확인 결과'],
    },
    {
      id: 'personal_data',
      label: '개인정보 유출·침해',
      description: '이름·연락처·주소·위치 등 개인정보가 동의 없이 수집·공개·유출된 경우예요.',
      signals: [/개인정보|이름|연락처|주소|위치|유출|노출|침해/],
      questions: ['어떤 개인정보가 노출·유출되었나요?', '언제 어디에서 유출 사실을 알게 되었나요?', '유출 주체나 관련 서비스는 어디인가요?', '유출 뒤 연락·거래·명의도용 등 이상이 있었나요?'],
      required: ['노출된 정보 종류', '발생 시각과 경로', '유출 주체·서비스 정보', '침해 사실 캡처'],
      recommended: ['서비스 공지·안내문', '관련 대화·메일 원본', '추가 피해 확인 기록'],
    },
  ],
  KISA_SECURITY: [
    {
      id: 'malicious_app',
      label: '악성 앱·원격제어',
      description: '의심 앱 설치, 원격제어, 악성 링크 실행으로 기기나 금융앱에 이상이 생긴 경우예요.',
      signals: [/악성|앱|원격|apk|링크|화면공유/, /설치|실행|허용|접속|이상/],
      questions: ['의심 URL·앱·첨부파일을 언제 실행했나요?', '어떤 권한이나 원격제어를 허용했나요?', '기기·금융앱에서 어떤 이상을 확인했나요?', '앱 삭제·네트워크 차단 등 현재 조치는 무엇인가요?'],
      required: ['의심 URL·앱 이름', '실행·침해 시각', '권한·원격제어 여부', '기기 이상 화면·알림'],
      recommended: ['문자·메일 원본', '거래·로그인 알림', '보안 점검·초기화 기록'],
    },
    {
      id: 'account_hacking',
      label: '해킹·계정 침해',
      description: '로그인 탈취, 비밀번호 변경, 무단 접근처럼 계정이나 서비스 침해가 의심되는 경우예요.',
      signals: [/해킹|계정|로그인|비밀번호|무단.?접근|침해/, /변경|탈취|이상|차단|알림/],
      questions: ['어떤 계정·서비스에서 이상을 확인했나요?', '처음 이상을 확인한 시각은 언제인가요?', '비밀번호 변경이나 인증수단 변경이 있었나요?', '현재 계정 복구·차단 등 어떤 조치를 했나요?'],
      required: ['계정·서비스 이름', '이상 발생 시각', '로그인·보안 알림', '복구·차단 조치 내역'],
      recommended: ['접속 기록·기기 목록', '비밀번호 변경 메일', '서비스 고객센터 접수 내역'],
    },
    {
      id: 'ransomware',
      label: '랜섬웨어·파일 잠금',
      description: '파일이 암호화되거나 시스템 사용이 제한되고 복구 비용을 요구받은 경우예요.',
      signals: [/랜섬웨어|파일.?암호화|파일.?잠금|복구비|몸값/],
      questions: ['파일이나 시스템 이상을 처음 확인한 시각은 언제인가요?', '영향을 받은 기기·서비스·파일은 무엇인가요?', '복구 비용이나 연락처가 표시되었나요?', '기기를 끄거나 네트워크를 차단하는 등 현재 조치는 무엇인가요?'],
      required: ['이상 발생 시각', '영향받은 기기·서비스', '랜섬노트·오류 화면', '현재 보존·차단 조치'],
      recommended: ['로그·경보 기록', '공격 전후 파일 목록', '보안업체·기관 상담 기록'],
    },
  ],
  KISA_CALLER_ID_SPOOFING: [
    {
      id: 'institution_spoofing',
      label: '기관사칭 발신번호',
      description: '공공기관·금융회사 등을 사칭한 전화나 문자가 다른 번호로 표시된 경우예요.',
      signals: [/기관|경찰|검찰|은행|금융|사칭|고객센터/, /발신번호|전화|문자|번호/],
      questions: ['화면에 표시된 발신번호는 무엇인가요?', '언제 전화·문자를 받았고 어떤 기관을 주장했나요?', '통화·문자에서 어떤 요구를 받았나요?', '원본 통화기록·문자 화면을 보관했나요?'],
      required: ['표시된 발신번호', '수신 일시', '사칭한 기관과 요구 내용', '통화기록·문자 캡처'],
      recommended: ['통화 녹음 원본', '상대방이 보낸 URL·계정', '공식 대표번호 확인 기록'],
    },
    {
      id: 'caller_mismatch',
      label: '발신번호 변작·번호도용',
      description: '실제 발신자와 다르게 표시된 번호, 번호도용·변작이 의심되는 경우예요.',
      signals: [/발신번호|변작|거짓표시|번호도용|번호.?조작/],
      questions: ['수신 화면에 표시된 번호와 실제 발신 상황은 어떻게 달랐나요?', '수신 일시와 통신수단은 무엇인가요?', '번호가 변작되었다고 판단한 근거는 무엇인가요?', '통화·문자 원본을 그대로 보관했나요?'],
      required: ['표시된 발신번호', '수신 일시·통신수단', '변작 의심 근거', '원본 통화·문자 자료'],
      recommended: ['통신사 안내·확인 내용', '통화 녹음', '관련 URL·메시지 원본'],
    },
  ],
  KISA_SPAM: [
    {
      id: 'spam_message',
      label: '불법스팸 문자·메신저',
      description: '반복·대량 발송된 광고성 문자나 메신저 메시지를 신고하는 경우예요.',
      signals: [/스팸|광고|문자|메신저|대량|수신거부/],
      questions: ['어떤 메시지를 언제 받았나요?', '발신자·발신번호는 무엇인가요?', '광고·도박·대출 등 어떤 내용이었나요?', 'URL·첨부파일이 포함되어 있었나요?'],
      required: ['발신번호·발신자', '수신 일시', '메시지 원본', 'URL·첨부파일 정보'],
      recommended: ['메시지 전체 화면 캡처', '반복 수신 기록', '수신거부 요청·차단 내역'],
    },
    {
      id: 'spam_call_email',
      label: '불법스팸 전화·이메일',
      description: '원하지 않는 광고성 전화나 이메일이 반복·대량으로 수신된 경우예요.',
      signals: [/스팸|광고|전화|이메일|메일|대량/],
      questions: ['전화·이메일을 언제 어떤 주소·번호로 받았나요?', '발신자와 광고 내용은 무엇인가요?', '수신 동의나 철회 요청 사실이 있나요?', '반복 수신을 확인할 수 있는 기록이 있나요?'],
      required: ['발신번호·이메일 주소', '수신 일시', '통화·메일 원본', '광고 내용'],
      recommended: ['반복 수신 목록', '수신거부 요청 기록', '메일 헤더·통화내역'],
    },
  ],
  VOICE_PHISHING_1394: [
    {
      id: 'voice_phishing',
      label: '보이스피싱',
      description: '전화로 기관·가족 등을 사칭해 송금, 개인정보, 앱 설치를 요구한 경우예요.',
      signals: [/보이스피싱|전화|기관|가족|검찰|경찰|은행/, /송금|입금|인증|앱|원격|개인정보/],
      questions: ['누가 어떤 번호로 연락했고 어떤 기관을 주장했나요?', '통화 흐름과 요구 내용을 시간순으로 정리했나요?', '송금·정보 전달·앱 설치 중 실제로 한 행동은 무엇인가요?', '현재 추가 연락이나 금융거래 이상이 있나요?'],
      required: ['발신번호·사칭기관', '통화기록·녹음', '송금·정보 전달 등 실제 행동', '피해 일시·금액'],
      recommended: ['문자·URL 원본', '상대방 계좌·연락처', '금융회사·112 신고 기록'],
    },
    {
      id: 'smishing',
      label: '스미싱·악성링크',
      description: '문자 링크나 QR을 통해 개인정보 입력, 앱 설치, 결제 등을 유도받은 경우예요.',
      signals: [/스미싱|문자|qr|링크|url|악성/],
      questions: ['문자를 받은 시각과 발신번호는 무엇인가요?', '링크·QR을 열거나 앱을 설치했나요?', '개인정보·인증정보 입력 또는 결제가 있었나요?', '기기·계정에서 현재 확인되는 이상은 무엇인가요?'],
      required: ['문자 원본·발신번호', '링크·QR 주소', '열람·입력·설치 등 실제 행동', '결제·거래·기기 이상 기록'],
      recommended: ['문자 전체 캡처', '앱 이름·권한 화면', '금융·통신사 차단 기록'],
    },
    {
      id: 'messenger_phishing',
      label: '메신저피싱',
      description: '가족·지인 등을 사칭한 메신저가 송금이나 인증정보를 요구한 경우예요.',
      signals: [/메신저|카카오톡|카톡|지인|가족|자녀|엄마|아빠/, /송금|입금|인증|상품권|정보/],
      questions: ['어떤 메신저 계정이 누구라고 연락했나요?', '기존 연락처와 다른 점이나 사칭 정황은 무엇인가요?', '송금·상품권·인증정보 전달 중 실제로 한 행동은 무엇인가요?', '원본 대화와 상대방 프로필을 보관했나요?'],
      required: ['메신저 대화 원본', '상대방 프로필·계정 정보', '송금·상품권·정보 전달 기록', '실제 피해 일시·금액'],
      recommended: ['기존 지인과의 확인 대화', '통화내역', '상대방이 보낸 계좌·URL'],
    },
  ],
}

const FALLBACK_OPTION: ReportPreparationOption = {
  id: 'general',
  label: '기본 사실 확인',
  description: '현재 경로에 맞는 세부 유형을 선택하고, 확인된 사실과 보유 자료만 정리하세요.',
  questions: ['누가 어떤 경로로 연락했나요?', '무엇을 요구받았고 실제로 무엇을 했나요?', '언제 어떤 일이 발생했나요?', '원본 자료를 무엇을 보관했나요?'],
  required: ['발생 일시·경로', '상대방·서비스 정보', '피해 또는 의심 경위', '원본 자료'],
  recommended: ['통화·문자·메신저 기록', '화면 캡처', '추가 조치 기록'],
}

const ECRM_OPTION_BY_DETAIL_TYPE: Partial<Record<EcrmDetailType, string>> = {
  직거래사기: 'direct_trade',
  쇼핑몰사기: 'shopping_mall',
  게임사기: 'game',
  '조건만남 사기': 'romance_scam',
  로맨스스캠: 'romance_scam',
  '사이버 투자 사기': 'romance_scam',
  메신저피싱: 'phishing',
  피싱: 'phishing',
  파밍: 'phishing',
  스미싱: 'phishing',
  몸캠피싱: 'phishing',
  메모리해킹: 'hacking',
  '컴퓨터 등 사용사기': 'hacking',
  단순침입: 'hacking',
  계정도용: 'hacking',
  자료유출: 'hacking',
  자료훼손: 'hacking',
  서비스거부공격: 'hacking',
  랜섬웨어: 'hacking',
  악성프로그램: 'hacking',
}

function searchableText(
  analysis: AnalysisResult,
  answers: Record<string, AnalysisAnswer>,
  channels: string[],
  additionalInfo: Record<string, string>,
): string {
  const answerText = Object.entries(answers).flatMap(([key, value]) => [key, ...(Array.isArray(value) ? value : [value])])
  return [...answerText, ...channels, ...Object.values(additionalInfo), ...(analysis.routing_analysis?.incident_types ?? []), analysis.summary, analysis.situation_summary ?? ''].join(' ').toLowerCase()
}

export function getReportPreparationOptions(routeId: RouteId): ReportPreparationOption[] {
  return ROUTE_OPTIONS[routeId] ?? [FALLBACK_OPTION]
}

export function recommendReportPreparationType(
  routeId: RouteId,
  analysis: AnalysisResult,
  answers: Record<string, AnalysisAnswer>,
  channels: string[],
  additionalInfo: Record<string, string>,
): ReportPreparationOption {
  const options = getReportPreparationOptions(routeId)
  const text = searchableText(analysis, answers, channels, additionalInfo)
  if (routeId === 'ECRM') {
    const officialType = recommendEcrmCrimeType(text).detailType
    const optionId = officialType ? ECRM_OPTION_BY_DETAIL_TYPE[officialType] : undefined
    const officialOption = optionId ? options.find(option => option.id === optionId) : undefined
    if (officialOption) return officialOption
  }
  return options.find(option => option.signals?.every(signal => signal.test(text))) ?? options[0]
}

export function recommendEcrmReportCrimeType(
  analysis: AnalysisResult,
  answers: Record<string, AnalysisAnswer>,
  channels: string[],
  additionalInfo: Record<string, string>,
): EcrmCrimeTypeRecommendation {
  return recommendEcrmCrimeType(searchableText(analysis, answers, channels, additionalInfo))
}

export function recommendPrimaryRouteId(
  analysis: AnalysisResult,
  situation: SituationType,
  answers: Record<string, AnalysisAnswer>,
  channels: string[],
  additionalInfo: Record<string, string>,
  drafts: RouteDraft[],
): RouteId | null {
  const available = new Set(drafts.map(draft => draft.route_id))
  const routes = (analysis.routing_analysis?.routes ?? []).filter(route => route.applicable && available.has(route.route_id) && !HIDDEN_REGISTRATION_ROUTE_IDS.has(route.route_id))
  if (routes.length === 0) return drafts.find(draft => !HIDDEN_REGISTRATION_ROUTE_IDS.has(draft.route_id))?.route_id ?? null

  const text = searchableText(analysis, answers, channels, additionalInfo)
  const has = (pattern: RegExp) => pattern.test(text)
  const find = (routeId: RouteId) => routes.find(route => route.route_id === routeId)?.route_id

  if (find('VOICE_PHISHING_1394') && has(/보이스피싱|스미싱|메신저피싱|기관사칭|안전계좌|피싱/)) return 'VOICE_PHISHING_1394'
  if (find('ECRM') && (situation === 'victimized' || has(/사기|송금|입금|피해|거래|미배송|연락.?두절/))) return 'ECRM'
  if (find('KISA_SECURITY') && has(/해킹|랜섬웨어|악성|원격|침해|계정/)) return 'KISA_SECURITY'
  if (find('KISA_PRIVACY') && has(/개인정보|명의|신분증|인증번호|비밀번호|계좌번호|카드번호/)) return 'KISA_PRIVACY'
  if (find('KISA_CALLER_ID_SPOOFING') && has(/발신번호|변작|거짓표시|번호도용/)) return 'KISA_CALLER_ID_SPOOFING'
  if (find('KISA_SPAM') && has(/스팸|광고문자|광고|수신거부/)) return 'KISA_SPAM'

  return [...routes].sort((left, right) => right.confidence - left.confidence)[0]?.route_id ?? null
}

export function getRouteRecommendation(routes: RouteRecommendation[] | undefined, routeId: RouteId | null): RouteRecommendation | undefined {
  return routeId ? routes?.find(route => route.route_id === routeId) : undefined
}
