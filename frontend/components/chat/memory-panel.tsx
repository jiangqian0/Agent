"use client"

import * as React from "react"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Card, CardContent } from "@/components/ui/card"
import { cn } from "@/lib/utils"
import { format } from "date-fns"
import { Brain, Sparkles, AlertTriangle, CheckCircle2, BookOpen, Lightbulb, RefreshCw, Settings, Database, Trash2 } from "lucide-react"
import { useI18n } from "@/lib/stores/i18n-store"
import { Memory } from "@/lib/types"
import { agentApi } from "@/lib/api/agent"
import { MemorySettingsPanel } from "./memory-settings"
import { CrossSessionImportPanel } from "./cross-session-import"

const MEMORY_TYPE_CONFIG: Record<string, { labelKey: string; icon: React.ReactNode; color: string; bgColor: string }> = {
  project_knowledge: { labelKey: "memory_type_project_knowledge", icon: <BookOpen className="h-3 w-3" />, color: "text-purple-600", bgColor: "bg-purple-500/10" },
  pattern_error: { labelKey: "memory_type_pattern_error", icon: <AlertTriangle className="h-3 w-3" />, color: "text-red-600", bgColor: "bg-red-500/10" },
  pattern_success: { labelKey: "memory_type_pattern_success", icon: <CheckCircle2 className="h-3 w-3" />, color: "text-green-600", bgColor: "bg-green-500/10" },
  reference: { labelKey: "memory_type_reference", icon: <Sparkles className="h-3 w-3" />, color: "text-orange-600", bgColor: "bg-orange-500/10" },
  working: { labelKey: "memory_type_working", icon: <Brain className="h-3 w-3" />, color: "text-gray-600", bgColor: "bg-gray-500/10" },
}

interface MemoryPanelProps {
  memories: Memory[]
  sessionId?: string
  /** 刷新后通知父组件重新拉取记忆列表 */
  onRefresh?: () => void
}

