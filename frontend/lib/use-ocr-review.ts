'use client'

import { useEffect, useRef, useState } from 'react'
import { requestOCRReview } from './api'

interface Review {
  text: string
  cleanedText: string
  original: string
  message: string
  status: string
  ready: boolean
  loading: boolean
}
interface InitialReview {
  files: File[]
  ocrText: string
  ocrReviewed?: boolean
  ocrOriginalText?: string
}

export function useOCRReview(files: File[], initialData: InitialReview) {
  const initial = useRef(initialData)
  const [attempt, setAttempt] = useState(0)
  const [review, setReview] = useState<Review>({
    text: initialData.ocrText,
    cleanedText: initialData.ocrText,
    original: initialData.ocrOriginalText ?? initialData.ocrText,
    message: initialData.ocrReviewed ? '확인한 내용이에요. 필요하면 다시 수정해주세요.' : '',
    status: initialData.ocrReviewed ? 'reviewed' : 'not_requested',
    ready: Boolean(initialData.ocrReviewed),
    loading: false,
  })

  useEffect(() => {
    if (!files.length) {
      setReview({ text: '', cleanedText: '', original: '', message: '', status: 'not_requested', ready: false, loading: false })
      return
    }
    if (files === initial.current.files && initial.current.ocrReviewed && attempt === 0) return
    const controller = new AbortController()
    let active = true
    const timeout = window.setTimeout(() => controller.abort(), 120000)
    setReview({ text: '', cleanedText: '', original: '', message: '', status: 'loading', ready: false, loading: true })
    void requestOCRReview(files, controller.signal).then(result => {
      if (!active) return
      const outline = result.outline_text?.trim() || result.review_text
      setReview({
        text: outline,
        cleanedText: result.review_text,
        original: result.combined_text,
        message: result.refinement_message,
        status: result.refinement_status,
        ready: true,
        loading: false,
      })
    }).catch(error => {
      if (!active) return
      setReview({
        text: '', cleanedText: '', original: '', status: 'error', ready: true, loading: false,
        message: controller.signal.aborted
          ? '이미지를 읽는 시간이 너무 오래 걸려요. 다시 시도하거나 내용을 직접 입력해주세요.'
          : error instanceof Error && error.message !== 'Failed to fetch'
            ? error.message
            : 'OCR 서버에 연결하지 못했어요. 다시 시도하거나 내용을 직접 입력해주세요.',
      })
    }).finally(() => window.clearTimeout(timeout))
    return () => {
      active = false
      window.clearTimeout(timeout)
      controller.abort()
    }
  }, [files, attempt])

  return {
    ...review,
    reset: () => setReview({ text: '', cleanedText: '', original: '', message: '', status: 'not_requested', ready: false, loading: false }),
    edit: (text: string) => setReview(current => ({ ...current, text })),
    retry: () => {
      setReview(current => ({ ...current, ready: false, loading: true }))
      setAttempt(current => current + 1)
    },
  }
}
