import * as React from "react"
import { X, Search, Wrench, Plug, Check, Loader2 } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { ScrollArea } from "@/components/ui/scroll-area"
import { cn } from "@/lib/utils"
import { useI18n } from "@/lib/stores/i18n-store"

interface ToolItem {
  name: string
  description: string
  source: "skill" | "mcp"
  danger_level?: string
}

interface ToolSelectorPanelProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  onToolSelected: (tools: string[]) => void
  selectedTools: string[]
}

export function ToolSelectorPanel({
  open,
  onOpenChange,
  onToolSelected,
  selectedTools,
}: ToolSelectorPanelProps) {
  const t = useI18n((s) => s.t)
  const [skills, setSkills] = React.useState<ToolItem[]>([])
  const [loading, setLoading] = React.useState(false)
  const [search, setSearch] = React.useState("")

  React.useEffect(() => {
    if (open) {
      loadTools()
    }
  }, [open])

  const loadTools = async () => {
    setLoading(true)
    try {
      const res = await fetch("/api/skills/whitelist?role=standard")
      const data = await res.json()

      const items: ToolItem[] = []
      for (const s of data.skills || []) {
        items.push({
          name: s.name,
          description: s.description || s.name,
          source: "skill",
          danger_level: s.danger_level,
        })
      }
      for (const t of data.mcp_tools || []) {
        items.push({
          name: t.name,
          description: t.description || t.name,
          source: "mcp",
          danger_level: t.danger_level,
        })
      }
      setSkills(items)
    } catch (err) {
      console.error("Failed to load tools:", err)
    } finally {
      setLoading(false)
    }
  }

  const filteredSkills = skills.filter(
    (s) =>
      s.name.toLowerCase().includes(search.toLowerCase()) ||
      s.description.toLowerCase().includes(search.toLowerCase())
  )

  const isSelected = (name: string) => selectedTools.includes(name)

  const toggleTool = (name: string) => {
    if (isSelected(name)) {
      onToolSelected(selectedTools.filter((t) => t !== name))
    } else {
      onToolSelected([...selectedTools, name])
    }
  }

  const handleConfirm = () => {
    onOpenChange(false)
  }

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-background rounded-xl shadow-xl w-[600px] max-h-[70vh] flex flex-col">
        <div className="flex items-center justify-between px-4 py-3 border-b">
          <div className="flex items-center gap-2">
            <Wrench className="h-5 w-5 text-primary" />
            <h2 className="font-semibold">{t("tools")}</h2>
            {selectedTools.length > 0 && (
              <Badge variant="secondary" className="ml-2">
                {selectedTools.length} {t("complete", "已选")}
              </Badge>
            )}
          </div>
          <Button
            variant="ghost"
            size="sm"
            className="h-8 w-8 p-0"
            onClick={() => onOpenChange(false)}
          >
            <X className="h-4 w-4" />
          </Button>
        </div>

        <div className="px-4 py-3 border-b">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder={t("confirm_skip", "搜索工具...")}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>
        </div>

        <ScrollArea className="flex-1 px-4 py-3">
          {loading ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : filteredSkills.length === 0 ? (
            <div className="text-center py-8 text-muted-foreground">
              {search ? t("no_matching_tools") : t("no_available_tools")}
            </div>
          ) : (
            <div className="space-y-4">
              <div>
                <div className="text-xs font-medium text-muted-foreground mb-2 flex items-center gap-1">
                  <Wrench className="h-3 w-3" />
                  Skills ({skills.filter((s) => s.source === "skill").length})
                </div>
                <div className="grid grid-cols-2 gap-2">
                  {filteredSkills
                    .filter((s) => s.source === "skill")
                    .map((skill) => (
                      <button
                        key={skill.name}
                        onClick={() => toggleTool(skill.name)}
                        className={cn(
                          "flex items-start gap-2 p-2 rounded-lg border text-left transition-colors hover:border-primary/50",
                          isSelected(skill.name)
                            ? "border-primary bg-primary/5"
                            : "border-border"
                        )}
                      >
                        <div
                          className={cn(
                            "h-5 w-5 rounded border flex items-center justify-center shrink-0 mt-0.5",
                            isSelected(skill.name)
                              ? "border-primary bg-primary text-primary-foreground"
                              : "border-muted-foreground/30"
                          )}
                        >
                          {isSelected(skill.name) && (
                            <Check className="h-3 w-3" />
                          )}
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="font-medium text-sm truncate">
                            {skill.name}
                          </div>
                          <div className="text-xs text-muted-foreground line-clamp-2">
                            {skill.description}
                          </div>
                        </div>
                      </button>
                    ))}
                </div>
              </div>

              <div>
                <div className="text-xs font-medium text-muted-foreground mb-2 flex items-center gap-1">
                  <Plug className="h-3 w-3" />
                  MCP 工具 ({skills.filter((s) => s.source === "mcp").length})
                </div>
                <div className="grid grid-cols-2 gap-2">
                  {filteredSkills
                    .filter((s) => s.source === "mcp")
                    .map((tool) => (
                      <button
                        key={tool.name}
                        onClick={() => toggleTool(tool.name)}
                        className={cn(
                          "flex items-start gap-2 p-2 rounded-lg border text-left transition-colors hover:border-primary/50",
                          isSelected(tool.name)
                            ? "border-primary bg-primary/5"
                            : "border-border"
                        )}
                      >
                        <div
                          className={cn(
                            "h-5 w-5 rounded border flex items-center justify-center shrink-0 mt-0.5",
                            isSelected(tool.name)
                              ? "border-primary bg-primary text-primary-foreground"
                              : "border-muted-foreground/30"
                          )}
                        >
                          {isSelected(tool.name) && (
                            <Check className="h-3 w-3" />
                          )}
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="font-medium text-sm truncate">
                            {tool.name}
                          </div>
                          <div className="text-xs text-muted-foreground line-clamp-2">
                            {tool.description}
                          </div>
                        </div>
                      </button>
                    ))}
                </div>
              </div>
            </div>
          )}
        </ScrollArea>

        <div className="flex items-center justify-between px-4 py-3 border-t bg-muted/30">
          <div className="text-xs text-muted-foreground">
            点击工具将其绑定到下次对话
          </div>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => onToolSelected([])}
            >
              清除
            </Button>
            <Button size="sm" onClick={handleConfirm}>
              确认 {selectedTools.length > 0 && `(${selectedTools.length})`}
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}
