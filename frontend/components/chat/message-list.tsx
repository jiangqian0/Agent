"use client"

import * as React from "react"
import { ScrollArea } from "@/components/ui/scroll-area"
import { MessageItem } from "./message-item"
import type { Message } from "@/lib/types"

interface MessageListProps {
  messages: Message[]
  isStreaming: boolean
  onScroll?: () => void
}

export function MessageList({ messages, isStreaming, onScroll }: MessageListProps) {
  const bottomRef = React.useRef<HTMLDivElement>(null)

  React.useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [messages, isStreaming])

  return (
    <ScrollArea className="h-full max-h-full px-4" onScroll={onScroll}>
      <div className="mx-auto max-w-3xl space-y-1">
        {messages.map((msg, idx) => (
          <MessageItem
            key={msg.id}
            message={msg}
            isStreaming={isStreaming && idx === messages.length - 1}
          />
        ))}
        {isStreaming && messages.length === 0 && (
          <div className="flex items-center justify-center py-12 text-muted-foreground text-sm">
            助手正在思考...
          </div>
        )}
        <div ref={bottomRef} />
      </div>
    </ScrollArea>
  )
}
