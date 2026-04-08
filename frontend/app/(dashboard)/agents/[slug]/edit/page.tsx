"use client"

import * as React from "react"
import { useParams, useRouter } from "next/navigation"
import Link from "next/link"
import { ArrowLeft, Bot, Sparkles, User, FileText, Settings, Plus, X, Loader2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Switch } from "@/components/ui/switch"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"
import { Skeleton } from "@/components/ui/skeleton"
import { toast } from "sonner"
import { getAgent, updateAgent, getAgentTemplates } from "@/lib/api/agent-config"
import type { AgentConfig, AgentTemplate } from "@/lib/types/agent"

const LAYERS = [
  { value: "coordinator", label: "协调者（Coordinator）", desc: "规划任务、调度子智能体" },
  { value: "coder", label: "编码者（Coder）", desc: "执行具体编码任务" },
  { value: "reviewer", label: "审查者（Reviewer）", desc: "评审代码或方案" },
  { value: "memory", label: "记忆者（Memory）", desc: "存取和管理记忆" },
  { value: "custom", label: "自定义（Custom）", desc: "自定义角色" },
]

interface SectionProps {
  icon: React.ReactNode
  title: string
  description: string
  badge?: string
  children: React.ReactNode
}

function Section({ icon, title, description, badge, children }: SectionProps) {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          {icon}
          <CardTitle className="text-base">{title}</CardTitle>
          {badge && <Badge variant="outline" className="text-xs">{badge}</Badge>}
        </div>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">{children}</CardContent>
    </Card>
  )
}

