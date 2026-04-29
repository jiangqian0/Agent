"use client"

import * as React from "react"
import { Square, GripHorizontal } from "lucide-react"
import { cn } from "@/lib/utils"

interface StreamIndicatorProps {
  thinkingText?: string
  onInterrupt?: () => void
}

export function StreamIndicator({ thinkingText, onInterrupt }: StreamIndicatorProps) {
  const [height, setHeight] = React.useState(80)
  const [isDragging, setIsDragging] = React.useState(false)

  const handleMouseDown = (e: React.MouseEvent) => {
    e.preventDefault()
    setIsDragging(true)
    const startY = e.clientY
    const startHeight = height

    const onMouseMove = (moveEvent: MouseEvent) => {
      const deltaY = startY - moveEvent.clientY
      const newHeight = Math.min(300, Math.max(40, startHeight + deltaY))
      setHeight(newHeight)
    }

    const onMouseUp = () => {
      setIsDragging(false)
      document.removeEventListener("mousemove", onMouseMove)
      document.removeEventListener("mouseup", onMouseUp)
    }

    document.addEventListener("mousemove", onMouseMove)
    document.addEventListener("mouseup", onMouseUp)
  }

  return (
    <div className="bg-gradient-to-r from-slate-100 via-slate-50 to-slate-100 border-t border-slate-200">
      <div
        className={cn(
          "h-4 flex items-center justify-center cursor-ns-resize transition-all duration-200",
          isDragging ? "bg-slate-200/50" : "hover:bg-slate-200/30"
        )}
        onMouseDown={handleMouseDown}
      >
        <GripHorizontal className="h-3 w-3 text-slate-400/70" />
      </div>
      <div className="flex items-center gap-3 px-4 py-2">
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
          <span
            className="text-xs text-muted-foreground flex-1 min-w-0 overflow-y-auto whitespace-pre-wrap"
            style={{ maxHeight: `${height}px` }}
          >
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
    </div>
  )
}
