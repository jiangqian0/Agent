"use client"

import * as React from "react"
import { Bot, User, RotateCcw, Copy, Check } from "lucide-react"
import ReactMarkdown from "react-markdown"
import remarkGfm from "remark-gfm"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import { useI18n } from "@/lib/stores/i18n-store"
import type { Message } from "@/lib/types"
import { ThinkingChain } from "./thinking-chain"
import type { Components } from "react-markdown"

function CopyButton({ code }: { code: string }) {
  const [copied, setCopied] = React.useState(false)

  const handleCopy = async () => {
    await navigator.clipboard.writeText(code)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <Button
      variant="ghost"
      size="icon"
      onClick={handleCopy}
      className="absolute top-2 right-2 h-7 w-7 opacity-0 group-hover:opacity-100 transition-opacity"
      title={copied ? "已复制" : "复制代码"}
    >
      {copied ? <Check className="h-3.5 w-3.5 text-green-500" /> : <Copy className="h-3.5 w-3.5" />}
    </Button>
  )
}

const markdownComponents: Components = {
  code({ className, children, ...props }) {
    const match = /language-(\w+)/.exec(className || "")
    const code = String(children).replace(/\n$/, "")

    if (!match) {
      return (
        <code className={cn("bg-muted px-1.5 py-0.5 rounded text-sm font-mono text-rose-500", className)} {...props}>
          {children}
        </code>
      )
    }

    return (
      <div className="relative group">
        <pre className="bg-[#1e1e1e] dark:bg-[#0d1117] rounded-lg p-4 my-2 overflow-x-auto text-sm">
          <code className={cn("text-[#d4d4d4] font-mono", className)} {...props}>
            {children}
          </code>
        </pre>
        <CopyButton code={code} />
      </div>
    )
  },
  pre({ children }) {
    return <>{children}</>
  },
  a({ href, children }) {
    return (
      <a
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        className="text-emerald-600 hover:text-emerald-700 underline underline-offset-2"
      >
        {children}
      </a>
    )
  },
  table({ children }) {
    return (
      <div className="overflow-x-auto my-2 rounded-lg border">
        <table className="min-w-full text-sm">{children}</table>
      </div>
    )
  },
  th({ children }) {
    return <th className="border-b border-r bg-muted/60 px-3 py-1.5 text-left font-medium">{children}</th>
  },
  td({ children }) {
    return <td className="border-b border-r px-3 py-1.5">{children}</td>
  },
  ul({ children }) {
    return <ul className="list-disc list-inside space-y-1 my-1">{children}</ul>
  },
  ol({ children }) {
    return <ol className="list-decimal list-inside space-y-1 my-1">{children}</ol>
  },
  li({ children }) {
    return <li className="text-sm leading-relaxed">{children}</li>
  },
  blockquote({ children }) {
    return (
      <blockquote className="border-l-4 border-emerald-400 pl-3 my-2 text-slate-600 italic bg-emerald-50/40 rounded-r-lg py-1">
        {children}
      </blockquote>
    )
  },
  h1({ children }) {
    return <h1 className="text-xl font-bold mt-4 mb-2">{children}</h1>
  },
  h2({ children }) {
    return <h2 className="text-lg font-bold mt-3 mb-1.5">{children}</h2>
  },
  h3({ children }) {
    return <h3 className="text-base font-semibold mt-2 mb-1">{children}</h3>
  },
  p({ children }) {
    return <p className="text-sm leading-relaxed">{children}</p>
  },
}

interface MessageItemProps {
  message: Message
  isStreaming?: boolean
  streamingThinking?: string
  onResend?: (content: string) => void
}

