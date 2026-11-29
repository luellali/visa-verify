import { createFileRoute } from "@tanstack/react-router"
import { useCallback, useEffect, useRef, useState } from "react"
import {
  EvidencePreview,
  type EvidenceBlock,
} from "@/components/Visa/EvidencePreview"
import { VoiceRecorder } from "@/components/Visa/VoiceRecorder"
import { getAccessToken } from "@/lib/supabase"

export const Route = createFileRoute("/_layout/")({ component: VisaWorkspace })

type Application = { id: string; title: string; input_version: number }
type Message = { id: string; role: "user" | "assistant"; content: string }
type Fact = {
  id: string
  key: string
  value: string
  source_type: string
  source_ref: string | null
  supersedes_id: string | null
}
type Issue = {
  id: string
  title: string
  description: string
  evidence_ref: string | null
  rule_key: string | null
  category: "explanation" | "discrepancy" | "evidence"
  status: string
}
type Clarification = { id: string; issue_id: string; content: string }
type IssueDocument = { id: string; issue_id: string; document_id: string }
type IssueEvent = {
  id: string
  issue_id: string
  action: string
  reason: string | null
}
type Document = {
  id: string
  filename: string
  media_type: string
  size_bytes: number
  parse_status: string
  category: string
  subject: string
  supersedes_document_id: string | null
  is_current: boolean
}
type Suggestion = {
  key: string
  value: string
  quote: string
  source_message_id: string
}
type DocumentSuggestion = {
  key: string
  value: string
  block_id: string
  quote: string
}
type DocumentSource = {
  document_id: string
  parse_job_id: string
  block_id: string
}
function documentSource(fact: Fact): DocumentSource | null {
  if (fact.source_type !== "confirmed_document_suggestion" || !fact.source_ref)
    return null
  try {
    const source = JSON.parse(fact.source_ref) as DocumentSource
    return source.document_id && source.parse_job_id && source.block_id
      ? source
      : null
  } catch {
    return null
  }
}
const suggestionKeys: Record<string, string> = {
  访问目的: "访问目的",
  行程时长: "行程时长",
  停留时间: "行程时长",
  停留时长: "行程时长",
  职业: "职业",
  费用承担: "费用承担",
  费用来源: "费用承担",
  费用支付来源: "费用承担",
}
const clarificationFields: Record<string, string> = {
  "basic:purpose": "访问目的",
  "basic:duration": "行程时长",
  "basic:payer": "费用承担",
  "context:sponsor-relationship-v1": "资助人与关系",
  "context:sponsor-support-v1": "资助范围",
  "context:employment-income-v1": "收入来源及周期",
  "context:own-funds-source-v1": "本人资金来源",
  "context:travel-budget-v1": "旅行预算及币种",
  "context:refusal-status-v1": "是否曾被拒签",
  "context:refusal-details-v1": "拒签经历说明",
  "context:travel-history-v1": "过往旅行情况",
  "context:minor-travel-party-v1": "同行方式",
  "context:minor-consent-v1": "监护人同意情况",
}
type ParseJob = {
  id: string
  status: string
  result?: { json_content?: { texts?: { text?: string }[] } }
}
type ExportSnapshot = { id: string; input_version: number; created_at: string }
type ReviewRun = {
  id: string
  input_version: number
  scope: string
  created_at: string
}
type Detail = {
  unconfirmed_source_facts: number
  review_modules: { key: string; label: string; status: string }[]
  reviews: ReviewRun[]
  storage_provider: "local" | "supabase"
  application: Application
  messages: Message[]
  facts: Fact[]
  issues: Issue[]
  clarifications: Clarification[]
  issue_documents: IssueDocument[]
  issue_events: IssueEvent[]
  documents: Document[]
  exports: ExportSnapshot[]
  metrics: {
    knowledge: number | null
    simulation: number | null
    stale: boolean
    updated_at: string | null
    knowledge_detail: {
      reason: string
      scope?: string
      checkpoints?: { name: string; status: string }[]
    }
    simulation_detail: { reason: string }
  }
}

