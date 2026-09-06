export interface EcrmPreparationGuide {
  label: string
  questions: string[]
  required: string[]
  recommended: string[]
}

export const ECRM_PREPARATION_GUIDES: Record<string, EcrmPreparationGuide> = {
  direct_trade: {
    label: '직거래·중고거래 사기',
    questions: ['거래 게시물·상품 URL은 무엇인가요?', '판매자 아이디·연락처·계좌번호는 무엇인가요?', '대금을 보낸 일시와 금액은 얼마인가요?', '배송·환불 약속과 실제 진행은 어떻게 달랐나요?'],
    required: ['거래 게시물·상품 페이지 URL', '판매자 아이디·연락처·계좌번호', '이체확인증·거래내역', '배송·환불 관련 기록'],
    recommended: ['거래 대화 전체', '판매자 프로필·게시물 캡처', '배송조회·운송장 기록'],
  },
  shopping_mall: {
    label: '쇼핑몰 사기',
    questions: ['쇼핑몰 이름과 접속 URL은 무엇인가요?', '주문·결제 일시와 금액·수단은 무엇인가요?', '주문·배송·환불 상태는 어떻게 되나요?', '사업자 정보나 고객센터와 주고받은 내용이 있나요?'],
    required: ['쇼핑몰 URL·상호', '주문·결제 내역', '배송·환불 요청 기록', '사업자·고객센터 정보'],
    recommended: ['상품 페이지·주문 화면 캡처', '쇼핑몰 공지·약관', '문의·통화 기록'],
  },
  game: {
    label: '게임 사기',
    questions: ['게임명·서버·캐릭터 또는 계정 정보는 무엇인가요?', '어떤 아이템·계정 거래를 약속했나요?', '대금·계정·아이템을 언제 어떻게 주고받았나요?', '상대방이 계정을 회수하거나 연락을 끊었나요?'],
    required: ['게임명·서버·캐릭터·상대방 ID', '거래 약속이 담긴 대화', '결제·송금 또는 계정 전달 기록', '피해가 발생한 과정'],
    recommended: ['거래 게시글·프로필 캡처', '게임 로그·아이템 이동 기록', '상대방의 추가 연락 기록'],
  },
  romance_scam: {
    label: '온라인 관계형 사기·로맨스스캠',
    questions: ['처음 접촉한 경로와 관계가 이어진 기간은 언제인가요?', '상대방 프로필·계정·사용한 연락처는 무엇인가요?', '어떤 명목으로 언제 얼마를 요구했나요?', '송금·정보 전달 뒤 상대방의 반응은 어땠나요?'],
    required: ['시간순 대화 원본', '상대방 프로필·계정·연락처', '송금·결제 내역', '돈을 요구한 명목과 약속 내용'],
    recommended: ['상대방 사진·프로필 변경 기록', '통화·영상통화 기록', '추가 요구·환불 약속 기록'],
  },
  phishing: {
    label: '기관사칭·피싱형 사기',
    questions: ['상대방이 사칭한 기관과 연락처는 무엇인가요?', '통화·문자·메신저 흐름을 시간순으로 정리했나요?', '송금·정보 입력·앱 설치 중 실제로 한 행동은 무엇인가요?', '추가 연락·송금 요구나 현재 피해가 더 있나요?'],
    required: ['발신번호·상대방 계정', '통화·문자·메신저 원본', '송금·결제·정보 입력 기록', '앱 설치·원격제어 등 실제 행동'],
    recommended: ['통화 녹음·통화내역', '문자·메신저 캡처', '상대방이 보낸 URL·앱 이름'],
  },
  hacking: {
    label: '계정·기기 침해형 피해',
    questions: ['의심 링크·앱·첨부파일을 언제 사용했나요?', '어떤 기기·계정·금융앱에 이상이 생겼나요?', '비밀번호·인증번호·신분증 등 전달한 정보가 있나요?', '비밀번호 변경·앱 삭제·기기 점검 등 현재 조치는 무엇인가요?'],
    required: ['의심 URL·앱 이름', '침해가 시작된 시각', '기기·계정 이상 화면', '비밀번호 변경·차단 등 조치 내역'],
    recommended: ['문자·메일 원본', '로그인 알림·거래 알림', '보안 프로그램 검사 결과'],
  },
  other: {
    label: '기타 사이버사기',
    questions: ['누가 연락했고 어떤 경로였나요?', '무엇을 요구받았고 실제로 무엇을 했나요?', '접촉·행동이 발생한 시각과 금액·장소는 언제인가요?', '대화·거래 등 원본 자료를 무엇을 보관했나요?'],
    required: ['접촉·행동 일시와 경로', '상대방 정보', '피해 또는 의심 경위의 시간순 정리', '대화·거래 등 원본 자료'],
    recommended: ['통화·문자·메신저 기록', 'URL·프로필 캡처', '추가 연락·피해구제 기록'],
  },
}

export function guideForEcrmDetail(detailType: string | null): EcrmPreparationGuide | null {
  if (!detailType) return null
  if (['직거래사기'].includes(detailType)) return ECRM_PREPARATION_GUIDES.direct_trade
  if (detailType === '쇼핑몰사기') return ECRM_PREPARATION_GUIDES.shopping_mall
  if (detailType === '게임사기') return ECRM_PREPARATION_GUIDES.game
  if (['로맨스스캠', '조건만남 사기', '사이버 투자 사기'].includes(detailType)) return ECRM_PREPARATION_GUIDES.romance_scam
  if (['피싱', '파밍', '스미싱', '몸캠피싱', '메신저피싱'].includes(detailType)) return ECRM_PREPARATION_GUIDES.phishing
  if (['컴퓨터 등 사용사기', '메모리해킹', '단순침입', '계정도용', '자료유출', '자료훼손', '서비스거부공격', '랜섬웨어', '악성프로그램'].includes(detailType)) return ECRM_PREPARATION_GUIDES.hacking
  return ECRM_PREPARATION_GUIDES.other
}
