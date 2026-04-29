"use client"

import * as React from "react"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Database, Plus, Check, Loader2 } from "lucide-react"
import { toast } from "sonner"
import { knowledgeApi } from "@/lib/api/knowledge"
import type { KnowledgeBase } from "@/lib/types"

interface KnowledgeBaseSelectorProps {
  selectedIds: string[]
  onChange: (ids: string[]) => void
}

export function KnowledgeBaseSelector({ selectedIds, onChange }: KnowledgeBaseSelectorProps) {
  const [knowledgeBases, setKnowledgeBases] = React.useState<KnowledgeBase[]>([])
  const [loading, setLoading] = React.useState(false)
  const [open, setOpen] = React.useState(false)

  React.useEffect(() => {
    loadKnowledgeBases()
  }, [])

  const loadKnowledgeBases = async () => {
    setLoading(true)
    try {
      const data = await knowledgeApi.list(0, 50)
      setKnowledgeBases(data.items)
    } catch (error) {
      console.error("Failed to load knowledge bases:", error)
      toast.error("加载知识库失败")
    } finally {
      setLoading(false)
    }
  }

  const handleToggle = (kbId: string) => {
    if (selectedIds.includes(kbId)) {
      onChange(selectedIds.filter((id) => id !== kbId))
    } else {
      onChange([...selectedIds, kbId])
    }
  }

  const handleClear = () => {
    onChange([])
  }

  const selectedKBs = knowledgeBases.filter((kb) => selectedIds.includes(kb.id))

  return (
    <div className="flex items-center gap-2">
      <DropdownMenu open={open} onOpenChange={setOpen}>
        <DropdownMenuTrigger asChild>
          <Button variant="outline" size="sm" className="h-8 gap-2">
            <Database className="h-4 w-4" />
            <span>知识库</span>
            {selectedIds.length > 0 && (
              <Badge variant="secondary" className="ml-1">
                {selectedIds.length}
              </Badge>
            )}
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" className="w-72">
          <div className="p-2">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium">选择知识库</span>
              {selectedIds.length > 0 && (
                <Button variant="ghost" size="sm" className="h-6 text-xs" onClick={handleClear}>
                  清除
                </Button>
              )}
            </div>
            {loading ? (
              <div className="flex items-center justify-center py-4">
                <Loader2 className="h-4 w-4 animate-spin" />
              </div>
            ) : knowledgeBases.length === 0 ? (
              <div className="py-4 text-center text-sm text-muted-foreground">
                暂无知识库，请先创建
              </div>
            ) : (
              <ScrollArea className="h-64">
                {knowledgeBases.map((kb) => (
                  <DropdownMenuItem
                    key={kb.id}
                    onSelect={(e) => e.preventDefault()}
                    className="flex items-center gap-2 cursor-pointer"
                  >
                    <div
                      className="flex items-center gap-2 flex-1"
                      onClick={() => handleToggle(kb.id)}
                    >
                      <div
                        className={`w-4 h-4 rounded border ${
                          selectedIds.includes(kb.id)
                            ? "bg-primary border-primary"
                            : "border-muted-foreground"
                        }`}
                      >
                        {selectedIds.includes(kb.id) && (
                          <Check className="w-3 h-3 text-primary-foreground" />
                        )}
                      </div>
                      <div className="flex flex-col">
                        <span className="text-sm font-medium">{kb.name}</span>
                        <span className="text-xs text-muted-foreground truncate max-w-[200px]">
                          {kb.description || "无描述"}
                        </span>
                      </div>
                    </div>
                    <Badge variant="outline" className="text-xs">
                      {kb.document_count} 文档
                    </Badge>
                  </DropdownMenuItem>
                ))}
              </ScrollArea>
            )}
          </div>
          <DropdownMenuSeparator />
          <DropdownMenuItem
            onSelect={(e) => {
              e.preventDefault()
              setOpen(false)
              // TODO: 打开创建知识库对话框
              toast.info("创建知识库功能开发中")
            }}
            className="cursor-pointer"
          >
            <Plus className="w-4 h-4 mr-2" />
            新建知识库
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      {/* 已选知识库标签 */}
      {selectedKBs.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {selectedKBs.map((kb) => (
            <Badge
              key={kb.id}
              variant="secondary"
              className="cursor-pointer hover:bg-destructive hover:text-destructive-foreground"
              onClick={() => handleToggle(kb.id)}
            >
              {kb.name}
              <span className="ml-1">×</span>
            </Badge>
          ))}
        </div>
      )}
    </div>
  )
}
