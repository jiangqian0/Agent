"use client"

import * as React from "react"
import { MessageList } from "./message-list"
import { ChatInput } from "./chat-input"
import { ToolLogPanel } from "./tool-log-panel"
import { MemoryPanel } from "./memory-panel"
import { FileChangePanel } from "./file-change-panel"
import { PersonaPanel } from "./persona-panel"
import { ToolBadgePanel } from "./tool-badge-panel"
import { useAuthStore } from "@/lib/stores/auth-store"
import { useModelStore, useAgentStore } from "@/lib/stores/model-store"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { StreamIndicator } from "./stream-indicator"
import { useStreamStore } from "@/lib/stores/stream-store"
import { useSessionStore } from "@/lib/stores/session-store"
import { agentApi } from "@/lib/api/agent"
import type { Message, ToolLog, Memory, FileChange, StreamEvent } from "@/lib/types"
import { toast } from "sonner"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"

interface ChatPanelProps {
  sessionId: string
  selectedModel?: string
  agentSlug?: string
  onAgentChange?: (slug: string | null) => void
}

/** Merge consecutive thinking events in-place in an array. */
function mergeThinkingEvents(events: StreamEvent[]): StreamEvent[] {
  const merged: StreamEvent[] = []
  for (const e of events) {
    const last = merged[merged.length - 1]
    if (e.type === "thinking" && last?.type === "thinking") {
      last.content += e.content
    } else {
      merged.push(e)
    }
  }
  return merged
}

