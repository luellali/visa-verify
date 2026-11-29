import { useEffect, useRef, useState } from "react"
import { getAccessToken } from "@/lib/supabase"

async function toWav(blob: Blob): Promise<Blob> {
  const context = new AudioContext()
  try {
    const decoded = await context.decodeAudioData(await blob.arrayBuffer())
    const frames = Math.ceil(decoded.duration * 16000)
    if (!frames || frames > 90 * 16000) throw new Error("录音需在 90 秒以内。")
    const offline = new OfflineAudioContext(1, frames, 16000)
    const source = offline.createBufferSource()
    source.buffer = decoded
    source.connect(offline.destination)
    source.start()
    const samples = (await offline.startRendering()).getChannelData(0)
    const buffer = new ArrayBuffer(44 + samples.length * 2)
    const view = new DataView(buffer)
    const write = (offset: number, text: string) =>
      [...text].forEach((c, i) => view.setUint8(offset + i, c.charCodeAt(0)))
    write(0, "RIFF")
    view.setUint32(4, 36 + samples.length * 2, true)
    write(8, "WAVE")
    write(12, "fmt ")
    view.setUint32(16, 16, true)
    view.setUint16(20, 1, true)
    view.setUint16(22, 1, true)
    view.setUint32(24, 16000, true)
    view.setUint32(28, 32000, true)
    view.setUint16(32, 2, true)
    view.setUint16(34, 16, true)
    write(36, "data")
    view.setUint32(40, samples.length * 2, true)
    samples.forEach((sample, i) => {
      const s = Math.max(-1, Math.min(1, sample))
      view.setInt16(44 + i * 2, s < 0 ? s * 32768 : s * 32767, true)
    })
    return new Blob([buffer], { type: "audio/wav" })
  } finally {
    await context.close()
  }
}

export function VoiceRecorder({
  applicationId,
  onDraft,
}: {
  applicationId: string
  onDraft: (text: string) => void
}) {
  const recorder = useRef<MediaRecorder | null>(null)
  const stream = useRef<MediaStream | null>(null)
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const [recording, setRecording] = useState(false)
  const [working, setWorking] = useState(false)
  const [clip, setClip] = useState<Blob | null>(null)
  const [draft, setDraft] = useState("")
  const [error, setError] = useState("")
  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current)
      if (recorder.current && recorder.current.state !== "inactive")
        recorder.current.stop()
      stream.current?.getTracks().forEach((track) => track.stop())
    },
    [],
  )
  const start = async () => {
    setError("")
    try {
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder)
        throw new Error("当前浏览器不支持录音。")
      const media = await navigator.mediaDevices.getUserMedia({ audio: true })
      stream.current = media
      const next = new MediaRecorder(media)
      const chunks: Blob[] = []
      next.ondataavailable = (event) => {
        if (event.data.size) chunks.push(event.data)
      }
      next.onstop = () => {
        if (timer.current) clearTimeout(timer.current)
        media.getTracks().forEach((track) => track.stop())
        setClip(
          chunks.length ? new Blob(chunks, { type: next.mimeType }) : null,
        )
        setRecording(false)
      }
      recorder.current = next
      setClip(null)
      setDraft("")
      next.start()
      setRecording(true)
      timer.current = setTimeout(() => {
        if (next.state !== "inactive") next.stop()
      }, 89000)
    } catch (e) {
      stream.current?.getTracks().forEach((track) => track.stop())
      setError(
        e instanceof Error && e.name === "NotAllowedError"
          ? "未获得麦克风权限，请在浏览器设置中允许后重试。"
          : "无法启动录音，请检查浏览器和麦克风。",
      )
    }
  }
  const transcribe = async () => {
    if (!clip) return
    setWorking(true)
    setError("")
    try {
      const wav = await toWav(clip)
      const form = new FormData()
      form.append("audio", wav, "recording.wav")
      const response = await fetch(
        `${import.meta.env.VITE_API_URL ?? ""}/api/v1/visa/applications/${applicationId}/transcriptions`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${await getAccessToken()}`,
          },
          body: form,
        },
      )
      if (!response.ok)
        throw new Error(
          response.status === 503
            ? "本机语音服务未就绪，请稍后重试。"
            : "转写失败，请重录后重试。",
        )
      const result = (await response.json()) as { text: string }
      setDraft(result.text || "")
      if (!result.text) setError("没有识别到语音，请重录。")
    } catch (e) {
      setError(e instanceof Error ? e.message : "转写失败，请重试。")
    } finally {
      setWorking(false)
    }
  }
  return (
    <div className="space-y-2 rounded-xl border p-3">
      <p>
        语音说明{" "}
        <span className="text-xs text-muted-foreground">
          录音仅发送到本机转写；确认前不会保存到申请。
        </span>
      </p>
      {error && (
        <p role="alert" className="text-red-700">
          {error}
        </p>
      )}
      <div className="flex gap-3">
        {recording ? (
          <button
            type="button"
            onClick={() => recorder.current?.stop()}
            className="text-emerald-700"
          >
            结束录音
          </button>
        ) : (
          <button
            type="button"
            disabled={working}
            onClick={start}
            className="text-emerald-700"
          >
            {clip ? "重新录音" : "开始录音"}
          </button>
        )}
        {clip && !recording && (
          <button
            type="button"
            disabled={working}
            onClick={transcribe}
            className="text-emerald-700"
          >
            {working ? "正在转写…" : "转写录音"}
          </button>
        )}
      </div>
      {draft && (
        <>
          <textarea
            aria-label="转写草稿"
            className="min-h-24 w-full rounded-lg border p-2"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <button
            type="button"
            onClick={() => onDraft(draft)}
            className="text-emerald-700"
          >
            确认文字并填入输入框
          </button>
        </>
      )}
    </div>
  )
}
