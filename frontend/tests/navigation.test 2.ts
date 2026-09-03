import assert from 'node:assert/strict'
import test from 'node:test'

import { resetScrollForUploadStep, scrollToPageTop } from '../lib/navigation.ts'

test('화면 전환 시 페이지 스크롤을 최상단으로 초기화한다', () => {
  const calls: Array<{ left: number; top: number; behavior: ScrollBehavior }> = []
  const scrollTarget = {
    scrollTo: (options: ScrollToOptions) => {
      calls.push(options as { left: number; top: number; behavior: ScrollBehavior })
    },
  }

  scrollToPageTop(scrollTarget)

  assert.deepEqual(calls, [{ left: 0, top: 0, behavior: 'auto' }])
})

test('자료 입력 단계로 전환할 때도 페이지 스크롤을 최상단으로 초기화한다', () => {
  const calls: ScrollToOptions[] = []
  const scrollTarget = {
    scrollTo: (options: ScrollToOptions) => {
      calls.push(options)
    },
  }

  resetScrollForUploadStep(scrollTarget)

  assert.deepEqual(calls, [{ left: 0, top: 0, behavior: 'auto' }])
})