export function ChatPanel({ sessionId, selectedModel, agentSlug, onAgentChange }: ChatPanelProps) {
  const {
    isStreaming,
    messages,
    toolLogs,
    memories,
    fileChanges,
    currentTurnEvents,
    startTurn,
    endTurn,
    addMessage,
    updateMessage,
    appendEvent,
    appendToolLog,
    appendMemory,
    appendFileChange,
    clearCurrentSession,
    setMessages,
  } = useStreamStore()

  const [rightPanelOpen] = React.useState(true)
  const [rightTab, setRightTab] = React.useState("tools")
  const [currentEvent, setCurrentEvent] = React.useState<StreamEvent | undefined>(undefined)
  const [lastFailedMessage, setLastFailedMessage] = React.useState<string | null>(null)
  const [retryLoading, setRetryLoading] = React.useState(false)
  const [confirmDialog, setConfirmDialog] = React.useState<{
    open: boolean
    toolName: string
    instruction: string
    message: string
  } | null>(null)
  const [confirmLoading, setConfirmLoading] = React.useState(false)
  const { setAgentSlug } = useAgentStore()

  // 当前 Agent 切换时，同步到全局状态
  React.useEffect(() => {
    setAgentSlug?.(agentSlug ?? null)
  }, [agentSlug])

  // 加载会话历史（工具日志、记忆、文件变更）
  React.useEffect(() => {
    clearCurrentSession()
    agentApi.getMessages(sessionId).then(({ messages: msgs }) => {
      setMessages(msgs)
    }).catch(() => {})
    agentApi.getToolLogs(sessionId).then(({ logs }) => {
      logs.forEach(appendToolLog)
    }).catch(() => {})
    agentApi.getMemories(sessionId).then(({ memories: mems }) => {
      mems.forEach(appendMemory)
    }).catch(() => {})
    agentApi.getFileChanges(sessionId).then(({ changes }) => {
      changes.forEach(appendFileChange)
    }).catch(() => {})
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId])

  const lastThinkingText = React.useMemo(() => {
    // 从 currentTurnEvents 提取已合并的最后一个 thinking 内容
    const thinking = currentTurnEvents.filter((e) => e.type === "thinking")
    return thinking[thinking.length - 1]?.content || ""
  }, [currentTurnEvents])

  const handleSend = async (messageText: string, _attachments?: unknown[]) => {
    if (isStreaming) return
    setLastFailedMessage(null)

    startTurn()

    const userMsg: Message = {
      id: `user-${Date.now()}`,
      role: "user",
      content: messageText,
      createdAt: new Date().toISOString(),
    }
    addMessage(userMsg)

    const assistantMsgId = `assistant-${Date.now()}`
    addMessage({
      id: assistantMsgId,
      role: "assistant",
      content: "",
      createdAt: new Date().toISOString(),
      model: selectedModel,
    })

    // 用来给 updateMessage 用的完整事件列表（流结束后合并 thinking）
    const rawEvents: StreamEvent[] = []

    try {
      let assistantText = ""

      for await (const _event of agentApi.chat(
        { sessionId, message: messageText, model: selectedModel, agentSlug },
        (event) => {
          setCurrentEvent(event)
          // 写入 store（由 store 做 thinking 合并，右栏实时展示）
          appendEvent(event)
          rawEvents.push(event)

          const data = event.data as Record<string, unknown> | undefined

          if (event.type === "tool_call" && data) {
            const log: ToolLog = {
              id: `tool-${Date.now()}-${Math.random()}`,
              toolName: String(data.toolName ?? data.tool_name ?? "unknown"),
              toolProvider: String(data.provider ?? "unknown"),
              inputParams: (data.params as Record<string, unknown>) || {},
              status: "running",
              createdAt: event.timestamp,
            }
            appendToolLog(log)
          }

          if (event.type === "tool_result" && data) {
            const log: ToolLog = {
              id: `tool-result-${Date.now()}-${Math.random()}`,
              toolName: String(data.toolName ?? data.tool_name ?? "unknown"),
              toolProvider: String(data.provider ?? "unknown"),
              inputParams: {},
              output: data.result as Record<string, unknown>,
              status: data.error ? "error" : "completed",
              error: data.error as string | undefined,
              durationMs: data.duration_ms as number | undefined,
              createdAt: event.timestamp,
            }
            appendToolLog(log)
          }

          if (event.type === "memory_read" || event.type === "memory_write") {
            const mem: Memory = {
              id: `mem-${Date.now()}-${Math.random()}`,
              memoryType: String(data?.memoryType ?? data?.memory_type ?? "general"),
              content: event.content,
              importance: Number(data?.importance ?? 3),
              tags: data?.tags as string[] | undefined,
              createdAt: event.timestamp,
            }
            appendMemory(mem)
          }

          if (event.type === "file_change" && data) {
            const fc: FileChange = {
              id: `fc-${Date.now()}-${Math.random()}`,
              filePath: String(data?.filePath ?? data?.file_path ?? ""),
              changeType: (data?.changeType ?? data?.change_type ?? "modify") as FileChange["changeType"],
              oldContent: data?.oldContent as string | undefined,
              newContent: data?.newContent as string | undefined,
              createdAt: event.timestamp,
            }
            appendFileChange(fc)
          }

          if (event.type === "needs_confirmation" && data) {
            setConfirmDialog({
              open: true,
              toolName: String(data?.toolName ?? ""),
              instruction: String(data?.instruction ?? ""),
              message: String(data?.message ?? "此命令存在风险，需要您确认是否继续执行。"),
            })
          }

          if (event.type === "complete" && event.content && event.content !== "Done") {
            assistantText = event.content
          } else if (event.type === "error") {
            assistantText = assistantText ? `${assistantText}\n${event.content}` : event.content
          }
        }
      )) {
        void _event
      }

      // 流结束后，把合并后的 thinking 事件链附着到消息上
      const mergedEvents = mergeThinkingEvents(rawEvents)
      const thinkingEvents = mergedEvents.filter(
        (e) => e.type === "thinking" || e.type === "tool_call" || e.type === "tool_result"
      )

      if (assistantText.trim()) {
        updateMessage(assistantMsgId, {
          content: assistantText,
          streamEvents: thinkingEvents,
        })
      } else {
        updateMessage(assistantMsgId, {
          content: "（暂无回复，请检查模型 API 配置与后端日志）",
          streamEvents: thinkingEvents,
        })
      }
    } catch (err) {
      console.error("Stream error:", err)
      const msg = err instanceof Error ? err.message : "对话请求失败"
      updateMessage(assistantMsgId, { content: `请求失败：${msg}` })
      setLastFailedMessage(messageText)
      toast.error(msg)
    } finally {
      endTurn()
      setCurrentEvent(undefined)
    }
  }

  const handleRetry = async () => {
    if (!lastFailedMessage || isStreaming || retryLoading) return
    setRetryLoading(true)
    try {
      // Remove the last user message and failed assistant response
      useStreamStore.setState((state) => ({
        messages: state.messages.slice(0, -2),
      }))
      await handleSend(lastFailedMessage)
    } finally {
      setRetryLoading(false)
      setLastFailedMessage(null)
    }
  }

  return (
    <div className="flex min-h-0 flex-1 overflow-hidden">
      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <div className="min-h-0 flex-1 overflow-hidden">
          <MessageList messages={messages} isStreaming={isStreaming} />
        </div>
        {isStreaming && <StreamIndicator thinkingText={lastThinkingText} />}
        {lastFailedMessage && (
          <div className="shrink-0 border-t border-destructive/30 bg-destructive/5 px-4 py-2 flex items-center gap-3">
            <span className="text-xs text-destructive">请求失败</span>
            <span className="text-xs text-muted-foreground truncate flex-1 max-w-md">
              "{lastFailedMessage.length > 60 ? lastFailedMessage.slice(0, 60) + "…" : lastFailedMessage}"
            </span>
            <button
              onClick={handleRetry}
              disabled={retryLoading || isStreaming}
              className="shrink-0 text-xs px-3 py-1 rounded-md bg-destructive text-destructive-foreground hover:bg-destructive/90 disabled:opacity-50"
            >
              {retryLoading ? "重试中…" : "重试"}
            </button>
            <button
              onClick={() => setLastFailedMessage(null)}
              className="shrink-0 text-xs text-muted-foreground hover:text-foreground"
            >
              关闭
            </button>
          </div>
        )}
        <div className="shrink-0 border-t bg-background p-4">
          <ChatInput onSend={handleSend} disabled={false} isStreaming={isStreaming} />
        </div>
      </div>

      {rightPanelOpen && (
        <div className="w-96 border-l bg-card flex flex-col shrink-0">
          <Tabs value={rightTab} onValueChange={setRightTab} className="flex flex-col h-full">
            <TabsList className="w-full grid grid-cols-4">
              <TabsTrigger value="tools">工具</TabsTrigger>
              <TabsTrigger value="memory">记忆</TabsTrigger>
              <TabsTrigger value="files">文件</TabsTrigger>
              <TabsTrigger value="persona">人格</TabsTrigger>
            </TabsList>
            <div className="flex-1 overflow-hidden">
              <TabsContent value="tools" className="h-full m-0">
                <ToolLogPanel logs={toolLogs} currentEvent={currentEvent} />
              </TabsContent>
              <TabsContent value="memory" className="h-full m-0">
                <MemoryPanel memories={memories} />
              </TabsContent>
              <TabsContent value="files" className="h-full m-0">
                <FileChangePanel changes={fileChanges} />
              </TabsContent>
              <TabsContent value="persona" className="h-full m-0">
                <PersonaPanel agentSlug={agentSlug} />
              </TabsContent>
            </div>
          </Tabs>
        </div>
      )}

      {confirmDialog && (
        <Dialog open={confirmDialog.open} onOpenChange={(open) => {
          if (!open) {
            setConfirmLoading(true)
            fetch("/api/confirm-command", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                tool: confirmDialog.toolName,
                instruction: confirmDialog.instruction,
                approved: false,
              }),
            }).finally(() => {
              setConfirmLoading(false)
              setConfirmDialog(null)
            })
          }
        }}>
          <DialogContent className="max-w-md">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2 text-destructive">
                <span>⚠️</span> 危险操作确认
              </DialogTitle>
              <DialogDescription>{confirmDialog.message}</DialogDescription>
            </DialogHeader>
            <div className="space-y-3">
              <div className="rounded-md bg-muted p-3 font-mono text-xs">
                <div className="text-muted-foreground mb-1">工具：{confirmDialog.toolName}</div>
                <div className="break-all">{confirmDialog.instruction}</div>
              </div>
            </div>
            <DialogFooter className="gap-2">
              <Button
                variant="outline"
                onClick={() => {
                  setConfirmLoading(true)
                  fetch("/api/confirm-command", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                      tool: confirmDialog.toolName,
                      instruction: confirmDialog.instruction,
                      approved: false,
                    }),
                  }).finally(() => {
                    setConfirmLoading(false)
                    setConfirmDialog(null)
                  })
                }}
                disabled={confirmLoading}
              >
                取消
              </Button>
              <Button
                variant="destructive"
                onClick={() => {
                  setConfirmLoading(true)
                  fetch("/api/confirm-command", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                      tool: confirmDialog.toolName,
                      instruction: confirmDialog.instruction,
                      approved: true,
                    }),
                  }).finally(() => {
                    setConfirmLoading(false)
                    setConfirmDialog(null)
                  })
                }}
                disabled={confirmLoading}
              >
                {confirmLoading ? "执行中..." : "确认执行"}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      )}

      <ToolBadgePanel role={useAuthStore((s) => s.user?.role ?? "standard")} />
    </div>
  )
}
