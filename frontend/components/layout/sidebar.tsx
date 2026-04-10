"use client"

import * as React from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { Bot, Plus, Search, Settings, Shield, Trash2, ChevronRight, Users, Cpu } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Separator } from "@/components/ui/separator"
import { Badge } from "@/components/ui/badge"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { cn } from "@/lib/utils"
import { useSessionStore } from "@/lib/stores/session-store"
import { useAuthStore } from "@/lib/stores/auth-store"
import { useModelStore, MODEL_OPTIONS } from "@/lib/stores/model-store"
import { agentApi } from "@/lib/api/agent"
import { listAgents } from "@/lib/api/agent-config"
import { format } from "date-fns"
import { toast } from "sonner"
import { QuickCommandsPanel } from "@/components/quick-commands"
import type { AgentConfig } from "@/lib/types/agent"

interface SidebarProps {
  className?: string
  onAgentChange?: (slug: string | null) => void
  currentAgentSlug?: string | null
}

const LAYER_COLORS: Record<string, string> = {
  coordinator: "bg-purple-500/10 text-purple-600",
  coder: "bg-blue-500/10 text-blue-600",
  reviewer: "bg-orange-500/10 text-orange-600",
  memory: "bg-emerald-500/10 text-emerald-600",
  custom: "bg-stone-500/10 text-stone-600",
}

