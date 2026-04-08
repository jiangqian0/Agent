"use client"

import * as React from "react"

interface StreamIndicatorProps {
  thinkingText?: string
}

export function StreamIndicator({ thinkingText }: StreamIndicatorProps) {
  return (
    <div className="flex items-center gap-2 px-4 py-2 bg-muted/50 border-t">
      <div className="flex gap-1">
        {[0, 1, 2].map((i) => (
          <div
            key={i}
            className="h-2 w-2 rounded-full bg-primary animate-pulse"
            style={{ animationDelay: `${i * 200}ms` }}
          />
        ))}
      </div>
      {thinkingText && (
        <span className="text-xs text-muted-foreground truncate flex-1">{thinkingText}</span>
      )}
    </div>
  )
}
