"use client"

import * as React from "react"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Card, CardContent } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"
import { format } from "date-fns"
import { Brain, Sparkles, AlertTriangle, CheckCircle2, BookOpen, Lightbulb, RefreshCw, Trash2 } from "lucide-react"

interface Memory {
  id: string
  content: string
  memory_type: string
  priority: number
  tags: string[]
  source: string
  usage_count: number
  created_at: string
  updated_at?: string
}

const MEMORY_TYPE_CONFIG: Record<string, { label: string; icon: React.ReactNode; color: string; bgColor: string }> = {
  user_profile: { label: "用户画像", icon: <Brain className="h-3 w-3" />, color: "text-blue-600", bgColor: "bg-blue-500/10" },
  project_knowledge: { label: "项目知识", icon: <BookOpen className="h-3 w-3" />, color: "text-purple-600", bgColor: "bg-purple-500/10" },
  decision: { label: "关键决策", icon: <Lightbulb className="h-3 w-3" />, color: "text-yellow-600", bgColor: "bg-yellow-500/10" },
  pattern_success: { label: "成功模式", icon: <CheckCircle2 className="h-3 w-3" />, color: "text-green-600", bgColor: "bg-green-500/10" },
  pattern_error: { label: "失败教训", icon: <AlertTriangle className="h-3 w-3" />, color: "text-red-600", bgColor: "bg-red-500/10" },
  reference: { label: "技术笔记", icon: <Sparkles className="h-3 w-3" />, color: "text-orange-600", bgColor: "bg-orange-500/10" },
  working: { label: "工作记忆", icon: <Brain className="h-3 w-3" />, color: "text-gray-600", bgColor: "bg-gray-500/10" },
}

interface MemoryPanelProps {
  memories: Memory[]
}

export function MemoryPanel({ memories }: MemoryPanelProps) {
  const [filter, setFilter] = React.useState<string>("all")
  const [loading, setLoading] = React.useState(false)

  const filteredMemories = React.useMemo(() => {
    if (filter === "all") return memories
    return memories.filter((m) => m.memory_type === filter)
  }, [memories, filter])

  const grouped = React.useMemo(() => {
    const map = new Map<string, Memory[]>()
    for (const mem of filteredMemories) {
      const arr = map.get(mem.memory_type) || []
      arr.push(mem)
      map.set(mem.memory_type, arr)
    }
    return map
  }, [filteredMemories])

  const handleRefresh = async () => {
    setLoading(true)
    // 触发后端遗忘调度（定时任务可改为 cron）
    try {
      await fetch("/api/memory/extract/forget", { method: "POST" })
    } catch {}
    setLoading(false)
  }

  const typeOptions = [
    { value: "all", label: "全部" },
    ...Object.keys(MEMORY_TYPE_CONFIG).map((k) => ({
      value: k,
      label: MEMORY_TYPE_CONFIG[k].label,
    })),
  ]

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="px-3 py-2 border-b flex items-center gap-2 shrink-0">
        <Badge variant="info" className="text-xs">记忆</Badge>
        <span className="text-xs text-muted-foreground">{memories.length} 条</span>
        <button
          onClick={handleRefresh}
          className="ml-auto text-xs text-muted-foreground hover:text-foreground"
          title="触发遗忘调度"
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
              "shrink-0 px-2 py-1 rounded text-xs transition-colors",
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
              <p>{filter === "all" ? "暂无记忆数据" : "该类型暂无记忆"}</p>
              <p className="text-xs text-muted-foreground/60">
                AI 会话结束后自动提取值得记忆的内容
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
                    <span className={cn("flex items-center gap-1 text-xs font-medium", cfg.color)}>
                      {cfg.icon}
                      <span>{cfg.label}</span>
                    </span>
                    <span className="text-xs text-muted-foreground">({items.length})</span>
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
  )
}

function MemoryCard({ memory }: { memory: Memory }) {
  const cfg = MEMORY_TYPE_CONFIG[memory.memory_type] || MEMORY_TYPE_CONFIG.reference

  return (
    <Card className={cn("text-xs transition-colors hover:border-primary/30", cfg.bgColor)}>
      <CardContent className="p-3 space-y-2">
        <p className="text-foreground whitespace-pre-wrap leading-relaxed">
          {memory.content}
        </p>

        <div className="flex items-center gap-2 flex-wrap">
          {/* Priority indicator */}
          <div className="flex items-center gap-1">
            {Array.from({ length: 5 }).map((_, i) => (
              <span
                key={i}
                className={cn(
                  "text-xs",
                  i < Math.round(memory.priority * 5) ? "text-yellow-500" : "text-gray-200"
                )}
              >
                ★
              </span>
            ))}
          </div>

          {/* Tags */}
          {memory.tags?.map((tag) => (
            <Badge key={tag} variant="outline" className="text-xs">
              {tag}
            </Badge>
          ))}

          {/* Usage */}
          <span className="ml-auto text-xs text-muted-foreground flex items-center gap-1">
            <RefreshCw className="h-2.5 w-2.5" />
            {memory.usage_count}
          </span>

          {/* Time */}
          <span className="text-muted-foreground">
            {format(new Date(memory.created_at), "MM/dd HH:mm")}
          </span>
        </div>
      </CardContent>
    </Card>
  )
}
