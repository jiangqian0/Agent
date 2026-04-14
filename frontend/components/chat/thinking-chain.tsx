"use client"

import * as React from "react"
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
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
  thinking: "思考",
  tool_call: "工具调用",
  tool_result: "工具结果",
  memory_read: "记忆读取",
  memory_write: "记忆写入",
  file_change: "文件变更",
  sub_agent_start: "子代理启动",
  sub_agent_end: "子代理结束",
  error: "错误",
  complete: "完成",
  metadata: "元数据",
  needs_confirmation: "危险确认",
}

export function ThinkingChain({ events }: ThinkingChainProps) {
  if (events.length === 0) return null

  return (
    <Accordion type="single" collapsible className="w-full">
      <AccordionItem value="thinking">
        <AccordionTrigger className="py-1 text-xs text-muted-foreground hover:no-underline">
          思维链 ({events.length}步)
        </AccordionTrigger>
        <AccordionContent>
          <div className="space-y-2 rounded-md border bg-card p-3">
            {events.map((event, idx) => (
              <div key={idx} className="flex flex-col gap-1 text-xs">
                <div className="flex items-center gap-2">
                  <Badge variant={EVENT_COLORS[event.type] as "default"} className="text-xs">
                    {EVENT_LABELS[event.type] || event.type}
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
