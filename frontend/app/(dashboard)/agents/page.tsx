"use client"

import * as React from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import {
  Plus,
  Bot,
  Search,
  Code2,
  FileText,
  Globe,
  Brain,
  BarChart3,
  MoreHorizontal,
  Pencil,
  Trash2,
  Lock,
  ChevronRight,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Badge } from "@/components/ui/badge"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Skeleton } from "@/components/ui/skeleton"
import { listAgents, deleteAgent } from "@/lib/api/agent-config"
import type { AgentConfig } from "@/lib/types/agent"
import { toast } from "sonner"

const LAYER_ICONS: Record<string, React.ElementType> = {
  coordinator: Brain,
  coder: Code2,
  reviewer: FileText,
  memory: BarChart3,
  custom: Bot,
}

const LAYER_COLORS: Record<string, string> = {
  coordinator: "bg-purple-500/10 text-purple-500 border-purple-500/20",
  coder: "bg-blue-500/10 text-blue-500 border-blue-500/20",
  reviewer: "bg-orange-500/10 text-orange-500 border-orange-500/20",
  memory: "bg-green-500/10 text-green-500 border-green-500/20",
  custom: "bg-gray-500/10 text-gray-500 border-gray-500/20",
}

export default function AgentsPage() {
  const router = useRouter()
  const [agents, setAgents] = React.useState<AgentConfig[]>([])
  const [loading, setLoading] = React.useState(true)
  const [search, setSearch] = React.useState("")
  const [filterLayer, setFilterLayer] = React.useState<string>("all")

  React.useEffect(() => {
    loadAgents()
  }, [])

  async function loadAgents() {
    try {
      const data = await listAgents()
      setAgents(data)
    } catch (err) {
      toast.error("加载智能体列表失败")
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  async function handleDelete(slug: string, name: string) {
    if (!confirm(`确定删除智能体 "${name}" 吗？此操作不可撤销。`)) return
    try {
      await deleteAgent(slug)
      setAgents((prev) => prev.filter((a) => a.slug !== slug))
      toast.success(`智能体 "${name}" 已删除`)
    } catch (err) {
      toast.error("删除失败")
      console.error(err)
    }
  }

  const filtered = agents.filter((agent) => {
    const matchSearch =
      !search ||
      agent.name.toLowerCase().includes(search.toLowerCase()) ||
      agent.description?.toLowerCase().includes(search.toLowerCase()) ||
      agent.slug.toLowerCase().includes(search.toLowerCase())
    const matchLayer =
      filterLayer === "all" || agent.layer === filterLayer
    return matchSearch && matchLayer
  })

  const layerGroups = {
    coordinator: filtered.filter((a) => a.layer === "coordinator"),
    reviewer: filtered.filter((a) => a.layer === "reviewer"),
    memory: filtered.filter((a) => a.layer === "memory"),
    coder: filtered.filter((a) => a.layer === "coder"),
    custom: filtered.filter((a) => a.layer === "custom"),
  }

  if (loading) {
    return (
      <div className="p-6 space-y-6">
        <div className="flex items-center justify-between">
          <Skeleton className="h-8 w-32" />
          <Skeleton className="h-10 w-28" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[...Array(6)].map((_, i) => (
            <Skeleton key={i} className="h-48 w-full" />
          ))}
        </div>
      </div>
    )
  }

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold">智能体管理</h1>
          <p className="text-sm text-muted-foreground mt-1">
            共有 {agents.length} 个智能体，{filtered.length} 个可见
          </p>
        </div>
        <Button asChild>
          <Link href="/agents/new">
            <Plus className="mr-2 h-4 w-4" />
            创建智能体
          </Link>
        </Button>
      </div>

      {/* Filters */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="搜索智能体..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
        <div className="flex gap-2 flex-wrap">
          {["all", "coordinator", "reviewer", "memory", "coder", "custom"].map(
            (layer) => (
              <Button
                key={layer}
                variant={filterLayer === layer ? "default" : "outline"}
                size="sm"
                onClick={() => setFilterLayer(layer)}
              >
                {layer === "all" ? "全部" : layer}
              </Button>
            )
          )}
        </div>
      </div>

      {/* Agent Grid */}
      {filtered.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-12">
            <Bot className="h-12 w-12 text-muted-foreground mb-4" />
            <p className="text-muted-foreground">
              {search ? "没有找到匹配的智能体" : "还没有创建智能体"}
            </p>
            {!search && (
              <Button asChild className="mt-4">
                <Link href="/agents/new">
                  <Plus className="mr-2 h-4 w-4" />
                  创建第一个智能体
                </Link>
              </Button>
            )}
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered.map((agent) => {
            const LayerIcon = LAYER_ICONS[agent.layer] || Bot
            return (
              <Card key={agent.id} className="group hover:border-primary/50 transition-colors">
                <CardHeader className="pb-3">
                  <div className="flex items-start justify-between">
                    <div className="flex items-center gap-3">
                      <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-muted">
                        <LayerIcon className="h-5 w-5" />
                      </div>
                      <div className="min-w-0">
                        <CardTitle className="text-base truncate">
                          {agent.name}
                        </CardTitle>
                        <CardDescription className="text-xs">
                          {agent.slug}
                        </CardDescription>
                      </div>
                    </div>

                    <div className="flex items-center gap-1">
                      {agent.visibility === "system" && (
                        <Lock className="h-3.5 w-3.5 text-muted-foreground" />
                      )}
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-8 w-8 opacity-0 group-hover:opacity-100 transition-opacity"
                          >
                            <MoreHorizontal className="h-4 w-4" />
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          <DropdownMenuItem asChild>
                            <Link href={`/agents/${agent.slug}`}>
                              <ChevronRight className="mr-2 h-4 w-4" />
                              查看详情
                            </Link>
                          </DropdownMenuItem>
                          <DropdownMenuItem asChild>
                            <Link href={`/agents/${agent.slug}/edit`}>
                              <Pencil className="mr-2 h-4 w-4" />
                              编辑配置
                            </Link>
                          </DropdownMenuItem>
                          {agent.visibility !== "system" && (
                            <DropdownMenuItem
                              className="text-destructive focus:text-destructive"
                              onClick={() => handleDelete(agent.slug, agent.name)}
                            >
                              <Trash2 className="mr-2 h-4 w-4" />
                              删除智能体
                            </DropdownMenuItem>
                          )}
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </div>
                  </div>
                </CardHeader>

                <CardContent className="space-y-3">
                  <p className="text-sm text-muted-foreground line-clamp-2">
                    {agent.description || "暂无描述"}
                  </p>

                  <div className="flex items-center gap-2 flex-wrap">
                    <Badge
                      variant="outline"
                      className={LAYER_COLORS[agent.layer]}
                    >
                      {agent.layer}
                    </Badge>
                    {agent.visibility === "system" && (
                      <Badge variant="outline">系统内置</Badge>
                    )}
                    {agent.bound_skills?.length > 0 && (
                      <Badge variant="secondary">
                        {agent.bound_skills.length} 个技能
                      </Badge>
                    )}
                  </div>

                  <div className="flex gap-2 pt-2">
                    <Button
                      variant="outline"
                      size="sm"
                      className="flex-1"
                      asChild
                    >
                      <Link href={`/agents/${agent.slug}`}>
                        查看详情
                      </Link>
                    </Button>
                    <Button
                      size="sm"
                      className="flex-1"
                      onClick={() => router.push(`/chat?agent=${agent.slug}`)}
                    >
                      开始对话
                    </Button>
                  </div>
                </CardContent>
              </Card>
            )
          })}
        </div>
      )}
    </div>
  )
}
