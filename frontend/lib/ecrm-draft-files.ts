const ECRM_IMAGE_WIDTH = 1600
const ECRM_IMAGE_HEIGHT = 2400
const ECRM_IMAGE_PADDING = 96
const ECRM_IMAGE_LINE_HEIGHT = 42
export const ECRM_IMAGE_MAX_BYTES = 1024 * 1024

function wrapDraftText(
  context: CanvasRenderingContext2D,
  text: string,
  maxWidth: number,
): string[] {
  const wrapped: string[] = []

  text.split('\n').forEach(rawLine => {
    if (!rawLine) {
      wrapped.push('')
      return
    }

    let currentLine = ''
    Array.from(rawLine).forEach(character => {
      const candidate = `${currentLine}${character}`
      if (currentLine && context.measureText(candidate).width > maxWidth) {
        wrapped.push(currentLine.trimEnd())
        currentLine = character.trimStart()
      } else {
        currentLine = candidate
      }
    })
    wrapped.push(currentLine)
  })

  return wrapped
}

function canvasToJpeg(canvas: HTMLCanvasElement, quality: number): Promise<Blob> {
  return new Promise((resolve, reject) => {
    canvas.toBlob(blob => {
      if (blob) resolve(blob)
      else reject(new Error('Draft image generation failed'))
    }, 'image/jpeg', quality)
  })
}

export async function createEcrmDraftImages(text: string): Promise<Blob[]> {
  await document.fonts?.ready
  const measurementCanvas = document.createElement('canvas')
  const measurementContext = measurementCanvas.getContext('2d')
  if (!measurementContext) throw new Error('Canvas is unavailable')

  measurementContext.font = '26px "Noto Sans KR", "Apple SD Gothic Neo", sans-serif'
  const contentWidth = ECRM_IMAGE_WIDTH - ECRM_IMAGE_PADDING * 2
  const lines = wrapDraftText(measurementContext, text, contentWidth)
  const linesPerPage = Math.floor(
    (ECRM_IMAGE_HEIGHT - ECRM_IMAGE_PADDING * 2 - 54) / ECRM_IMAGE_LINE_HEIGHT,
  )
  const totalPages = Math.max(1, Math.ceil(lines.length / linesPerPage))
  const blobs: Blob[] = []

  for (let pageIndex = 0; pageIndex < totalPages; pageIndex += 1) {
    const canvas = document.createElement('canvas')
    canvas.width = ECRM_IMAGE_WIDTH
    canvas.height = ECRM_IMAGE_HEIGHT
    const context = canvas.getContext('2d')
    if (!context) throw new Error('Canvas is unavailable')

    context.fillStyle = '#ffffff'
    context.fillRect(0, 0, canvas.width, canvas.height)
    context.fillStyle = '#0f1923'
    context.font = '26px "Noto Sans KR", "Apple SD Gothic Neo", sans-serif'
    context.textBaseline = 'top'

    const pageLines = lines.slice(pageIndex * linesPerPage, (pageIndex + 1) * linesPerPage)
    pageLines.forEach((line, lineIndex) => {
      context.fillText(
        line,
        ECRM_IMAGE_PADDING,
        ECRM_IMAGE_PADDING + lineIndex * ECRM_IMAGE_LINE_HEIGHT,
      )
    })

    context.fillStyle = '#64748b'
    context.font = '22px "Noto Sans KR", "Apple SD Gothic Neo", sans-serif'
    context.textAlign = 'right'
    context.fillText(
      `금융 SOS 참고 초안 · ${pageIndex + 1}/${totalPages}`,
      ECRM_IMAGE_WIDTH - ECRM_IMAGE_PADDING,
      ECRM_IMAGE_HEIGHT - ECRM_IMAGE_PADDING,
    )

    let blob: Blob | null = null
    for (const quality of [0.92, 0.86, 0.8, 0.72, 0.64, 0.56, 0.48]) {
      const candidate = await canvasToJpeg(canvas, quality)
      if (candidate.size <= ECRM_IMAGE_MAX_BYTES) {
        blob = candidate
        break
      }
    }
    if (!blob) throw new Error('Draft image exceeds ECRM file size limit')
    blobs.push(blob)
  }

  return blobs
}

export async function createDraftPdf(jpegBlobs: Blob[]): Promise<Blob> {
  const { PDFDocument } = await import('pdf-lib')
  const pdfDocument = await PDFDocument.create()
  const pageWidth = 595.28
  const pageHeight = 841.89
  const margin = 32

  for (const blob of jpegBlobs) {
    const jpeg = await pdfDocument.embedJpg(new Uint8Array(await blob.arrayBuffer()))
    const scale = Math.min(
      (pageWidth - margin * 2) / jpeg.width,
      (pageHeight - margin * 2) / jpeg.height,
    )
    const width = jpeg.width * scale
    const height = jpeg.height * scale
    const page = pdfDocument.addPage([pageWidth, pageHeight])
    page.drawImage(jpeg, {
      x: (pageWidth - width) / 2,
      y: (pageHeight - height) / 2,
      width,
      height,
    })
  }

  const bytes = await pdfDocument.save()
  return new Blob([new Uint8Array(bytes).buffer], { type: 'application/pdf' })
}

export function triggerDownload(blob: Blob, filename: string): void {
  const objectUrl = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = objectUrl
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1_000)
}

export function localDateStamp(date: Date): string {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}${month}${day}`
}
