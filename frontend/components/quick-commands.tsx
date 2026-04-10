"use client"

import * as React from "react"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { toast } from "sonner"
import { filesApi, type QuickCommand } from "@/lib/api/files"
import { Zap, Trash2, Eye, BarChart3, X, Loader2 } from "lucide-react"

const QUICK_COMMANDS: QuickCommand[] = [
  {
    id: "cleanup-7days",
    label: "清理 7 天前文件",
    description: "删除 7 天前的上传文件",
    icon: "🧹",
    action: async () => {
      const result = await filesApi.cleanup(7, false)
      if (result.success) {
        return { message: `已删除 ${result.deleted_count} 个文件` }
      }
      throw new Error(result.errors?.[0]?.error || "清理失败")
    },
    variant: "destructive",
  },
  {
    id: "cleanup-30days",
    label: "清理 30 天前文件",
    description: "删除 30 天前的上传文件",
    icon: "🗑️",
    action: async () => {
      const result = await filesApi.cleanup(30, false)
      if (result.success) {
        return { message: `已删除 ${result.deleted_count} 个文件` }
      }
      throw new Error(result.errors?.[0]?.error || "清理失败")
    },
    variant: "destructive",
  },
  {
    id: "dry-run-cleanup",
    label: "预览可清理文件",
    description: "查看即将被删除的文件（不实际删除）",
    icon: "👁️",
    action: async () => {
      const result = await filesApi.cleanup(7, true)
      return {
        message: `可清理 ${result.deleted_count} 个文件`,
        details: result.deleted_files?.map((f: { filename: string }) => f.filename),
      }
    },
    variant: "outline",
  },
  {
    id: "storage-stats",
    label: "存储统计",
    description: "查看当前存储使用情况",
    icon: "📊",
    action: async () => {
      const stats = await filesApi.getStats()
      if (stats.success) {
        return {
          message: `共 ${stats.total_files} 个文件，占用 ${stats.total_size_mb} MB`,
          details: stats.files?.slice(0, 5).map((f: { filename: string }) => f.filename),
        }
      }
      throw new Error(stats.error || "获取统计失败")
    },
    variant: "default",
  },
]

interface QuickCommandsPanelProps {
  className?: string
}

export function QuickCommandsPanel({ className }: QuickCommandsPanelProps) {
  const [open, setOpen] = React.useState(false)
  const [loading, setLoading] = React.useState<string | null>(null)
  const [result, setResult] = React.useState<{ message: string; details?: string[] } | null>(null)

  const handleExecute = async (cmd: QuickCommand) => {
    setLoading(cmd.id)
    setResult(null)
    try {
      const res = await cmd.action()
      if (res) {
        setResult(res)
        if (res.message) {
          toast.success(res.message)
        }
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "执行失败"
      toast.error(msg)
    } finally {
      setLoading(null)
    }
  }

  const getIcon = (icon: string) => {
    switch (icon) {
      case "🧹": return <Zap className="h-4 w-4" />
      case "🗑️": return <Trash2 className="h-4 w-4" />
      case "👁️": return <Eye className="h-4 w-4" />
      case "📊": return <BarChart3 className="h-4 w-4" />
      default: return <BarChart3 className="h-4 w-4" />
    }
  }

  const getVariant = (variant?: string) => {
    switch (variant) {
      case "destructive": return "destructive"
      case "outline": return "outline"
      default: return "secondary"
    }
  }

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button variant="outline" size="sm" className={className}>
          <Zap className="h-4 w-4 mr-1" />
          快捷指令
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-80 p-0" align="end">
        <div className="flex items-center justify-between px-4 py-3 border-b">
          <div className="flex items-center gap-2">
            <Zap className="h-4 w-4 text-primary" />
            <span className="font-medium text-sm">快捷指令</span>
          </div>
          <Button
            variant="ghost"
            size="icon"
            className="h-6 w-6"
            onClick={() => setOpen(false)}
          >
            <X className="h-3 w-3" />
          </Button>
        </div>

        <ScrollArea className="h-80">
          <div className="p-2 space-y-1">
            {QUICK_COMMANDS.map((cmd) => (
              <button
                key={cmd.id}
                onClick={() => handleExecute(cmd)}
                disabled={loading !== null}
                className="w-full flex items-start gap-3 p-3 rounded-lg text-left hover:bg-accent/50 transition-colors disabled:opacity-50"
              >
                <div className={`shrink-0 h-8 w-8 rounded-lg flex items-center justify-center ${
                  cmd.variant === "destructive" ? "bg-destructive/10 text-destructive" : "bg-primary/10 text-primary"
                }`}>
                  {loading === cmd.id ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    getIcon(cmd.icon)
                  )}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-sm">{cmd.label}</span>
                    <Badge variant={getVariant(cmd.variant)} className="text-xs px-1.5 py-0.5">
                      {cmd.variant === "destructive" ? "危险" : cmd.variant === "outline" ? "预览" : "常规"}
                    </Badge>
                  </div>
                  <p className="text-xs text-muted-foreground mt-0.5">{cmd.description}</p>
                </div>
              </button>
            ))}
          </div>

          {result && (
            <div className="mx-2 mb-2 p-3 rounded-lg bg-accent/50 border">
              <p className="text-sm font-medium text-primary">{result.message}</p>
              {result.details && result.details.length > 0 && (
                <div className="mt-2 space-y-1">
                  {result.details.slice(0, 3).map((d, i) => (
                    <p key={i} className="text-xs text-muted-foreground truncate">
                      {d}
                    </p>
                  ))}
                  {result.details.length > 3 && (
                    <p className="text-xs text-muted-foreground">
                      ...还有 {result.details.length - 3} 个文件
                    </p>
                  )}
                </div>
              )}
            </div>
          )}
        </ScrollArea>
      </PopoverContent>
    </Popover>
  )
}

export { QUICK_COMMANDS }