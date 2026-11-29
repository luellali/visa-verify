import { useEffect, useRef, useState } from "react"
import * as pdfjs from "pdfjs-dist"
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url"

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl

export type EvidenceBlock = {
  id: string
  text: string
  page: number
  rect: { x: number; y: number; width: number; height: number }
}

export function EvidencePreview({
  url,
  type,
  selected,
}: {
  url: string
  type: string
  selected: EvidenceBlock | null
}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [error, setError] = useState("")
  const page = selected?.page ?? 1
  useEffect(() => {
    if (type !== "application/pdf") return
    let cancelled = false
    let task: ReturnType<typeof pdfjs.getDocument> | undefined
    let render: { cancel: () => void } | undefined
    setError("")
    async function draw() {
      try {
        const bytes = await (await fetch(url)).arrayBuffer()
        if (cancelled) return
        task = pdfjs.getDocument({ data: bytes })
        const pdf = await task.promise
        const pdfPage = await pdf.getPage(page)
        if (cancelled || !canvas.current) return
        const viewport = pdfPage.getViewport({ scale: 1.5 })
        const target = canvas.current
        target.width = viewport.width
        target.height = viewport.height
        const context = target.getContext("2d")
        if (!context) throw new Error("Canvas is unavailable")
        const rendered = pdfPage.render({
          canvas: target,
          canvasContext: context,
          viewport,
        })
        render = rendered
        await rendered.promise
      } catch {
        if (!cancelled) setError("无法显示此页，请下载原件查看。")
      }
    }
    void draw()
    return () => {
      cancelled = true
      render?.cancel()
      void task?.destroy()
    }
  }, [url, type, page])

  return (
    <div>
      <p className="mb-2 text-xs text-muted-foreground">
        第 {page} 页 · 位置由解析服务提供，请以原件为准。
      </p>
      {error && <p role="alert">{error}</p>}
      <div className="relative inline-block w-full overflow-hidden rounded-lg border leading-none">
        {type.startsWith("image/") ? (
          <img src={url} alt="材料预览" className="block w-full" />
        ) : (
          <canvas ref={canvas} className="block w-full" />
        )}
        {selected && (
          <span
            aria-label="选中的原文位置"
            className="pointer-events-none absolute border-2 border-amber-500 bg-yellow-300/40"
            style={{
              left: `${selected.rect.x * 100}%`,
              top: `${selected.rect.y * 100}%`,
              width: `${selected.rect.width * 100}%`,
              height: `${selected.rect.height * 100}%`,
            }}
          />
        )}
      </div>
    </div>
  )
}
