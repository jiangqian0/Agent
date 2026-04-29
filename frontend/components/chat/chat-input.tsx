"use client"

import * as React from "react"
import { Send, Loader2, Paperclip, Mic, MicOff, X, FileText, Image as ImageIcon } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { cn } from "@/lib/utils"
import { useI18n } from "@/lib/stores/i18n-store"
import { toast } from "sonner"

interface Attachment {
  id: string
  name: string
  type: string
  size: number
  /** base64 data URL for small files, or a preview URL */
  url: string
  /** 显示用的缩略图或文件名 */
  preview?: string
}

interface ChatInputProps {
  onSend: (message: string, attachments?: Attachment[]) => void
  disabled?: boolean
  isStreaming?: boolean
}

const MAX_FILE_SIZE = 10 * 1024 * 1024 // 10MB
const ALLOWED_TYPES = [
  "image/png", "image/jpeg", "image/gif", "image/webp",
  "text/plain", "text/markdown", "text/csv",
  "application/pdf",
  "application/json",
]

export function ChatInput({ onSend, disabled, isStreaming }: ChatInputProps) {
  const t = useI18n((s) => s.t)
  const [input, setInput] = React.useState("")
  const [attachments, setAttachments] = React.useState<Attachment[]>([])
  const [isRecording, setIsRecording] = React.useState(false)
  const [recordingTime, setRecordingTime] = React.useState(0)

  const fileInputRef = React.useRef<HTMLInputElement>(null)
  const mediaRecorderRef = React.useRef<MediaRecorder | null>(null)
  const audioChunksRef = React.useRef<Blob[]>([])
  const recordingTimerRef = React.useRef<ReturnType<typeof setInterval> | null>(null)

  // 清理录音计时器
  React.useEffect(() => {
    return () => {
      if (recordingTimerRef.current) {
        clearInterval(recordingTimerRef.current)
      }
    }
  }, [])

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    const text = input.trim()
    if ((!text && attachments.length === 0) || disabled || isStreaming) return

    // 将附件转为文本描述嵌入消息
    const attachmentDescriptions = attachments
      .map((a) => `[附件: ${a.name} (${formatBytes(a.size)})]`)
      .join("\n")

    const fullMessage = attachmentDescriptions
      ? `${text}\n\n${attachmentDescriptions}`
      : text

    onSend(fullMessage, attachments)
    setInput("")
    setAttachments([])
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault()
      handleSubmit(e as unknown as React.FormEvent)
    }
  }

  // 文件选择
  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || [])
    processFiles(files)
    // reset input
    if (fileInputRef.current) {
      fileInputRef.current.value = ""
    }
  }

  const processFiles = async (files: File[]) => {
    const newAttachments: Attachment[] = []
    for (const file of files) {
      if (file.size > MAX_FILE_SIZE) {
        toast.error(t("file_exceeded_limit", `文件 ${file.name} 超过 10MB 限制`))
        continue
      }
      try {
        const url = await readFileAsDataURL(file)
        const preview = file.type.startsWith("image/")
          ? url
          : undefined
        newAttachments.push({
          id: `att-${Date.now()}-${Math.random()}`,
          name: file.name,
          type: file.type,
          size: file.size,
          url,
          preview,
        })
      } catch (err) {
        console.error("Failed to read file:", err)
      }
    }
    setAttachments((prev) => [...prev, ...newAttachments])
  }

  const removeAttachment = (id: string) => {
    setAttachments((prev) => prev.filter((a) => a.id !== id))
  }

  // 语音录制
  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mediaRecorder = new MediaRecorder(stream, {
        mimeType: "audio/webm;codecs=opus",
      })
      audioChunksRef.current = []

      mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) {
          audioChunksRef.current.push(e.data)
        }
      }

      mediaRecorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop())
        const blob = new Blob(audioChunksRef.current, { type: "audio/webm" })
        const url = await readBlobAsDataURL(blob)
        const attachment: Attachment = {
          id: `audio-${Date.now()}`,
          name: `voice_${recordingTime}s.webm`,
          type: "audio/webm",
          size: blob.size,
          url,
        }
        setAttachments((prev) => [...prev, attachment])
      }

      mediaRecorderRef.current = mediaRecorder
      mediaRecorder.start()
      setIsRecording(true)
      setRecordingTime(0)
      recordingTimerRef.current = setInterval(() => {
        setRecordingTime((t) => t + 1)
      }, 1000)
    } catch (err) {
      console.error("Failed to start recording:", err)
      toast.error(t("mic_permission_denied"))
    }
  }

  const stopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop()
    }
    if (recordingTimerRef.current) {
      clearInterval(recordingTimerRef.current)
      recordingTimerRef.current = null
    }
    setIsRecording(false)
  }

  const canSend = (input.trim().length > 0 || attachments.length > 0) && !disabled && !isStreaming

  return (
    <div className="space-y-2">
      {/* 附件预览栏 */}
      {attachments.length > 0 && (
        <div className="flex gap-2 flex-wrap">
          {attachments.map((att) => (
            <div
              key={att.id}
              className="relative flex items-center gap-2 px-3 py-1.5 rounded-full bg-muted border text-xs group"
            >
              {att.preview ? (
                <img src={att.preview} alt={att.name} className="h-5 w-5 rounded object-cover" />
              ) : att.type.startsWith("audio/") ? (
                <Mic className="h-4 w-4 text-green-600 shrink-0" />
              ) : (
                <FileText className="h-4 w-4 text-blue-600 shrink-0" />
              )}
              <span className="truncate max-w-[120px]">{att.name}</span>
              <span className="text-muted-foreground">{formatBytes(att.size)}</span>
              <button
                type="button"
                title={t("remove_attachment")}
                onClick={() => removeAttachment(att.id)}
                className="ml-1 text-muted-foreground hover:text-destructive transition-colors"
              >
                <X className="h-3 w-3" />
              </button>
            </div>
          ))}
        </div>
      )}

      <form onSubmit={handleSubmit} className="flex items-end gap-2">
        {/* 工具按钮组 */}
        <div className="flex items-end gap-1 shrink-0 pb-1">
          {/* 文件上传 */}
          <input
            aria-label={t("add_attachment")}
            title={t("add_attachment")}
            ref={fileInputRef}
            type="file"
            multiple
            accept={ALLOWED_TYPES.join(",")}
            onChange={handleFileChange}
            className="hidden"
          />
          <Button
            type="button"
            variant="ghost"
            size="icon"
            disabled={disabled || isStreaming}
            onClick={() => fileInputRef.current?.click()}
            title={t("add_attachment")}
          >
            <Paperclip className="h-4 w-4" />
          </Button>

          {/* 语音录制 */}
          {isRecording ? (
            <Button
              type="button"
              variant="destructive"
              size="icon"
              onClick={stopRecording}
              title={`${t("stop_recording")} (${recordingTime}s)`}
              className="animate-pulse"
            >
              <MicOff className="h-4 w-4" />
            </Button>
          ) : (
            <Button
              type="button"
              variant="ghost"
              size="icon"
              disabled={disabled || isStreaming}
              onClick={startRecording}
              title={t("start_recording")}
            >
              <Mic className="h-4 w-4" />
            </Button>
          )}
        </div>

        {/* 输入框 */}
        <Textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={
            isRecording
              ? `${t("sending", "录音中...")} ${recordingTime}s，${t("confirm_skip", "发送后自动停止")}`
              : t("input_placeholder")
          }
          disabled={disabled || isStreaming}
          className="min-h-[44px] max-h-[200px] resize-none py-2 rounded-xl border-2 focus:border-primary/50 transition-soft"
          rows={1}
          style={{
            height: "auto",
            overflow: "auto",
          }}
          onInput={(e) => {
            const target = e.target as HTMLTextAreaElement
            target.style.height = "auto"
            const lineHeight = 24
            const maxLines = 10
            target.style.height = Math.min(target.scrollHeight, lineHeight * maxLines) + "px"
          }}
        />

        <Button
          type="submit"
          size="icon"
          disabled={!canSend}
          className="shrink-0 h-[44px] w-[44px] rounded-xl bg-gradient-primary hover:opacity-90 shadow-soft hover:shadow-soft-lg transition-soft"
        >
          {isStreaming ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
        </Button>
      </form>
    </div>
  )
}

// ── Helpers ────────────────────────────────────────────────────────────────

function readFileAsDataURL(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as string)
    reader.onerror = reject
    reader.readAsDataURL(file)
  })
}

function readBlobAsDataURL(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as string)
    reader.onerror = reject
    reader.readAsDataURL(blob)
  })
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes}B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)}KB`
  return `${(bytes / 1024 / 1024).toFixed(1)}MB`
}
