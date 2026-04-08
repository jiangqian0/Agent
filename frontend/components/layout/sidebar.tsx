"use client"

import * as React from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { Bot, Plus, Search, Settings, Shield, Trash2, ChevronRight, Users, Cpu, BookMarked, BarChart3, Eye } from "lucide-react"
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
  memory: "bg-green-500/10 text-green-600",
  custom: "bg-gray-500/10 text-gray-600",
}

export function Sidebar({ className, onAgentChange, currentAgentSlug }: SidebarProps) {
  const router = useRouter()
  const { sessions, setSessions, addSession, removeSession, activeSessionId, setActiveSession } =
    useSessionStore()
  const { user } = useAuthStore()
  const { selectedModel, setModel } = useModelStore()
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
            <Bot className="h-5 w-5" />
          </Button>
        </div>
        <div className="flex-1 space-y-2 p-2">
          <Button variant="outline" size="icon" onClick={handleNewChat}>
            <Plus className="h-4 w-4" />
          </Button>
          <Button variant="outline" size="icon" onClick={() => setCollapsed(false)}>
            <Users className="h-4 w-4" />
          </Button>
        </div>
      </div>
    )
  }

  return (
    <div className={cn("flex h-full flex-col border-r bg-card", className)}>
      {/* Header */}
      <div className="flex h-14 items-center gap-2 border-b px-4">
        <Link
          href="/dashboard"
          className="flex min-w-0 flex-1 items-center gap-2 rounded-md outline-none ring-offset-background hover:opacity-90 focus-visible:ring-2 focus-visible:ring-ring"
          title="返回工作台"
        >
          <Bot className="h-6 w-6 shrink-0 text-primary" />
          <span className="truncate font-semibold">AI Agent</span>
        </Link>
        <Button
          variant="ghost"
          size="icon"
          className="ml-auto h-7 w-7"
          onClick={() => setCollapsed(true)}
        >
          <Settings className="h-4 w-4" />
        </Button>
      </div>

      {/* New chat */}
      <div className="p-3">
        <Button onClick={() => handleNewChat(currentAgentSlug || undefined)} className="w-full gap-2">
          <Plus className="h-4 w-4" />
          新对话
        </Button>
      </div>

      {/* Agent switcher */}
      <div className="px-3 pb-2">
        <div className="relative">
          <Button
            variant="outline"
            className="w-full justify-between text-xs"
            onClick={() => setAgentsOpen(!agentsOpen)}
          >
            <span className="flex items-center gap-1.5 truncate">
              <Cpu className="h-3 w-3 shrink-0" />
              {currentAgent ? currentAgent.name : "主 Agent（默认）"}
            </span>
            <ChevronRight className={cn("h-3 w-3 shrink-0 transition-transform", agentsOpen && "rotate-90")} />
          </Button>

          {agentsOpen && (
            <div className="absolute left-0 right-0 top-full mt-1 z-50 bg-popover border rounded-md shadow-lg overflow-hidden">
              <button
                onClick={() => handleAgentSelect(null)}
                className={cn(
                  "w-full flex items-center gap-2 px-3 py-2 text-xs hover:bg-accent transition-colors",
                  !currentAgentSlug && "bg-accent font-medium"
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
                    "w-full flex items-center gap-2 px-3 py-2 text-xs hover:bg-accent transition-colors",
                    currentAgentSlug === agent.slug && "bg-accent font-medium"
                  )}
                >
                  <Bot className="h-3.5 w-3.5 shrink-0" />
                  <div className="flex-1 min-w-0 text-left">
                    <div className="truncate font-medium">{agent.name}</div>
                    <div className="truncate text-muted-foreground">{agent.slug}</div>
                  </div>
                  <Badge className={cn("shrink-0 text-[10px] px-1", LAYER_COLORS[agent.layer] || LAYER_COLORS.custom)}>
                    {agent.layer}
                  </Badge>
                </button>
              ))}
              {agents.length === 0 && (
                <div className="px-3 py-2 text-xs text-muted-foreground">
                  暂无子智能体
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Session search */}
      <div className="px-3 pb-2">
        <div className="relative">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="搜索会话..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-8"
          />
        </div>
      </div>

      {/* Session list */}
      <ScrollArea className="flex-1 px-3">
        <div className="space-y-1 h-full min-h-0">
          {filteredSessions.map((session) => (
            <div
              key={session.id}
              onClick={() => handleSelectSession(session.id)}
              className={cn(
                "group relative flex cursor-pointer items-center gap-2 rounded-md px-2 py-2 text-sm hover:bg-accent",
                activeSessionId === session.id && "bg-accent"
              )}
            >
              <div className="flex-1 truncate">
                <div className="truncate font-medium">{session.title}</div>
                <div className="truncate text-xs text-muted-foreground">
                  {session.updatedAt ? format(new Date(session.updatedAt), "MM/dd HH:mm") : "—"}
                </div>
              </div>
              <Button
                variant="ghost"
                size="icon"
                className="ml-auto h-6 w-6 opacity-0 group-hover:opacity-100"
                onClick={(e) => handleDeleteSession(e, session.id)}
              >
                <Trash2 className="h-3 w-3 text-destructive" />
              </Button>
            </div>
          ))}
        </div>
      </ScrollArea>

      <Separator />

      {/* Model selector */}
      <div className="p-3">
        <Select value={selectedModel} onValueChange={setModel}>
          <SelectTrigger className="w-full">
            <SelectValue placeholder="选择模型" />
          </SelectTrigger>
          <SelectContent>
            {MODEL_OPTIONS.map((m) => (
              <SelectItem key={m.value} value={m.value}>
                {m.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <Separator />

      <div className="p-3">
        <Link href="/agents">
          <Button variant="ghost" className="w-full justify-start gap-2">
            <Bot className="h-4 w-4" />
            智能体管理
          </Button>
        </Link>
      </div>

      {isAdmin && (
        <>
          <Separator />
          <div className="p-3">
            <Link href="/admin/users">
              <Button variant="ghost" className="w-full justify-start gap-2">
                <Shield className="h-4 w-4" />
                管理面板
              </Button>
            </Link>
          </div>
        </>
      )}
    </div>
  )
}
