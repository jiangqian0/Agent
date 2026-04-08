"use client"

import * as React from "react"
import * as Diff from "diff"
import { Button } from "@/components/ui/button"
import { ScrollArea } from "@/components/ui/scroll-area"
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"

interface DiffViewerProps {
  oldContent: string
  newContent: string
  filePath: string
  onClose: () => void
}

export function DiffViewer({ oldContent, newContent, filePath, onClose }: DiffViewerProps) {
  const changes = Diff.diffLines(oldContent, newContent)

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-4xl max-h-[80vh] flex flex-col">
        <DialogHeader>
          <DialogTitle className="font-mono text-sm truncate">{filePath}</DialogTitle>
        </DialogHeader>
        <ScrollArea className="flex-1">
          <div className="font-mono text-xs overflow-x-auto">
            {changes.map((part, idx) => {
              const lines = part.value.split("\n").filter((_, i, arr) => i < arr.length - 1 || part.value.slice(-1) !== "\n" ? true : i < arr.length - 1)
              return lines.map((line, lineIdx) => (
                <div
                  key={`${idx}-${lineIdx}`}
                  className={`flex ${
                    part.added
                      ? "bg-green-100 text-green-900"
                      : part.removed
                      ? "bg-red-100 text-red-900"
                      : ""
                  }`}
                >
                  <span className="select-none px-2 py-0.5 text-muted-foreground border-r w-12 text-right shrink-0">
                    {part.added ? "+" : part.removed ? "-" : " "}
                  </span>
                  <pre className="px-2 py-0.5 whitespace-pre flex-1">{line || " "}</pre>
                </div>
              ))
            })}
          </div>
        </ScrollArea>
        <div className="flex justify-end pt-2 border-t">
          <Button onClick={onClose} variant="outline">关闭</Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}
