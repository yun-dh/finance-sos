export interface EcrmCrimeTypeRecommendation {
  category: string | null
  crimeType: string | null
  detailType: string | null
  reason: string
}

const RULES: Array<{ detailType: string; keywords: RegExp; reason: string }> = [
  { detailType: '직거래 사기', keywords: /중고|직거래|당근|번개장터|개인\s*거래/, reason: '개인 간 온라인 거래 정황이 확인됐어요.' },
  { detailType: '쇼핑몰 사기', keywords: /쇼핑몰|온라인몰|주문|미배송|배송되지|상품을 받지/, reason: '온라인 상품 주문·배송 피해 정황이 확인됐어요.' },
  { detailType: '게임 사기', keywords: /게임|아이템|캐릭터|게임\s*계정/, reason: '게임 재화·계정 거래 피해 정황이 확인됐어요.' },
  { detailType: '계정도용', keywords: /계정\s*(탈취|도용)|로그인\s*탈취|비밀번호가?\s*변경/, reason: '온라인 계정이 탈취·도용된 정황이 확인됐어요.' },
  { detailType: '자료유출', keywords: /자료\s*유출|데이터\s*유출|파일\s*유출/, reason: '정보통신망 침해로 자료가 유출된 정황이 확인됐어요.' },
  { detailType: '악성프로그램', keywords: /악성\s*(앱|프로그램)|apk|랜섬웨어/, reason: '악성프로그램 설치·실행 정황이 확인됐어요.' },
]

export function recommendEcrmCrimeType(text: string): EcrmCrimeTypeRecommendation {
  const normalized = text.replace(/\s+/g, ' ').trim()
  const matched = RULES.find(rule => rule.keywords.test(normalized))
  if (!matched) {
    return {
      category: null,
      crimeType: null,
      detailType: null,
      reason: '입력한 정보만으로는 ECRM 범죄유형을 확정하기 어려워요. 공식 화면에서 가장 가까운 유형을 직접 확인해주세요.',
    }
  }

  if (['계정도용', '자료유출'].includes(matched.detailType)) {
    return { category: '정보통신망 침해 범죄', crimeType: '해킹', detailType: matched.detailType, reason: matched.reason }
  }
  if (matched.detailType === '악성프로그램') {
    return { category: '정보통신망 침해 범죄', crimeType: '악성프로그램', detailType: matched.detailType, reason: matched.reason }
  }
  return { category: '정보통신망 이용 범죄', crimeType: '사이버 사기', detailType: matched.detailType, reason: matched.reason }
}
