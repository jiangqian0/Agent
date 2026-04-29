"use client"

import * as React from "react"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { agentApi } from "@/lib/api/agent"
import { FileText, User, Sparkles, RefreshCw } from "lucide-react"

interface PersonaSection {
  name: string
  label: string
  icon: React.ReactNode
  color: "purple" | "blue" | "green"
  content: string
}

interface PersonaPanelProps {
  agentSlug?: string
}

const TAB_LABELS = ["Soul（人格）", "USER（用户画像）", "用户经验"] as const
type TabKey = typeof TAB_LABELS[number]

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api"

export function PersonaPanel({ agentSlug }: PersonaPanelProps) {
  const [sections, setSections] = React.useState<PersonaSection[]>([])
  const [loading, setLoading] = React.useState(true)
  const [error, setError] = React.useState<string | null>(null)
  const [activeTab, setActiveTab] = React.useState<TabKey>("Soul（人格）")
  const [lastModified, setLastModified] = React.useState<Record<string, string>>({})
  const [updated, setUpdated] = React.useState(false)
  const [refreshing, setRefreshing] = React.useState(false)
  const [refreshSuccess, setRefreshSuccess] = React.useState(false)

  const load = React.useCallback(async () => {
    setRefreshing(true)
    setRefreshSuccess(false)
    setError(null)
    try {
      const params = agentSlug ? `?agent_slug=${encodeURIComponent(agentSlug)}` : ""
      const [data, mtimes] = await Promise.all([
        agentApi.getPersona(params),
        fetch(`${API_BASE}/persona/last-modified`).then((r) => r.json()).catch(() => ({})),
      ])
      setLastModified(mtimes as Record<string, string>)
      setSections([
        {
          name: data.soul.name,
          label: "Soul（人格）",
          icon: <Sparkles className="h-3 w-3" />,
          color: "purple" as const,
          content: data.soul.content,
        },
        {
          name: data.userProfile.name,
          label: "USER（用户画像）",
          icon: <User className="h-3 w-3" />,
          color: "blue" as const,
          content: data.userProfile.content,
        },
        {
          name: data.userExperience.name,
          label: "用户经验",
          icon: <FileText className="h-3 w-3" />,
          color: "green" as const,
          content: data.userExperience.content,
        },
      ])
      setRefreshSuccess(true)
      setTimeout(() => setRefreshSuccess(false), 2000)
    } catch (e) {
      setError(e instanceof Error ? e.message : "加载失败")
    } finally {
      setRefreshing(false)
    }
  }, [agentSlug])

  // 初始化加载
  React.useEffect(() => {
    load()
  }, [load])

  // SSE 监听人格变更，变更后重新拉取
  React.useEffect(() => {
    let evtSource: EventSource | null = null
    let reconnectTimer: ReturnType<typeof setTimeout>

    function connect() {
      evtSource = new EventSource(`${API_BASE}/persona/stream`)
      evtSource.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data)
          if (data.type === "persona_change") {
            // 仅当变更的 agent_slug 与当前面板一致时才刷新
            if (data.agent_slug === agentSlug) {
              load()
            }
          }
        } catch {
          // ignore parse errors
        }
      }
      evtSource.onerror = () => {
        evtSource?.close()
        // 5 秒后自动重连
        reconnectTimer = setTimeout(connect, 5000)
      }
    }

    connect()
    return () => {
      evtSource?.close()
      clearTimeout(reconnectTimer)
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // updated 变化时强制重新渲染（mtime 对比后主动刷新）
  React.useEffect(() => {
    if (updated) {
      setUpdated(false)
    }
  }, [updated])

  if (loading && sections.length === 0) {
    return (
      <div className="flex flex-col h-full">
        <div className="px-3 py-2 border-b flex items-center gap-2 shrink-0">
          <Badge variant="purple" className="text-sm">人格设定</Badge>
        </div>
        <div className="flex-1 flex items-center justify-center">
          <RefreshCw className="h-4 w-4 animate-spin text-muted-foreground" />
        </div>
      </div>
    )
  }

  if (error && sections.length === 0) {
    return (
      <div className="flex flex-col h-full">
        <div className="px-3 py-2 border-b flex items-center gap-2 shrink-0">
          <Badge variant="purple" className="text-xs">人格设定</Badge>
          <button
            onClick={load}
            className="ml-auto text-sm text-muted-foreground hover:text-foreground underline"
          >
            重试
          </button>
        </div>
        <div className="flex-1 flex items-center justify-center text-sm text-destructive px-4 text-center">
          {error}
        </div>
      </div>
    )
  }

  const currentSection = sections.find((s) => s.label === activeTab)

  return (
    <div className="flex flex-col h-full">
      <div className="px-3 py-2 border-b flex items-center justify-between shrink-0">
        <Badge variant="purple" className="text-xs">人格设定</Badge>
        <div className="flex items-center gap-2">
          {lastModified.soul && (
            <span className="text-sm text-muted-foreground">
              {new Date(lastModified.soul).toLocaleTimeString()}
            </span>
          )}
          {refreshSuccess ? (
            <span className="text-sm text-green-500">已刷新</span>
          ) : (
            <button
              onClick={load}
              disabled={refreshing}
              className="text-sm text-muted-foreground hover:text-foreground disabled:opacity-50"
              title="刷新"
            >
              <RefreshCw className={`h-3 w-3 ${refreshing ? "animate-spin" : ""}`} />
            </button>
          )}
        </div>
      </div>

      {/* Tab buttons — shrink */}
      <div className="flex border-b shrink-0">
        {sections.map((s) => (
          <button
            key={s.label}
            onClick={() => setActiveTab(s.label as TabKey)}
            className={`flex-1 flex items-center justify-center gap-1.5 py-2 text-sm border-b-2 transition-colors ${
              activeTab === s.label
                ? "border-primary text-primary font-medium"
                : "border-transparent text-muted-foreground hover:text-foreground"
            }`}
          >
            {s.icon}
            <span>{s.label.split("（")[0]}</span>
          </button>
        ))}
      </div>

      {/* Content — fills remaining height */}
      {currentSection && (
        <div className="flex-1 min-h-0 px-3 py-2 overflow-hidden">
          <ScrollArea className="h-[calc(100vh-280px)]">
            <div className="space-y-2 pr-3">
              <div className="flex items-center gap-1 text-sm text-muted-foreground">
                {currentSection.icon}
                <span>{currentSection.label}</span>
              </div>
              <pre className="text-sm font-mono whitespace-pre-wrap text-muted-foreground leading-relaxed bg-muted rounded-md p-3">
                {currentSection.content || "(未配置)"}
              </pre>
              <p className="text-sm text-muted-foreground/60 px-1">
                AI 在对话中更新此文件时会自动同步。
              </p>
            </div>
          </ScrollArea>
        </div>
      )}
    </div>
  )
}
