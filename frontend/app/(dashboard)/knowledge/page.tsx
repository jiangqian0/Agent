"use client"

import * as React from "react"
import Link from "next/link"
import { useRouter } from "next/navigation"
import {
  Plus,
  FolderOpen,
  Search,
  Upload,
  FileText,
  Trash2,
  Edit,
  MoreHorizontal,
  HardDrive,
  Clock,
  ChevronRight,
  X,
  File,
  RefreshCw,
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
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import {
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import { Textarea } from "@/components/ui/textarea"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { TooltipProvider } from "@/components/ui/tooltip"
import { Skeleton } from "@/components/ui/skeleton"
import { knowledgeApi } from "@/lib/api/knowledge"
import type { KnowledgeBase, KnowledgeBaseCreate } from "@/lib/types"
import { cn } from "@/lib/utils"
import { toast } from "sonner"
import { formatDistanceToNow } from "date-fns"
import { zhCN } from "date-fns/locale"
import { zodResolver } from "@hookform/resolvers/zod"
import { useForm } from "react-hook-form"
import * as z from "zod"

const CHUNK_STRATEGIES = [
  { value: "naive", label: "朴素切片" },
  { value: "semantic", label: "语义切片" },
  { value: "recursive", label: "递归切片" },
  { value: "markdown", label: "Markdown 切片" },
  { value: "pdf_heading", label: "PDF 标题切片" },
] as const

const formSchema = z.object({
  name: z.string().min(1, "请输入名称").max(100, "名称过长"),
  description: z.string().optional(),
  chunkStrategy: z.enum(["naive", "semantic", "recursive", "markdown", "pdf_heading"]),
  chunkSize: z.number().min(100).max(2000).default(512),
  chunkOverlap: z.number().min(0).max(200).default(50),
})

type FormValues = z.infer<typeof formSchema>

function toLocalDate(ts: number | string | undefined | null): Date {
  if (!ts) return new Date()
  const ms = typeof ts === "number" ? (ts < 10_000_000_000 ? ts * 1000 : ts) : ts
  return new Date(ms)
}

export default function KnowledgePage() {
  const router = useRouter()
  const [knowledgeBases, setKnowledgeBases] = React.useState<KnowledgeBase[]>([])
  const [loading, setLoading] = React.useState(true)
  const [search, setSearch] = React.useState("")
  const [dialogOpen, setDialogOpen] = React.useState(false)
  const [editingKb, setEditingKb] = React.useState<KnowledgeBase | null>(null)
  const [saving, setSaving] = React.useState(false)
  const [selectedFiles, setSelectedFiles] = React.useState<File[]>([])
  const fileInputRef = React.useRef<HTMLInputElement>(null)

  React.useEffect(() => {
    loadKnowledgeBases()
  }, [])

  async function loadKnowledgeBases() {
    try {
      const data = await knowledgeApi.list(0, 100)
      setKnowledgeBases(data.items)
    } catch (err) {
      toast.error("加载知识库列表失败")
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  async function handleDelete(kbId: string, name: string) {
    if (!confirm(`确定删除知识库 "${name}" 吗？此操作不可撤销，将同时删除所有文档和切片。`)) return
    try {
      await knowledgeApi.delete(kbId)
      setKnowledgeBases((prev) => prev.filter((k) => k.id !== kbId))
      toast.success(`知识库 "${name}" 已删除`)
    } catch (err) {
      toast.error("删除失败")
      console.error(err)
    }
  }

  const form = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      name: "",
      description: "",
      chunkStrategy: "naive",
      chunkSize: 512,
      chunkOverlap: 50,
    },
  })

  async function onSubmit(values: FormValues) {
    console.log("Form submitted with values:", values)
    setSaving(true)
    try {
      // 转换为后端期望的 snake_case 格式
      const apiData = {
        name: values.name,
        description: values.description || undefined,
        chunk_strategy: values.chunkStrategy,
        chunk_size: values.chunkSize,
        chunk_overlap: values.chunkOverlap,
      }
      console.log("Sending API data:", apiData)

      if (editingKb) {
        const updated = await knowledgeApi.update(editingKb.id, apiData)
        setKnowledgeBases((prev) =>
          prev.map((k) => (k.id === updated.id ? updated : k))
        )
        toast.success("知识库已更新")
      } else {
        // 创建知识库
        const created = await knowledgeApi.create(apiData)
        console.log("Created knowledge base:", created)
        setKnowledgeBases((prev) => [created, ...prev])

        // 如果有选中文件，上传到知识库
        if (selectedFiles.length > 0) {
          for (const file of selectedFiles) {
            try {
              await knowledgeApi.upload(created.id, file)
            } catch (uploadErr) {
              console.error(`上传文件 ${file.name} 失败:`, uploadErr)
            }
          }
          toast.success(`知识库已创建，${selectedFiles.length} 个文件正在处理`)
        } else {
          toast.success("知识库已创建")
        }
      }
      setDialogOpen(false)
      form.reset()
      setEditingKb(null)
      setSelectedFiles([])
    } catch (err) {
      console.error("Submit error:", err)
      toast.error(editingKb ? "更新失败" : "创建失败")
      console.error(err)
    } finally {
      setSaving(false)
    }
  }

  function openCreateDialog() {
    setEditingKb(null)
    setSelectedFiles([])
    form.reset({
      name: "",
      description: "",
      chunkStrategy: "naive",
      chunkSize: 512,
      chunkOverlap: 50,
    })
    setDialogOpen(true)
  }

  function openEditDialog(kb: KnowledgeBase) {
    setEditingKb(kb)
    form.reset({
      name: kb.name,
      description: kb.description || "",
      chunkStrategy: kb.chunkStrategy as any,
      chunkSize: kb.chunkSize,
      chunkOverlap: kb.chunkOverlap,
    })
    setDialogOpen(true)
  }

  const filtered = knowledgeBases.filter((kb) =>
    kb.name.toLowerCase().includes(search.toLowerCase()) ||
    kb.description?.toLowerCase().includes(search.toLowerCase())
  )

  const strategyLabel = (value: string) =>
    CHUNK_STRATEGIES.find((s) => s.value === value)?.label || value

  return (
    <TooltipProvider>
    <div className="container mx-auto max-w-6xl p-6 space-y-6">
      {/* 标题与操作 */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <FolderOpen className="h-6 w-6 text-emerald-600" />
          <h1 className="text-2xl font-bold">知识库管理</h1>
          <Button variant="ghost" size="icon" onClick={() => loadKnowledgeBases()} title="刷新">
            <RefreshCw className="h-4 w-4" />
          </Button>
        </div>
        <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
          <DialogTrigger asChild>
            <Button className="gap-2" onClick={openCreateDialog}>
              <Plus className="h-4 w-4" />
              创建知识库
            </Button>
          </DialogTrigger>
          <DialogContent className="sm:max-w-[500px]">
            <DialogHeader>
              <DialogTitle>{editingKb ? "编辑知识库" : "创建知识库"}</DialogTitle>
              <DialogDescription>
                {editingKb ? "修改知识库配置" : "创建一个新的知识库用于文档管理"}
              </DialogDescription>
            </DialogHeader>
            <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
                <FormField
                  control={form.control}
                  name="name"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>名称</FormLabel>
                      <FormControl>
                        <Input placeholder="例如：产品文档" {...field} />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />
                <FormField
                  control={form.control}
                  name="description"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>描述</FormLabel>
                      <FormControl>
                        <Textarea
                          placeholder="知识库用途说明"
                          {...field}
                          value={field.value || ""}
                        />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />
                <div className="grid grid-cols-2 gap-4">
                  <FormField
                    control={form.control}
                    name="chunkSize"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>切片大小</FormLabel>
                        <FormControl>
                          <Input
                            type="number"
                            {...field}
                            onChange={(e) => field.onChange(Number(e.target.value))}
                          />
                        </FormControl>
                        <FormDescription className="text-xs">
                          字符数
                        </FormDescription>
                        <FormMessage />
                      </FormItem>
                    )}
                  />
                  <FormField
                    control={form.control}
                    name="chunkOverlap"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel>切片重叠</FormLabel>
                        <FormControl>
                          <Input
                            type="number"
                            {...field}
                            onChange={(e) => field.onChange(Number(e.target.value))}
                          />
                        </FormControl>
                        <FormDescription className="text-xs">
                          字符数
                        </FormDescription>
                        <FormMessage />
                      </FormItem>
                    )}
                  />
                </div>
                <FormField
                  control={form.control}
                  name="chunkStrategy"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>切片策略</FormLabel>
                      <Select onValueChange={field.onChange} value={field.value}>
                        <FormControl>
                          <SelectTrigger>
                            <SelectValue placeholder="选择策略" />
                          </SelectTrigger>
                        </FormControl>
                        <SelectContent>
                          {CHUNK_STRATEGIES.map((s) => (
                            <SelectItem key={s.value} value={s.value}>
                              {s.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      <FormDescription>
                        决定文档如何被切分成小块
                      </FormDescription>
                      <FormMessage />
                    </FormItem>
                  )}
                />

                {/* 文件上传区域（仅创建时显示） */}
                {!editingKb && (
                  <div className="space-y-2">
                    <FormLabel>上传文档（可选）</FormLabel>
                    <div
                      className={cn(
                        "border-2 border-dashed rounded-lg p-4 text-center cursor-pointer transition-colors",
                        "hover:border-primary/50 hover:bg-muted/50",
                        selectedFiles.length > 0 && "border-primary/30 bg-primary/5"
                      )}
                      onClick={() => fileInputRef.current?.click()}
                    >
                      <input
                        ref={fileInputRef}
                        type="file"
                        multiple
                        accept=".pdf,.txt,.md,.docx,.doc,.html,.csv,.json"
                        className="hidden"
                        aria-label="上传文件"
                        title="选择要上传的文件"
                        onChange={(e) => {
                          const files = Array.from(e.target.files || [])
                          setSelectedFiles(prev => [...prev, ...files])
                          e.target.value = ""
                        }}
                      />
                      {selectedFiles.length === 0 ? (
                        <div className="text-muted-foreground">
                          <Upload className="h-8 w-8 mx-auto mb-2" />
                          <p className="text-sm">点击或拖拽文件到此处上传</p>
                          <p className="text-xs mt-1">支持 PDF、TXT、Markdown、Word、HTML 等格式</p>
                        </div>
                      ) : (
                        <div className="space-y-2">
                          {selectedFiles.map((file, idx) => (
                            <div key={idx} className="flex items-center justify-between bg-background rounded px-3 py-2">
                              <div className="flex items-center gap-2 overflow-hidden">
                                <File className="h-4 w-4 shrink-0 text-muted-foreground" />
                                <span className="text-sm truncate">{file.name}</span>
                                <span className="text-xs text-muted-foreground shrink-0">
                                  ({(file.size / 1024).toFixed(1)} KB)
                                </span>
                              </div>
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation()
                                  setSelectedFiles(prev => prev.filter((_, i) => i !== idx))
                                }}
                                className="p-1 hover:bg-muted rounded"
                                aria-label={`移除文件 ${file.name}`}
                              >
                                <X className="h-3 w-3" />
                              </button>
                            </div>
                          ))}
                          <p className="text-xs text-muted-foreground">
                            点击添加更多文件
                          </p>
                        </div>
                      )}
                    </div>
                  </div>
                )}

                <DialogFooter>
                  <Button type="submit" disabled={saving}>
                    {saving ? "保存中..." : editingKb ? "保存修改" : "创建"}
                  </Button>
                </DialogFooter>
              </form>
          </DialogContent>
        </Dialog>
      </div>

      {/* 搜索 */}
      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="搜索知识库..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="pl-9"
        />
      </div>

      {/* 知识库网格 */}
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[...Array(6)].map((_, i) => (
            <Card key={i}>
              <CardHeader>
                <Skeleton className="h-4 w-3/4" />
                <Skeleton className="h-3 w-1/2" />
              </CardHeader>
              <CardContent>
                <Skeleton className="h-3 w-full mb-2" />
                <Skeleton className="h-3 w-2/3" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <Card className="text-center py-12">
          <CardContent>
            <FolderOpen className="h-12 w-12 mx-auto text-muted-foreground mb-4" />
            <p className="text-muted-foreground">
              {search ? "未找到匹配的知识库" : "��无知识库，点击「创建知识库」开始"}
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered.map((kb) => (
            <Card
              key={kb.id}
              className="group hover:shadow-md transition-shadow cursor-pointer"
              onClick={() => router.push(`/knowledge/${kb.id}`)}
            >
              <CardHeader className="pb-3">
                <div className="flex items-start justify-between">
                  <div className="flex items-start gap-3">
                    <div className="p-2 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
                      <HardDrive className="h-5 w-5 text-emerald-600" />
                    </div>
                    <div className="space-y-1">
                      <CardTitle className="text-base line-clamp-1">
                        {kb.name}
                      </CardTitle>
                      <CardDescription className="text-xs line-clamp-2">
                        {kb.description || "暂无描述"}
                      </CardDescription>
                    </div>
                  </div>
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild onClick={(e) => e.stopPropagation()}>
                      <Button variant="ghost" size="icon" className="h-8 w-8">
                        <MoreHorizontal className="h-4 w-4" />
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      <DropdownMenuItem
                        onClick={(e) => {
                          e.stopPropagation()
                          router.push(`/knowledge/${kb.id}`)
                        }}
                      >
                        <FileText className="h-4 w-4 mr-2" />
                        查看文档
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        onClick={(e) => {
                          e.stopPropagation()
                          openEditDialog(kb)
                        }}
                      >
                        <Edit className="h-4 w-4 mr-2" />
                        编辑配置
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        className="text-destructive"
                        onClick={(e) => {
                          e.stopPropagation()
                          handleDelete(kb.id, kb.name)
                        }}
                      >
                        <Trash2 className="h-4 w-4 mr-2" />
                        删除知识库
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                {/* 统计信息 */}
                <div className="flex items-center gap-4 text-xs text-muted-foreground">
                  <div className="flex items-center gap-1">
                    <FileText className="h-3 w-3" />
                    <span>{kb.documentCount} 文档</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <span>•</span>
                    <span>{kb.chunkCount} 切片</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    <span title={toLocalDate(kb.updatedAt).toLocaleString()}>
                      {formatDistanceToNow(toLocalDate(kb.updatedAt), {
                        addSuffix: true,
                        locale: zhCN,
                      })}
                    </span>
                  </div>
                </div>

                {/* 切片策略标签 */}
                <div className="flex items-center gap-2">
                  <Badge
                    variant="outline"
                    className="text-xs px-2 py-0 h-5 font-normal"
                  >
                    {strategyLabel(kb.chunkStrategy)}
                  </Badge>
                  {kb.embeddingUsed && (
                    <Badge
                      variant="secondary"
                      className="text-xs px-2 py-0 h-5 font-normal bg-purple-500/10 text-purple-600 border-purple-500/20"
                    >
                      Embedding
                    </Badge>
                  )}
                </div>

                {/* 进入详情 */}
                <div className="pt-2 border-t">
                  <Button
                    variant="ghost"
                    size="sm"
                    className="w-full gap-2 text-emerald-600 hover:text-emerald-700 hover:bg-emerald-500/5"
                    onClick={(e) => {
                      e.stopPropagation()
                      router.push(`/knowledge/${kb.id}`)
                    }}
                  >
                    管理文档
                    <ChevronRight className="h-4 w-4 ml-auto" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
    </TooltipProvider>
  )
}
