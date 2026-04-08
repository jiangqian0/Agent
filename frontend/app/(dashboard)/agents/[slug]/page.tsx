"use client"

import * as React from "react"
import { useParams, useRouter } from "next/navigation"
import Link from "next/link"
import {
  ArrowLeft,
  Bot,
  Sparkles,
  User,
  FileText,
  Settings,
  Pencil,
  MessageSquare,
  Lock,
  Globe,
  Users,
  Loader2,
  ChevronRight,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { ScrollArea } from "@/components/ui/scroll-area"
import { getAgent, getAgentSkills } from "@/lib/api/agent-config"
import type { AgentConfig, AgentSkillPreview } from "@/lib/types/agent"

const LAYER_LABELS: Record<string, string> = {
  coordinator: "协调者",
  coder: "编码者",
  reviewer: "审查者",
  memory: "记忆者",
  custom: "自定义",
}

const VISIBILITY_ICONS: Record<string, React.ReactNode> = {
  system: <Lock className="h-3.5 w-3.5" />,
  shared: <Globe className="h-3.5 w-3.5" />,
  private: <Users className="h-3.5 w-3.5" />,
}

const VISIBILITY_LABELS: Record<string, string> = {
  system: "系统内置",
  shared: "团队共享",
  private: "仅我可见",
}

interface InfoRowProps { label: string; value?: string | null }
function InfoRow({ label, value }: InfoRowProps) {
  return (
    <div className="flex items-start gap-3">
      <span className="text-xs text-muted-foreground w-28 shrink-0 pt-0.5">{label}</span>
      <span className="text-xs text-foreground">{value || "—"}</span>
    </div>
  )
}

function SectionCard({ icon, title, children }: { icon: React.ReactNode; title: string; children: React.ReactNode }) {
  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-center gap-2">
          {icon}
          <CardTitle className="text-sm">{title}</CardTitle>
        </div>
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  )
}

