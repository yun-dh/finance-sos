export const ECRM_DETAIL_TYPES = [
  '직거래사기', '게임사기', '쇼핑몰사기', '조건만남 사기', '로맨스스캠', '사이버 투자 사기',
  '메신저피싱', '컴퓨터 등 사용사기', '이메일 무역사기', '피싱', '파밍', '스미싱', '몸캠피싱',
  '메모리해킹', '개인·위치정보 침해', '사이버 저작권 침해', '단순침입', '계정도용', '자료유출',
  '자료훼손', '서비스거부공격', '랜섬웨어', '악성프로그램', '불법촬영물 유포', '아동성착취물',
  '불법성영상물', '불법합성물', '통신매체이용음란', '사이버 명예훼손·모욕',
  '스포츠토토', '경마·경륜·경정', '카지노게임',
] as const

export type EcrmDetailType = typeof ECRM_DETAIL_TYPES[number]

export interface EcrmCrimeTypeRecommendation {
  detailType: EcrmDetailType | null
  matchedDetailTypes: EcrmDetailType[]
  reason: string
}

type CrimeTypeRule = { detailType: EcrmDetailType; signals: RegExp[] }

// 여러 단서를 함께 확인할 때만 추천합니다. 단일 단어만으로 신고 유형을 확정하지 않습니다.
const RULES: CrimeTypeRule[] = [
  { detailType: '로맨스스캠', signals: [/로맨스스캠|연인|연애|결혼|데이트앱|사귀/, /송금|입금|돈|금전|투자|사기/] },
  { detailType: '조건만남 사기', signals: [/조건만남/, /입금|돈|사기|보증금/] },
  { detailType: '몸캠피싱', signals: [/몸캠|성적.*영상|알몸|음란.*영상/, /협박|유포|돈.*요구/] },
  { detailType: '이메일 무역사기', signals: [/이메일|메일/, /무역|거래처|인보이스/, /계좌.*변경|송금/] },
  { detailType: '메신저피싱', signals: [/메신저|카카오톡|카톡|문자/, /가족.*사칭|자녀.*사칭|엄마.*번호.*바뀌|지인.*사칭/] },
  { detailType: '사이버 투자 사기', signals: [/투자|리딩방|수익.*보장/, /입금|송금|출금.*불가|출금.*거부|사기/] },
  { detailType: '직거래사기', signals: [/중고|직거래|당근|번개장터|개인.*거래/, /송금|입금|못.*받|받지.*못|사기|연락.*두절/] },
  { detailType: '게임사기', signals: [/게임|아이템|캐릭터/, /거래|사기|입금|송금/] },
  { detailType: '쇼핑몰사기', signals: [/쇼핑몰|온라인몰/, /결제|입금|미배송|배송되지|사기/] },
  { detailType: '랜섬웨어', signals: [/랜섬웨어|파일.*암호화/, /금전|돈|복구|몸값/] },
  { detailType: '계정도용', signals: [/계정.*(탈취|도용)|로그인.*탈취/] },
  { detailType: '자료유출', signals: [/자료.*유출|데이터.*유출|파일.*유출/, /해킹|침입|탈취/] },
  { detailType: '스미싱', signals: [/문자|sms|스미싱/i, /악성.*앱|악성.*링크|가짜.*링크|apk|소액결제/] },
  { detailType: '파밍', signals: [/파밍|정상.*사이트.*가짜/] },
  { detailType: '메모리해킹', signals: [/메모리해킹/] },
  { detailType: '피싱', signals: [/가짜.*(은행|금융).*사이트|피싱.*사이트/, /비밀번호|인증|정보.*입력/] },
  { detailType: '악성프로그램', signals: [/악성.*(앱|프로그램)/, /설치|실행|감염/] },
  { detailType: '개인·위치정보 침해', signals: [/개인정보|위치정보/, /무단.*(수집|제공)|동의.*없이.*(수집|제공)/] },
]

export function recommendEcrmCrimeType(text: string): EcrmCrimeTypeRecommendation {
  const normalized = text.replace(/\s+/g, ' ').trim()
  const matchedDetailTypes = [...new Set(
    RULES.filter(rule => rule.signals.every(signal => signal.test(normalized))).map(rule => rule.detailType),
  )]
  const detailType = matchedDetailTypes.length === 1 ? matchedDetailTypes[0] : null

  return {
    detailType,
    matchedDetailTypes,
    reason: detailType
      ? '입력 내용에서 이 유형의 특징을 찾았어요. 공식 신고 화면에서 최종 선택하세요.'
      : matchedDetailTypes.length > 1
        ? '여러 유형의 특징이 함께 있어요. 사건의 중심이 되는 유형을 직접 선택하세요.'
        : '현재 정보만으로 공식 세부유형을 좁히기 어려워요. 사건 내용을 확인한 뒤 직접 선택하세요.',
  }
}
