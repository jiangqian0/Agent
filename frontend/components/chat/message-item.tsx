"use client"

import * as React from "react"
import { Bot, User, RotateCcw } from "lucide-react"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import type { Message } from "@/lib/types"
import { ThinkingChain } from "./thinking-chain"

interface MessageItemProps {
  message: Message
  isStreaming?: boolean
  streamingThinking?: string
  onResend?: (content: string) => void
}

function renderMarkdown(content: string): string {
  const html = content
    .replace(/```(\w*)\n?([\s\S]*?)```/g, '<pre class="bg-muted rounded-lg p-3 my-2 overflow-x-auto text-sm"><code>$2</code></pre>')
    .replace(/`([^`]+)`/g, '<code class="bg-muted px-1.5 py-0.5 rounded text-sm font-mono">$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>")
    .replace(/\n/g, "<br/>")
  return html
}

export function MessageItem({ message, isStreaming, streamingThinking, onResend }: MessageItemProps) {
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
            "text-xs font-medium",
            isUser
              ? "bg-gradient-primary text-white"
              : "bg-gradient-to-br from-emerald-50 to-teal-50 text-emerald-600 border border-emerald-100"
          )}
        >
          {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
        </AvatarFallback>
      </Avatar>

      <div className={cn("flex flex-col gap-1 max-w-[75%]", isUser && "items-end")}>
        <div className="flex items-center gap-2">
          <Badge
            variant={isUser ? "default" : isAssistant ? "secondary" : "outline"}
            className={cn(
              "text-[11px] px-2 py-0 rounded-full",
              isUser && "bg-primary/90 text-primary-foreground"
            )}
          >
            {isUser ? "你" : isAssistant ? "助手" : "工具"}
          </Badge>
          {message.model && (
            <span className="text-[11px] text-muted-foreground">{message.model}</span>
          )}
          {isStreaming && (
            <span className="text-[11px] text-muted-foreground animate-pulse">生成中…</span>
          )}
        </div>

        <div
          className={cn(
            "relative rounded-2xl px-4 py-2.5 text-sm leading-relaxed shadow-sm",
            isUser
              ? "bg-primary text-primary-foreground rounded-tr-lg shadow-sm"
              : "bg-gradient-surface border border-border/50 text-foreground rounded-tl-lg"
          )}
        >
          {isTool ? (
            <div className="rounded-lg border bg-card p-3 text-sm">
              <div className="mb-1 font-medium">{message.content}</div>
              {message.tokenCount !== undefined && (
                <div className="text-xs text-muted-foreground">token: {message.tokenCount}</div>
              )}
            </div>
          ) : isAssistant ? (
            <div dangerouslySetInnerHTML={{ __html: renderMarkdown(message.content) }} />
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
              title="重新发送"
            >
              <RotateCcw className="h-3 w-3" />
            </button>
          )}
        </div>

        {/* 流式思考过程 - 可拖拽调整高度 */}
        {isStreaming && streamingThinking && (
          <div className="mt-0.5 rounded-lg border border-primary/20 bg-primary/5 text-xs relative group">
            <div
              className="flex items-center justify-center h-4 cursor-ns-resize hover:bg-primary/10 transition-colors rounded-t-lg"
              onMouseDown={handleDrag}
            >
              <div className={cn("w-8 h-0.5 rounded-full bg-primary/30", isDragging && "bg-primary/60")} />
            </div>
            <div className="px-3 pb-2 overflow-y-auto" style={{ maxHeight: thinkingHeight - 16 }}>
              <p className="text-muted-foreground whitespace-pre-wrap">{streamingThinking}</p>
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
          <span className="text-[11px] text-muted-foreground/70">{message.tokenCount} tokens</span>
        )}
      </div>
    </div>
  )
}