async function request<T>(path: string, body?: unknown): Promise<T> {
  const token = await getAccessToken()
  const response = await fetch(
    `${import.meta.env.VITE_API_URL ?? ""}/api/v1/visa${path}`,
    {
      method: body === undefined ? "GET" : "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    },
  )
  if (!response.ok)
    throw new Error(
      response.status === 401
        ? "登录状态已失效，请点击右上角“退出登录”，然后重新登录。"
        : `请求失败（${response.status}），请稍后重试。`,
    )
  return response.json() as Promise<T>
}

function VisaWorkspace() {
  const [applications, setApplications] = useState<Application[]>([])
  const [detail, setDetail] = useState<Detail | null>(null)
  const [tab, setTab] = useState<"沟通" | "材料" | "档案" | "待办" | "复核">(
    "沟通",
  )
  const [input, setInput] = useState("")
  const [factKey, setFactKey] = useState("访问目的")
  const [issueType, setIssueType] = useState("explanation")
  const [exportSelection, setExportSelection] = useState<string[]>([])
  const [issueDocument, setIssueDocument] = useState<Record<string, string>>({})
  const [documentMetadata, setDocumentMetadata] = useState<
    Record<string, { category: string; subject: string }>
  >({})
  const [versionChoice, setVersionChoice] = useState<Record<string, string>>({})
  const [error, setError] = useState("")
  const [parseText, setParseText] = useState("")
  const [preview, setPreview] = useState<{
    url: string
    name: string
    type: string
    documentId: string
    parseJobId?: string
  } | null>(null)
  const [evidence, setEvidence] = useState<EvidenceBlock[]>([])
  const [evidenceTotal, setEvidenceTotal] = useState(0)
  const [selectedEvidence, setSelectedEvidence] =
    useState<EvidenceBlock | null>(null)
  const [documentConsent, setDocumentConsent] = useState(false)
  const [documentSuggestions, setDocumentSuggestions] = useState<
    DocumentSuggestion[]
  >([])
  const [documentJob, setDocumentJob] = useState("")
  const [documentTruncated, setDocumentTruncated] = useState(false)
  const [aiConsent, setAiConsent] = useState(false)
  const [chatConsent, setChatConsent] = useState(false)
  const [cloudConsent, setCloudConsent] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadStatus, setUploadStatus] = useState<string[]>([])
  const [retryUploadFiles, setRetryUploadFiles] = useState<File[]>([])
  const [uploadApplicationId, setUploadApplicationId] = useState<string | null>(
    null,
  )
  const uploadController = useRef<AbortController | null>(null)
  const [suggestions, setSuggestions] = useState<Suggestion[]>([])
  const [busy, setBusy] = useState(false)
  const refreshList = useCallback(
    async () => setApplications(await request<Application[]>("/applications")),
    [],
  )
  const open = useCallback(
    async (id: string) =>
      setDetail(await request<Detail>(`/applications/${id}`)),
    [],
  )
  useEffect(() => {
    refreshList().catch((e: Error) => setError(e.message))
  }, [refreshList])
  useEffect(() => {
    setExportSelection([])
  }, [detail?.application.id])
  useEffect(
    () => () => {
      if (preview) URL.revokeObjectURL(preview.url)
    },
    [preview],
  )
  const act = async (action: () => Promise<void>) => {
    setBusy(true)
    setError("")
    try {
      await action()
    } catch (e) {
      setError(e instanceof Error ? e.message : "操作失败")
    } finally {
      setBusy(false)
    }
  }
  const create = () =>
    act(async () => {
      const app = await request<Application>("/applications", {
        destination: "GB",
      })
      await refreshList()
      await open(app.id)
    })
  const send = () =>
    act(async () => {
      if (!detail || !input.trim()) return
      const base = `/applications/${detail.application.id}`
      if (tab === "沟通") {
        if (!chatConsent)
          throw new Error("请先勾选同意发送对话文字给 DeepSeek，才能获取回复。")
        const message = await request<Message>(`${base}/messages`, {
          content: input.trim(),
        })
        setInput("")
        setChatConsent(false)
        setDetail((current) =>
          current && current.application.id === detail.application.id
            ? { ...current, messages: [...current.messages, message] }
            : current,
        )
        try {
          await request(`${base}/chat-replies`, {
            message_id: message.id,
            consent_to_send_messages_to_deepseek: true,
          })
        } catch {
          await open(detail.application.id)
          throw new Error(
            "消息已保存，但 AI 暂时无法回复。请稍后勾选同意并点击“重试回复”。",
          )
        }
      }
      if (tab === "档案") {
        const previous = detail.facts
          .filter((f) => f.key === factKey)
          .slice(-1)[0]
        await request(`${base}/facts`, {
          key: factKey,
          value: input.trim(),
          supersedes_id: previous?.id ?? null,
        })
      }
      if (tab === "待办")
        await request(`${base}/issues`, {
          category: issueType,
          title: input.trim(),
        })
      setInput("")
      await open(detail.application.id)
    })
  const retryChat = (message: Message) =>
    act(async () => {
      if (!detail) return
      if (!chatConsent) throw new Error("请先勾选同意发送对话文字给 DeepSeek。")
      setChatConsent(false)
      await request(`/applications/${detail.application.id}/chat-replies`, {
        message_id: message.id,
        consent_to_send_messages_to_deepseek: true,
      })
      await open(detail.application.id)
    })
  const upload = async (files: File[]) => {
    if (!detail || !files.length || uploadController.current) return
    if (files.length > 20) {
      setError("一次最多选择 20 份材料，请分批上传。")
      return
    }
    if (detail.storage_provider === "supabase" && !cloudConsent) {
      setError("请先同意本次上传到 Supabase。")
      return
    }
    const applicationId = detail.application.id
    setUploadApplicationId(applicationId)
    const useCloud = detail.storage_provider === "supabase"
    const controller = new AbortController()
    uploadController.current = controller
    setUploading(true)
    setError("")
    setCloudConsent(false)
    setRetryUploadFiles([])
    const retryFiles: File[] = []
    const update = (index: number, status: string) =>
      setUploadStatus((current) =>
        current.map((item, i) =>
          i === index ? `${files[i].name}：${status}` : item,
        ),
      )
    setUploadStatus(files.map((file) => `${file.name}：等待上传`))
    try {
      for (const [index, file] of files.entries()) {
        if (controller.signal.aborted) {
          update(index, "已取消；可重新选择")
          retryFiles.push(file)
          continue
        }
        if (
          !/\.(pdf|png|jpe?g)$/i.test(file.name) ||
          file.size === 0 ||
          file.size > 10 * 1024 * 1024
        ) {
          update(index, "格式不支持、文件为空或超过 10 MB")
          continue
        }
        update(index, "上传中")
        const form = new FormData()
        form.append("file", file)
        if (useCloud) form.append("cloud_consent", "true")
        try {
          const response = await fetch(
            `${import.meta.env.VITE_API_URL ?? ""}/api/v1/visa/applications/${applicationId}/documents`,
            {
              method: "POST",
              headers: { Authorization: `Bearer ${await getAccessToken()}` },
              body: form,
              signal: controller.signal,
            },
          )
          update(
            index,
            response.ok
              ? "已接收"
              : response.status === 409
                ? "已存在，无需重复上传"
                : response.status === 413
                  ? "超过 10 MB"
                  : `上传失败（${response.status}），可重新选择`,
          )
          if (!response.ok && ![409, 413, 415].includes(response.status))
            retryFiles.push(file)
        } catch {
          retryFiles.push(file)
          update(
            index,
            controller.signal.aborted
              ? "已取消；若文件已接收，请以材料列表为准"
              : "网络或登录异常，可重新选择",
          )
        }
      }
    } finally {
      setRetryUploadFiles(retryFiles)
      uploadController.current = null
      setUploading(false)
      try {
        const refreshed = await request<Detail>(
          `/applications/${applicationId}`,
        )
        setDetail((current) =>
          current?.application.id === applicationId ? refreshed : current,
        )
      } catch {
        setError("上传处理结束，但材料列表刷新失败；请稍后重新打开申请。")
      }
    }
  }
  const previewFile = (document: Document, source?: DocumentSource) =>
    act(async () => {
      if (!detail) return
      const response = await fetch(
        `${import.meta.env.VITE_API_URL ?? ""}/api/v1/visa/applications/${detail.application.id}/documents/${document.id}`,
        {
          headers: {
            Authorization: `Bearer ${await getAccessToken()}`,
          },
        },
      )
      if (!response.ok) throw new Error("无法读取这份材料。")
      let blocks: { items: EvidenceBlock[]; total: number } = {
        items: [],
        total: 0,
      }
      if (["complete", "partial"].includes(document.parse_status)) {
        const job = source
          ? `&parse_job_id=${encodeURIComponent(source.parse_job_id)}`
          : ""
        const base = `/applications/${detail.application.id}/documents/${document.id}/evidence`
        blocks = await request(`${base}?limit=100${job}`)
        if (source) {
          const match = await request<{ items: EvidenceBlock[] }>(
            `${base}?block_id=${encodeURIComponent(source.block_id)}${job}`,
          )
          setSelectedEvidence(match.items[0] ?? null)
        } else setSelectedEvidence(null)
      }
      setEvidence(blocks.items)
      setEvidenceTotal(blocks.total)
      if (!source) setSelectedEvidence(null)
      setDocumentConsent(false)
      setDocumentSuggestions([])
      setDocumentJob("")
      setPreview({
        url: URL.createObjectURL(await response.blob()),
        name: document.filename,
        type: document.media_type,
        documentId: document.id,
        parseJobId: source?.parse_job_id,
      })
    })
  const suggestDocument = () =>
    act(async () => {
      if (!detail || !preview || !documentConsent) return
      setDocumentConsent(false)
      const result = await request<{
        parse_job_id: string
        suggestions: DocumentSuggestion[]
        truncated: boolean
      }>(
        `/applications/${detail.application.id}/documents/${preview.documentId}/suggestions`,
        { consent_to_send_document_text_to_deepseek: true },
      )
      setDocumentSuggestions(result.suggestions)
      setDocumentJob(result.parse_job_id)
      setDocumentTruncated(result.truncated)
    })
  const confirmDocument = (item: DocumentSuggestion) =>
    act(async () => {
      if (!detail || !preview || !documentJob) return
      const previous = detail.facts
        .filter((fact) => fact.key === item.key)
        .slice(-1)[0]
      await request(
        `/applications/${detail.application.id}/documents/${preview.documentId}/facts`,
        {
          ...item,
          parse_job_id: documentJob,
          supersedes_id: previous?.id ?? null,
        },
      )
      setDocumentSuggestions((items) =>
        items.filter((candidate) => candidate !== item),
      )
      await open(detail.application.id)
    })
  const focusDocumentSuggestion = (item: DocumentSuggestion) =>
    act(async () => {
      if (!detail || !preview || !documentJob) return
      const match = await request<{ items: EvidenceBlock[] }>(
        `/applications/${detail.application.id}/documents/${preview.documentId}/evidence?block_id=${encodeURIComponent(item.block_id)}&parse_job_id=${encodeURIComponent(documentJob)}`,
      )
      if (!match.items.length) throw new Error("无法定位该原文，请核对原件。")
      setSelectedEvidence(match.items[0])
    })
  const moreEvidence = () =>
    act(async () => {
      if (!detail || !preview) return
      const job = preview.parseJobId
        ? `&parse_job_id=${encodeURIComponent(preview.parseJobId)}`
        : ""
      const next = await request<{ items: EvidenceBlock[]; total: number }>(
        `/applications/${detail.application.id}/documents/${preview.documentId}/evidence?limit=100&offset=${evidence.length}${job}`,
      )
      setEvidence((items) => [...items, ...next.items])
      setEvidenceTotal(next.total)
    })
  const download = (document: Document) =>
    act(async () => {
      if (!detail) return
      const response = await fetch(
        `${import.meta.env.VITE_API_URL ?? ""}/api/v1/visa/applications/${detail.application.id}/documents/${document.id}`,
        {
          headers: {
            Authorization: `Bearer ${await getAccessToken()}`,
          },
        },
      )
      if (!response.ok) throw new Error("无法读取这份材料。")
      const url = URL.createObjectURL(await response.blob())
      const link = window.document.createElement("a")
      link.href = url
      link.download = document.filename
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    })
  const saveDocumentMetadata = (document: Document) =>
    act(async () => {
      if (!detail) return
      const draft = documentMetadata[document.id] ?? {
        category: document.category,
        subject: document.subject,
      }
      try {
        await request(
          `/applications/${detail.application.id}/documents/${document.id}/metadata`,
          {
            ...draft,
            expected_input_version: detail.application.input_version,
          },
        )
      } catch {
        throw new Error(
          "保存材料信息失败。若申请已在其他页面更新，请刷新后重新选择。",
        )
      }
      setDocumentMetadata((current) => {
        const next = { ...current }
        delete next[document.id]
        return next
      })
      await open(detail.application.id)
    })
  const adoptDocumentVersion = (document: Document) =>
    act(async () => {
      if (!detail || !versionChoice[document.id]) return
      const previous = detail.documents.find(
        (item) => item.id === versionChoice[document.id],
      )
      if (!previous) throw new Error("请选择要替换的当前版本。")
      if (
        !window.confirm(
          `确定采用“${document.filename}”作为“${previous.filename}”的新版本？旧版仍可查看，但基于旧版的当前档案信息将待重新核对。`,
        )
      )
        return
      await request(
        `/applications/${detail.application.id}/documents/${document.id}/adopt-version`,
        {
          previous_document_id: previous.id,
          expected_input_version: detail.application.input_version,
        },
      )
      setExportSelection((current) =>
        current.filter((id) => id !== previous.id),
      )
      setVersionChoice((current) => ({ ...current, [document.id]: "" }))
      await open(detail.application.id)
    })
  const parse = (document: Document) =>
    act(async () => {
      if (!detail) return
      setParseText("")
      const base = `/applications/${detail.application.id}/documents/${document.id}/parse`
      const job = await request<ParseJob>(base, {})
      const status = await request<ParseJob>(`${base}/${job.id}`)
      if (status.status === "complete" || status.status === "partial") {
        const text = status.result?.json_content?.texts
          ?.map((t) => t.text ?? "")
          .filter(Boolean)
          .join("\n")
        setParseText(text || "解析结果没有可展示的文本；可能需要核对原件。")
      } else if (status.status === "failed")
        setError("解析失败，请检查文件后重试。")
      else setParseText("正在解析，请稍后再次点击查看进度。")
      await open(detail.application.id)
    })
  const runBasicReview = () =>
    act(async () => {
      if (!detail) return
      await request(`/applications/${detail.application.id}/basic-review`, {})
      await open(detail.application.id)
    })
  const runTimelineReview = () =>
    act(async () => {
      if (!detail) return
      await request(
        `/applications/${detail.application.id}/timeline-review`,
        {},
      )
      await open(detail.application.id)
    })
  const runContextReview = () =>
    act(async () => {
      if (!detail) return
      await request(`/applications/${detail.application.id}/context-review`, {})
      await open(detail.application.id)
    })
  const createExport = () =>
    act(async () => {
      if (!detail || !exportSelection.length) {
        setError("请先选择需要打包的材料。")
        return
      }
      await request(`/applications/${detail.application.id}/exports`, {
        document_ids: exportSelection,
      })
      await open(detail.application.id)
    })
  const downloadExport = (snapshot: ExportSnapshot) =>
    act(async () => {
      if (!detail) return
      const response = await fetch(
        `${import.meta.env.VITE_API_URL ?? ""}/api/v1/visa/applications/${detail.application.id}/exports/${snapshot.id}`,
        {
          headers: {
            Authorization: `Bearer ${await getAccessToken()}`,
          },
        },
      )
      if (!response.ok) throw new Error("无法读取材料包。")
      const url = URL.createObjectURL(await response.blob())
      const link = window.document.createElement("a")
      link.href = url
      link.download = `途签材料包-${snapshot.id.slice(0, 8)}.zip`
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    })
  const moveExportFile = (index: number, direction: -1 | 1) => {
    setExportSelection((current) => {
      const nextIndex = index + direction
      if (nextIndex < 0 || nextIndex >= current.length) return current
      const next = [...current]
      ;[next[index], next[nextIndex]] = [next[nextIndex], next[index]]
      return next
    })
  }
  const suggestProfile = () =>
    act(async () => {
      if (!detail || !aiConsent) return
      setAiConsent(false)
      const result = await request<{ suggestions: Suggestion[] }>(
        `/applications/${detail.application.id}/profile-suggestions`,
        { consent_to_send_messages_to_deepseek: true },
      )
      setSuggestions(result.suggestions)
    })
  const confirmSuggestion = (item: Suggestion) =>
    act(async () => {
      if (!detail) return
      const canonicalKey = suggestionKeys[item.key]
      if (!canonicalKey) throw new Error("该字段暂不支持直接入档，请手动整理。")
      const previous = detail.facts
        .filter((f) => f.key === canonicalKey)
        .slice(-1)[0]
      await request(
        `/applications/${detail.application.id}/facts/from-suggestion`,
        {
          ...item,
          supersedes_id: previous?.id ?? null,
        },
      )
      setSuggestions((items) => items.filter((entry) => entry !== item))
      await open(detail.application.id)
    })
  const issueAction = (issue: Issue) =>
    act(async () => {
      if (!detail) return
      await request(
        `/applications/${detail.application.id}/issues/${issue.id}/action`,
        { action: issue.status === "deferred" ? "resume" : "defer" },
      )
      await open(detail.application.id)
    })
  const reply = (issue: Issue) =>
    act(async () => {
      if (!detail || !input.trim()) {
        setError("请先在下方输入解释。 ")
        return
      }
      await request(
        `/applications/${detail.application.id}/issues/${issue.id}/clarifications`,
        { content: input.trim() },
      )
      setInput("")
      await open(detail.application.id)
    })
  const confirmReply = (issue: Issue, clarification: Clarification) =>
    act(async () => {
      if (!detail) return
      await request(
        `/applications/${detail.application.id}/issues/${issue.id}/confirm-clarification`,
        { clarification_id: clarification.id },
      )
      await open(detail.application.id)
    })
  const linkIssueDocument = (issue: Issue) =>
    act(async () => {
      if (!detail || !issueDocument[issue.id]) return
      await request(
        `/applications/${detail.application.id}/issues/${issue.id}/documents`,
        {
          document_id: issueDocument[issue.id],
        },
      )
      setIssueDocument((current) => ({ ...current, [issue.id]: "" }))
      await open(detail.application.id)
    })
  return (
    <div className="mx-auto max-w-md space-y-5 text-sm">
      <header className="space-y-1">
        <p className="text-emerald-700">✳ 途签 · 签证准备助手</p>
        <h1 className="text-2xl font-semibold">
          {detail ? "英国签证准备" : "这次想去哪里？"}
        </h1>
        <p className="text-muted-foreground">
          {detail ? "申请数据保存在你的账户中" : "选择目的地，开始准备材料。"}
        </p>
      </header>
      {error && (
        <div role="alert" className="rounded-xl bg-red-50 p-3 text-red-700">
          {error}
        </div>
      )}
      {detail && detail.unconfirmed_source_facts > 0 && (
        <div
          role="status"
          className="rounded-xl bg-amber-50 p-3 text-amber-800"
        >
          有 {detail.unconfirmed_source_facts}{" "}
          项旧档案来自所属人未确认或不再采用的材料。请在“材料”中核对，并在“复核”中重新检查；此前的检查结果可能已过时。
        </div>
      )}
      {!detail ? (
        <>
          <button
            disabled={busy}
            onClick={create}
            className="w-full rounded-xl bg-emerald-800 p-4 text-left text-white"
          >
            🇬🇧 英国 <span className="float-right">开始准备 →</span>
          </button>
          <p className="text-muted-foreground">
            日本、法国、澳大利亚、新西兰等目的地即将支持。
          </p>
          {applications.length > 0 && (
            <section className="space-y-2">
              <h2 className="font-semibold">继续已有申请</h2>
              {applications.map((a) => (
                <button
                  key={a.id}
                  onClick={() => act(() => open(a.id))}
                  className="block w-full rounded-xl border p-4 text-left"
                >
                  {a.title} →
                </button>
              ))}
            </section>
          )}
        </>
      ) : (
        <>
          <button
            onClick={() => {
              setDetail(null)
              setPreview(null)
              setParseText("")
              setSuggestions([])
              setInput("")
              setAiConsent(false)
              setCloudConsent(false)
            }}
            className="text-emerald-700"
          >
            ← 返回申请列表
          </button>
          <div className="grid grid-cols-2 gap-3">
            <details className="rounded-xl border p-4">
              <summary className="cursor-pointer text-muted-foreground">
                线索掌握程度
              </summary>
              <p className="mt-2 text-2xl">—</p>
              <p className="text-xs text-muted-foreground">
                {detail.metrics.stale ? "资料已更新，请重新检查" : "待评估"}
              </p>
              <p className="mt-2 text-xs">
                {detail.metrics.knowledge_detail.reason}
              </p>
              {detail.metrics.knowledge_detail.scope && (
                <p className="mt-2 text-xs">
                  {detail.metrics.knowledge_detail.scope}
                </p>
              )}
              {detail.metrics.knowledge_detail.checkpoints?.map((item) => (
                <p key={item.name} className="mt-1 text-xs">
                  {item.name}：{item.status}
                </p>
              ))}
            </details>
            <details className="rounded-xl border p-4">
              <summary className="cursor-pointer text-muted-foreground">
                模拟签证通过率
              </summary>
              <p className="mt-2 text-2xl">—</p>
              <p className="text-xs text-muted-foreground">待评估</p>
              <p className="mt-2 text-xs">
                {detail.metrics.simulation_detail.reason}
              </p>
            </details>
          </div>
          <p className="rounded-xl bg-amber-50 p-3 text-amber-800">
            支持手动整理、材料解析和基础缺项检查；完整自动审查与评分尚未完成。
          </p>
          <nav className="flex gap-6 border-b">
            {(["沟通", "材料", "档案", "待办", "复核"] as const).map((t) => (
              <button
                key={t}
                className={`pb-3 ${tab === t ? "border-b-2 border-emerald-700 font-semibold" : "text-muted-foreground"}`}
                onClick={() => {
                  setTab(t)
                  setInput("")
                }}
              >
                {t}
              </button>
            ))}
          </nav>
          <section className="min-h-40 space-y-3">
            {tab === "沟通" && (
              <>
                <div className="rounded-xl bg-emerald-50 p-4 text-emerald-900">
                  准备去英国，好的。可以先告诉我你的出行打算。
                </div>
                {detail.messages.map((m) => (
                  <div
                    className={
                      m.role === "assistant"
                        ? "mr-8 rounded-xl bg-emerald-50 p-3 whitespace-pre-wrap"
                        : "ml-8 rounded-xl border p-3 whitespace-pre-wrap"
                    }
                    key={m.id}
                  >
                    <p className="mb-1 text-xs text-muted-foreground">
                      {m.role === "assistant" ? "途签 AI" : "你"}
                    </p>
                    {m.content}
                  </div>
                ))}
                <label className="flex gap-2 rounded-xl bg-amber-50 p-3 text-xs text-amber-800">
                  <input
                    type="checkbox"
                    checked={chatConsent}
                    onChange={(event) => setChatConsent(event.target.checked)}
                  />
                  我同意本次将最近最多 10 条对话文字发送给 DeepSeek
                  以生成回复，不发送原文件。请避免输入密码等无关敏感信息。
                </label>
                {detail.messages.length > 0 &&
                  detail.messages[detail.messages.length - 1].role ===
                    "user" && (
                    <button
                      type="button"
                      disabled={busy}
                      className="text-emerald-700 underline"
                      onClick={() =>
                        retryChat(detail.messages[detail.messages.length - 1])
                      }
                    >
                      重试回复最近一条消息
                    </button>
                  )}
                {busy && (
                  <p className="text-xs text-muted-foreground">
                    正在处理，请稍候…
                  </p>
                )}
              </>
            )}
            {tab === "材料" && (
              <>
                {detail.storage_provider === "supabase" && (
                  <label className="flex gap-2 rounded-xl bg-amber-50 p-3 text-amber-800">
                    <input
                      type="checkbox"
                      checked={cloudConsent}
                      onChange={(e) => setCloudConsent(e.target.checked)}
                    />
                    我同意将本次选择的材料上传到已配置的 Supabase 私有存储
                  </label>
                )}
                <label
                  className="block cursor-pointer rounded-xl border border-dashed p-4 text-center text-emerald-700"
                  onDragOver={(event) => event.preventDefault()}
                  onDrop={(event) => {
                    event.preventDefault()
                    const files = Array.from(event.dataTransfer.files)
                    if (files.length) void upload(files)
                  }}
                >
                  ＋ 选择或拖入 PDF / 图片（每份不超过 10 MB，每次最多 20 份）
                  <input
                    className="hidden"
                    type="file"
                    disabled={
                      uploading ||
                      (detail.storage_provider === "supabase" && !cloudConsent)
                    }
                    accept=".pdf,.png,.jpg,.jpeg"
                    multiple
                    onChange={(e) => {
                      const files = Array.from(e.target.files ?? [])
                      if (files.length) void upload(files)
                      e.target.value = ""
                    }}
                  />
                </label>
                <label className="block cursor-pointer rounded-xl border p-3 text-center text-emerald-700">
                  拍照导入（设备支持时）
                  <input
                    className="hidden"
                    type="file"
                    accept="image/jpeg,image/png"
                    capture="environment"
                    disabled={
                      uploading ||
                      (detail.storage_provider === "supabase" && !cloudConsent)
                    }
                    onChange={(e) => {
                      const files = Array.from(e.target.files ?? [])
                      if (files.length) void upload(files)
                      e.target.value = ""
                    }}
                  />
                </label>
                {uploadStatus.length > 0 &&
                  uploadApplicationId === detail.application.id && (
                    <div
                      aria-live="polite"
                      className="rounded-xl bg-emerald-50 p-3 text-xs"
                    >
                      <p className="mb-1 font-semibold">本次上传</p>
                      {uploadStatus.map((status, index) => (
                        <p key={`${index}-${status}`}>{status}</p>
                      ))}
                      {uploading && (
                        <button
                          type="button"
                          className="mt-2 text-emerald-700 underline"
                          onClick={() => uploadController.current?.abort()}
                        >
                          取消剩余上传
                        </button>
                      )}
                      {!uploading && retryUploadFiles.length > 0 && (
                        <button
                          type="button"
                          className="mt-2 text-emerald-700 underline"
                          disabled={
                            detail.storage_provider === "supabase" &&
                            !cloudConsent
                          }
                          onClick={() => void upload(retryUploadFiles)}
                        >
                          重试未完成的 {retryUploadFiles.length} 份材料
                        </button>
                      )}
                      {!uploading &&
                        retryUploadFiles.length > 0 &&
                        detail.storage_provider === "supabase" &&
                        !cloudConsent && (
                          <p className="mt-1">
                            请先重新勾选上传同意项，再重试。
                          </p>
                        )}
                    </div>
                  )}
                {detail.documents.map((d) => (
                  <div key={d.id} className="space-y-3 rounded-xl border p-3">
                    <div className="flex items-center justify-between gap-3">
                      <span>
                        {d.filename}
                        <small className="block text-muted-foreground">
                          已保存 ·{" "}
                          {d.parse_status === "complete"
                            ? "解析完成"
                            : d.parse_status === "partial"
                              ? "部分解析"
                              : d.parse_status === "processing" ||
                                  d.parse_status === "queued"
                                ? "解析中"
                                : d.parse_status === "failed"
                                  ? "解析失败"
                                  : "尚未解析"}
                        </small>
                      </span>
                      <div className="flex gap-3">
                        <button
                          onClick={() => previewFile(d)}
                          className="text-emerald-700"
                        >
                          预览
                        </button>
                        <button
                          onClick={() => parse(d)}
                          className="text-emerald-700"
                        >
                          解析
                        </button>
                        <button
                          onClick={() => download(d)}
                          className="text-emerald-700"
                        >
                          下载
                        </button>
                      </div>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      分类：{d.category} · 所属人：{d.subject}
                      （用户选择，尚未核验）
                    </p>
                    <p className="text-xs text-muted-foreground">
                      版本：{d.is_current ? "当前采用" : "历史版本"}
                      {d.supersedes_document_id
                        ? ` · 替代 ${detail.documents.find((item) => item.id === d.supersedes_document_id)?.filename ?? "旧材料"}`
                        : ""}
                    </p>
                    {d.is_current &&
                      !d.supersedes_document_id &&
                      detail.documents.some(
                        (item) =>
                          item.id !== d.id &&
                          item.is_current &&
                          item.category === d.category &&
                          item.subject === d.subject &&
                          d.category !== "未分类" &&
                          d.subject === "本人",
                      ) && (
                        <details className="text-xs">
                          <summary className="cursor-pointer text-emerald-700">
                            将此材料作为新版本
                          </summary>
                          <div className="mt-2 grid gap-2">
                            <p>
                              请选择需要替换的同类别、同所属人材料。旧版会保留，基于旧版的当前信息需重新核对。
                            </p>
                            <select
                              className="rounded border p-2"
                              value={versionChoice[d.id] ?? ""}
                              onChange={(event) =>
                                setVersionChoice((current) => ({
                                  ...current,
                                  [d.id]: event.target.value,
                                }))
                              }
                            >
                              <option value="">选择当前版本</option>
                              {detail.documents
                                .filter(
                                  (item) =>
                                    item.id !== d.id &&
                                    item.is_current &&
                                    item.category === d.category &&
                                    item.subject === d.subject,
                                )
                                .map((item) => (
                                  <option key={item.id} value={item.id}>
                                    {item.filename}
                                  </option>
                                ))}
                            </select>
                            <button
                              type="button"
                              disabled={busy || !versionChoice[d.id]}
                              className="text-left text-emerald-700 underline disabled:opacity-40"
                              onClick={() => adoptDocumentVersion(d)}
                            >
                              确认采用新版本
                            </button>
                          </div>
                        </details>
                      )}
                    <details className="text-xs">
                      <summary className="cursor-pointer text-emerald-700">
                        确认分类与所属人
                      </summary>
                      <div className="mt-2 grid gap-2">
                        <label>
                          材料类别{" "}
                          <select
                            className="ml-2 rounded border p-1"
                            value={
                              documentMetadata[d.id]?.category ?? d.category
                            }
                            onChange={(event) =>
                              setDocumentMetadata((current) => ({
                                ...current,
                                [d.id]: {
                                  category: event.target.value,
                                  subject: current[d.id]?.subject ?? d.subject,
                                },
                              }))
                            }
                          >
                            {[
                              "未分类",
                              "护照",
                              "资金证明",
                              "工作证明",
                              "行程资料",
                              "其他",
                            ].map((value) => (
                              <option key={value}>{value}</option>
                            ))}
                          </select>
                        </label>
                        <label>
                          材料所属人{" "}
                          <select
                            className="ml-2 rounded border p-1"
                            value={documentMetadata[d.id]?.subject ?? d.subject}
                            onChange={(event) =>
                              setDocumentMetadata((current) => ({
                                ...current,
                                [d.id]: {
                                  category:
                                    current[d.id]?.category ?? d.category,
                                  subject: event.target.value,
                                },
                              }))
                            }
                          >
                            {["待确认", "本人", "其他人"].map((value) => (
                              <option key={value}>{value}</option>
                            ))}
                          </select>
                        </label>
                        <p className="text-muted-foreground">
                          仅“本人”材料可提取到本人档案。改为“其他人”或“待确认”时，基于此材料的当前档案信息将变为待确认并重新检查。
                        </p>
                        <button
                          type="button"
                          className="text-left text-emerald-700 underline"
                          disabled={busy}
                          onClick={() => saveDocumentMetadata(d)}
                        >
                          保存分类与所属人
                        </button>
                      </div>
                    </details>
                  </div>
                ))}
                {preview && (
                  <div className="space-y-2 rounded-xl border p-3">
                    <div className="flex justify-between">
                      <span>{preview.name}</span>
                      <button
                        className="text-emerald-700"
                        onClick={() => setPreview(null)}
                      >
                        关闭
                      </button>
                    </div>
                    <EvidencePreview
                      url={preview.url}
                      type={preview.type}
                      selected={selectedEvidence}
                    />
                    {evidence.length > 0 && (
                      <div className="max-h-64 space-y-2 overflow-auto">
                        <p className="text-xs text-muted-foreground">
                          选择原文以定位到对应页面和区域（{evidence.length}/
                          {evidenceTotal}）
                        </p>
                        {evidence.map((block) => (
                          <button
                            key={block.id}
                            type="button"
                            onClick={() => setSelectedEvidence(block)}
                            className="block w-full rounded-lg border p-2 text-left text-xs"
                          >
                            第 {block.page} 页 · {block.text}
                          </button>
                        ))}
                        {evidence.length < evidenceTotal && (
                          <button
                            type="button"
                            onClick={moreEvidence}
                            disabled={busy}
                            className="text-emerald-700"
                          >
                            加载更多原文
                          </button>
                        )}
                      </div>
                    )}
                    {evidence.length > 0 && (
                      <div className="space-y-2 rounded-lg bg-amber-50 p-3">
                        <p className="font-semibold">从材料原文提取档案建议</p>
                        {(detail.documents.find(
                          (document) => document.id === preview.documentId,
                        )?.subject !== "本人" ||
                          !detail.documents.find(
                            (document) => document.id === preview.documentId,
                          )?.is_current) && (
                          <p className="text-amber-800">
                            只有已采用且所属人为本人的材料可以提取本人档案建议。
                          </p>
                        )}
                        <p className="text-xs">
                          将本材料可定位原文的前 12000 字（每块最多 1000
                          字）发送给
                          DeepSeek，不发送原文件。请先确认允许；结果需要人工核对。
                        </p>
                        <label className="flex gap-2">
                          <input
                            type="checkbox"
                            checked={documentConsent}
                            onChange={(event) =>
                              setDocumentConsent(event.target.checked)
                            }
                          />
                          我同意本次发送材料原文给 DeepSeek
                        </label>
                        <button
                          type="button"
                          disabled={
                            !documentConsent ||
                            busy ||
                            detail.documents.find(
                              (document) => document.id === preview.documentId,
                            )?.subject !== "本人" ||
                            !detail.documents.find(
                              (document) => document.id === preview.documentId,
                            )?.is_current
                          }
                          onClick={suggestDocument}
                          className="rounded-lg bg-emerald-800 px-3 py-2 text-white disabled:opacity-40"
                        >
                          提取材料建议
                        </button>
                        {documentJob && !documentSuggestions.length && (
                          <p className="text-xs">没有待确认的建议。</p>
                        )}
                        {documentTruncated && (
                          <p className="text-xs">
                            部分原文超出本次处理范围，不能据此视为已完整审查。
                          </p>
                        )}
                        {documentSuggestions.map((item, index) => (
                          <div
                            key={`${item.block_id}-${index}`}
                            className="space-y-1 rounded-lg border bg-white p-3"
                          >
                            <p>
                              {item.key}：{item.value}
                            </p>
                            <p className="text-xs">原文：{item.quote}</p>
                            <div className="flex gap-4">
                              <button
                                type="button"
                                disabled={busy}
                                onClick={() => focusDocumentSuggestion(item)}
                                className="text-emerald-700"
                              >
                                定位原文
                              </button>
                              <button
                                type="button"
                                disabled={busy}
                                onClick={() => confirmDocument(item)}
                                className="text-emerald-700"
                              >
                                核对无误，保存档案
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
                {parseText && (
                  <pre className="max-h-72 whitespace-pre-wrap overflow-auto rounded-xl bg-emerald-50 p-3 text-xs text-emerald-900">
                    {parseText}
                  </pre>
                )}
              </>
            )}
            {tab === "复核" && (
              <div className="space-y-3">
                <h2 className="font-semibold">复核当前资料</h2>
                <button
                  disabled={busy}
                  onClick={runBasicReview}
                  className="w-full rounded-xl border p-3 text-emerald-700"
                >
                  检查基础信息缺项
                </button>
                <p className="text-xs text-muted-foreground">
                  仅检查访问目的、停留时长和费用承担是否填写，不判断签证资格。
                </p>
                <button
                  disabled={busy}
                  onClick={runTimelineReview}
                  className="w-full rounded-xl border p-3 text-emerald-700"
                >
                  检查行程与护照日期
                </button>
                <p className="text-xs text-muted-foreground">
                  比较档案中填写的入境日期、离境日期和护照有效期；这些日期更新后会自动复查。缺失或格式无效时不作判断，结果不代表已核验原件。
                </p>
                <button
                  disabled={busy}
                  onClick={runContextReview}
                  className="w-full rounded-xl border p-3 text-emerald-700"
                >
                  检查适用背景模块
                </button>
                <p className="text-xs text-muted-foreground">
                  覆盖工作收入、本人资金、第三方支持、未成年人出行及历史情况的部分背景问题，填写相关档案后自动复查；尚未核验材料或比较金额。
                </p>
                <div className="rounded-xl border p-3 text-xs">
                  <p className="mb-2 font-semibold">模块覆盖状态</p>
                  {detail.review_modules.map((module) => (
                    <p key={module.key}>
                      {module.label}：
                      {(
                        {
                          applicable: "适用（部分覆盖）",
                          not_applicable: "当前不适用",
                          unknown: "条件待确认",
                          not_supported: "本版未覆盖",
                        } as Record<string, string>
                      )[module.status] ?? module.status}
                    </p>
                  ))}
                </div>
                {detail.reviews.length > 0 && (
                  <p className="text-xs text-muted-foreground">
                    最近检查：{detail.reviews[0].scope} · 输入版本{" "}
                    {detail.reviews[0].input_version}
                    {detail.reviews[0].input_version !==
                    detail.application.input_version
                      ? "（已有更新，请重新检查）"
                      : ""}
                  </p>
                )}
                <p>
                  已保存 {detail.documents.length} 份材料 ·{" "}
                  {
                    detail.issues.filter(
                      (i) => !["resolved", "not_applicable"].includes(i.status),
                    ).length
                  }{" "}
                  项未解决
                </p>
                <p className="rounded-xl bg-amber-50 p-3 text-amber-800">
                  尚未完成自动审查。请核对原件后再使用材料包；内部待办不会写入原件。材料包快照当前保存在本机服务。
                </p>
                {detail.issues.filter(
                  (i) => !["resolved", "not_applicable"].includes(i.status),
                ).length > 0 && (
                  <details className="rounded-xl border p-3 text-xs">
                    <summary>查看未解决事项</summary>
                    {detail.issues
                      .filter(
                        (i) =>
                          !["resolved", "not_applicable"].includes(i.status),
                      )
                      .map((i) => (
                        <p className="mt-2" key={i.id}>
                          {i.title}
                        </p>
                      ))}
                  </details>
                )}
                <p className="text-xs text-muted-foreground">
                  请选择要打包的原件，并在下方调整顺序。尚未生成目录或解释信。
                </p>
                {detail.documents.map((d) => (
                  <label
                    className="flex gap-2 rounded-xl border p-3"
                    key={d.id}
                  >
                    <input
                      type="checkbox"
                      disabled={!d.is_current}
                      checked={exportSelection.includes(d.id)}
                      onChange={(event) =>
                        setExportSelection((current) =>
                          event.target.checked
                            ? [...current, d.id]
                            : current.filter((id) => id !== d.id),
                        )
                      }
                    />
                    <span>
                      {d.filename}
                      {!d.is_current && "（历史版本，不能打包）"}
                      <small className="block text-muted-foreground">
                        {d.media_type} ·{" "}
                        {(d.size_bytes / 1024 / 1024).toFixed(2)} MB
                      </small>
                    </span>
                  </label>
                ))}
                {exportSelection.length > 0 && (
                  <div className="rounded-xl bg-emerald-50 p-3">
                    <p className="mb-2 font-semibold">打包顺序</p>
                    {exportSelection.map((id, index) => {
                      const document = detail.documents.find((d) => d.id === id)
                      return document ? (
                        <div key={id} className="flex items-center gap-2 py-1">
                          <span className="min-w-0 flex-1 break-all">
                            {index + 1}. {document.filename}
                          </span>
                          <button
                            type="button"
                            className="text-emerald-700 disabled:opacity-40"
                            disabled={index === 0}
                            onClick={() => moveExportFile(index, -1)}
                            aria-label={`上移 ${document.filename}`}
                          >
                            上移
                          </button>
                          <button
                            type="button"
                            className="text-emerald-700 disabled:opacity-40"
                            disabled={index === exportSelection.length - 1}
                            onClick={() => moveExportFile(index, 1)}
                            aria-label={`下移 ${document.filename}`}
                          >
                            下移
                          </button>
                        </div>
                      ) : null
                    })}
                  </div>
                )}
                <button
                  disabled={busy || !exportSelection.length}
                  onClick={createExport}
                  className="w-full rounded-xl bg-emerald-800 p-3 text-white disabled:opacity-50"
                >
                  打包已选原件（{exportSelection.length}）
                </button>
                {detail.exports.map((e) => (
                  <button
                    key={e.id}
                    onClick={() => downloadExport(e)}
                    className="block w-full rounded-xl border p-3 text-left"
                  >
                    下载材料包 · 输入版本 {e.input_version}{" "}
                    {e.input_version !== detail.application.input_version
                      ? "（已有更新）"
                      : ""}{" "}
                    ↓
                  </button>
                ))}
              </div>
            )}
            {tab === "档案" && (
              <>
                {detail.facts.length ? (
                  [...detail.facts].reverse().map((f) => (
                    <div className="rounded-xl border p-3" key={f.id}>
                      <span className="text-muted-foreground">
                        {f.key} ·{" "}
                        {f.source_type === "user_confirmed_suggestion"
                          ? "AI 建议，经用户确认"
                          : f.source_type === "confirmed_document_suggestion"
                            ? "材料提取，经用户确认"
                            : f.source_type === "confirmed_clarification"
                              ? "补充回复，经用户确认"
                              : f.source_type === "document_subject_changed"
                                ? "材料所属人变更，待重新确认"
                                : f.source_type === "document_version_changed"
                                  ? "材料版本已更新，待重新确认"
                                  : "用户自述"}
                        {detail.facts.some(
                          (later) => later.supersedes_id === f.id,
                        )
                          ? " · 已更正的历史记录"
                          : " · 当前记录"}
                        {documentSource(f) &&
                          (detail.documents.find(
                            (document) =>
                              document.id === documentSource(f)?.document_id,
                          )?.subject !== "本人" ||
                            !detail.documents.find(
                              (document) =>
                                document.id === documentSource(f)?.document_id,
                            )?.is_current) &&
                          " · 材料所属人或版本不适用，未纳入检查"}
                      </span>
                      <p>{f.value}</p>
                      {f.source_type === "user_confirmed_suggestion" && (
                        <p className="mt-1 text-xs text-muted-foreground">
                          来源：
                          {detail.messages.find((m) => m.id === f.source_ref)
                            ?.content ?? "原始消息不可用"}
                        </p>
                      )}
                      {documentSource(f) &&
                        (() => {
                          const source = documentSource(f)
                          const document = detail.documents.find(
                            (item) => item.id === source?.document_id,
                          )
                          return source && document ? (
                            <button
                              type="button"
                              className="mt-1 text-xs text-emerald-700 underline"
                              onClick={() => {
                                setTab("材料")
                                previewFile(document, source)
                              }}
                            >
                              查看来源：{document.filename}
                            </button>
                          ) : (
                            <p className="text-xs">来源材料不可用</p>
                          )
                        })()}
                    </div>
                  ))
                ) : (
                  <p className="text-muted-foreground">
                    尚无记录。你可以先填写已知信息。
                  </p>
                )}
                <div className="space-y-3 rounded-xl border p-3">
                  <p className="font-semibold">AI 整理建议</p>
                  <p className="text-muted-foreground">
                    会把本申请最近最多 20 条文字消息（每条最多 2000 字）发送给
                    DeepSeek；不发送原始文件。建议需你核对，不会自动写入档案。
                  </p>
                  <label className="flex gap-2">
                    <input
                      type="checkbox"
                      checked={aiConsent}
                      onChange={(e) => setAiConsent(e.target.checked)}
                    />
                    我同意本次发送以上文字给 DeepSeek
                  </label>
                  <button
                    disabled={!aiConsent || busy}
                    onClick={suggestProfile}
                    className="rounded-lg bg-emerald-800 px-3 py-2 text-white disabled:opacity-40"
                  >
                    生成建议
                  </button>
                  {suggestions.map((item, index) => (
                    <div
                      className="rounded-lg bg-emerald-50 p-3 text-emerald-900"
                      key={`${item.source_message_id}-${index}`}
                    >
                      <strong>
                        {item.key}：{item.value}
                      </strong>
                      <p>原文：{item.quote}</p>
                      {suggestionKeys[item.key] ? (
                        <button
                          disabled={busy}
                          onClick={() => confirmSuggestion(item)}
                          className="mt-2 underline underline-offset-4 disabled:opacity-50"
                        >
                          核对无误，保存到{suggestionKeys[item.key]}
                        </button>
                      ) : (
                        <p>请核对后手动录入。</p>
                      )}
                    </div>
                  ))}
                </div>
              </>
            )}
            {tab === "待办" &&
              (detail.issues.length ? (
                detail.issues.map((i) => (
                  <div className="rounded-xl border p-3" key={i.id}>
                    <span className="text-muted-foreground">
                      {{
                        explanation: "待解释",
                        discrepancy: "待核对",
                        evidence: "待补证",
                      }[i.category] ?? i.category}{" "}
                      ·{" "}
                      {i.status === "not_applicable"
                        ? "当前不适用"
                        : i.status === "resolved"
                          ? i.rule_key
                            ? "已填写（未核验）"
                            : "已解决"
                          : i.status === "submitted"
                            ? detail.issue_documents.some(
                                (link) => link.issue_id === i.id,
                              )
                              ? "已提交补充内容，待复核"
                              : "已回复，待复核"
                            : i.status === "deferred"
                              ? "已暂缓"
                              : "待处理"}
                    </span>
                    <p className="my-2 font-semibold">{i.title}</p>
                    {i.description && (
                      <p className="mb-2 text-muted-foreground">
                        {i.description}
                      </p>
                    )}
                    {i.evidence_ref && (
                      <p className="mb-2 text-xs text-muted-foreground">
                        来源：{i.evidence_ref}
                      </p>
                    )}
                    <details className="mb-3 text-xs text-muted-foreground">
                      <summary className="cursor-pointer">查看处理记录</summary>
                      {detail.clarifications
                        .filter((c) => c.issue_id === i.id)
                        .map((c) => (
                          <p key={c.id}>你的解释：{c.content}</p>
                        ))}
                      {detail.issue_events
                        .filter((e) => e.issue_id === i.id)
                        .map((e) => (
                          <p key={e.id}>
                            {(
                              {
                                created: "已创建",
                                check_created: "检查发现缺项",
                                reply_submitted: "已提交解释",
                                document_submitted: "已关联补充材料",
                                defer: "已暂缓",
                                resume: "已恢复",
                                resolved: "检查项已完成",
                                reopened: "已重新打开",
                                not_applicable: "当前不适用",
                              } as Record<string, string>
                            )[e.action] ?? e.action}
                            {e.reason ? `：${e.reason}` : ""}
                          </p>
                        ))}
                    </details>
                    {detail.issue_documents
                      .filter((link) => link.issue_id === i.id)
                      .map((link) => {
                        const document = detail.documents.find(
                          (item) => item.id === link.document_id,
                        )
                        return document ? (
                          <button
                            type="button"
                            className="mb-2 block text-left text-xs text-emerald-700 underline"
                            key={link.id}
                            onClick={() => {
                              setTab("材料")
                              previewFile(document)
                            }}
                          >
                            补充材料：{document.filename}（待核验）
                          </button>
                        ) : null
                      })}
                    {!["resolved", "not_applicable"].includes(i.status) &&
                      detail.documents.length > 0 && (
                        <div className="mb-3 flex gap-2">
                          <select
                            aria-label="选择补充材料"
                            className="min-w-0 flex-1 rounded-lg border p-2"
                            value={issueDocument[i.id] ?? ""}
                            onChange={(event) =>
                              setIssueDocument((current) => ({
                                ...current,
                                [i.id]: event.target.value,
                              }))
                            }
                          >
                            <option value="">选择已上传的补充材料</option>
                            {detail.documents
                              .filter(
                                (document) =>
                                  document.is_current &&
                                  !detail.issue_documents.some(
                                    (link) =>
                                      link.issue_id === i.id &&
                                      link.document_id === document.id,
                                  ),
                              )
                              .map((document) => (
                                <option key={document.id} value={document.id}>
                                  {document.filename}
                                </option>
                              ))}
                          </select>
                          <button
                            type="button"
                            className="text-emerald-700"
                            disabled={busy || !issueDocument[i.id]}
                            onClick={() => linkIssueDocument(i)}
                          >
                            关联
                          </button>
                        </div>
                      )}
                    {i.status === "submitted" &&
                      i.rule_key &&
                      clarificationFields[i.rule_key] &&
                      (() => {
                        const replies = detail.clarifications.filter(
                          (c) => c.issue_id === i.id,
                        )
                        const latest = replies[replies.length - 1]
                        return latest ? (
                          <div className="mb-3 rounded-lg bg-emerald-50 p-3">
                            <p>最近回复：{latest.content}</p>
                            <p className="my-1 text-xs text-muted-foreground">
                              确认后将回复记入“{clarificationFields[i.rule_key]}
                              ”并重新检查相关项目；这不代表已核验材料。
                            </p>
                            {i.rule_key === "context:minor-travel-party-v1" && (
                              <p className="text-xs">
                                请只回复“独自”或“有人陪同”。
                              </p>
                            )}
                            {i.rule_key === "context:minor-consent-v1" && (
                              <p className="text-xs">
                                请只回复“已取得”或“尚未取得”。
                              </p>
                            )}
                            {i.rule_key === "context:refusal-status-v1" && (
                              <p className="text-xs">
                                请只回复“有”或“无”；不确定可先暂缓。
                              </p>
                            )}
                            <button
                              className="mt-2 text-emerald-700 underline"
                              disabled={busy}
                              onClick={() => confirmReply(i, latest)}
                            >
                              确认并重新检查
                            </button>
                          </div>
                        ) : null
                      })()}
                    {!["resolved", "not_applicable"].includes(i.status) && (
                      <div className="flex gap-4">
                        <button
                          className="text-emerald-700"
                          onClick={() => reply(i)}
                        >
                          使用下方文字回复
                        </button>
                        <button
                          className="text-emerald-700"
                          onClick={() => issueAction(i)}
                        >
                          {i.status === "deferred" ? "恢复处理" : "稍后处理"}
                        </button>
                      </div>
                    )}
                  </div>
                ))
              ) : (
                <p className="text-muted-foreground">
                  还没有待办，可手动添加需要处理的问题。
                </p>
              ))}
          </section>
          {tab === "档案" && (
            <select
              value={factKey}
              onChange={(e) => {
                setFactKey(e.target.value)
                setInput("")
              }}
              className="w-full rounded-xl border bg-transparent p-3"
            >
              {[
                "访问目的",
                "行程时长",
                "职业",
                "工作状态",
                "收入来源及周期",
                "本人资金来源",
                "旅行预算及币种",
                "是否曾被拒签",
                "拒签经历说明",
                "过往旅行情况",
                "费用承担",
                "费用承担方式",
                "资助人与关系",
                "资助范围",
                "出生日期",
                "入境日期",
                "离境日期",
                "护照有效期至",
                "同行方式",
                "监护人同意情况",
              ].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          )}
          {tab === "待办" && (
            <select
              value={issueType}
              onChange={(e) => setIssueType(e.target.value)}
              className="w-full rounded-xl border bg-transparent p-3"
            >
              <option value="explanation">待解释</option>
              <option value="discrepancy">待核对</option>
              <option value="evidence">待补证</option>
            </select>
          )}
          {(tab === "沟通" || tab === "待办") && (
            <VoiceRecorder
              key={`${detail.application.id}-${tab}`}
              applicationId={detail.application.id}
              onDraft={(text) =>
                setInput((current) => (current ? `${current} ${text}` : text))
              }
            />
          )}
          {tab !== "材料" && tab !== "复核" && (
            <div className="flex gap-2">
              {tab === "档案" &&
              [
                "费用承担方式",
                "是否曾被拒签",
                "工作状态",
                "同行方式",
                "监护人同意情况",
              ].includes(factKey) ? (
                <select
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  className="min-w-0 flex-1 rounded-xl border bg-transparent p-3"
                >
                  <option value="">请选择</option>
                  {(factKey === "费用承担方式"
                    ? ["本人", "第三方", "共同承担", "待确认"]
                    : factKey === "是否曾被拒签"
                      ? ["有", "无", "待确认"]
                      : factKey === "工作状态"
                        ? [
                            "在职",
                            "自雇",
                            "学生",
                            "退休",
                            "无业",
                            "其他",
                            "待确认",
                          ]
                        : factKey === "同行方式"
                          ? ["独自", "有人陪同", "待确认"]
                          : ["已取得", "尚未取得", "待确认"]
                  ).map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              ) : (
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder={
                    tab === "沟通"
                      ? "说说你的出行打算…"
                      : tab === "档案"
                        ? [
                            "出生日期",
                            "入境日期",
                            "离境日期",
                            "护照有效期至",
                          ].includes(factKey)
                          ? "日期格式：YYYY-MM-DD"
                          : "输入档案信息"
                        : "输入待办或回复内容"
                  }
                  className="min-w-0 flex-1 rounded-xl border bg-transparent p-3"
                />
              )}
              <button
                disabled={busy}
                onClick={send}
                className="rounded-xl bg-emerald-800 px-4 text-white"
              >
                {tab === "待办" ? "添加" : tab === "沟通" ? "发送" : "保存"}
              </button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
