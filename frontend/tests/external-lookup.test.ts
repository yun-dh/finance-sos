import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import { getExternalLookupStatusLabel } from '../lib/analysis-flow.ts'
import * as analysisFlow from '../lib/analysis-flow.ts'

const pageSource = readFileSync(
  new URL('../app/page.tsx', import.meta.url),
  'utf8',
)
const analysisFlowSource = readFileSync(
  new URL('../lib/analysis-flow.ts', import.meta.url),
  'utf8',
)

test('외부 조회 상태를 안전 단정 없이 사용자 문구로 변환한다', () => {
  assert.equal(getExternalLookupStatusLabel('official_match', 'local_registry'), '공식 대표번호와 일치해요')
  assert.equal(getExternalLookupStatusLabel('official_match', 'naver_official_domain'), 'NAVER 검색에서 공식 도메인을 확인했어요')
  assert.equal(getExternalLookupStatusLabel('detected'), '위험 URL이 확인됐어요')
  assert.equal(getExternalLookupStatusLabel('not_detected'), '알려진 위험 목록에서 발견되지 않았어요')
  assert.equal(getExternalLookupStatusLabel('mentions_found'), '공개 검색 정황이 발견됐어요')
  assert.equal(getExternalLookupStatusLabel('no_public_mentions'), '공개 검색에서 관련 문서를 찾지 못했어요')
  assert.equal(getExternalLookupStatusLabel('unavailable'), '외부 조회를 완료하지 못했어요')
})

test('결과 화면이 외부 조회 결과와 provider 출처를 표시한다', () => {
  assert.match(pageSource, /external_lookup/)
  assert.match(pageSource, /외부 안전성 조회/)
  assert.match(analysisFlowSource, /공개 검색 정황이 발견됐어요/)
  assert.match(pageSource, /Google Web Risk/)
  assert.match(pageSource, /NAVER 검색 API/)
})

test('금융회사 연락처와 은행 후보 API가 프런트 API 레이어에 등록되어 있다', () => {
  const apiSource = readFileSync(new URL('../lib/api.ts', import.meta.url), 'utf8')
  assert.match(apiSource, /\/api\/bank-candidates/)
  assert.match(apiSource, /\/api\/institution-contact/)
  assert.match(apiSource, /InstitutionContact/)
})

test('외부 조회를 시도했다면 빈 결과와 요청 실패 상태도 숨기지 않는다', () => {
  const getViewState = (
    analysisFlow as unknown as {
      getExternalLookupViewState?: (input: {
        requested: boolean
        analysisFailed: boolean
        lookup?: {
          consented: boolean
          urls: unknown[]
          phones: unknown[]
        }
      }) => string
    }
  ).getExternalLookupViewState

  assert.ok(getViewState)
  assert.equal(getViewState({
    requested: true,
    analysisFailed: false,
    lookup: { consented: true, urls: [], phones: [] },
  }), 'no_targets')
  assert.equal(getViewState({
    requested: true,
    analysisFailed: true,
  }), 'failed')
  assert.equal(getViewState({
    requested: true,
    analysisFailed: false,
    lookup: { consented: true, urls: [], phones: [{}] },
  }), 'results')
  assert.equal(getViewState({
    requested: false,
    analysisFailed: false,
  }), 'hidden')
})

test('외부 조회 빈 결과와 실패 상태를 사용자에게 구분해 설명한다', () => {
  const getViewMessage = (
    analysisFlow as unknown as {
      getExternalLookupViewMessage?: (state: string) => {
        title: string
        description: string
      } | null
    }
  ).getExternalLookupViewMessage

  assert.ok(getViewMessage)
  assert.deepEqual(getViewMessage('no_targets'), {
    title: '조회 가능한 URL이나 전화번호를 찾지 못했어요',
    description: '직접 입력한 값이나 이미지에서 조회 가능한 형식을 확인하지 못했어요. 입력값을 확인한 뒤 다시 시도해주세요.',
  })
  assert.deepEqual(getViewMessage('failed'), {
    title: '외부 조회를 완료하지 못했어요',
    description: '입력한 URL이나 전화번호를 외부 서비스에서 확인하지 못했어요. 잠시 후 다시 시도해주세요.',
  })
  assert.equal(getViewMessage('results'), null)
})
