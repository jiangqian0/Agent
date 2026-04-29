"use client"

import * as React from "react"
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { formatDuration } from "@/lib/utils"
import { useI18n } from "@/lib/stores/i18n-store"
import type { ToolLog, StreamEvent } from "@/lib/types"
import { format } from "date-fns"

interface ToolLogPanelProps {
  logs: ToolLog[]
  currentEvent?: StreamEvent
}

export function ToolLogPanel({ logs, currentEvent }: ToolLogPanelProps) {
  const t = useI18n((s) => s.t)
  const isActive = currentEvent?.type === "tool_call" || currentEvent?.type === "tool_result"

  // 去重：使用 Map 确保 id 唯一
  const uniqueLogs = React.useMemo(() => {
    const seen = new Set<string>()
    return logs.filter((log) => {
      if (seen.has(log.id)) return false
      seen.add(log.id)
      return true
    })
  }, [logs])

  return (
    <div className="flex flex-col h-full">
      <div className="px-3 py-2 border-b flex items-center gap-2">
        <Badge variant="orange" className="text-sm">{t("tools")}</Badge>
        <span className="text-sm text-muted-foreground">{uniqueLogs.length} {t("files", "条记录")}</span>
        {isActive && <span className="ml-auto h-2 w-2 rounded-full bg-orange-500 animate-pulse" />}
      </div>
      <ScrollArea className="flex-1">
        {uniqueLogs.length === 0 ? (
          <div className="flex items-center justify-center h-32 text-sm text-muted-foreground">
            {t("loading", "暂无工具调用")}
          </div>
        ) : (
          <Accordion type="multiple" className="px-3 py-2">
            {uniqueLogs.map((log) => (
              <AccordionItem key={log.id} value={log.id} className="border-b">
                <AccordionTrigger className="py-2 text-sm hover:no-underline">
                  <div className="flex items-center gap-2 w-full">
                    <Badge variant="outline" className="text-sm">{log.toolName}</Badge>
                    <span className="text-muted-foreground">{log.toolProvider}</span>
                    <span
                      className={cn(
                        "ml-auto h-2 w-2 rounded-full shrink-0",
                        log.status === "running" ? "bg-yellow-500 animate-pulse" :
                        log.status === "success" || log.status === "completed"
                          ? "bg-green-500"
                          : "bg-red-500"
                      )}
                    />
                    {log.durationMs && (
                      <span className="text-sm text-muted-foreground ml-1">
                        {formatDuration(log.durationMs)}
                      </span>
                    )}
                  </div>
                </AccordionTrigger>
                <AccordionContent>
                  <div className="space-y-2 text-sm">
                    <div>
                      <div className="font-medium text-muted-foreground mb-1">{t("input_params")}:</div>
                      <pre className="bg-muted rounded p-2 overflow-x-auto whitespace-pre-wrap">
                        {JSON.stringify(log.inputParams, null, 2)}
                      </pre>
                    </div>
                    {log.output && (
                      <div>
                        <div className="font-medium text-muted-foreground mb-1">{t("output")}:</div>
                        <pre className="bg-muted rounded p-2 overflow-x-auto whitespace-pre-wrap">
                          {JSON.stringify(log.output, null, 2)}
                        </pre>
                      </div>
                    )}
                    {log.error && (
                      <div className="text-destructive">{t("error")}: {log.error}</div>
                    )}
                    <div className="text-muted-foreground">
                      {format(new Date(log.createdAt), "HH:mm:ss")}
                    </div>
                  </div>
                </AccordionContent>
              </AccordionItem>
            ))}
          </Accordion>
        )}
      </ScrollArea>
    </div>
  )
}

function cn(...classes: (string | undefined | null | false)[]): string {
  return classes.filter(Boolean).join(" ")
}
