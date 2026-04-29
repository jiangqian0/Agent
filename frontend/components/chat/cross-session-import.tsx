"use client"

import * as React from "react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog"
import { Database, Search, CheckCircle2, Brain } from "lucide-react"
import { useI18n } from "@/lib/stores/i18n-store"
import { agentApi } from "@/lib/api/agent"
import { cn } from "@/lib/utils"
import { format } from "date-fns"

interface SessionSummary {
  id: string
  title: string
  memoryCount: number
  lastActiveAt: number
}

interface MemoryPreview {
  id: string
  content: string
  memoryType: string
  importance: number
  createdAt: number
}

interface CrossSessionImportPanelProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  currentSessionId?: string
  onImportComplete?: () => void
}

const MEMORY_TYPE_LABELS: Record<string, string> = {
  user_profile: "用户",
  project_knowledge: "项目",
  decision: "决策",
  pattern_success: "成功",
  pattern_error: "失败",
  reference: "参考",
  working: "工作",
}

export function CrossSessionImportPanel({
  open,
  onOpenChange,
  currentSessionId,
  onImportComplete,
}: CrossSessionImportPanelProps) {
  const t = useI18n((s) => s.t)
  const [sessions, setSessions] = React.useState<SessionSummary[]>([])
  const [selectedSession, setSelectedSession] = React.useState<string | null>(null)
  const [memories, setMemories] = React.useState<MemoryPreview[]>([])
  const [selectedMemories, setSelectedMemories] = React.useState<Set<string>>(new Set())
  const [search, setSearch] = React.useState("")
  const [loading, setLoading] = React.useState(false)
  const [importing, setImporting] = React.useState(false)

  React.useEffect(() => {
    if (open) {
      loadSessions()
    }
  }, [open, currentSessionId])

  const loadSessions = async () => {
    setLoading(true)
    try {
      const res = await agentApi.getSessionList()
      const filtered = (res || []).filter((s: SessionSummary) => s.id !== currentSessionId && s.memoryCount > 0)
      setSessions(filtered)
    } catch (e) {
      console.error("Failed to load sessions:", e)
      setSessions([])
    }
    setLoading(false)
  }

  const loadSessionMemories = async (sessionId: string) => {
    setLoading(true)
    try {
      const res = await agentApi.getSessionMemories(sessionId)
      setMemories(res || [])
      setSelectedMemories(new Set())
    } catch (e) {
      console.error("Failed to load memories:", e)
      setMemories([])
    }
    setLoading(false)
  }

  const handleSessionSelect = (sessionId: string) => {
    setSelectedSession(sessionId)
    loadSessionMemories(sessionId)
  }

  const handleMemoryToggle = (memoryId: string) => {
    setSelectedMemories((prev) => {
      const next = new Set(prev)
      if (next.has(memoryId)) {
        next.delete(memoryId)
      } else {
        next.add(memoryId)
      }
      return next
    })
  }

  const handleSelectAll = () => {
    if (selectedMemories.size === filteredMemories.length) {
      setSelectedMemories(new Set())
    } else {
      setSelectedMemories(new Set(filteredMemories.map((m) => m.id)))
    }
  }

  const handleImport = async () => {
    if (selectedMemories.size === 0) return
    setImporting(true)
    try {
      await agentApi.importMemories(currentSessionId, Array.from(selectedMemories))
      onImportComplete?.()
      onOpenChange(false)
    } catch (e) {
      console.error("Failed to import memories:", e)
    }
    setImporting(false)
  }

  const filteredMemories = React.useMemo(() => {
    if (!search) return memories
    const lower = search.toLowerCase()
    return memories.filter(
      (m) =>
        m.content.toLowerCase().includes(lower) ||
        MEMORY_TYPE_LABELS[m.memoryType]?.toLowerCase().includes(lower)
    )
  }, [memories, search])

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl max-h-[80vh] flex flex-col">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Database className="h-5 w-5" />
            {t("cross_session_import", "从其他会话导入记忆")}
          </DialogTitle>
        </DialogHeader>

        <div className="flex flex-1 gap-4 min-h-0">
          {/* Session List */}
          <div className="w-1/3 border-r pr-4">
            <div className="mb-3">
              <div className="relative">
                <Search className="absolute left-2 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                <Input
                  placeholder={t("search_session", "搜索会话")}
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="pl-8 h-8 text-sm"
                />
              </div>
            </div>

            <ScrollArea className="h-[calc(80vh-180px)]">
              <div className="space-y-2">
                {sessions.length === 0 ? (
                  <p className="text-sm text-muted-foreground text-center py-4">
                    {t("no_session_with_memory", "暂无带记忆的会话")}
                  </p>
                ) : (
                  sessions.map((session) => (
                    <button
                      key={session.id}
                      onClick={() => handleSessionSelect(session.id)}
                      className={cn(
                        "w-full text-left p-2 rounded border transition-colors",
                        selectedSession === session.id
                          ? "border-primary bg-primary/5"
                          : "border-muted hover:border-muted-foreground/30"
                      )}
                    >
                      <div className="text-sm font-medium truncate">
                        {session.title || t("untitled_session", "无标题会话")}
                      </div>
                      <div className="text-xs text-muted-foreground mt-1 flex items-center justify-between">
                        <span>{session.memoryCount} {t("memories", "条记忆")}</span>
                        <span>{format(new Date(session.lastActiveAt), "MM/dd HH:mm")}</span>
                      </div>
                    </button>
                  ))
                )}
              </div>
            </ScrollArea>
          </div>

          {/* Memory List */}
          <div className="flex-1 flex flex-col min-h-0">
            {!selectedSession ? (
              <div className="flex-1 flex items-center justify-center text-muted-foreground">
                <div className="text-center">
                  <Brain className="h-12 w-12 mx-auto opacity-20" />
                  <p className="mt-2 text-sm">{t("select_session_to_import", "选择左侧会话查看记忆")}</p>
                </div>
              </div>
            ) : (
              <>
                <div className="flex items-center justify-between mb-3">
                  <Label className="text-sm">
                    {t("select_memories_to_import", "选择要导入的记忆")} ({selectedMemories.size}/{filteredMemories.length})
                  </Label>
                  <Button variant="ghost" size="sm" onClick={handleSelectAll} className="h-7 text-xs">
                    {selectedMemories.size === filteredMemories.length ? t("deselect_all", "取消全选") : t("select_all", "全选")}
                  </Button>
                </div>

                <ScrollArea className="flex-1">
                  <div className="space-y-2">
                    {filteredMemories.map((memory) => (
                      <div
                        key={memory.id}
                        className={cn(
                          "p-3 rounded border transition-colors cursor-pointer",
                          selectedMemories.has(memory.id)
                            ? "border-primary bg-primary/5"
                            : "border-muted hover:border-muted-foreground/30"
                        )}
                        onClick={() => handleMemoryToggle(memory.id)}
                      >
                        <div className="flex items-start gap-2">
                          <Checkbox
                            checked={selectedMemories.has(memory.id)}
                            className="mt-0.5"
                          />
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2 mb-1">
                              <Badge variant="outline" className="text-xs">
                                {MEMORY_TYPE_LABELS[memory.memoryType] || memory.memoryType}
                              </Badge>
                              <div className="flex items-center gap-0.5">
                                {Array.from({ length: 5 }).map((_, i) => (
                                  <span
                                    key={i}
                                    className={cn(
                                      "text-xs",
                                      i < Math.round(memory.importance * 5)
                                        ? "text-yellow-500"
                                        : "text-gray-200"
                                    )}
                                  >
                                    ★
                                  </span>
                                ))}
                              </div>
                            </div>
                            <p className="text-sm line-clamp-2">{memory.content}</p>
                            <p className="text-xs text-muted-foreground mt-1">
                              {format(new Date(memory.createdAt), "yyyy/MM/dd HH:mm")}
                            </p>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </ScrollArea>
              </>
            )}
          </div>
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("cancel", "取消")}
          </Button>
          <Button onClick={handleImport} disabled={selectedMemories.size === 0 || importing}>
            {importing ? t("importing", "导入中...") : t("import_selected", "导入选中记忆")} ({selectedMemories.size})
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
