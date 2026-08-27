interface ScrollTarget {
  scrollTo(options: ScrollToOptions): void
}

export function scrollToPageTop(target: ScrollTarget = window): void {
  target.scrollTo({ left: 0, top: 0, behavior: 'auto' })
}

export function resetScrollForUploadStep(target: ScrollTarget = window): void {
  scrollToPageTop(target)
}