export function Sidebar({ className, onAgentChange, currentAgentSlug }: SidebarProps) {
  const router = useRouter()
  const { sessions, setSessions, addSession, removeSession, activeSessionId, setActiveSession } =
    useSessionStore()
  const { user } = useAuthStore()
  const { selectedModel, setModel } = useModelStore()
  const { apiKeys } = useModelStore()
  const [search, setSearch] = React.useState("")
  const [collapsed, setCollapsed] = React.useState(false)
  const [agents, setAgents] = React.useState<AgentConfig[]>([])
  const [agentsOpen, setAgentsOpen] = React.useState(false)

  const filteredSessions = (Array.isArray(sessions) ? sessions : []).filter((s) =>
    (s.title ?? "").toLowerCase().includes(search.toLowerCase())
  )

  React.useEffect(() => {
    agentApi.listSessions().then(({ sessions: s }) => setSessions(s ?? [])).catch(() => {})
    listAgents().then(setAgents).catch(() => {})
  }, [setSessions])

  const handleNewChat = async (agentSlug?: string) => {
    try {
      const session = await agentApi.createSession()
      addSession(session)
      setActiveSession(session.id)
      const url = `/chat/${session.id}${agentSlug ? `?agent=${encodeURIComponent(agentSlug)}` : ""}`
      router.push(url)
    } catch (e) {
      console.error(e)
      const msg = e instanceof Error ? e.message : "创建会话失败"
      toast.error(`${msg}。请确认后端已启动（默认 http://localhost:8000）。`)
    }
  }

  const handleDeleteSession = async (e: React.MouseEvent, id: string) => {
    e.preventDefault()
    e.stopPropagation()
    try {
      await agentApi.deleteSession(id)
      removeSession(id)
      if (activeSessionId === id) {
        router.push("/dashboard")
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "删除失败"
      toast.error(msg)
    }
  }

  const handleSelectSession = (id: string) => {
    setActiveSession(id)
    router.push(`/chat/${id}`)
  }

  const handleAgentSelect = (slug: string | null) => {
    onAgentChange?.(slug)
    setAgentsOpen(false)
  }

  const currentAgent = agents.find((a) => a.slug === currentAgentSlug)
  const isAdmin = user?.role === "admin" || user?.role === "super_admin"

  if (collapsed) {
    return (
      <div className={cn("flex h-full flex-col border-r bg-card", className)}>
        <div className="flex h-14 items-center justify-center border-b px-2">
          <Button variant="ghost" size="icon" onClick={() => setCollapsed(false)}>
            <Bot className="h-5 w-5 text-primary" />
          </Button>
        </div>
        <div className="flex-1 space-y-2 p-2">
          <Button variant="ghost" size="icon" onClick={() => handleNewChat()} className="w-full rounded-lg hover:bg-accent/50">
            <Plus className="h-4 w-4" />
          </Button>
          <Button variant="ghost" size="icon" onClick={() => setCollapsed(false)} className="w-full rounded-lg hover:bg-accent/50">
            <Users className="h-4 w-4" />
          </Button>
        </div>
      </div>
    )
  }

  return (
    <div className={cn("flex h-full flex-col border-r bg-card", className)}>
      {/* 标题栏 */}
      <div className="flex h-12 items-center gap-2 border-b px-3">
        <Link
          href="/dashboard"
          className="flex min-w-0 flex-1 items-center gap-2 rounded-md px-1.5 py-1 hover:bg-accent/50 transition-all outline-none"
          title="返回工作台"
        >
          <div className="h-7 w-7 rounded-lg bg-gradient-primary flex items-center justify-center shadow-sm">
            <Bot className="h-4 w-4 text-white" />
          </div>
          <span className="truncate text-sm font-semibold">AI Agent</span>
        </Link>
        <Button
          variant="ghost"
          size="icon"
          className="h-7 w-7 rounded-lg hover:bg-accent/50"
          onClick={() => setCollapsed(true)}
        >
          <Settings className="h-3.5 w-3.5 text-muted-foreground" />
        </Button>
      </div>

      {/* 新建对话按钮 */}
      <div className="px-2 pt-2.5 pb-1.5">
        <Button
          onClick={() => handleNewChat(currentAgentSlug || undefined)}
          className="w-full gap-2 h-9 rounded-lg bg-gradient-primary hover:opacity-90 shadow-sm text-white text-sm font-medium transition-all"
        >
          <Plus className="h-4 w-4" />
          新对话
        </Button>
      </div>

      {/* 子智能体切换 */}
      <div className="px-2 pb-1.5">
        <div className="relative">
          <Button
            variant="outline"
            className="w-full justify-between text-xs h-8 rounded-lg border-border bg-background/50 hover:bg-accent/30 transition-all"
            onClick={() => setAgentsOpen(!agentsOpen)}
          >
            <span className="flex items-center gap-1.5 truncate">
              <Cpu className="h-3 w-3 shrink-0 text-primary" />
              <span className="truncate">{currentAgent ? currentAgent.name : "主 Agent"}</span>
            </span>
            <ChevronRight
              className={cn("h-3 w-3 shrink-0 transition-transform duration-200 text-muted-foreground", agentsOpen && "rotate-90")}
            />
          </Button>

          {agentsOpen && (
            <div className="absolute left-0 right-0 top-full mt-1 z-50 bg-popover border rounded-xl shadow-lg overflow-hidden animate-in fade-in-0 zoom-in-95 duration-150">
              <button
                onClick={() => handleAgentSelect(null)}
                className={cn(
                  "w-full flex items-center gap-2 px-3 py-2 text-xs hover:bg-accent/50 transition-colors",
                  !currentAgentSlug && "bg-accent/30 font-medium"
                )}
              >
                <Bot className="h-3.5 w-3.5 shrink-0" />
                <span>主 Agent（默认）</span>
              </button>
              <Separator />
              {agents.map((agent) => (
                <button
                  key={agent.id}
                  onClick={() => handleAgentSelect(agent.slug)}
                  className={cn(
                    "w-full flex items-center gap-2 px-3 py-2 text-xs hover:bg-accent/50 transition-colors",
                    currentAgentSlug === agent.slug && "bg-accent/30 font-medium"
                  )}
                >
                  <Bot className="h-3.5 w-3.5 shrink-0" />
                  <div className="flex-1 min-w-0 text-left">
                    <div className="truncate font-medium">{agent.name}</div>
                    <div className="truncate text-muted-foreground text-[10px]">{agent.slug}</div>
                  </div>
                  <Badge className={cn("shrink-0 text-[10px] px-1 py-0", LAYER_COLORS[agent.layer] || LAYER_COLORS.custom)}>
                    {agent.layer}
                  </Badge>
                </button>
              ))}
              {agents.length === 0 && (
                <div className="px-3 py-2.5 text-xs text-muted-foreground">
                  暂无子智能体
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* 会话搜索 */}
      <div className="px-2 pb-1.5">
        <div className="relative">
          <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-muted-foreground" />
          <Input
            placeholder="搜索会话"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-8 h-8 rounded-lg text-xs bg-background/50 border-border focus:border-primary/40 transition-all"
          />
        </div>
      </div>

      {/* 会话列表 */}
      <ScrollArea className="flex-1 px-2 min-h-0">
        <div className="space-y-0.5 pb-2">
          {filteredSessions.map((session) => (
            <div
              key={session.id}
              onClick={() => handleSelectSession(session.id)}
              className={cn(
                "group flex items-center gap-2 rounded-lg px-2 py-2 cursor-pointer transition-all",
                activeSessionId === session.id
                  ? "bg-accent/30 border border-primary/15"
                  : "hover:bg-accent/40"
              )}
            >
              <div className="flex-1 min-w-0">
                <div className="text-xs font-medium truncate leading-tight">{session.title}</div>
                <div className="text-[11px] text-muted-foreground mt-0.5">
                  {session.updatedAt ? format(new Date(session.updatedAt), "MM/dd HH:mm") : ""}
                </div>
              </div>
              <Button
                variant="ghost"
                size="icon"
                className="h-5 w-5 p-0 rounded-md opacity-0 group-hover:opacity-100 hover:bg-destructive/10 hover:text-destructive transition-all shrink-0"
                onClick={(e) => handleDeleteSession(e, session.id)}
              >
                <Trash2 className="h-3 w-3" />
              </Button>
            </div>
          ))}
          {filteredSessions.length === 0 && (
            <div className="py-8 text-center">
              <p className="text-xs text-muted-foreground">{search ? "没有匹配的会话" : "暂无会话记录"}</p>
            </div>
          )}
        </div>
      </ScrollArea>

      <Separator />

      {/* 快捷指令 */}
      <div className="shrink-0">
        <QuickCommandsPanel />
      </div>

      <Separator />

      {/* 模型选择 */}
      <div className="px-2 py-2 shrink-0">
        <Select value={selectedModel} onValueChange={(val) => {
          setModel(val)
          const label = MODEL_OPTIONS.find(m => m.value === val)?.label ?? val
          const hasKey = !!apiKeys[val]
          toast.success(`已切换到 ${label}${hasKey ? "（使用自定义 Key）" : ""}`)
        }}>
          <SelectTrigger className="w-full h-8 rounded-lg text-xs bg-background/50">
            <SelectValue placeholder="选择模型" />
          </SelectTrigger>
          <SelectContent>
            {MODEL_OPTIONS.map((m) => (
              <SelectItem key={m.value} value={m.value} className="text-xs">
                {m.label}{apiKeys[m.value] ? " ✓" : ""}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <Separator />

      {/* 底部导航 */}
      <div className="px-2 py-1.5 shrink-0 space-y-0.5">
        <Link href="/agents" className="block">
          <Button variant="ghost" className="w-full justify-start gap-2 h-8 rounded-lg text-xs text-muted-foreground hover:text-foreground hover:bg-accent/50">
            <Bot className="h-3.5 w-3.5" />
            智能体管理
          </Button>
        </Link>

        {isAdmin && (
          <Link href="/admin/users" className="block">
            <Button variant="ghost" className="w-full justify-start gap-2 h-8 rounded-lg text-xs text-muted-foreground hover:text-foreground hover:bg-accent/50">
              <Shield className="h-3.5 w-3.5" />
              管理面板
            </Button>
          </Link>
        )}
      </div>
    </div>
  )
}
