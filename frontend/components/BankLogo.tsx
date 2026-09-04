import styles from './BankLogo.module.css'

const BANK_MARKS: Array<[string, string, string]> = [
  ['KB국민', 'KB', 'kb'],
  ['신한', '신한', 'shinhan'],
  ['우리', '우리', 'woori'],
  ['하나', '하나', 'hana'],
  ['NH농협', 'NH', 'nh'],
  ['IBK기업', 'IBK', 'ibk'],
  ['SC제일', 'SC', 'sc'],
  ['씨티', 'Citi', 'citi'],
  ['케이뱅크', 'K', 'kbank'],
  ['카카오뱅크', '카카오', 'kakao'],
  ['토스뱅크', 'toss', 'toss'],
  ['새마을금고', 'MG', 'mg'],
  ['신협', '신협', 'cu'],
  ['수협', '수협', 'suhyup'],
  ['부산은행', 'BNK', 'bnk'],
  ['경남은행', 'BNK', 'bnk'],
  ['iM뱅크', 'iM', 'im'],
  ['광주은행', '광주', 'regional'],
  ['전북은행', '전북', 'regional'],
  ['제주은행', '제주', 'regional'],
  ['우체국', '우체국', 'post'],
  ['저축은행', '저축', 'savings'],
]

function bankMark(bank: string): [string, string] {
  const match = BANK_MARKS.find(([name]) => bank.includes(name) || name.includes(bank))
  if (match) return [match[1], match[2]]
  return [bank.trim().slice(0, 2) || '?', 'fallback']
}

export default function BankLogo({ bank }: { bank: string }) {
  const [mark, tone] = bankMark(bank)
  return <span className={`${styles.logo} ${styles[`logo--${tone}`]}`} aria-label={`${bank} 로고`} title={`${bank} 로고`}>{mark}</span>
}