export function MessageItem ({ message, isStreaming, streamingThinking, onResend }: MessageItemProps) {
  const t = useI18n((s) => s.t)
  const [hovered, setHovered] = React.useState(false)
  const [thinkingHeight, setThinkingHeight] = React.useState(128)
  const [isDragging, setIsDragging] = React.useState(false)
  const isUser = message.role === "user"
  const isAssistant = message.role === "assistant"
  const isTool = message.role === "tool"

  const thinkingEvents = message.streamEvents?.filter((e) => e.type === "thinking") || []

  const handleDrag = React.useCallback((e: React.MouseEvent) => {
    e.preventDefault()
    setIsDragging(true)
    const startY = e.clientY
    const startHeight = thinkingHeight

    const onMove = (moveEvent: MouseEvent) => {
      const delta = startY - moveEvent.clientY
      const newHeight = Math.min(Math.max(64, startHeight + delta), 400)
      setThinkingHeight(newHeight)
    }

    const onUp = () => {
      setIsDragging(false)
      document.removeEventListener("mousemove", onMove)
      document.removeEventListener("mouseup", onUp)
    }

    document.addEventListener("mousemove", onMove)
    document.addEventListener("mouseup", onUp)
  }, [thinkingHeight])

  return (
    <div
      className={cn("flex gap-3 py-3.5 group", isUser && "flex-row-reverse")}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      <Avatar className="h-8 w-8 shrink-0 mt-0.5">
        <AvatarFallback
          className={cn(
            "text-xs font-medium transition-all duration-200",
            isUser
              ? "bg-gradient-to-br from-emerald-800 to-teal-800 text-white shadow-sm"
              : isTool
              ? "bg-gradient-to-br from-slate-500 to-slate-600 text-slate-800"
              : "bg-gradient-to-br from-emerald-500 to-teal-500 text-emerald-800"
          )}
        >
          {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
        </AvatarFallback>
      </Avatar>

      <div className={cn("flex flex-col gap-1 max-w-[75%]", isUser && "items-end")}>
        <div className="flex items-center gap-2">
          <Badge
            variant={isUser ? "default" : "secondary"}
            className={cn(
              "text-[13px] px-3 py-1 rounded-full transition-all duration-200",
              isUser && "bg-gradient-to-r from-emerald-800 to-teal-700 text-white shadow-sm",
              isAssistant && "bg-gradient-to-r from-emerald-800 to-teal-600 text-white  border-emerald-500",
              isTool && "bg-gradient-to-r from-slate-400 to-slate-500 text-slate-800 border border-slate-600"
            )}
          >
            {isUser ? t("role_user") : isAssistant ? t("role_assistant") : t("role_tool")}
          </Badge>
          {message.model && (
            <span className="text-[11px] text-muted-foreground">{message.model}</span>
          )}
          {isStreaming && (
            <span className="text-[12px] text-muted-foreground animate-pulse">{t("generating")}</span>
          )}
        </div>

        <div
          className={cn(
            "relative rounded-2xl px-4 py-2.5 text-sm leading-relaxed shadow-sm transition-all duration-200",
            isUser
              ? "bg-gradient-to-br from-emerald-700 to-teal-600 text-white rounded-tr-sm shadow-md"
              : isAssistant
              ? "bg-slate-50/80 border border-slate-200/60 text-foreground rounded-tl-sm shadow-sm"
              : "bg-slate-100 border-l-4 border-slate-400 text-foreground rounded-tl-sm"
          )}
        >
          {isTool ? (
            <div className="rounded-lg border bg-card p-3 text-sm">
              <div className="mb-1 font-medium">{message.content}</div>
              {message.tokenCount !== undefined && (
                <div className="text-xs text-muted-foreground">{t("token_label")}: {message.tokenCount}</div>
              )}
            </div>
          ) : isAssistant ? (
            <div className="markdown-body">
              <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
                {message.content}
              </ReactMarkdown>
            </div>
          ) : (
            <p className="whitespace-pre-wrap">{message.content}</p>
          )}

          {/* 重新发送按钮（用户消息悬浮显示） */}
          {isUser && onResend && (
            <button
              onClick={() => onResend(message.content)}
              className={cn(
                "absolute -left-3 -top-3 flex h-6 w-6 items-center justify-center rounded-full",
                "bg-background border border-border shadow-sm",
                "text-muted-foreground hover:text-primary hover:border-primary/40",
                "opacity-0 group-hover:opacity-100 transition-all duration-150",
                "focus:opacity-100 focus-visible:ring-2 focus-visible:ring-primary/50"
              )}
              title={t("resend")}
            >
              <RotateCcw className="h-3 w-3" />
            </button>
          )}
        </div>

        {/* 流式思考过程 - 放在回复气泡下方 */}
        {isStreaming && streamingThinking && (
          <div className="mt-2 rounded-xl border border-slate-200 bg-slate-50 text-xs relative overflow-hidden">
            <div
              className="flex items-center justify-center h-4 cursor-ns-resize hover:bg-slate-100 transition-all duration-200"
              onMouseDown={handleDrag}
            >
              <div className={cn("w-8 h-0.5 rounded-full transition-all duration-200", isDragging ? "bg-slate-400" : "bg-slate-300")} />
            </div>
            <div className="px-3 pb-2 overflow-y-auto" style={{ maxHeight: thinkingHeight - 16 }}>
              <p className="text-slate-600 whitespace-pre-wrap animate-pulse">{streamingThinking}</p>
            </div>
          </div>
        )}

        {/* 思考过程（思考完成后） */}
        {thinkingEvents.length > 0 && !isStreaming && (
          <div className="mt-0.5">
            <ThinkingChain events={thinkingEvents} />
          </div>
        )}

        {message.tokenCount !== undefined && !isTool && (
          <span className="text-[11px] text-muted-foreground/70">{message.tokenCount} {t("tokens_suffix")}</span>
        )}
      </div>
    </div>
  )
}
