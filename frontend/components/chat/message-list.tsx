"use client"

import * as React from "react"
import { ScrollArea } from "@/components/ui/scroll-area"
import { MessageItem } from "./message-item"
import { useI18n } from "@/lib/stores/i18n-store"
import type { Message } from "@/lib/types"

interface MessageListProps {
  messages: Message[]
  isStreaming: boolean
  streamingThinking?: string
  onScroll?: () => void
  onResend?: (content: string) => void
}

export function MessageList({ messages, isStreaming, streamingThinking, onScroll, onResend }: MessageListProps) {
  const t = useI18n((s) => s.t)
  const bottomRef = React.useRef<HTMLDivElement>(null)

  React.useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [messages, isStreaming])

  return (
    <div className="relative flex flex-col h-full w-full overflow-hidden">
      {messages.length === 0 && !isStreaming ? (
        <div className="flex-1 flex flex-col items-center justify-center text-center space-y-3 min-h-0">
          <div className="h-14 w-14 rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg">
            <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
            </svg>
          </div>
          <div>
            <p className="text-base font-semibold text-foreground">{t("empty_messages_title")}</p>
            <p className="text-sm text-muted-foreground mt-1">{t("empty_messages_subtitle")}</p>
          </div>
        </div>
      ) : (
        <ScrollArea className="flex-1 px-6 py-6" onScroll={onScroll}>
          <div className="mx-auto max-w-3xl space-y-6 pr-4">
            {messages.map((msg, idx) => (
              <MessageItem
                key={msg.id}
                message={msg}
                isStreaming={isStreaming && idx === messages.length - 1}
                streamingThinking={(isStreaming && idx === messages.length - 1) ? streamingThinking : undefined}
                onResend={onResend}
              />
            ))}
            {isStreaming && messages.length === 0 && (
              <div className="flex items-center justify-center py-12 text-muted-foreground text-sm">
                {t("ai_thinking")}
              </div>
            )}
            <div ref={bottomRef} />
          </div>
        </ScrollArea>
      )}
    </div>
  )
}
