"use client"

import * as React from "react"
import { agentApi } from "@/lib/api/agent"
import type { ToolWhitelist, ToolWhitelistItem } from "@/lib/types"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"

const DANGER_COLOR: Record<string, string> = {
  safe: "bg-green-100 text-green-800 border-green-300",
  low: "bg-green-50 text-green-700 border-green-200",
  medium: "bg-yellow-100 text-yellow-800 border-yellow-300",
  high: "bg-orange-100 text-orange-800 border-orange-300",
  critical: "bg-red-100 text-red-800 border-red-300",
}

const SOURCE_ICON: Record<string, string> = {
  skill: "⚙",
  mcp: "🔌",
}

interface ToolBadgePanelProps {
  role?: string
  className?: string
}

export function ToolBadgePanel({ role = "standard", className }: ToolBadgePanelProps) {
  const [whitelist, setWhitelist] = React.useState<ToolWhitelist | null>(null)
  const [collapsed, setCollapsed] = React.useState(true)  // pill visible by default
  const [open, setOpen] = React.useState(false)

  React.useEffect(() => {
    agentApi.getToolWhitelist(role).then(setWhitelist).catch(() => {})
  }, [role])

  // Show pill immediately while loading
  const toolCount = whitelist?.skills.length ?? 0
  const mcpCount = whitelist?.mcp_tools.length ?? 0

  if (collapsed) {
    return (
      <button
        onClick={() => setCollapsed(false)}
        className={cn(
          "fixed bottom-20 right-4 z-50 flex items-center gap-1.5 px-2.5 py-1.5 rounded-full",
          "bg-card border shadow-sm text-xs font-medium text-muted-foreground hover:text-foreground",
          "transition-colors cursor-pointer",
          className
        )}
      >
        <span>{SOURCE_ICON.skill}</span>
        <Badge variant="outline" className="text-xs px-1.5 py-0">
          {whitelist ? whitelist.total : "…"}
        </Badge>
        <span className="text-[10px] text-muted-foreground/60">工具</span>
      </button>
    )
  }

  if (open) {
    return (
      <div
        className={cn(
          "fixed bottom-20 right-4 z-50 w-72 max-h-80 flex flex-col rounded-xl",
          "bg-card border shadow-xl overflow-hidden",
          className
        )}
      >
        <div className="flex items-center justify-between px-3 py-2 border-b bg-muted/50">
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold">可用工具</span>
            <Badge variant="outline" className="text-xs">
              {role}
            </Badge>
          </div>
          <div className="flex items-center gap-1">
            <button
              onClick={() => setCollapsed(true)}
              className="p-1 rounded hover:bg-muted text-muted-foreground hover:text-foreground"
              title="最小化"
            >
              <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                <path d="M1 6h10" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
              </svg>
            </button>
            <button
              onClick={() => { setOpen(false); setCollapsed(true) }}
              className="p-1 rounded hover:bg-muted text-muted-foreground hover:text-foreground"
              title="关闭"
            >
              <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                <path d="M1 1l10 10M11 1L1 11" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
              </svg>
            </button>
          </div>
        </div>

        <div className="flex gap-2 px-3 py-1.5 border-b bg-muted/30 text-xs text-muted-foreground">
          <span>{whitelist?.skills.length ?? 0} 技能</span>
          <span className="text-muted-foreground/40">·</span>
          <span>{whitelist?.mcp_tools.length ?? 0} MCP</span>
        </div>

        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {!whitelist ? (
            <div className="flex items-center justify-center h-16 text-xs text-muted-foreground">
              加载中…
            </div>
          ) : (
            <>
              {whitelist.skills.map((tool) => (
                <ToolRow key={`skill:${tool.name}`} tool={{ ...tool, source: "skill" }} />
              ))}
              {whitelist.mcp_tools.map((tool) => (
                <ToolRow key={`mcp:${tool.name}`} tool={{ ...tool, source: "mcp" }} />
              ))}
            </>
          )}
        </div>
      </div>
    )
  }

  return (
    <div
      onClick={() => setOpen(true)}
      className={cn(
        "fixed bottom-20 right-4 z-50 flex items-center gap-1.5 px-2.5 py-1.5 rounded-full",
        "bg-card border shadow-sm text-xs font-medium hover:bg-muted/50 transition-colors cursor-pointer",
        className
      )}
    >
      <span>{SOURCE_ICON.skill}</span>
      <Badge variant="outline" className="text-xs px-1.5 py-0">
        {whitelist ? whitelist.total : "…"}
      </Badge>
      <span className="text-[10px] text-muted-foreground/60">工具</span>
    </div>
  )
}

function ToolRow({ tool }: { tool: ToolWhitelistItem }) {
  return (
    <div className="flex items-start gap-2 px-2 py-1.5 rounded-md hover:bg-muted/60">
      <span className="text-sm leading-tight mt-0.5">{SOURCE_ICON[tool.source]}</span>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-1.5">
          <span className="text-xs font-medium truncate">{tool.name}</span>
          {tool.danger_level && (
            <Badge
              variant="outline"
              className={cn("text-[10px] px-1 py-0", DANGER_COLOR[tool.danger_level] ?? "")}
            >
              {tool.danger_level}
            </Badge>
          )}
        </div>
        {tool.description && (
          <p className="text-[10px] text-muted-foreground leading-snug line-clamp-2 mt-0.5">
            {tool.description}
          </p>
        )}
      </div>
    </div>
  )
}
