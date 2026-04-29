"use client"

import * as React from "react"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { cn } from "@/lib/utils"
import { useI18n } from "@/lib/stores/i18n-store"
import type { StreamEvent } from "@/lib/types"
import { format } from "date-fns"

interface HookLog {
  id: string
  type: "hook_alert" | "hook_log" | "hook_performance"
  level: string
  hook: string
  message: string
  skill: string
  instructionPreview?: string
  timestamp: string
  success?: boolean
  duration?: number
  warning?: boolean
  piiSummary?: Array<{ type: string; count: number }>
  complianceKeywords?: string[]
}

interface HookPanelProps {
  events: StreamEvent[]
  currentEvent?: StreamEvent
}

const LEVEL_STYLES: Record<string, { bg: string; text: string; labelKey: string }> = {
  critical: { bg: "bg-red-100 dark:bg-red-950/40", text: "text-red-700 dark:text-red-300", labelKey: "hook_level_critical" },
  warning: { bg: "bg-yellow-100 dark:bg-yellow-950/40", text: "text-yellow-700 dark:text-yellow-300", labelKey: "hook_level_warning" },
  caution: { bg: "bg-orange-100 dark:bg-orange-950/40", text: "text-orange-700 dark:text-orange-300", labelKey: "hook_level_caution" },
  info: { bg: "bg-blue-100 dark:bg-blue-950/40", text: "text-blue-700 dark:text-blue-300", labelKey: "hook_level_info" },
}

const ACTION_LABELS: Record<string, string> = {
  file_write: "hook_action_file_write",
  command_exec: "hook_action_command_exec",
  skill_exec: "hook_action_skill_exec",
  data_modify: "hook_action_data_modify",
}

function parseHookEvent(event: StreamEvent): HookLog | null {
  const data = event.data as Record<string, unknown> | undefined
  if (!data) return null

  const level = String(data.level ?? "info")
  const skill = String(data.skill ?? "unknown")
  const hookName = String(data.hook ?? "")
  const message = String(data.message ?? "")

  if (event.type === "hook_alert") {
    return {
      id: `hook-alert-${Date.now()}-${Math.random()}`,
      type: "hook_alert",
      level,
      hook: hookName,
      message,
      skill,
      instructionPreview: data.instruction_preview as string | undefined,
      timestamp: event.timestamp,
      piiSummary: data.pii_summary as Array<{ type: string; count: number }> | undefined,
      complianceKeywords: data.compliance_keywords as string[] | undefined,
    }
  }

  if (event.type === "hook_log") {
    return {
      id: `hook-log-${Date.now()}-${Math.random()}`,
      type: "hook_log",
      level: data.success ? "info" : "caution",
      hook: hookName,
      message,
      skill,
      timestamp: event.timestamp,
      success: data.success as boolean | undefined,
      duration: data.duration as number | undefined,
      warning: data.warning as boolean | undefined,
    }
  }

  if (event.type === "hook_performance") {
    return {
      id: `hook-perf-${Date.now()}-${Math.random()}`,
      type: "hook_performance",
      level: "info",
      hook: hookName,
      message,
      skill,
      timestamp: event.timestamp,
      duration: data.duration as number | undefined,
    }
  }

  return null
}

function HookAlertCard({ log, t }: { log: HookLog; t: (key: string) => string }) {
  const [expanded, setExpanded] = React.useState(false)
  const style = LEVEL_STYLES[log.level] ?? LEVEL_STYLES.info
  const isActive = true

  return (
    <div className={cn("rounded-lg border p-3 space-y-2 transition-all", style.bg, isActive && "border-current/30")}>
      <div className="flex items-center gap-2">
        <Badge variant={LEVEL_STYLES[log.level] ? LEVEL_STYLES[log.level].text as "default" : "outline"} className="text-sm">{t(style.labelKey)}</Badge>
        <Badge variant="outline" className="text-sm">{log.hook}</Badge>
        <Badge variant="outline" className="text-sm ml-auto">{log.skill}</Badge>
      </div>
      <div className={cn("text-sm", style.text)}>{log.message}</div>

      {log.piiSummary && log.piiSummary.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {log.piiSummary.map((item, i) => (
            <Badge key={i} variant="warning" className="text-sm">
              {item.type} ×{item.count}
            </Badge>
          ))}
          <Badge variant="orange" className="text-sm">{t("hook_pii_audit")}</Badge>
        </div>
      )}

      {log.complianceKeywords && log.complianceKeywords.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {log.complianceKeywords.map((kw, i) => (
            <Badge key={i} variant="purple" className="text-sm">{kw}</Badge>
          ))}
          <Badge variant="destructive" className="text-sm">{t("hook_strict_monitoring")}</Badge>
        </div>
      )}

      {log.instructionPreview && (
        <div className="text-sm bg-muted rounded p-2 font-mono truncate">
          {log.instructionPreview}
        </div>
      )}

      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <span>{format(new Date(log.timestamp), "HH:mm:ss")}</span>
        <button onClick={() => setExpanded(!expanded)} className="ml-auto text-primary hover:underline">
          {expanded ? t("hook_collapse") : t("hook_view_details")}
        </button>
      </div>
    </div>
  )
}

