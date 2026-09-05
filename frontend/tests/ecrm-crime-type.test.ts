import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import { ECRM_CRIME_CATALOG } from '../lib/ecrm-crime-type.ts'

test('공식 ECRM 신고 화면의 32개 세부유형과 설명을 카탈로그로 보존한다', () => {
  assert.equal(ECRM_CRIME_CATALOG.length, 32)
  assert.equal(ECRM_CRIME_CATALOG[0].detailType, '직거래사기')
  assert.match(ECRM_CRIME_CATALOG[0].description, /중고나라.*번개장터/)
  assert.equal(ECRM_CRIME_CATALOG.at(-1)?.detailType, '카지노게임')
  for (const entry of ECRM_CRIME_CATALOG) {
    assert.ok(entry.category)
    assert.ok(entry.description)
    assert.ok(entry.matchingHints.length > 0)
  }
})

test('카탈로그는 클라이언트에서 규칙 점수로 추천하지 않는다', () => {
  const source = readFileSync(new URL('../lib/ecrm-crime-type.ts', import.meta.url), 'utf8')
  assert.doesNotMatch(source, /recommendEcrmCrimeType|const RULES/)
})
