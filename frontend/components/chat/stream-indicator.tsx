"use client"

import * as React from "react"
import { Square } from "lucide-react"
import { cn } from "@/lib/utils"

interface StreamIndicatorProps {
  thinkingText?: string
  onInterrupt?: () => void
}

export function StreamIndicator({ thinkingText, onInterrupt }: StreamIndicatorProps) {
  return (
    <div className="flex items-center gap-3 px-4 py-2 bg-muted/50 border-t border-primary/20">
      <div className="flex gap-1 shrink-0">
        {[0, 1, 2].map((i) => (
          <div
            key={i}
            className="h-2 w-2 rounded-full bg-primary animate-bounce"
            style={{ animationDelay: `${i * 150}ms`, animationDuration: "0.8s" }}
          />
        ))}
      </div>
      {thinkingText && (
        <span className="text-xs text-muted-foreground truncate flex-1 min-w-0">
          {thinkingText}
        </span>
      )}
      {onInterrupt && (
        <button
          onClick={onInterrupt}
          title="打断 Agent（停止当前回复）"
          className={cn(
            "shrink-0 flex items-center gap-1 px-2 py-1 rounded-md text-xs",
            "bg-destructive/10 text-destructive hover:bg-destructive/20",
            "border border-destructive/20 transition-colors"
          )}
        >
          <Square className="h-3 w-3 fill-current" />
          打断
        </button>
      )}
    </div>
  )
}