export default function EditAgentPage() {
  const params = useParams()
  const router = useRouter()
  const slug = params.slug as string

  const [submitting, setSubmitting] = React.useState(false)
  const [loading, setLoading] = React.useState(true)

  const [form, setForm] = React.useState({
    name: "",
    description: "",
    soul: "",
    user_context: "",
    user_experience: "",
    bound_skills: [] as string[],
    bound_mcp_tools: [] as string[],
    enable_global_fallback: true,
    model: "",
    temperature: 0.7,
    max_iterations: 10,
    layer: "custom",
  })

  const [templates, setTemplates] = React.useState<AgentTemplate[]>([])
  const [skillInput, setSkillInput] = React.useState("")
  const [mcpInput, setMcpInput] = React.useState("")
  const [isSystem, setIsSystem] = React.useState(false)

  React.useEffect(() => {
    if (!slug) return
    Promise.all([
      getAgent(slug),
      getAgentTemplates().catch(() => ({ templates: [] as AgentTemplate[] })),
    ])
      .then(([agent, tpl]) => {
        setIsSystem(agent.visibility === "system")
        setForm({
          name: agent.name,
          description: agent.description || "",
          soul: agent.soul || "",
          user_context: agent.user_context || "",
          user_experience: agent.user_experience || "",
          bound_skills: agent.bound_skills || [],
          bound_mcp_tools: agent.bound_mcp_tools || [],
          enable_global_fallback: agent.enable_global_fallback,
          model: agent.model || "",
          temperature: agent.temperature ?? 0.7,
          max_iterations: agent.max_iterations ?? 10,
          layer: agent.layer || "custom",
        })
        if (tpl.templates) setTemplates(tpl.templates)
      })
      .catch((e) => toast.error(e instanceof Error ? e.message : "加载失败"))
      .finally(() => setLoading(false))
  }, [slug])

  const addSkill = () => {
    const id = skillInput.trim()
    if (id && !form.bound_skills.includes(id)) {
      setForm((f) => ({ ...f, bound_skills: [...f.bound_skills, id] }))
    }
    setSkillInput("")
  }

  const removeSkill = (id: string) => {
    setForm((f) => ({ ...f, bound_skills: f.bound_skills.filter((s) => s !== id) }))
  }

  const addMcpTool = () => {
    const id = mcpInput.trim()
    if (id && !form.bound_mcp_tools.includes(id)) {
      setForm((f) => ({ ...f, bound_mcp_tools: [...f.bound_mcp_tools, id] }))
    }
    setMcpInput("")
  }

  const removeMcpTool = (id: string) => {
    setForm((f) => ({ ...f, bound_mcp_tools: f.bound_mcp_tools.filter((t) => t !== id) }))
  }

  const applyTemplate = (template: AgentTemplate) => {
    setForm((f) => ({
      ...f,
      soul: template.soul_template?.replace("{{name}}", f.name || "我的智能体") || f.soul,
      description: template.description || f.description,
    }))
    toast.success(`已应用模板「${template.name}」`)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!form.name.trim()) { toast.error("名称不能为空"); return }
    setSubmitting(true)
    try {
      await updateAgent(slug, form as any)
      toast.success("保存成功")
      router.push(`/agents/${slug}`)
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "保存失败")
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) {
    return (
      <div className="flex flex-col h-full">
        <div className="flex items-center gap-3 px-6 py-4 border-b">
          <Skeleton className="h-9 w-9" />
          <Skeleton className="h-5 w-40" />
        </div>
        <div className="flex-1 p-6 space-y-4">
          <Skeleton className="h-48 w-full" />
          <Skeleton className="h-48 w-full" />
        </div>
      </div>
    )
  }

  return (
    <div className="flex flex-col h-full overflow-hidden">
      <div className="flex items-center gap-3 px-6 py-4 border-b bg-background">
        <Button variant="ghost" size="icon" asChild>
          <Link href={`/agents/${slug}`}><ArrowLeft className="h-4 w-4" /></Link>
        </Button>
        <div>
          <h1 className="text-lg font-semibold">编辑智能体</h1>
          <p className="text-xs text-muted-foreground">{slug}</p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="flex-1 overflow-y-auto">
        <div className="max-w-3xl mx-auto p-6 space-y-6">

          {/* Basic Info */}
          <Section icon={<Bot className="h-4 w-4" />} title="基础信息" description="智能体的名称和标识">
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="name">名称</Label>
                <Input id="name" placeholder="智能体名称" value={form.name} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="layer">角色层级</Label>
                <Select value={form.layer} onValueChange={(v) => setForm((f) => ({ ...f, layer: v }))}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {LAYERS.map((l) => (
                      <SelectItem key={l.value} value={l.value}>
                        <div className="flex flex-col">
                          <span>{l.label}</span>
                          <span className="text-xs text-muted-foreground">{l.desc}</span>
                        </div>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="space-y-2">
              <Label htmlFor="description">描述</Label>
              <Textarea id="description" placeholder="简要描述..." rows={2} value={form.description} onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))} />
            </div>
            {isSystem && (
              <div className="flex items-center gap-2 p-2 rounded-md bg-muted text-xs text-muted-foreground">
                <span>系统内置智能体，只能编辑人格设定和技能绑定。</span>
              </div>
            )}
          </Section>

          {/* Prompt Templates */}
          {templates.length > 0 && (
            <Section icon={<Sparkles className="h-4 w-4" />} title="提示词模板" description="选择模板可快速替换人格设定">
              <div className="flex flex-wrap gap-2">
                {templates.map((t) => (
                  <Button key={t.id} type="button" variant="outline" size="sm" onClick={() => applyTemplate(t)}>
                    <Sparkles className="mr-1 h-3 w-3" />
                    {t.name}
                  </Button>
                ))}
              </div>
            </Section>
          )}

          {/* Soul */}
          <Section icon={<Sparkles className="h-4 w-4" />} title="Soul（人格）" description="系统提示词，定义核心人格" badge="关键">
            <Textarea
              rows={12}
              placeholder={"# 角色定义\n\n你是一个..."}
              value={form.soul}
              onChange={(e) => setForm((f) => ({ ...f, soul: e.target.value }))}
              className="font-mono text-xs"
            />
          </Section>

          {/* User Context */}
          <Section icon={<User className="h-4 w-4" />} title="用户画像" description="目标用户特征">
            <Textarea
              rows={6}
              placeholder={"## 目标用户\n\n..."}
              value={form.user_context}
              onChange={(e) => setForm((f) => ({ ...f, user_context: e.target.value }))}
              className="font-mono text-xs"
            />
          </Section>

          {/* User Experience */}
          <Section icon={<FileText className="h-4 w-4" />} title="交互规则" description="行为规范">
            <Textarea
              rows={6}
              placeholder={"## 交互规范\n\n..."}
              value={form.user_experience}
              onChange={(e) => setForm((f) => ({ ...f, user_experience: e.target.value }))}
              className="font-mono text-xs"
            />
          </Section>

          {/* Skills */}
          <Section icon={<Settings className="h-4 w-4" />} title="技能绑定" description="绑定专用技能">
            <div className="space-y-3">
              <div className="flex gap-2">
                <Input
                  placeholder="输入 Skill ID"
                  value={skillInput}
                  onChange={(e) => setSkillInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), addSkill())}
                />
                <Button type="button" variant="outline" size="sm" onClick={addSkill}>
                  <Plus className="h-4 w-4" />
                </Button>
              </div>
              {form.bound_skills.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {form.bound_skills.map((s) => (
                    <Badge key={s} variant="secondary" className="gap-1 pr-1">
                      {s}
                      <button type="button" onClick={() => removeSkill(s)} className="ml-1 rounded-sm hover:bg-muted p-0.5">
                        <X className="h-3 w-3" />
                      </button>
                    </Badge>
                  ))}
                </div>
              )}
              <div className="flex items-center gap-2">
                <Switch
                  id="fallback"
                  checked={form.enable_global_fallback}
                  onCheckedChange={(v) => setForm((f) => ({ ...f, enable_global_fallback: v }))}
                />
                <Label htmlFor="fallback" className="text-sm font-normal">启用全局技能兜底</Label>
              </div>
            </div>
          </Section>

          {/* MCP Tools */}
          <Section icon={<Settings className="h-4 w-4" />} title="MCP 工具绑定" description="绑定外部工具">
            <div className="space-y-3">
              <div className="flex gap-2">
                <Input
                  placeholder="输入 MCP 工具 ID"
                  value={mcpInput}
                  onChange={(e) => setMcpInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), addMcpTool())}
                />
                <Button type="button" variant="outline" size="sm" onClick={addMcpTool}>
                  <Plus className="h-4 w-4" />
                </Button>
              </div>
              {form.bound_mcp_tools.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {form.bound_mcp_tools.map((t) => (
                    <Badge key={t} variant="outline" className="gap-1 pr-1">
                      {t}
                      <button type="button" onClick={() => removeMcpTool(t)} className="ml-1 rounded-sm hover:bg-muted p-0.5">
                        <X className="h-3 w-3" />
                      </button>
                    </Badge>
                  ))}
                </div>
              )}
            </div>
          </Section>

          {/* Model Settings */}
          <Section icon={<Settings className="h-4 w-4" />} title="模型配置" description="高级参数">
            <div className="grid grid-cols-3 gap-4">
              <div className="space-y-2">
                <Label htmlFor="model">模型</Label>
                <Input id="model" placeholder="如 deepseek-chat" value={form.model} onChange={(e) => setForm((f) => ({ ...f, model: e.target.value }))} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="temperature">温度</Label>
                <Input id="temperature" type="number" min={0} max={2} step={0.1} value={form.temperature} onChange={(e) => setForm((f) => ({ ...f, temperature: parseFloat(e.target.value) }))} />
              </div>
              <div className="space-y-2">
                <Label htmlFor="max_iterations">最大迭代次数</Label>
                <Input id="max_iterations" type="number" min={1} max={100} value={form.max_iterations} onChange={(e) => setForm((f) => ({ ...f, max_iterations: parseInt(e.target.value) }))} />
              </div>
            </div>
          </Section>

          <Separator />

          <div className="flex justify-end gap-3">
            <Button variant="outline" type="button" asChild>
              <Link href={`/agents/${slug}`}>取消</Link>
            </Button>
            <Button type="submit" disabled={submitting}>
              {submitting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              保存修改
            </Button>
          </div>
        </div>
      </form>
    </div>
  )
}
