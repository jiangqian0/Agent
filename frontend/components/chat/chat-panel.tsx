"use client"

import * as React from "react"
import { MessageList } from "./message-list"
import { ChatInput } from "./chat-input"
import { ToolLogPanel } from "./tool-log-panel"
import { MemoryPanel } from "./memory-panel"
import { FileChangePanel } from "./file-change-panel"
import { PersonaPanel } from "./persona-panel"
import { CollabPanel } from "./collab-panel"
import { HookPanel } from "./hook-panel"
import { StreamIndicator } from "./stream-indicator"
import { ToolSelectorPanel } from "./tool-selector-panel"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useStreamStore } from "@/lib/stores/stream-store"
import { useModelStore, MODEL_BASE_URLS } from "@/lib/stores/model-store"
import { agentApi } from "@/lib/api/agent"
import type { Message, ToolLog, Memory, FileChange, StreamEvent, ModeSelection } from "@/lib/types"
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
import { Input } from "@/components/ui/input"
import { AlertCircle, Zap, Square, Loader2, Wrench, X } from "lucide-react"
import { cn } from "@/lib/utils"
import { useAgentStore } from "@/lib/stores/model-store"
import { ApiKeyConfigModal } from "@/components/api-key-config-modal"
import { Badge } from "@/components/ui/badge"

interface ChatPanelProps {
  sessionId: string
  selectedModel?: string
  agentSlug?: string
  onAgentChange?: (slug: string | null) => void
}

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