function HookLogCard({ log }: { log: HookLog }) {
  return (
    <div className="rounded-lg border p-3 space-y-2">
      <div className="flex items-center gap-2">
        <span className={cn(
          "h-2 w-2 rounded-full shrink-0",
          log.success === false ? "bg-red-500" : "bg-green-500"
        )} />
        <Badge variant="outline" className="text-sm">{log.hook}</Badge>
        <Badge variant="outline" className="text-sm ml-auto">{log.skill}</Badge>
        {log.warning && <Badge variant="orange" className="text-sm">含告警</Badge>}
      </div>
      <div className="text-sm">{log.message}</div>
      <div className="flex items-center gap-2 text-xs text-muted-foreground">
        <span>{format(new Date(log.timestamp), "HH:mm:ss")}</span>
        {log.duration !== undefined && log.duration > 0 && (
          <span>耗时 {log.duration.toFixed(1)}s</span>
        )}
      </div>
    </div>
  )
}

export function HookPanel({ events, currentEvent }: HookPanelProps) {
  const t = useI18n((s) => s.t)
  const [activeTab, setActiveTab] = React.useState("alerts")

  const hookLogs = React.useMemo<HookLog[]>(() => {
    const logs: HookLog[] = []
    for (const ev of events) {
      if (ev.type === "hook_alert" || ev.type === "hook_log") {
        const log = parseHookEvent(ev)
        if (log) logs.push(log)
      }
    }
    return logs
  }, [events])

  const alerts = hookLogs.filter((l) => l.type === "hook_alert")
  const logs = hookLogs.filter((l) => l.type === "hook_log" || l.type === "hook_performance")
  const hasCritical = alerts.some((a) => a.level === "critical")
  const hasWarning = alerts.some((a) => a.level === "warning")

  return (
    <div className="flex flex-col h-full">
      <div className="px-3 py-2 border-b flex items-center gap-2">
        <Badge variant={hasCritical ? "destructive" : hasWarning ? "warning" : "info"} className="text-sm">
          {t("hooks")}
        </Badge>
        <span className="text-sm text-muted-foreground">
          {hookLogs.length} {t("complete", "条记录")}
          {hasCritical && ` · ${t("hook_level_critical", "含危险告警")}`}
        </span>
        {(currentEvent?.type === "hook_alert" || currentEvent?.type === "hook_log") && (
          <span className="ml-auto h-2 w-2 rounded-full bg-orange-500 animate-pulse" />
        )}
      </div>

      <div className="px-3 pt-2">
        <div className="grid grid-cols-2 gap-1 text-sm">
          <button
            onClick={() => setActiveTab("alerts")}
            className={cn(
              "py-1.5 rounded-md text-center transition-colors",
              activeTab === "alerts"
                ? "bg-orange-100 text-orange-700 dark:bg-orange-900/40 dark:text-orange-300 font-medium"
                : "text-muted-foreground hover:bg-muted"
            )}
          >
            {t("hook_alert")} {alerts.length > 0 && `(${alerts.length})`}
          </button>
          <button
            onClick={() => setActiveTab("logs")}
            className={cn(
              "py-1.5 rounded-md text-center transition-colors",
              activeTab === "logs"
                ? "bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300 font-medium"
                : "text-muted-foreground hover:bg-muted"
            )}
          >
            {t("hook_log")} {logs.length > 0 && `(${logs.length})`}
          </button>
        </div>
      </div>

      <ScrollArea className="flex-1 px-3 py-2">
        {activeTab === "alerts" && (
          <div className="space-y-2">
            {alerts.length === 0 ? (
              <div className="flex items-center justify-center h-32 text-sm text-muted-foreground">
                {t("hook_no_alerts")}
              </div>
            ) : (
              alerts.map((log) => (
                <HookAlertCard key={log.id} log={log} t={t} />
              ))
            )}
          </div>
        )}

        {activeTab === "logs" && (
          <div className="space-y-2">
            {logs.length === 0 ? (
              <div className="flex items-center justify-center h-32 text-sm text-muted-foreground">
                {t("hook_no_logs")}
              </div>
            ) : (
              logs.map((log) => (
                <HookLogCard key={log.id} log={log} />
              ))
            )}
          </div>
        )}
      </ScrollArea>
    </div>
  )
}