export function MemoryPanel({ memories, sessionId, onRefresh }: MemoryPanelProps) {
  const t = useI18n((s) => s.t)
  const [filter, setFilter] = React.useState<string>("all")
  const [loading, setLoading] = React.useState(false)
  const [settingsOpen, setSettingsOpen] = React.useState(false)
  const [importOpen, setImportOpen] = React.useState(false)
  const [extractedCount, setExtractedCount] = React.useState<number | null>(null)

  const filteredMemories = React.useMemo(() => {
    if (filter === "all") return memories
    return memories.filter((m) => m.memoryType === filter)
  }, [memories, filter])

  React.useEffect(() => { setExtractedCount(null) }, [filter])

  const grouped = React.useMemo(() => {
    const map = new Map<string, Memory[]>()
    for (const mem of filteredMemories) {
      const arr = map.get(mem.memoryType) || []
      arr.push(mem)
      map.set(mem.memoryType, arr)
    }
    return map
  }, [filteredMemories])

  const handleRefresh = async () => {
    setLoading(true)
    setExtractedCount(null)
    try {
      if (sessionId) {
        const res = await agentApi.extractSessionMemories(sessionId)
        setExtractedCount(res.extracted_count ?? res.memories?.length ?? 0)
      }
    } catch {}
    onRefresh?.()
    setLoading(false)
  }

  const handleForgetting = async () => {
    setLoading(true)
    try {
      await agentApi.extractAndForget()
    } catch {}
    onRefresh?.()
    setLoading(false)
  }

  const typeOptions = [
    { value: "all", label: t("memory_all") },
    ...Object.keys(MEMORY_TYPE_CONFIG).map((k) => ({
      value: k,
      label: t(MEMORY_TYPE_CONFIG[k].labelKey),
    })),
  ]

  return (
    <>
      <div className="flex flex-col h-full">
        {/* Header */}
        <div className="px-3 py-2 border-b flex items-center gap-2 shrink-0">
          <Badge variant="info" className="text-sm">{t("memory")}</Badge>
          <span className="text-sm text-muted-foreground">{memories.length} {t("complete", "条")}</span>
          {extractedCount !== null && (
            <span className="text-xs text-muted-foreground">
              +{extractedCount}
            </span>
          )}
          <button
            onClick={() => setImportOpen(true)}
            className="ml-auto text-sm text-muted-foreground hover:text-foreground"
            title={t("cross_session_import", "跨会话导入")}
          >
            <Database className="h-3 w-3" />
          </button>
          <button
            onClick={handleForgetting}
            className="text-sm text-muted-foreground hover:text-foreground"
            title={t("memory_forgetting", "遗忘机制")}
          >
            <Trash2 className="h-3 w-3" />
          </button>
          <button
            onClick={() => setSettingsOpen(true)}
            className="text-sm text-muted-foreground hover:text-foreground"
            title={t("memory_settings", "记忆设置")}
          >
            <Settings className="h-3 w-3" />
          </button>
          <button
            onClick={handleRefresh}
            className="text-sm text-muted-foreground hover:text-foreground"
            title={t("memory_refresh")}
          >
            <RefreshCw className={cn("h-3 w-3", loading && "animate-spin")} />
          </button>
        </div>

        {/* Filter tabs */}
        <div className="flex gap-1 px-2 py-1.5 border-b overflow-x-auto shrink-0">
          {typeOptions.map((opt) => (
            <button
              key={opt.value}
              onClick={() => setFilter(opt.value)}
              className={cn(
                "shrink-0 px-2 py-1 rounded text-sm transition-colors",
                filter === opt.value
                  ? "bg-primary text-primary-foreground"
                  : "bg-muted text-muted-foreground hover:bg-muted/80"
              )}
            >
              {opt.label}
            </button>
          ))}
        </div>

        {/* Memory list */}
        <ScrollArea className="flex-1">
          {filteredMemories.length === 0 ? (
            <div className="flex items-center justify-center h-32 text-sm text-muted-foreground">
              <div className="text-center space-y-2">
                <Brain className="h-8 w-8 mx-auto opacity-30" />
                <p>{filter === "all" ? t("no_memory_data") : t("no_memory_in_type")}</p>
                <p className="text-xs text-muted-foreground/60">
                  {t("memory_auto_extract")}
                </p>
              </div>
            </div>
          ) : (
            <div className="p-3 space-y-5">
              {Array.from(grouped.entries()).map(([type, items]) => {
                const cfg = MEMORY_TYPE_CONFIG[type] || MEMORY_TYPE_CONFIG.reference
                return (
                  <div key={type}>
                    <div className="flex items-center gap-2 mb-2">
                      <span className={cn("flex items-center gap-1 text-sm font-medium", cfg.color)}>
                        {cfg.icon}
                        <span>{t(cfg.labelKey)}</span>
                      </span>
                      <span className="text-sm text-muted-foreground">({items.length})</span>
                    </div>
                    <div className="space-y-2">
                      {items.map((mem) => (
                        <MemoryCard key={mem.id} memory={mem} />
                      ))}
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </ScrollArea>
      </div>

      <MemorySettingsPanel open={settingsOpen} onOpenChange={setSettingsOpen} sessionId={sessionId} />
      <CrossSessionImportPanel
        open={importOpen}
        onOpenChange={setImportOpen}
        currentSessionId={sessionId}
        onImportComplete={handleRefresh}
      />
    </>
  )
}

function MemoryCard({ memory }: { memory: Memory }) {
  const cfg = MEMORY_TYPE_CONFIG[memory.memoryType] || MEMORY_TYPE_CONFIG.reference

  return (
    <Card className={cn("text-xs transition-colors hover:border-primary/30", cfg.bgColor)}>
      <CardContent className="p-3 space-y-2">
        <p className="text-foreground whitespace-pre-wrap leading-relaxed">
          {memory.content}
        </p>

        <div className="flex items-center gap-2 flex-wrap">
          <div className="flex items-center gap-1">
            {Array.from({ length: 5 }).map((_, i) => (
              <span
                key={i}
                className={cn(
                  "text-xs",
                  i < Math.round(memory.importance * 5) ? "text-yellow-500" : "text-gray-200"
                )}
              >
                ★
              </span>
            ))}
          </div>

          {memory.tags?.map((tag) => (
            <Badge key={tag} variant="outline" className="text-xs">
              {tag}
            </Badge>
          ))}

          <span className="ml-auto text-xs text-muted-foreground flex items-center gap-1">
            <RefreshCw className="h-2.5 w-2.5" />
            {memory.usageCount}
          </span>

          <span className="text-muted-foreground">
            {format(new Date(memory.createdAt), "MM/dd HH:mm")}
          </span>
        </div>
      </CardContent>
    </Card>
  )
}
