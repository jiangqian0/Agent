"use client"

import * as React from "react"
import { cn } from "@/lib/utils"

interface ResizableSplitterProps {
  children: React.ReactNode
  panel?: React.ReactNode
  /** 'first' = 固定右侧，'second' = 固定左侧，'both' = 两侧都随拖拽变化 */
  adjustable?: "first" | "second" | "both"
  /** 调整哪一侧：'first' = 左侧固定，'second' = 右侧固定 */
  side?: "first" | "second"
  /** 初始/固定侧尺寸（px） */
  defaultSize?: number
  /** 最小尺寸（px） */
  minSize?: number
  /** 最大尺寸（px） */
  maxSize?: number
  /** 拖拽方向：'horizontal' = 左右分栏，'vertical' = 上下分栏 */
  direction?: "horizontal" | "vertical"
  /** splitter 宽度/高度 */
  splitterSize?: number
  className?: string
}

export function ResizableSplitter({
  children,
  panel,
  adjustable = "second",
  side = "first",
  defaultSize = 300,
  minSize = 200,
  maxSize = 600,
  direction = "horizontal",
  splitterSize = 6,
  className,
}: ResizableSplitterProps) {
  const [size, setSize] = React.useState(defaultSize)
  const [dragging, setDragging] = React.useState(false)
  const startPosRef = React.useRef(0)
  const startSizeRef = React.useRef(defaultSize)

  const isHorizontal = direction === "horizontal"
  const isFirst = side === "first"

  const startDrag = React.useCallback((e: React.MouseEvent) => {
    e.preventDefault()
    startPosRef.current = isHorizontal ? e.clientX : e.clientY
    startSizeRef.current = size
    setDragging(true)
  }, [isHorizontal, size])

  React.useEffect(() => {
    if (!dragging) return

    const onMove = (e: MouseEvent) => {
      const pos = isHorizontal ? e.clientX : e.clientY
      const delta = pos - startPosRef.current
      let newSize: number

      if (adjustable === "both") {
        newSize = startSizeRef.current + delta
      } else if (adjustable === "first") {
        newSize = startSizeRef.current + delta
      } else {
        newSize = startSizeRef.current - delta
      }

      setSize(Math.min(maxSize, Math.max(minSize, newSize)))
    }

    const onUp = () => setDragging(false)

    document.addEventListener("mousemove", onMove)
    document.addEventListener("mouseup", onUp)
    return () => {
      document.removeEventListener("mousemove", onMove)
      document.removeEventListener("mouseup", onUp)
    }
  }, [dragging, isHorizontal, adjustable, minSize, maxSize])

  const splitter = (
    <div
      className={cn(
        "group relative shrink-0 flex items-center justify-center select-none transition-colors duration-100",
        isHorizontal ? "w-1.5 cursor-col-resize" : "h-1.5 cursor-row-resize",
        dragging ? "bg-primary/30" : "bg-transparent hover:bg-primary/15"
      )}
      style={isHorizontal ? { width: splitterSize } : { height: splitterSize }}
      onMouseDown={startDrag}
    >
      <div
        className={cn(
          "rounded-full bg-primary/40 group-hover:bg-primary transition-colors duration-100",
          isHorizontal ? "h-8 w-1" : "h-1 w-8"
        )}
      />
    </div>
  )

  const mainStyle = isHorizontal
    ? { width: size, flexShrink: 0, overflow: "hidden" }
    : { height: size, flexShrink: 0, overflow: "hidden" }
  const sideStyle = isHorizontal
    ? { flex: 1, overflow: "hidden", minWidth: 0 }
    : { flex: 1, overflow: "hidden", minHeight: 0 }

  if (adjustable === "both") {
    return (
      <div
        className={cn("flex h-full", isHorizontal ? "flex-row" : "flex-col", className)}
      >
        <div style={mainStyle}>{children}</div>
        {splitter}
        <div style={sideStyle}>{panel}</div>
      </div>
    )
  }

  return (
    <div
      className={cn("flex h-full", isHorizontal ? "flex-row" : "flex-col", className)}
    >
      {isFirst ? (
        <>
          <div style={mainStyle}>{children}</div>
          {splitter}
          <div style={sideStyle}>{panel}</div>
        </>
      ) : (
        <>
          <div style={sideStyle}>{children}</div>
          {splitter}
          <div style={mainStyle}>{panel}</div>
        </>
      )}
    </div>
  )
}
