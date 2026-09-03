'use client'

import Image from 'next/image'
import { useEffect, useRef, useState } from 'react'

import styles from './ImagePreviewGallery.module.css'

interface ImagePreviewGalleryProps {
  files: File[]
  onRemove: (index: number) => void
  onReplace: () => void
}

interface PreviewImage {
  file: File
  url: string
}

export default function ImagePreviewGallery({ files, onRemove, onReplace }: ImagePreviewGalleryProps) {
  const [previews, setPreviews] = useState<PreviewImage[]>([])
  const [activePreview, setActivePreview] = useState<PreviewImage | null>(null)
  const dialogRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const nextPreviews = files.map(file => ({ file, url: URL.createObjectURL(file) }))
    setPreviews(nextPreviews)
    setActivePreview(null)

    return () => {
      nextPreviews.forEach(preview => URL.revokeObjectURL(preview.url))
    }
  }, [files])

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return

    if (activePreview && !dialog.open) dialog.showModal()
    if (!activePreview && dialog.open) dialog.close()
  }, [activePreview])

  return (
    <section className={styles.gallery} aria-labelledby="selected-images-title">
      <div className={styles.heading}>
        <div>
          <p className={styles.eyebrow}>선택 완료</p>
          <h3 id="selected-images-title">{files.length}개 사진을 선택했어요</h3>
          <p>사진을 선택하면 원본 비율로 크게 확인할 수 있어요.</p>
        </div>
        <button type="button" className={styles.replaceButton} onClick={onReplace}>
          다른 사진 선택
        </button>
      </div>

      <div className={`${styles.grid} ${files.length === 1 ? styles.singleGrid : ''}`}>
        {previews.map((preview, index) => (
          <article className={styles.card} key={`${preview.file.name}-${preview.file.lastModified}-${index}`}>
            <button
              type="button"
              className={`${styles.imageButton} ${files.length === 1 ? styles.singleImage : ''}`}
              onClick={() => setActivePreview(preview)}
              aria-label={`${index + 1}번째 사진 ${preview.file.name} 크게 보기`}
            >
              <Image
                src={preview.url}
                alt={`선택한 ${index + 1}번째 사진: ${preview.file.name}`}
                width={1200}
                height={900}
                unoptimized
                className={styles.image}
              />
              <span className={styles.orderBadge}>{index + 1}</span>
            </button>
            <div className={styles.caption}>
              <span title={preview.file.name}>{preview.file.name}</span>
              <button
                type="button"
                onClick={() => onRemove(index)}
                aria-label={`${index + 1}번째 사진 ${preview.file.name} 삭제`}
              >
                삭제
              </button>
            </div>
          </article>
        ))}
      </div>

      <dialog
        ref={dialogRef}
        className={styles.dialog}
        aria-labelledby="image-preview-dialog-title"
        onClose={() => setActivePreview(null)}
        onClick={event => {
          if (event.target === event.currentTarget) event.currentTarget.close()
        }}
      >
        {activePreview && (
          <div className={styles.dialogContent}>
            <div className={styles.dialogHeading}>
              <div>
                <p className={styles.eyebrow}>사진 크게 보기</p>
                <h3 id="image-preview-dialog-title">{activePreview.file.name}</h3>
              </div>
              <button type="button" onClick={() => dialogRef.current?.close()} aria-label="사진 크게 보기 닫기">
                닫기
              </button>
            </div>
            <div className={styles.dialogImageWrap}>
              <Image
                src={activePreview.url}
                alt={`확대된 사진: ${activePreview.file.name}`}
                width={1600}
                height={1200}
                unoptimized
                className={styles.dialogImage}
              />
            </div>
          </div>
        )}
      </dialog>
    </section>
  )
}
