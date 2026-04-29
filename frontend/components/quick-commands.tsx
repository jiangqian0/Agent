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
import { filesApi } from "@/lib/api/files"
import { useI18n } from "@/lib/stores/i18n-store"
import { translations } from "@/lib/i18n/translations"
import { cn } from "@/lib/utils"
import { Zap, Trash2, Eye, BarChart3, X, Loader2 } from "lucide-react"

type TranslationKey = keyof (typeof translations)["zh"]

interface QuickCommandAction {
  messageKey?: string
  message?: string
  count?: number
  totalFiles?: number
  totalSizeMb?: number
  details?: string[]
}

interface QuickCommandItem {
  id: string
  labelKey: string
  descKey: string
  icon: string
  action: () => Promise<QuickCommandAction>
  variant?: "default" | "destructive" | "outline"
}

const QUICK_COMMANDS: QuickCommandItem[] = [
  {
    id: "cleanup-7days",
    labelKey: "quick_command_cleanup_7days",
    descKey: "quick_command_cleanup_7days_desc",
    icon: "🧹",
    action: async () => {
      const result = await filesApi.cleanup(7, false)
      if (result.success) {
        return { messageKey: "quick_command_deleted", count: result.deleted_count }
      }
      throw new Error(result.errors?.[0]?.error || "cleanup_failed")
    },
    variant: "destructive",
  },
  {
    id: "cleanup-30days",
    labelKey: "quick_command_cleanup_30days",
    descKey: "quick_command_cleanup_30days_desc",
    icon: "🗑️",
    action: async () => {
      const result = await filesApi.cleanup(30, false)
      if (result.success) {
        return { messageKey: "quick_command_deleted", count: result.deleted_count }
      }
      throw new Error(result.errors?.[0]?.error || "cleanup_failed")
    },
    variant: "destructive",
  },
  {
    id: "dry-run-cleanup",
    labelKey: "quick_command_preview_cleanup",
    descKey: "quick_command_preview_cleanup_desc",
    icon: "👁️",
    action: async () => {
      const result = await filesApi.cleanup(7, true)
      return {
        messageKey: "quick_command_cleanable",
        count: result.deleted_count,
        details: result.deleted_files?.map((f: { filename: string }) => f.filename),
      }
    },
    variant: "outline",
  },
  {
    id: "storage-stats",
    labelKey: "quick_command_storage_stats",
    descKey: "quick_command_storage_stats_desc",
    icon: "📊",
    action: async () => {
      const stats = await filesApi.getStats()
      if (stats.success) {
        return {
          messageKey: "quick_command_storage_message",
          totalFiles: stats.total_files,
          totalSizeMb: stats.total_size_mb,
          details: stats.files?.slice(0, 5).map((f: { filename: string }) => f.filename),
        }
      }
      throw new Error(stats.error || "stats_failed")
    },
    variant: "default",
  },
]

interface QuickCommandsPanelProps {
  className?: string
}

export function QuickCommandsPanel({ className }: QuickCommandsPanelProps) {
  const language = useI18n((s) => s.language)
  const t = useI18n((s) => s.t)
  const [open, setOpen] = React.useState(false)
  const [loading, setLoading] = React.useState<string | null>(null)
  const [result, setResult] = React.useState<{ messageKey: string; message?: string; count?: number; totalFiles?: number; totalSizeMb?: number; details?: string[] } | null>(null)

  const handleExecute = async (cmd: QuickCommandItem) => {
    setLoading(cmd.id)
    setResult(null)
    try {
      const res = await cmd.action()
      if (res) {
        setResult(res)
        const message = buildResultMessage(res)
        if (message) {
          toast.success(message)
        }
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : t("quick_command_failed")
      toast.error(t(msg as TranslationKey, msg))
    } finally {
      setLoading(null)
    }
  }

  const buildResultMessage = (res: { messageKey?: string; message?: string; count?: number; totalFiles?: number; totalSizeMb?: number }): string => {
    if (res.message) return res.message
    if (res.messageKey === "quick_command_deleted") {
      return `${t("quick_command_files_deleted")} ${res.count} ${t("quick_command_files_count")}`
    }
    if (res.messageKey === "quick_command_cleanable") {
      return `${t("quick_command_cleanable_count")} ${res.count} ${t("quick_command_files_count")}`
    }
    if (res.messageKey === "quick_command_storage_message") {
      return `${t("quick_command_total_count")} ${res.totalFiles} ${t("quick_command_total_files_count")}, ${t("quick_command_occupied")} ${res.totalSizeMb} ${t("quick_command_mb")}`
    }
    return ""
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

  const getBadgeVariant = (variant?: string) => {
    switch (variant) {
      case "destructive": return t("quick_command_danger")
      case "outline": return t("quick_command_preview")
      default: return t("quick_command_normal")
    }
  }

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button variant="outline" size="sm" className={cn("bg-gradient-to-r from-emerald-800 to-teal-800 border-emerald-600 hover:from-emerald-700 hover:to-teal-700 hover:border-emerald-500 text-emerald-200", className)}>
          <Zap className="h-4 w-4 mr-1 text-emerald-300" />
          {t("quick_command_shortcut")}
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-80 p-0" align="end">
        <div className="flex items-center justify-between px-4 py-3 border-b bg-gradient-to-r from-emerald-800 to-teal-800">
          <div className="flex items-center gap-2">
            <Zap className="h-4 w-4 text-emerald-300" />
            <span className="font-semibold text-sm text-emerald-200">{t("quick_command_shortcut")}</span>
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
                className={cn(
                  "w-full flex items-start gap-3 p-3 rounded-lg text-left transition-all duration-200 disabled:opacity-50",
                  cmd.variant === "destructive" 
                    ? "bg-gradient-to-r from-red-800/80 to-orange-800/80 border border-red-700 hover:from-red-700/80 hover:to-orange-700/80 text-red-200 hover:shadow-md" 
                    : cmd.variant === "outline"
                    ? "bg-gradient-to-r from-blue-800/80 to-indigo-800/80 border border-blue-700 hover:from-blue-700/80 hover:to-indigo-700/80 text-blue-200 hover:shadow-md"
                    : "bg-gradient-to-r from-emerald-800/80 to-teal-800/80 border border-emerald-700 hover:from-emerald-700/80 hover:to-teal-700/80 text-emerald-200 hover:shadow-md"
                )}
              >
                <div className="shrink-0 h-8 w-8 rounded-lg flex items-center justify-center bg-white/10 shadow-sm border border-white/20">
                  {loading === cmd.id ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    getIcon(cmd.icon)
                  )}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-sm">{t(cmd.labelKey as never)}</span>
                    <Badge variant={getVariant(cmd.variant)} className="text-xs px-1.5 py-0.5">
                      {getBadgeVariant(cmd.variant)}
                    </Badge>
                  </div>
                  <p className="text-xs mt-0.5 opacity-80">{t(cmd.descKey as never)}</p>
                </div>
              </button>
            ))}
          </div>

          {result && (
            <div className="mx-2 mb-2 p-3 rounded-lg bg-accent/50 border">
              <p className="text-sm font-medium text-primary">{buildResultMessage(result)}</p>
              {result.details && result.details.length > 0 && (
                <div className="mt-2 space-y-1">
                  {result.details.slice(0, 3).map((d, i) => (
                    <p key={i} className="text-xs text-muted-foreground truncate">
                      {d}
                    </p>
                  ))}
                  {result.details.length > 3 && (
                    <p className="text-xs text-muted-foreground">
                      {t("quick_command_more_files")} {result.details.length - 3} {t("quick_command_files_count")}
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