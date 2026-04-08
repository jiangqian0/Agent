"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import Link from "next/link"
import { ArrowLeft, Bot, Eye, Sparkles, User, FileText, Settings, Plus, X, Loader2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Switch } from "@/components/ui/switch"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"
import { toast } from "sonner"
import { createAgent, getAgentTemplates } from "@/lib/api/agent-config"
import type { AgentTemplate, CreateAgentConfigPayload } from "@/lib/types/agent"

const LAYERS = [
  { value: "coordinator", label: "协调者（Coordinator）", desc: "规划任务、调度子智能体" },
  { value: "coder", label: "编码者（Coder）", desc: "执行具体编码任务" },
  { value: "reviewer", label: "审查者（Reviewer）", desc: "评审代码或方案" },
  { value: "memory", label: "记忆者（Memory）", desc: "存取和管理记忆" },
  { value: "custom", label: "自定义（Custom）", desc: "自定义角色" },
]

const VISIBILITIES = [
  { value: "private", label: "仅我可见", desc: "只有创建者可以查看和使用" },
  { value: "shared", label: "团队共享", desc: "所有认证用户可用" },
  { value: "system", label: "系统内置", desc: "全局可见，不可删除（管理员）" },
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

export default function NewAgentPage() {
  const router = useRouter()
  const [submitting, setSubmitting] = React.useState(false)

  const [form, setForm] = React.useState<CreateAgentConfigPayload>({
    name: "",
    slug: "",
    description: "",
    soul: "",
    user_context: "",
    user_experience: "",
    bound_skills: [],
    bound_mcp_tools: [],
    enable_global_fallback: true,
    model: "",
    temperature: 0.7,
    max_iterations: 10,
    layer: "custom",
    visibility: "private",
  })

  const [templates, setTemplates] = React.useState<AgentTemplate[]>([])
  const [skillInput, setSkillInput] = React.useState("")
  const [mcpInput, setMcpInput] = React.useState("")
  const [slugManuallyEdited, setSlugManuallyEdited] = React.useState(false)

  React.useEffect(() => {
    getAgentTemplates().then(({ templates: t }) => setTemplates(t)).catch(() => {})
  }, [])

  const handleNameChange = (name: string) => {
    setForm((f) => ({
      ...f,
      name,
      slug: slugManuallyEdited ? f.slug : name.toLowerCase().replace(/\s+/g, "-").replace(/[^a-z0-9-]/g, ""),
    }))
  }

  const handleSlugChange = (slug: string) => {
    setSlugManuallyEdited(true)
    setForm((f) => ({ ...f, slug }))
  }

  const addSkill = () => {
    const id = skillInput.trim()
    if (id && !form.bound_skills?.includes(id)) {
      setForm((f) => ({ ...f, bound_skills: [...(f.bound_skills || []), id] }))
    }
    setSkillInput("")
  }

  const removeSkill = (id: string) => {
    setForm((f) => ({ ...f, bound_skills: (f.bound_skills || []).filter((s) => s !== id) }))
  }

  const addMcpTool = () => {
    const id = mcpInput.trim()
    if (id && !form.bound_mcp_tools?.includes(id)) {
      setForm((f) => ({ ...f, bound_mcp_tools: [...(f.bound_mcp_tools || []), id] }))
    }
    setMcpInput("")
  }

  const removeMcpTool = (id: string) => {
    setForm((f) => ({ ...f, bound_mcp_tools: (f.bound_mcp_tools || []).filter((t) => t !== id) }))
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
    if (!form.name.trim()) { toast.error("请填写智能体名称"); return }
    if (!form.slug.trim()) { toast.error("请填写 slug"); return }

    setSubmitting(true)
    try {
      const agent = await createAgent(form)
      toast.success(`智能体「${agent.name}」创建成功`)
      router.push(`/agents/${agent.slug}`)
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "创建失败")
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="flex flex-col h-full overflow-hidden">
      <div className="flex items-center gap-3 px-6 py-4 border-b bg-background">
        <Button variant="ghost" size="icon" asChild>
          <Link href="/agents"><ArrowLeft className="h-4 w-4" /></Link>
        </Button>
        <div>
          <h1 className="text-lg font-semibold">创建智能体</h1>
          <p className="text-xs text-muted-foreground">低代码 Agent Builder</p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="flex-1 overflow-y-auto">
        <div className="max-w-3xl mx-auto p-6 space-y-6">

          {/* Basic Info */}
          <Section icon={<Bot className="h-4 w-4" />} title="基础信息" description="智能体的名称和标识">
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="name">名称 <span className="text-destructive">*</span></Label>
                <Input
                  id="name"
                  placeholder="例如：代码审查助手"
                  value={form.name}
                  onChange={(e) => handleNameChange(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="slug">Slug <span className="text-destructive">*</span></Label>
                <Input
                  id="slug"
                  placeholder="例如：code-reviewer"
                  value={form.slug}
                  onChange={(e) => handleSlugChange(e.target.value)}
                />
              </div>
            </div>
            <div className="space-y-2">
              <Label htmlFor="description">描述</Label>
              <Textarea id="description" placeholder="简要描述这个智能体的用途..." rows={2} value={form.description || ""} onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))} />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label>角色层级</Label>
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
              <div className="space-y-2">
                <Label>可见性</Label>
                <Select value={form.visibility} onValueChange={(v) => setForm((f) => ({ ...f, visibility: v }))}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {VISIBILITIES.map((v) => (
                      <SelectItem key={v.value} value={v.value}>
                        <div className="flex flex-col">
                          <span>{v.label}</span>
                          <span className="text-xs text-muted-foreground">{v.desc}</span>
                        </div>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
          </Section>

          {/* Prompt Templates */}
          {templates.length > 0 && (
            <Section icon={<Sparkles className="h-4 w-4" />} title="提示词模板" description="选择一个模板快速初始化人格设定">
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

          {/* Soul (人格设定) */}
          <Section icon={<Sparkles className="h-4 w-4" />} title="Soul（人格）" description="系统提示词，定义智能体的核心人格、角色和能力" badge="关键">
            <Textarea
              placeholder={"# 角色定义\n\n你是一个专业的代码审查助手...\n\n## 能力\n- 精通多种编程语言\n- 能够发现潜在 bug\n..."}
              rows={12}
              value={form.soul || ""}
              onChange={(e) => setForm((f) => ({ ...f, soul: e.target.value }))}
              className="font-mono text-xs"
            />
          </Section>

          {/* User Context */}
          <Section icon={<User className="h-4 w-4" />} title="用户画像" description="定义目标用户群体的特征，智能体据此调整沟通风格">
            <Textarea
              placeholder={"## 目标用户\n\n- 经验等级：中级开发者\n- 主要语言：中文\n- 使用场景：日常代码审查和优化建议\n..."}
              rows={6}
              value={form.user_context || ""}
              onChange={(e) => setForm((f) => ({ ...f, user_context: e.target.value }))}
              className="font-mono text-xs"
            />
          </Section>

          {/* User Experience */}
          <Section icon={<FileText className="h-4 w-4" />} title="交互规则" description="定义智能体与用户交互时的行为规范">
            <Textarea
              placeholder={"## 交互规范\n\n- 回答简洁明了，优先给出结论\n- 复杂问题分步骤说明\n- 遇到不确定的问题，坦诚告知用户\n..."}
              rows={6}
              value={form.user_experience || ""}
              onChange={(e) => setForm((f) => ({ ...f, user_experience: e.target.value }))}
              className="font-mono text-xs"
            />
          </Section>

          {/* Skills */}
          <Section icon={<Settings className="h-4 w-4" />} title="技能绑定" description="绑定此智能体专用的技能（Skill）">
            <div className="space-y-3">
              <div className="flex gap-2">
                <Input
                  placeholder="输入 Skill ID，例如 my-skill"
                  value={skillInput}
                  onChange={(e) => setSkillInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), addSkill())}
                />
                <Button type="button" variant="outline" size="sm" onClick={addSkill}>
                  <Plus className="h-4 w-4" />
                </Button>
              </div>
              {form.bound_skills && form.bound_skills.length > 0 && (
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
                <Label htmlFor="fallback" className="text-sm font-normal">
                  启用全局技能兜底（绑定技能未命中时自动检索全局技能库）
                </Label>
              </div>
            </div>
          </Section>

          {/* MCP Tools */}
          <Section icon={<Settings className="h-4 w-4" />} title="MCP 工具绑定" description="绑定此智能体可用的 MCP 外部工具">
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
              {form.bound_mcp_tools && form.bound_mcp_tools.length > 0 && (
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
          <Section icon={<Settings className="h-4 w-4" />} title="模型配置" description="高级配置，控制模型调用参数">
            <div className="grid grid-cols-3 gap-4">
              <div className="space-y-2">
                <Label htmlFor="model">模型</Label>
                <Input
                  id="model"
                  placeholder="如 deepseek-chat"
                  value={form.model || ""}
                  onChange={(e) => setForm((f) => ({ ...f, model: e.target.value }))}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="temperature">温度 (Temperature)</Label>
                <Input
                  id="temperature"
                  type="number"
                  min={0}
                  max={2}
                  step={0.1}
                  value={form.temperature ?? 0.7}
                  onChange={(e) => setForm((f) => ({ ...f, temperature: parseFloat(e.target.value) }))}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="max_iterations">最大迭代次数</Label>
                <Input
                  id="max_iterations"
                  type="number"
                  min={1}
                  max={100}
                  value={form.max_iterations ?? 10}
                  onChange={(e) => setForm((f) => ({ ...f, max_iterations: parseInt(e.target.value) }))}
                />
              </div>
            </div>
          </Section>

          <Separator />

          <div className="flex justify-end gap-3">
            <Button variant="outline" type="button" asChild>
              <Link href="/agents">取消</Link>
            </Button>
            <Button type="submit" disabled={submitting}>
              {submitting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              创建智能体
            </Button>
          </div>
        </div>
      </form>
    </div>
  )
}
