import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import test from 'node:test'

test('공유 메타데이터가 홈 화면 미리보기 이미지를 제공한다', () => {
  const layout = readFileSync(resolve(process.cwd(), 'app/layout.tsx'), 'utf8')
  const previewPath = resolve(process.cwd(), 'public/og-home.png')

  assert.match(layout, /metadataBase: new URL\("https:\/\/finance-sos\.vercel\.app"\)/)
  assert.match(layout, /openGraph:[\s\S]*images:[\s\S]*url: "\/og-home\.png"/)
  assert.match(layout, /twitter:[\s\S]*images: \["\/og-home\.png"\]/)
  assert.ok(existsSync(previewPath), '홈 화면 미리보기 이미지가 있어야 합니다')

  const signature = readFileSync(previewPath).subarray(0, 8)
  assert.deepEqual([...signature], [137, 80, 78, 71, 13, 10, 26, 10])
})