export function ChatPanel({ sessionId, selectedModel, agentSlug }: ChatPanelProps) {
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
    updateToolLog,
    appendMemory,
    appendFileChange,
    clearCurrentSession,
    setMessages,
    setCollabEvents,
    setHookEvents,
    collabEvents,
    hookEvents,
    appendCollabEvent,
    appendHookEvent,
  } = useStreamStore()

  const [rightTab, setRightTab] = React.useState("tools")
  const [rightTabBottom, setRightTabBottom] = React.useState("collab")
  const [currentEvent, setCurrentEvent] = React.useState<StreamEvent | undefined>(undefined)
  const [lastFailedMessage, setLastFailedMessage] = React.useState<string | null>(null)
  const [retryLoading, setRetryLoading] = React.useState(false)
  const [interruptLoading, setInterruptLoading] = React.useState(false)
  const [rightPanelSplit, setRightPanelSplit] = React.useState(50)

  // ── 确认弹窗 ────────────────────────────────────────────────
  const [confirmDialog, setConfirmDialog] = React.useState<{
    open: boolean
    toolName: string
    instruction: string
    message: string
  } | null>(null)
  const [confirmLoading, setConfirmLoading] = React.useState(false)

  // ── 模式建议弹窗 ────────────────────────────────────────────
  const [modeDialog, setModeDialog] = React.useState<{
    open: boolean
    mode: ModeSelection | null
  }>({ open: false, mode: null })

  // ── 追加问题弹窗 ────────────────────────────────────────────
  const [appendDialog, setAppendDialog] = React.useState({ open: false, value: "" })
  const [appendLoading, setAppendLoading] = React.useState(false)

  // ── API Key 配置弹窗 ────────────────────────────────────────
  const [apiKeyModal, setApiKeyModal] = React.useState({ open: false, error: "" })
  const { apiKeys, setApiKeys } = useModelStore()

  // 需要余额不足等错误时弹出配置框
  const showApiKeyConfig = (errorMsg: string) => {
    setApiKeyModal({ open: true, error: errorMsg })
  }

  // ── 快照恢复弹窗 ────────────────────────────────────────────
  const [snapshotDialog, setSnapshotDialog] = React.useState<{ open: boolean; snapshotId: string | null }>({
    open: false,
    snapshotId: null,
  })

  // ── 工具选择器弹窗 ─────────────────────────────────────────
  const [toolSelectorOpen, setToolSelectorOpen] = React.useState(false)
  const [selectedTools, setSelectedTools] = React.useState<string[]>([])

  // 当前 Agent 同步
  const { setAgentSlug } = useAgentStore()
  React.useEffect(() => {
    setAgentSlug?.(agentSlug ?? null)
  }, [agentSlug])

  // 加载历史
  React.useEffect(() => {
    clearCurrentSession()
    agentApi.getMessages(sessionId).then(({ messages: msgs }) => setMessages(msgs)).catch(() => {})
    agentApi.getToolLogs(sessionId).then(({ logs }) => logs.forEach(appendToolLog)).catch(() => {})
    agentApi.getMemories(sessionId).then(({ memories: mems }) => mems.forEach(appendMemory)).catch(() => {})
    agentApi.getFileChanges(sessionId).then(({ changes }) => changes.forEach(appendFileChange)).catch(() => {})
    agentApi.getCollabEvents(sessionId).then(({ events }) => setCollabEvents(events as StreamEvent[])).catch(() => {})
    agentApi.getHookEvents(sessionId).then(({ events }) => setHookEvents(events as StreamEvent[])).catch(() => {})
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId])

  const lastThinkingText = React.useMemo(() => {
    const thinking = currentTurnEvents.filter((e) => e.type === "thinking")
    return thinking[thinking.length - 1]?.content || ""
  }, [currentTurnEvents])

  // ── 发送消息核心逻辑 ─────────────────────────────────────────
  const doSend = async (messageText: string) => {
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

    const rawEvents: StreamEvent[] = []

    try {
      let assistantText = ""

      // 当前模型的前端配置 API Key（优先于后端环境变量）
      const currentApiKey = selectedModel ? apiKeys[selectedModel] : undefined
      const currentBaseUrl = selectedModel ? MODEL_BASE_URLS[selectedModel] : undefined

      for await (const _event of agentApi.chat(
        { sessionId, message: messageText, model: selectedModel, agentSlug, apiKey: currentApiKey, baseUrl: currentBaseUrl, forcedTools: selectedTools.length > 0 ? selectedTools : undefined },
        (event) => {
          setCurrentEvent(event)
          appendEvent(event)
          rawEvents.push(event)

          const data = event.data as Record<string, unknown> | undefined

          if (event.type === "tool_call" && data) {
            const toolName = String(data.toolName ?? data.tool_name ?? "unknown")
            appendToolLog({
              id: `tool-${Date.now()}-${Math.random()}`,
              toolName,
              toolProvider: String(data.provider ?? "unknown"),
              inputParams: (data.params as Record<string, unknown>) || {},
              status: "running",
              createdAt: event.timestamp,
            })
          }

          if (event.type === "tool_result" && data) {
            const toolName = String(data.toolName ?? data.tool_name ?? "unknown")
            updateToolLog(toolName, {
              output: data.result as Record<string, unknown>,
              status: data.error ? "error" : "completed",
              error: data.error as string | undefined,
              durationMs: data.duration_ms as number | undefined,
            })
          }

          if (event.type === "memory_read" || event.type === "memory_write") {
            appendMemory({
              id: `mem-${Date.now()}-${Math.random()}`,
              memoryType: String(data?.memoryType ?? data?.memory_type ?? "general"),
              content: event.content,
              importance: Number(data?.importance ?? 3),
              tags: data?.tags as string[] | undefined,
              createdAt: event.timestamp,
            })
          }

          if (event.type === "file_change" && data) {
            appendFileChange({
              id: `fc-${Date.now()}-${Math.random()}`,
              filePath: String(data?.filePath ?? data?.file_path ?? ""),
              changeType: (data?.changeType ?? data?.change_type ?? "modify") as FileChange["changeType"],
              oldContent: data?.oldContent as string | undefined,
              newContent: data?.newContent as string | undefined,
              createdAt: event.timestamp,
            })
          }

          if (event.type === "agent_register" || event.type === "agent_status" || event.type === "agent_transfer" || event.type === "agent_result" || event.type === "collab_complete") {
            appendCollabEvent(event)
          }

          if (event.type === "hook_alert" || event.type === "hook_log" || event.type === "hook_performance") {
            appendHookEvent(event)
          }

          if (event.type === "needs_confirmation" && data) {
            setConfirmDialog({
              open: true,
              toolName: String(data?.toolName ?? ""),
              instruction: String(data?.instruction ?? ""),
              message: String(data?.message ?? "此操作存在风险，需要您确认是否继续。"),
            })
          }

          if (event.type === "mode_selection" && data) {
            setModeDialog({
              open: true,
              mode: data as unknown as ModeSelection,
            })
          }

          if (event.type === "complete" && event.content && event.content !== "Done") {
            assistantText = event.content
          } else if (event.type === "error") {
            assistantText = assistantText ? `${assistantText}\n${event.content}` : event.content
          } else if (event.type === "stopped") {
            assistantText = assistantText || "[已停止] Agent 已被用户打断"
          }
        }
      )) {
        void _event
      }

      const merged = mergeThinkingEvents(rawEvents)
      const thinkingEvents = merged.filter(
        (e) => e.type === "thinking" || e.type === "tool_call" || e.type === "tool_result"
      )

      if (assistantText.trim()) {
        updateMessage(assistantMsgId, { content: assistantText, streamEvents: thinkingEvents })
      } else {
        updateMessage(assistantMsgId, {
          content: "（暂无回复，请检查模型配置与后端日志）",
          streamEvents: thinkingEvents,
        })
      }
    } catch (err) {
      console.error("Stream error:", err)
      const msg = err instanceof Error ? err.message : "对话请求失败"
    
      const isBalanceError =
        msg.toLowerCase().includes("balance") ||
        msg.toLowerCase().includes("insufficient") ||
        msg.toLowerCase().includes("quota") ||
        msg.toLowerCase().includes("rate limit") ||
        msg.toLowerCase().includes("invalid_request_error") ||
        msg.includes("402") ||
        msg.toLowerCase().includes("api key") ||
        msg.toLowerCase().includes("authentication") ||
        msg.toLowerCase().includes("unauthorized")

      if (isBalanceError) {
        showApiKeyConfig(msg)
      }

      updateMessage(assistantMsgId, { content: `请求失败：${msg}` })
      setLastFailedMessage(messageText)
      toast.error(msg)
    } finally {
      endTurn()
      setCurrentEvent(undefined)
    }
  }

  const handleSend = async (messageText: string, _attachments?: unknown[]) => {
    if (isStreaming) return
    setLastFailedMessage(null)
    await doSend(messageText)
  }

  // ── 重新发送（点击用户消息气泡上的按钮） ────────────────────
  const handleResend = async (content: string) => {
    if (isStreaming) return
    setLastFailedMessage(null)
    // 去掉最后两条（user + assistant），然后重发
    useStreamStore.setState((state) => ({
      messages: state.messages.slice(0, -2),
    }))
    await doSend(content)
  }

  // ── 重试（底部失败条） ───────────────────────────────────────
  const handleRetry = async () => {
    if (!lastFailedMessage || isStreaming || retryLoading) return
    setRetryLoading(true)
    try {
      useStreamStore.setState((state) => ({
        messages: state.messages.slice(0, -2),
      }))
      await doSend(lastFailedMessage)
    } finally {
      setRetryLoading(false)
      setLastFailedMessage(null)
    }
  }

  // ── 打断 ───────────────────────────────────────────────────
  const handleInterrupt = async () => {
    if (!isStreaming) return
    setInterruptLoading(true)
    try {
      await fetch("/api/chat/interrupt", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sessionId }),
      })
    } catch (err) {
      console.error("Interrupt error:", err)
    } finally {
      setInterruptLoading(false)
    }
  }

  // ── 追加问题 ───────────────────────────────────────────────
  const handleAppendQuestion = async () => {
    if (!appendDialog.value.trim()) return
    setAppendLoading(true)
    const q = appendDialog.value
    setAppendDialog({ open: false, value: "" })
    await doSend(q)
    setAppendLoading(false)
  }

  // ── 快照恢复 ────────────────────────────────────────────────
  const handleRecoverFromSnapshot = async () => {
    setSnapshotDialog({ open: false, snapshotId: null })
    // TODO: 实际加载快照内容并续接对话
    toast.info("快照恢复功能开发中")
  }

  // ── 确认弹窗 ────────────────────────────────────────────────
  const sendConfirm = async (approved: boolean) => {
    if (!confirmDialog) return
    setConfirmLoading(true)
    try {
      await fetch("/api/confirm-command", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tool: confirmDialog.toolName,
          instruction: confirmDialog.instruction,
          approved,
        }),
      })
    } finally {
      setConfirmLoading(false)
      setConfirmDialog(null)
    }
  }

  // ── 模式选择弹窗 ────────────────────────────────────────────
  const sendModeConfirm = async (approved: boolean) => {
    setConfirmLoading(true)
    try {
      await fetch("/api/chat/confirm-mode", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          mode: modeDialog.mode?.mode ?? "single",
          approved,
        }),
      })
    } finally {
      setConfirmLoading(false)
      setModeDialog({ open: false, mode: null })
    }
  }

  const mode = modeDialog.mode

  return (
    <div className="flex h-screen w-full overflow-hidden">
      {/* ── 主对话区 ─────────────────────────────────────── */}
      <div className="flex flex-col flex-1 min-w-0 h-full overflow-hidden">
        {/* 顶部工具栏 */}
        {isStreaming && (
          <div className="flex items-center gap-2 border-b px-4 py-2 bg-destructive/5 shrink-0">
            <div className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
            <span className="text-xs text-muted-foreground flex-1 truncate">
              {currentEvent?.type === "tool_call"
                ? `正在调用工具：${(currentEvent.data as Record<string, unknown>)?.toolName ?? ""}`
                : "助手正在处理…"}
            </span>
            <Button
              variant="outline"
              size="sm"
              className="h-6 px-2 text-xs gap-1 rounded-md border-destructive/30 text-destructive hover:bg-destructive/10 hover:border-destructive/50"
              onClick={handleInterrupt}
              disabled={interruptLoading}
            >
              {interruptLoading ? <Loader2 className="h-3 w-3 animate-spin" /> : <Square className="h-3 w-3" />}
              打断
            </Button>
            <Button
              variant="ghost"
              size="sm"
              className="h-6 px-2 text-xs rounded-md text-muted-foreground hover:text-foreground"
              onClick={() => setAppendDialog({ open: true, value: "" })}
            >
              追加问题
            </Button>
          </div>
        )}

        {/* 消息列表 */}
        <div className="flex-1 min-h-0 overflow-hidden">
          <MessageList
            messages={messages}
            isStreaming={isStreaming}
            onResend={handleResend}
          />
        </div>

        {/* 打字指示器 - 仅显示动画和打断按钮 */}
        {isStreaming && <StreamIndicator thinkingText={lastThinkingText} onInterrupt={handleInterrupt} />}

        {/* 失败重试条 */}
        {lastFailedMessage && (
          <div className="shrink-0 border-t border-destructive/20 bg-destructive/5 px-4 py-2.5 flex items-center gap-3">
            <AlertCircle className="h-4 w-4 text-destructive shrink-0" />
            <span className="text-xs text-destructive flex-1 truncate max-w-xs">
              "{lastFailedMessage.length > 50 ? lastFailedMessage.slice(0, 50) + "…" : lastFailedMessage}"
            </span>
            <Button
              variant="outline"
              size="sm"
              className="h-6 px-2 text-xs rounded-md border-destructive/30 text-destructive hover:bg-destructive/10"
              onClick={handleRetry}
              disabled={retryLoading || isStreaming}
            >
              {retryLoading ? <Loader2 className="h-3 w-3 animate-spin" /> : "重试"}
            </Button>
            <Button
              variant="ghost"
              size="sm"
              className="h-6 px-2 text-xs text-muted-foreground"
              onClick={() => setLastFailedMessage(null)}
            >
              关闭
            </Button>
          </div>
        )}

        {/* 输入框 */}
        <div className="shrink-0 border-t bg-gradient-surface">
          {selectedTools.length > 0 && (
            <div className="flex items-center gap-2 px-3 py-1.5 border-b bg-muted/30">
              <Wrench className="h-3.5 w-3.5 text-muted-foreground" />
              <span className="text-xs text-muted-foreground">优先工具:</span>
              <div className="flex items-center gap-1 flex-wrap">
                {selectedTools.map((tool) => (
                  <Badge key={tool} variant="secondary" className="text-xs gap-1 h-5 pl-1.5">
                    {tool}
                    <button
                      onClick={() => setSelectedTools(selectedTools.filter((t) => t !== tool))}
                      className="ml-0.5 rounded-sm hover:bg-muted p-0.5"
                    >
                      <X className="h-2.5 w-2.5" />
                    </button>
                  </Badge>
                ))}
              </div>
              <button
                onClick={() => setToolSelectorOpen(true)}
                className="ml-auto text-xs text-muted-foreground hover:text-foreground"
              >
                + 添加
              </button>
            </div>
          )}
          <div className="p-3 flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setToolSelectorOpen(true)}
              className="gap-1.5 text-xs"
            >
              <Wrench className="h-3.5 w-3.5" />
              选择工具
            </Button>
            <div className="flex-1">
              <ChatInput onSend={handleSend} disabled={false} isStreaming={isStreaming} />
            </div>
          </div>
        </div>
      </div>

      {/* ── 右侧面板（上下两栏，各 3 个面板）────────────────── */}
      <div className="h-full border-l bg-card flex flex-col w-[548px] shrink-0">
        {/* 上栏：工具、记忆、文件 */}
        <div className="flex flex-col border-b" style={{ height: `${rightPanelSplit}%` }}>
          <Tabs value={rightTab} onValueChange={setRightTab} className="flex flex-col h-full">
            <TabsList className="w-full grid grid-cols-3 rounded-none border-b bg-muted/50 h-10">
              <TabsTrigger value="tools" className="text-[15px] py-1.5 rounded-sm">工具</TabsTrigger>
              <TabsTrigger value="memory" className="text-[15px] py-1.5 rounded-sm">记忆</TabsTrigger>
              <TabsTrigger value="files" className="text-[15px] py-1.5 rounded-sm">文件</TabsTrigger>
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
            </div>
          </Tabs>
        </div>

        {/* 可拖拽分隔条 */}
        <div
          className="h-2 bg-muted/30 hover:bg-primary/20 cursor-row-resize flex items-center justify-center group active:bg-primary/30 select-none"
          onMouseDown={(e) => {
            const startY = e.clientY
            const startSplit = rightPanelSplit
            const containerHeight = (e.currentTarget.parentElement as HTMLElement).offsetHeight

            const onMouseMove = (moveEvent: MouseEvent) => {
              const deltaY = moveEvent.clientY - startY
              const deltaPercent = (deltaY / containerHeight) * 100
              const newSplit = Math.min(80, Math.max(20, startSplit + deltaPercent))
              setRightPanelSplit(newSplit)
            }

            const onMouseUp = () => {
              document.removeEventListener("mousemove", onMouseMove)
              document.removeEventListener("mouseup", onMouseUp)
            }

            document.addEventListener("mousemove", onMouseMove)
            document.addEventListener("mouseup", onMouseUp)
          }}
        >
          <div className="h-0.5 w-12 rounded-full bg-muted-foreground/30 group-hover:bg-primary transition-colors" />
        </div>

        {/* 下栏：协作、Hook、人格 */}
        <div className="flex flex-col flex-1 min-h-0" style={{ height: `${100 - rightPanelSplit}%` }}>
          <Tabs value={rightTabBottom} onValueChange={setRightTabBottom} className="flex flex-col h-full">
            <TabsList className="w-full grid grid-cols-3 rounded-none border-b bg-muted/50 h-10">
              <TabsTrigger value="collab" className="text-[15px] py-1.5 rounded-sm">协作</TabsTrigger>
              <TabsTrigger value="hooks" className="text-[15px] py-1.5 rounded-sm">Hook</TabsTrigger>
              <TabsTrigger value="persona" className="text-[15px] py-1.5 rounded-sm">人格</TabsTrigger>
            </TabsList>
            <div className="flex-1 overflow-hidden">
              <TabsContent value="collab" className="h-full m-0">
                <CollabPanel events={[...collabEvents, ...currentTurnEvents]} currentEvent={currentEvent} />
              </TabsContent>
              <TabsContent value="hooks" className="h-full m-0">
                <HookPanel events={[...hookEvents, ...currentTurnEvents]} currentEvent={currentEvent} />
              </TabsContent>
              <TabsContent value="persona" className="h-full m-0">
                <PersonaPanel agentSlug={agentSlug} />
              </TabsContent>
            </div>
          </Tabs>
        </div>
      </div>

      {/* ── 确认弹窗 ─────────────────────────────────────── */}
      {confirmDialog && (
        <Dialog
          open={confirmDialog.open}
          onOpenChange={(open) => {
            if (!open) sendConfirm(false)
          }}
        >
          <DialogContent className="max-w-md">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2 text-destructive">
                <AlertCircle className="h-5 w-5" />
                危险操作确认
              </DialogTitle>
              <DialogDescription>{confirmDialog.message}</DialogDescription>
            </DialogHeader>
            <div className="rounded-lg bg-muted p-3 font-mono text-xs">
              <div className="text-muted-foreground mb-1">工具：{confirmDialog.toolName}</div>
              <div className="break-all leading-relaxed">{confirmDialog.instruction}</div>
            </div>
            <DialogFooter className="gap-2">
              <Button variant="outline" onClick={() => sendConfirm(false)} disabled={confirmLoading}>
                取消
              </Button>
              <Button variant="destructive" onClick={() => sendConfirm(true)} disabled={confirmLoading}>
                {confirmLoading ? "执行中…" : "确认执行"}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      )}

      {/* ── 模式建议弹窗 ─────────────────────────────────── */}
      <Dialog
        open={modeDialog.open}
        onOpenChange={(open) => {
          if (!open) setModeDialog({ open: false, mode: null })
        }}
      >
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Zap className="h-5 w-5 text-amber-500" />
              模式建议
            </DialogTitle>
            <DialogDescription>
              {mode?.reason ?? "系统检测到适合多 Agent 协作的任务场景。"}
            </DialogDescription>
          </DialogHeader>

          {mode && (
            <div className="space-y-4">
              {/* 模式卡片 */}
              <div className="flex gap-3">
                {(["single", "sub_agent", "background", "team"] as const).map((m) => {
                  const active = mode.mode === m
                  return (
                    <button
                      key={m}
                      onClick={() =>
                        setModeDialog((d) => ({
                          ...d,
                          mode: d.mode ? { ...d.mode, mode: m } : null,
                        }))
                      }
                      className={cn(
                        "flex-1 rounded-xl border-2 p-3 text-center transition-all",
                        active
                          ? "border-primary bg-primary/5 text-primary"
                          : "border-border bg-background text-muted-foreground hover:border-primary/30"
                      )}
                    >
                      <div className="text-sm font-semibold">
                        {m === "single" ? "单 Agent" : m === "sub_agent" ? "子 Agent" : m === "background" ? "后台任务" : "团队协作"}
                      </div>
                    </button>
                  )
                })}
              </div>

              {/* 详情 */}
              {mode.mode !== "single" && (
                <div className="rounded-xl border bg-muted/50 p-4 space-y-2">
                  {mode.suggested_sub_agents && mode.suggested_sub_agents.length > 0 && (
                    <div>
                      <div className="text-xs font-medium text-muted-foreground mb-1">推荐子 Agent</div>
                      <div className="flex flex-wrap gap-1.5">
                        {mode.suggested_sub_agents.map((a) => (
                          <span key={a} className="inline-flex items-center rounded-full bg-primary/10 px-2 py-0.5 text-xs text-primary font-medium">
                            {a}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  {mode.team_members && mode.team_members.length > 0 && (
                    <div>
                      <div className="text-xs font-medium text-muted-foreground mb-1">团队成员</div>
                      <div className="space-y-1">
                        {mode.team_members.map((t, i) => (
                          <div key={i} className="flex items-center gap-2 text-xs">
                            <span className="font-medium">{t.name}</span>
                            <span className="text-muted-foreground">— {t.role}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                  {mode.estimated_time_saved && (
                    <div className="text-xs text-muted-foreground">
                      预计节省时间：<span className="font-medium text-foreground">{mode.estimated_time_saved}</span>
                    </div>
                  )}
                  <div className="text-xs text-muted-foreground">
                    置信度：<span className="font-medium text-foreground">{Math.round((mode.confidence ?? 0) * 100)}%</span>
                  </div>
                </div>
              )}
            </div>
          )}

          <DialogFooter className="gap-2">
            <Button variant="outline" onClick={() => sendModeConfirm(false)} disabled={confirmLoading}>
              保持单 Agent
            </Button>
            <Button onClick={() => sendModeConfirm(true)} disabled={confirmLoading}>
              <Zap className="h-4 w-4" />
              确认模式
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* ── 追加问题弹窗 ─────────────────────────────────── */}
      <Dialog
        open={appendDialog.open}
        onOpenChange={(open) => setAppendDialog((d) => ({ ...d, open }))}
      >
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>追加问题</DialogTitle>
            <DialogDescription>在当前回复完成之前，追加一个新的问题。</DialogDescription>
          </DialogHeader>
          <textarea
            className="min-h-[100px] w-full rounded-lg border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 resize-none"
            placeholder="输入您想追加的问题…"
            value={appendDialog.value}
            onChange={(e) => setAppendDialog((d) => ({ ...d, value: e.target.value }))}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault()
                handleAppendQuestion()
              }
            }}
          />
          <DialogFooter>
            <Button variant="outline" onClick={() => setAppendDialog({ open: false, value: "" })}>
              取消
            </Button>
            <Button onClick={handleAppendQuestion} disabled={!appendDialog.value.trim() || appendLoading}>
              {appendLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : "发送"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* ── 快照恢复弹窗 ─────────────────────────────────── */}
      <Dialog
        open={snapshotDialog.open}
        onOpenChange={(open) => setSnapshotDialog((d) => ({ ...d, open }))}
      >
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle>恢复会话快照</DialogTitle>
            <DialogDescription>
              检测到上次未完成的对话，是否从快照处继续？
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="gap-2">
            <Button variant="outline" onClick={() => setSnapshotDialog({ open: false, snapshotId: null })}>
              放弃
            </Button>
            <Button onClick={handleRecoverFromSnapshot}>恢复</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* ── API Key 配置弹窗（余额不足时弹出）────────────── */}
      <ApiKeyConfigModal
        open={apiKeyModal.open}
        onOpenChange={(open) => setApiKeyModal((d) => ({ ...d, open }))}
        errorMessage={apiKeyModal.error}
        onSave={(keys) => {
          setApiKeys(keys)
          if (lastFailedMessage) {
            handleRetry()
          }
        }}
      />

      {/* ── 工具选择器弹窗 ─────────────────────────────────── */}
      <ToolSelectorPanel
        open={toolSelectorOpen}
        onOpenChange={setToolSelectorOpen}
        onToolSelected={setSelectedTools}
        selectedTools={selectedTools}
      />
    </div>
  )
}
