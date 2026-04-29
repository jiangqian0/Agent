"use client"

import * as React from "react"
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { useI18n } from "@/lib/stores/i18n-store"
import type { StreamEvent } from "@/lib/types"
import { format } from "date-fns"

interface ThinkingChainProps {
  events: StreamEvent[]
}

const EVENT_COLORS: Record<string, string> = {
  thinking: "purple",
  tool_call: "orange",
  tool_result: "orange",
  memory_read: "info",
  memory_write: "success",
  file_change: "yellow",
  sub_agent_start: "cyan",
  sub_agent_end: "cyan",
  error: "destructive",
  complete: "success",
  metadata: "secondary",
  needs_confirmation: "destructive",
}

const EVENT_LABELS: Record<string, string> = {
  thinking: "thinking_event_thinking",
  tool_call: "thinking_event_tool_call",
  tool_result: "thinking_event_tool_result",
  memory_read: "thinking_event_memory_read",
  memory_write: "thinking_event_memory_write",
  file_change: "thinking_event_file_change",
  sub_agent_start: "thinking_event_sub_agent_start",
  sub_agent_end: "thinking_event_sub_agent_end",
  error: "thinking_event_error",
  complete: "thinking_event_complete",
  metadata: "thinking_event_metadata",
  needs_confirmation: "thinking_event_needs_confirmation",
}

export function ThinkingChain({ events }: ThinkingChainProps) {
  const t = useI18n((s) => s.t)
  if (events.length === 0) return null

  return (
    <Accordion type="single" collapsible className="w-full">
      <AccordionItem value="thinking">
        <AccordionTrigger className="py-1 text-xs text-muted-foreground hover:no-underline">
          {t("thinking_chain_title")} ({events.length}{t("thinking_chain_step")})
        </AccordionTrigger>
        <AccordionContent>
          <div className="space-y-2 rounded-md border bg-card p-3">
            {events.map((event, idx) => (
              <div key={idx} className="flex flex-col gap-1 text-xs">
                <div className="flex items-center gap-2">
                  <Badge variant={EVENT_COLORS[event.type] as "default"} className="text-xs">
                    {t(EVENT_LABELS[event.type] || event.type)}
                  </Badge>
                  <span className="text-muted-foreground">
                    {format(new Date(event.timestamp), "HH:mm:ss")}
                  </span>
                </div>
                <p className="whitespace-pre-wrap text-muted-foreground max-h-32 overflow-y-auto">{event.content}</p>
              </div>
            ))}
          </div>
        </AccordionContent>
      </AccordionItem>
    </Accordion>
  )
}
