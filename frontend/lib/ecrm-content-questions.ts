export interface EcrmContentQuestion {
  id: string
  label: string
  placeholder: string
}

const QUESTIONS: Record<string, EcrmContentQuestion[]> = {
  '직거래 사기': [
    { id: 'trade_item', label: '어떤 물건을 거래하려 했나요?', placeholder: '예: 중고 노트북' },
    { id: 'trade_promise', label: '상대방은 무엇을 약속했나요?', placeholder: '예: 입금 후 택배로 보내겠다고 했어요' },
    { id: 'trade_outcome', label: '거래 후 어떤 일이 있었나요?', placeholder: '예: 물건을 받지 못했고 연락이 끊겼어요' },
  ],
  '쇼핑몰 사기': [
    { id: 'order_item', label: '주문한 상품과 쇼핑몰은 무엇인가요?', placeholder: '상품명·쇼핑몰 이름·URL' },
    { id: 'delivery_promise', label: '배송이나 환불을 어떻게 약속했나요?', placeholder: '상대방이 안내한 배송·환불 내용' },
    { id: 'delivery_outcome', label: '결제 후 어떤 일이 있었나요?', placeholder: '미배송·환불 거부 등 확인된 사실' },
  ],
  '게임 사기': [
    { id: 'game_item', label: '어떤 게임·아이템·계정을 거래했나요?', placeholder: '게임명과 거래 대상' },
    { id: 'game_promise', label: '상대방은 무엇을 약속했나요?', placeholder: '거래 조건과 약속' },
    { id: 'game_outcome', label: '거래 후 어떤 일이 있었나요?', placeholder: '아이템 미전달·계정 탈취 등 확인된 사실' },
  ],
  '로맨스스캠': [
    { id: 'romance_contact', label: '언제 어떤 경로로 알게 되었나요?', placeholder: '처음 연락한 시기와 앱·SNS' },
    { id: 'romance_identity', label: '상대방은 자신을 누구라고 소개했나요?', placeholder: '상대방이 직접 밝힌 정보' },
    { id: 'romance_reason', label: '돈을 요구한 이유와 약속한 대가는 무엇인가요?', placeholder: '확인한 요구와 약속' },
  ],
  '계정도용': [
    { id: 'account_name', label: '도용된 계정은 무엇인가요?', placeholder: '서비스명·아이디' },
    { id: 'account_change', label: '언제 어떤 계정 변화를 확인했나요?', placeholder: '로그인 불가·비밀번호 변경 등' },
  ],
  '자료유출': [
    { id: 'leaked_data', label: '어떤 자료가 유출되었나요?', placeholder: '확인된 개인정보·파일 등' },
    { id: 'leak_route', label: '어떤 경로로 유출 사실을 알게 되었나요?', placeholder: '확인된 경위만 입력' },
  ],
  '악성프로그램': [
    { id: 'malware_app', label: '어떤 앱·파일을 설치하거나 실행했나요?', placeholder: '앱 이름·파일명·설치 경로' },
    { id: 'malware_effect', label: '설치 후 어떤 이상이 있었나요?', placeholder: '권한 허용·화면 공유·기기 이상 등' },
  ],
}

export function getEcrmContentQuestions(detailType: string | null): EcrmContentQuestion[] {
  return detailType ? QUESTIONS[detailType] ?? [] : []
}
