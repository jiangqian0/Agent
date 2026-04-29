"use client"

import * as React from "react"
import { useParams, useRouter } from "next/navigation"
import {
  ArrowLeft,
  Upload,
  FileText,
  Trash2,
  RefreshCw,
  File,
  FileSpreadsheet,
  Image,
  FileCode,
  Loader2,
  CheckCircle2,
  AlertCircle,
  Clock,
  XCircle,
  Search,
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
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import { Progress } from "@/components/ui/progress"
import { Skeleton } from "@/components/ui/skeleton"
import { knowledgeApi } from "@/lib/api/knowledge"
import type { KnowledgeBase, KBDocumentResponse } from "@/lib/types"
import { toast } from "sonner"
import { formatDistanceToNow } from "date-fns"
import { zhCN } from "date-fns/locale"
import { cn } from "@/lib/utils"

function toLocalDate(ts: number | string | undefined | null): Date {
  if (!ts) return new Date()
  const ms = typeof ts === "number" ? (ts < 10_000_000_000 ? ts * 1000 : ts) : ts
  return new Date(ms)
}

const STATUS_CONFIG = {
  pending: {
    icon: Clock,
    label: "等待中",
    color: "text-yellow-600",
    bg: "bg-yellow-500/10",
    border: "border-yellow-500/20",
  },
  processing: {
    icon: RefreshCw,
    label: "处理中",
    color: "text-blue-600",
    bg: "bg-blue-500/10",
    border: "border-blue-500/20",
    animate: true,
  },
  completed: {
    icon: CheckCircle2,
    label: "已完成",
    color: "text-emerald-600",
    bg: "bg-emerald-500/10",
    border: "border-emerald-500/20",
  },
  failed: {
    icon: XCircle,
    label: "失败",
    color: "text-red-600",
    bg: "bg-red-500/10",
    border: "border-red-500/20",
  },
} as const

const FILE_TYPE_ICONS: Record<string, React.ElementType> = {
  pdf: FileText,
  txt: FileText,
  md: FileText,
  docx: FileSpreadsheet,
  doc: FileSpreadsheet,
  xlsx: FileSpreadsheet,
  xls: FileSpreadsheet,
  png: Image,
  jpg: Image,
  jpeg: Image,
  gif: Image,
  svg: Image,
  py: FileCode,
  js: FileCode,
  ts: FileCode,
  tsx: FileCode,
  jsx: FileCode,
  json: FileCode,
  xml: FileCode,
  html: FileCode,
  css: FileCode,
}

function getFileIcon(fileType: string) {
  const type = fileType.toLowerCase().replace(".", "")
  return FILE_TYPE_ICONS[type] || File
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`
  return `${(bytes / 1024 / 1024 / 1024).toFixed(1)} GB`
}

export default function KnowledgeDetailPage() {
  const params = useParams()
  const router = useRouter()
  const kbId = params.id as string

  const [kb, setKb] = React.useState<KnowledgeBase | null>(null)
  const [documents, setDocuments] = React.useState<KBDocumentResponse[]>([])
  const [loading, setLoading] = React.useState(true)
  const [search, setSearch] = React.useState("")
  const [uploading, setUploading] = React.useState(false)
  const [deletingId, setDeletingId] = React.useState<string | null>(null)
  const [uploadProgress, setUploadProgress] = React.useState(0)
  const [isDragOver, setIsDragOver] = React.useState(false)
  const fileInputRef = React.useRef<HTMLInputElement>(null)

  React.useEffect(() => {
    loadData()
  }, [kbId])

  async function loadData() {
    setLoading(true)
    try {
      const [kbData, docsData] = await Promise.all([
        knowledgeApi.get(kbId),
        knowledgeApi.listDocuments(kbId),
      ])
      setKb(kbData)
      setDocuments(docsData)
    } catch (err) {
      toast.error("加载知识库失败")
      console.error(err)
      router.push("/knowledge")
    } finally {
      setLoading(false)
    }
  }

  async function handleUpload(file: File) {
    setUploading(true)
    setUploadProgress(0)
    const progressInterval = setInterval(() => {
      setUploadProgress((p) => Math.min(p + 10, 90))
    }, 200)

    try {
      const result = await knowledgeApi.upload(kbId, file)
      clearInterval(progressInterval)
      setUploadProgress(100)

      // 立即更新本地文档列表
      setDocuments((prev) => {
        const exists = prev.some(d => d.id === result.document.id)
        if (exists) return prev
        return [result.document, ...prev]
      })

      // 更新本地 KB 统计（乐观更新）
      setKb((prev) =>
        prev ? {
          ...prev,
          documentCount: prev.documentCount + 1,
          chunkCount: prev.chunkCount + (result.document.chunkCount || 0),
        } : prev
      )
      toast.success(`文档 "${file.name}" 上传成功`)

      // 1.5秒后从服务器重新加载完整数据
      setTimeout(async () => {
        try {
          const [kbData, docsData] = await Promise.all([
            knowledgeApi.get(kbId),
            knowledgeApi.listDocuments(kbId),
          ])
          setKb(kbData)
          setDocuments(docsData)
        } catch (e) {
          console.error("刷新数据失败:", e)
        }
        setUploadProgress(0)
      }, 1500)
    } catch (err) {
      clearInterval(progressInterval)
      toast.error(`上传失败: ${err instanceof Error ? err.message : "未知错误"}`)
      console.error(err)
    } finally {
      setUploading(false)
    }
  }

  async function handleDeleteDocument(docId: string, name: string) {
    if (!confirm(`确定删除文档 "${name}" 吗？此操作不可撤销。`)) return

    setDeletingId(docId)
    try {
      await knowledgeApi.deleteDocument(kbId, docId)
      setDocuments((prev) => prev.filter((d) => d.id !== docId))
      setKb((prev) =>
        prev ? { ...prev, documentCount: Math.max(0, prev.documentCount - 1) } : prev
      )
      toast.success(`文档 "${name}" 已删除`)
    } catch (err) {
      toast.error("删除失败")
      console.error(err)
    } finally {
      setDeletingId(null)
    }
  }

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const files = e.target.files
    if (!files || files.length === 0) return

    for (const file of files) {
      handleUpload(file)
    }

    e.target.value = ""
  }

  function handleDrop(e: React.DragEvent) {
    e.preventDefault()
    e.stopPropagation()
    setIsDragOver(false)
    const files = Array.from(e.dataTransfer.files)
    for (const file of files) {
      handleUpload(file)
    }
  }

  function handleDragOver(e: React.DragEvent) {
    e.preventDefault()
    e.stopPropagation()
    setIsDragOver(true)
  }

  function handleDragLeave(e: React.DragEvent) {
    e.preventDefault()
    e.stopPropagation()
    setIsDragOver(false)
  }

  const filtered = documents.filter((doc) =>
    doc.name.toLowerCase().includes(search.toLowerCase())
  )

  if (loading) {
    return (
      <div className="container mx-auto max-w-6xl p-6 space-y-6">
        <div className="flex items-center gap-4">
          <Skeleton className="h-10 w-10" />
          <Skeleton className="h-8 w-48" />
        </div>
        <Skeleton className="h-48" />
        <Skeleton className="h-64" />
      </div>
    )
  }

  if (!kb) {
    return null
  }

  return (
    <div className="container mx-auto max-w-6xl p-6 space-y-6">
      {/* 返回与标题 */}
      <div className="flex items-center gap-4">
        <Button variant="ghost" size="icon" onClick={() => router.push("/knowledge")}>
          <ArrowLeft className="h-5 w-5" />
        </Button>
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
            <FileText className="h-5 w-5 text-emerald-600" />
          </div>
          <div>
            <h1 className="text-xl font-bold">{kb.name}</h1>
            {kb.description && (
              <p className="text-sm text-muted-foreground">{kb.description}</p>
            )}
          </div>
        </div>
      </div>

      {/* 统计卡片 */}
      <div className="grid grid-cols-4 gap-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              文档数
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{kb.documentCount}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              切片数
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{kb.chunkCount}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              切片策略
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Badge variant="outline">{kb.chunkStrategy}</Badge>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              配置
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-xs text-muted-foreground">
              切片 {kb.chunkSize} / 重叠 {kb.chunkOverlap}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* 上传区域 */}
      <div
        className={cn(
          "border-2 border-dashed rounded-lg p-8 transition-colors cursor-pointer",
          isDragOver ? "border-emerald-500 bg-emerald-500/10" : "border-muted-foreground/25",
          uploading && "border-emerald-500/50 bg-emerald-500/5"
        )}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onClick={() => !uploading && fileInputRef.current?.click()}
      >
        <CardContent className="py-0">
          <div className="flex flex-col items-center justify-center gap-4">
            {uploading ? (
              <>
                <Loader2 className="h-10 w-10 text-emerald-600 animate-spin" />
                <div className="text-center">
                  <p className="font-medium">上传中...</p>
                  <Progress value={uploadProgress} className="w-48 mt-2" />
                </div>
              </>
            ) : (
              <>
                <Upload className="h-10 w-10 text-muted-foreground" />
                <div className="text-center">
                  <p className="font-medium">拖拽文件到此处上传</p>
                  <p className="text-sm text-muted-foreground mt-1">
                    或点击下方按钮选择文件
                  </p>
                  <p className="text-xs text-muted-foreground mt-1">
                    支持 PDF、TXT、MD、DOCX、XLSX 等格式
                  </p>
                </div>
                <input
                  type="file"
                  ref={fileInputRef}
                  onChange={handleFileChange}
                  accept=".pdf,.txt,.md,.docx,.doc,.xlsx,.xls,.csv,.json,.xml,.html,.css,.js,.ts,.tsx,.jsx,.py"
                  className="hidden"
                  multiple
                  aria-label="上传文档"
                />
                <Button
                  variant="outline"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={uploading}
                  className="gap-2"
                >
                  <FileText className="h-4 w-4" />
                  选择文件
                </Button>
              </>
            )}
          </div>
        </CardContent>
      </div>

      {/* 搜索 */}
      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="搜索文档..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="pl-9"
        />
      </div>

      {/* 文档列表 */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>文档列表</CardTitle>
              <CardDescription>共 {documents.length} 个文档</CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={loadData}
              className="gap-2"
            >
              <RefreshCw className="h-4 w-4" />
              刷新
            </Button>
          </div>
        </CardHeader>
        <CardContent className="p-0">
          {filtered.length === 0 ? (
            <div className="text-center py-12">
              <FileText className="h-12 w-12 mx-auto text-muted-foreground mb-4" />
              <p className="text-muted-foreground">
                {search ? "未找到匹配的文档" : "暂无文档，上传文件开始"}
              </p>
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-12">类型</TableHead>
                  <TableHead>文件名</TableHead>
                  <TableHead>大小</TableHead>
                  <TableHead>切片数</TableHead>
                  <TableHead>状态</TableHead>
                  <TableHead>上传时间</TableHead>
                  <TableHead className="w-12"></TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filtered.map((doc) => {
                  const status = STATUS_CONFIG[doc.status] || STATUS_CONFIG.pending
                  const StatusIcon = status.icon
                  const FileIcon = getFileIcon(doc.fileType)

                  return (
                    <TableRow key={doc.id}>
                      <TableCell>
                        <FileIcon className="h-5 w-5 text-muted-foreground" />
                      </TableCell>
                      <TableCell>
                        <div className="flex flex-col">
                          <span className="font-medium line-clamp-1">
                            {doc.name}
                          </span>
                          {doc.errorMessage && (
                            <span className="text-xs text-red-500 line-clamp-1">
                              {doc.errorMessage}
                            </span>
                          )}
                        </div>
                      </TableCell>
                      <TableCell className="text-muted-foreground text-sm">
                        {formatFileSize(doc.fileSize)}
                      </TableCell>
                      <TableCell>
                        {doc.chunkCount > 0 ? (
                          <Badge variant="secondary">{doc.chunkCount}</Badge>
                        ) : (
                          <span className="text-muted-foreground text-sm">-</span>
                        )}
                      </TableCell>
                      <TableCell>
                        <Tooltip>
                          <TooltipTrigger>
                            <Badge
                              variant="outline"
                              className={cn(
                                "gap-1",
                                status.bg,
                                status.border,
                                status.color
                              )}
                            >
                              {status.animate ? (
                                <StatusIcon className="h-3 w-3 animate-spin" />
                              ) : (
                                <StatusIcon className="h-3 w-3" />
                              )}
                              {status.label}
                            </Badge>
                          </TooltipTrigger>
                          {doc.errorMessage && (
                            <TooltipContent side="left">
                              <p className="max-w-xs">{doc.errorMessage}</p>
                            </TooltipContent>
                          )}
                        </Tooltip>
                      </TableCell>
                      <TableCell className="text-muted-foreground text-sm">
                        {formatDistanceToNow(toLocalDate(doc.createdAt), {
                          addSuffix: true,
                          locale: zhCN,
                        })}
                      </TableCell>
                      <TableCell>
                        <Button
                          variant="ghost"
                          size="icon"
                          className="h-8 w-8 text-muted-foreground hover:text-destructive"
                          onClick={() => handleDeleteDocument(doc.id, doc.name)}
                          disabled={deletingId === doc.id}
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      </TableCell>
                    </TableRow>
                  )
                })}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
