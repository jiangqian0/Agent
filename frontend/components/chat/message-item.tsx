"use client"

import * as React from "react"
import { Bot, User } from "lucide-react"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { cn } from "@/lib/utils"
import type { Message } from "@/lib/types"
import { ThinkingChain } from "./thinking-chain"

interface MessageItemProps {
  message: Message
  isStreaming?: boolean
}

function renderMarkdown(content: string): string {
  let html = content
    .replace(/```(\w*)\n?([\s\S]*?)```/g, '<pre class="bg-muted rounded p-3 my-2 overflow-x-auto text-sm"><code>$2</code></pre>')
    .replace(/`([^`]+)`/g, '<code class="bg-muted px-1 py-0.5 rounded text-sm font-mono">$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/\*([^*]+)\*/g, '<em>$1</em>')
    .replace(/\n/g, "<br/>")
  return html
}

export function MessageItem({ message, isStreaming }: MessageItemProps) {
  const isUser = message.role === "user"
  const isAssistant = message.role === "assistant"
  const isTool = message.role === "tool"

  const thinkingEvents = message.streamEvents?.filter(
    (e) => e.type === "thinking"
  ) || []

  return (
    <div className={cn("flex gap-3 py-4", isUser && "flex-row-reverse")}>
      <Avatar className="h-8 w-8 shrink-0">
        <AvatarFallback className={cn(isUser ? "bg-blue-100 text-blue-600" : "bg-primary/10")}>
          {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
        </AvatarFallback>
      </Avatar>

      <div className={cn("flex flex-col gap-1 max-w-[75%]", isUser && "items-end")}>
        <div className="flex items-center gap-2">
          <Badge variant={isUser ? "default" : isAssistant ? "secondary" : "outline"} className="text-xs">
            {isUser ? "用户" : isAssistant ? "助手" : "工具"}
          </Badge>
          {message.model && (
            <span className="text-xs text-muted-foreground">{message.model}</span>
          )}
          {isStreaming && (
            <span className="text-xs text-muted-foreground animate-pulse">生成中...</span>
          )}
        </div>

        {isTool ? (
          <div className="rounded-lg border bg-card p-3 text-sm">
            <div className="mb-1 font-medium">{message.content}</div>
            {message.tokenCount !== undefined && (
              <div className="text-xs text-muted-foreground">token: {message.tokenCount}</div>
            )}
          </div>
        ) : (
          <div
            className={cn(
              "rounded-2xl px-4 py-2 text-sm",
              isUser
                ? "bg-primary text-primary-foreground rounded-tr-sm"
                : "bg-muted rounded-tl-sm"
            )}
          >
            {isAssistant ? (
              <div dangerouslySetInnerHTML={{ __html: renderMarkdown(message.content) }} />
            ) : (
              <p className="whitespace-pre-wrap">{message.content}</p>
            )}
          </div>
        )}

        {thinkingEvents.length > 0 && (
          <ThinkingChain events={thinkingEvents} />
        )}

        {message.tokenCount !== undefined && !isTool && (
          <span className="text-xs text-muted-foreground">{message.tokenCount} tokens</span>
        )}
      </div>
    </div>
  )
}