export default function AgentDetailPage() {
  const params = useParams()
  const router = useRouter()
  const slug = params.slug as string

  const [agent, setAgent] = React.useState<AgentConfig | null>(null)
  const [skills, setSkills] = React.useState<AgentSkillPreview | null>(null)
  const [loading, setLoading] = React.useState(true)
  const [error, setError] = React.useState<string | null>(null)

  React.useEffect(() => {
    if (!slug) return
    Promise.all([
      getAgent(slug),
      getAgentSkills(slug),
    ])
      .then(([a, s]) => { setAgent(a); setSkills(s) })
      .catch((e) => setError(e instanceof Error ? e.message : "加载失败"))
      .finally(() => setLoading(false))
  }, [slug])

  if (loading) {
    return (
      <div className="flex flex-col h-full">
        <div className="flex items-center gap-3 px-6 py-4 border-b">
          <Skeleton className="h-9 w-9" />
          <Skeleton className="h-5 w-40" />
        </div>
        <div className="flex-1 p-6 space-y-4">
          <Skeleton className="h-32 w-full" />
          <Skeleton className="h-32 w-full" />
        </div>
      </div>
    )
  }

  if (error || !agent) {
    return (
      <div className="flex flex-col h-full items-center justify-center gap-4">
        <p className="text-destructive">{error || "智能体不存在"}</p>
        <Button variant="outline" asChild><Link href="/agents"><ArrowLeft className="mr-2 h-4 w-4" />返回列表</Link></Button>
      </div>
    )
  }

  return (
    <div className="flex flex-col h-full overflow-hidden">
      {/* Header */}
      <div className="flex items-center gap-3 px-6 py-4 border-b bg-background">
        <Button variant="ghost" size="icon" asChild>
          <Link href="/agents"><ArrowLeft className="h-4 w-4" /></Link>
        </Button>
        <div className="flex items-center gap-2 min-w-0">
          <Bot className="h-4 w-4 shrink-0" />
          <h1 className="text-lg font-semibold truncate">{agent.name}</h1>
          <Badge variant="outline" className="shrink-0">{LAYER_LABELS[agent.layer] || agent.layer}</Badge>
          {VISIBILITY_ICONS[agent.visibility] && (
            <span className="text-muted-foreground" title={VISIBILITY_LABELS[agent.visibility]}>
              {VISIBILITY_ICONS[agent.visibility]}
            </span>
          )}
        </div>
        <div className="ml-auto flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => router.push(`/agents/${slug}/edit`)}
            disabled={agent.visibility === "system"}
          >
            <Pencil className="mr-1.5 h-3.5 w-3.5" />
            编辑
          </Button>
          <Button size="sm" onClick={() => router.push(`/chat?agent=${slug}`)}>
            <MessageSquare className="mr-1.5 h-3.5 w-3.5" />
            开始对话
          </Button>
        </div>
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto">
        <div className="max-w-4xl mx-auto p-6 space-y-6">

          {/* Basic Info Card */}
          <SectionCard icon={<Bot className="h-4 w-4" />} title="基础信息">
            <div className="space-y-2">
              <InfoRow label="Slug" value={agent.slug} />
              <InfoRow label="描述" value={agent.description} />
              <InfoRow label="模型" value={agent.model} />
              <InfoRow label="温度" value={agent.temperature?.toString()} />
              <InfoRow label="最大迭代" value={agent.max_iterations?.toString()} />
              <InfoRow label="可见性" value={VISIBILITY_LABELS[agent.visibility]} />
              <InfoRow label="创建时间" value={agent.created_at ? new Date(agent.created_at).toLocaleString("zh-CN") : undefined} />
              <InfoRow label="更新时间" value={agent.updated_at ? new Date(agent.updated_at).toLocaleString("zh-CN") : undefined} />
            </div>
          </SectionCard>

          {/* Skills & MCP */}
          {(skills?.bound_skills.length || agent.bound_mcp_tools?.length) && (
            <SectionCard icon={<Settings className="h-4 w-4" />} title="技能与工具">
              <div className="space-y-4">
                {skills?.bound_skills.length ? (
                  <div>
                    <p className="text-xs text-muted-foreground mb-2">绑定技能（{skills.bound_skills.length}）</p>
                    <div className="space-y-2">
                      {skills.skill_details.map((s) => (
                        <div key={s.name} className="flex items-center justify-between rounded-md border p-2.5">
                          <div>
                            <p className="text-sm font-medium">{s.name}</p>
                            <p className="text-xs text-muted-foreground">{s.description}</p>
                          </div>
                          <div className="flex items-center gap-2">
                            <Badge variant="outline" className="text-xs">v{s.version}</Badge>
                            <Badge
                              variant={s.danger_level === "safe" ? "secondary" : "destructive"}
                              className="text-xs"
                            >
                              {s.danger_level === "safe" ? "安全" : s.danger_level}
                            </Badge>
                          </div>
                        </div>
                      ))}
                    </div>
                    {skills.global_fallback && (
                      <p className="text-xs text-muted-foreground mt-2">
                        启用了全局技能兜底
                      </p>
                    )}
                  </div>
                ) : null}
                {agent.bound_mcp_tools?.length ? (
                  <div>
                    <p className="text-xs text-muted-foreground mb-2">MCP 工具（{agent.bound_mcp_tools.length}）</p>
                    <div className="flex flex-wrap gap-2">
                      {agent.bound_mcp_tools.map((t) => (
                        <Badge key={t} variant="outline">{t}</Badge>
                      ))}
                    </div>
                  </div>
                ) : null}
              </div>
            </SectionCard>
          )}

          {/* Prompt Content Tabs */}
          {(agent.soul || agent.user_context || agent.user_experience) && (
            <Card>
              <CardHeader className="pb-0">
                <Tabs defaultValue="soul" className="w-full">
                  <TabsList className="grid w-full grid-cols-3">
                    {agent.soul && <TabsTrigger value="soul">Soul（人格）</TabsTrigger>}
                    {agent.user_context && <TabsTrigger value="user_context">用户画像</TabsTrigger>}
                    {agent.user_experience && <TabsTrigger value="user_experience">交互规则</TabsTrigger>}
                  </TabsList>

                  {agent.soul && (
                    <TabsContent value="soul" className="mt-4">
                      <ScrollArea className="h-80">
                        <div className="space-y-2">
                          <div className="flex items-center gap-1 text-xs text-muted-foreground">
                            <Sparkles className="h-3 w-3" />
                            <span>Soul（人格）</span>
                          </div>
                          <pre className="text-xs font-mono whitespace-pre-wrap text-muted-foreground bg-muted rounded-md p-3 leading-relaxed">
                            {agent.soul}
                          </pre>
                        </div>
                      </ScrollArea>
                    </TabsContent>
                  )}

                  {agent.user_context && (
                    <TabsContent value="user_context" className="mt-4">
                      <ScrollArea className="h-80">
                        <div className="space-y-2">
                          <div className="flex items-center gap-1 text-xs text-muted-foreground">
                            <User className="h-3 w-3" />
                            <span>用户画像</span>
                          </div>
                          <pre className="text-xs font-mono whitespace-pre-wrap text-muted-foreground bg-muted rounded-md p-3 leading-relaxed">
                            {agent.user_context}
                          </pre>
                        </div>
                      </ScrollArea>
                    </TabsContent>
                  )}

                  {agent.user_experience && (
                    <TabsContent value="user_experience" className="mt-4">
                      <ScrollArea className="h-80">
                        <div className="space-y-2">
                          <div className="flex items-center gap-1 text-xs text-muted-foreground">
                            <FileText className="h-3 w-3" />
                            <span>交互规则</span>
                          </div>
                          <pre className="text-xs font-mono whitespace-pre-wrap text-muted-foreground bg-muted rounded-md p-3 leading-relaxed">
                            {agent.user_experience}
                          </pre>
                        </div>
                      </ScrollArea>
                    </TabsContent>
                  )}
                </Tabs>
              </CardHeader>
            </Card>
          )}

          {/* Empty State */}
          {!agent.soul && !agent.user_context && !agent.user_experience && (
            <Card>
              <CardContent className="flex flex-col items-center justify-center py-12">
                <FileText className="h-10 w-10 text-muted-foreground mb-3" />
                <p className="text-sm text-muted-foreground">此智能体尚未配置人格设定</p>
                {agent.visibility !== "system" && (
                  <Button variant="outline" size="sm" className="mt-3" onClick={() => router.push(`/agents/${slug}/edit`)}>
                    <Pencil className="mr-1.5 h-3.5 w-3.5" />
                    去编辑
                  </Button>
                )}
              </CardContent>
            </Card>
          )}

          <div className="flex justify-end gap-3">
            <Button variant="outline" asChild>
              <Link href="/agents"><ArrowLeft className="mr-2 h-4 w-4" />返回列表</Link>
            </Button>
            <Button onClick={() => router.push(`/chat?agent=${slug}`)}>
              <MessageSquare className="mr-2 h-4 w-4" />
              与此智能体对话
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}
