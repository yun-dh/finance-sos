export type CurrencyCode = 'KRW' | 'USD' | 'JPY' | 'CNY' | 'EUR'

export interface CurrencyOption {
  code: CurrencyCode
  label: string
  symbol: string
  suffix: string
}

export const CURRENCY_OPTIONS: readonly CurrencyOption[] = [
  { code: 'KRW', label: '원화 (KRW)', symbol: '₩', suffix: '원' },
  { code: 'USD', label: '미국 달러 (USD)', symbol: '$', suffix: '' },
  { code: 'JPY', label: '일본 엔 (JPY)', symbol: '¥', suffix: '' },
  { code: 'CNY', label: '중국 위안 (CNY)', symbol: '元', suffix: '' },
  { code: 'EUR', label: '유로 (EUR)', symbol: '€', suffix: '' },
]

const CURRENCY_BY_CODE = Object.fromEntries(
  CURRENCY_OPTIONS.map(option => [option.code, option]),
) as Record<CurrencyCode, CurrencyOption>

export function formatAmountInput(value: string): string {
  const digits = value.replace(/\D/g, '').replace(/^0+(?=\d)/, '')
  return digits.replace(/\B(?=(\d{3})+(?!\d))/g, ',')
}

export function formatCurrencyAmount(value: string, currency: CurrencyCode): string {
  const amount = formatAmountInput(value)
  if (!amount) return ''
  const option = CURRENCY_BY_CODE[currency] ?? CURRENCY_BY_CODE.KRW
  if (option.code === 'KRW') return `${amount}${option.suffix}`
  return `${option.symbol}${amount}`
}

export function currencyOption(code: CurrencyCode): CurrencyOption {
  return CURRENCY_BY_CODE[code] ?? CURRENCY_BY_CODE.KRW
}

export function uniqueNonEmptyLines(lines: string[]): string[] {
  return [...new Set(lines.map(line => line.trim()).filter(Boolean))]
}
