"use client"

import * as React from "react"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Button } from "@/components/ui/button"
import { DiffViewer } from "./diff-viewer"
import { cn } from "@/lib/utils"
import { useI18n } from "@/lib/stores/i18n-store"
import type { FileChange } from "@/lib/types"
import { format } from "date-fns"
import { FilePlus, FileEdit, FileX } from "lucide-react"

interface FileChangePanelProps {
  changes: FileChange[]
}

export function FileChangePanel({ changes }: FileChangePanelProps) {
  const t = useI18n((s) => s.t)
  const [selectedChange, setSelectedChange] = React.useState<FileChange | null>(null)

  const getChangeIcon = (type: string) => {
    switch (type) {
      case "create": return <FilePlus className="h-3 w-3 text-green-600" />
      case "modify": return <FileEdit className="h-3 w-3 text-yellow-600" />
      case "delete": return <FileX className="h-3 w-3 text-red-600" />
      default: return null
    }
  }

  const getChangeBadge = (type: string) => {
    switch (type) {
      case "create": return { variant: "success" as const, label: t("confirm_skip", "创建") }
      case "modify": return { variant: "warning" as const, label: t("edit", "修改") }
      case "delete": return { variant: "destructive" as const, label: t("delete", "删除") }
      default: return { variant: "outline" as const, label: type }
    }
  }

  return (
    <div className="flex flex-col h-full">
      <div className="px-3 py-2 border-b flex items-center gap-2">
        <Badge variant="yellow" className="text-sm">{t("files")}</Badge>
        <span className="text-sm text-muted-foreground">{changes.length} {t("complete", "项变更")}</span>
      </div>
      <ScrollArea className="flex-1">
        {changes.length === 0 ? (
          <div className="flex items-center justify-center h-32 text-sm text-muted-foreground">
            {t("no_file_changes")}
          </div>
        ) : (
          <div className="p-3 space-y-2">
            {changes.map((change) => {
              const badge = getChangeBadge(change.changeType)
              return (
                <div
                  key={change.id}
                  className="flex items-center gap-2 rounded-md border bg-card p-2 text-sm hover:bg-accent/50 cursor-pointer"
                  onClick={() => setSelectedChange(change)}
                >
                  {getChangeIcon(change.changeType)}
                  <div className="flex-1 min-w-0">
                    <div className="truncate font-mono">{change.filePath.split("/").pop()}</div>
                    <div className="text-muted-foreground truncate">{change.filePath}</div>
                  </div>
                  <Badge variant={badge.variant} className="shrink-0 text-sm">{badge.label}</Badge>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-6 text-sm shrink-0"
                    onClick={(e) => { e.stopPropagation(); setSelectedChange(change) }}
                  >
                    差异
                  </Button>
                </div>
              )
            })}
          </div>
        )}
      </ScrollArea>
      {selectedChange && (
        <DiffViewer
          oldContent={selectedChange.oldContent || ""}
          newContent={selectedChange.newContent || ""}
          filePath={selectedChange.filePath}
          onClose={() => setSelectedChange(null)}
        />
      )}
    </div>
  )
}
