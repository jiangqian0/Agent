import { create } from "zustand"
import type { Message, StreamEvent, ToolLog, Memory, FileChange } from "@/lib/types"

/** Buffer for the currently-being-streamed thinking text */
interface ThinkingBuffer {
  content: string
  timestamp: string
}

interface StreamState {
  // --- 流式状态（每次发送时重置）---
  isStreaming: boolean
  currentTurnId: string | null
  currentTurnEvents: StreamEvent[]   // 最终的、已拼接的事件（供右上栏实时展示）
  thinkingBuffer: ThinkingBuffer | null  // 正在流式输入的 thinking 片段

  // --- 会话级累积数据（不清空）---
  messages: Message[]
  toolLogs: ToolLog[]
  memories: Memory[]
  fileChanges: FileChange[]

  // --- Actions ---
  startTurn: () => string
  endTurn: () => void
  setStreaming: (value: boolean) => void

  /** Feed a raw SSE event; thinking chunks are buffered and merged. */
  appendEvent: (event: StreamEvent) => void

  addMessage: (msg: Message) => void
  updateMessage: (id: string, updates: Partial<Message>) => void
  appendToolLog: (log: ToolLog) => void
  appendMemory: (mem: Memory) => void
  appendFileChange: (fc: FileChange) => void
  clearCurrentSession: () => void
  setMessages: (msgs: Message[]) => void
}

let _turnCounter = 0
function newTurnId() {
  return `turn-${Date.now()}-${++_turnCounter}`
}

export const useStreamStore = create<StreamState>((set, get) => ({
  isStreaming: false,
  currentTurnId: null,
  currentTurnEvents: [],
  thinkingBuffer: null,
  messages: [],
  toolLogs: [],
  memories: [],
  fileChanges: [],

  startTurn: () => {
    const turnId = newTurnId()
    set({ isStreaming: true, currentTurnId: turnId, currentTurnEvents: [], thinkingBuffer: null })
    return turnId
  },

  endTurn: () => {
    const { thinkingBuffer, currentTurnEvents } = get()
    const events = [...currentTurnEvents]
    // Flush any remaining thinking buffer as a single final event
    if (thinkingBuffer && thinkingBuffer.content.trim()) {
      events.push({
        type: "thinking",
        content: thinkingBuffer.content,
        timestamp: thinkingBuffer.timestamp,
      })
    }
    set({ isStreaming: false, currentTurnId: null, currentTurnEvents: events, thinkingBuffer: null })
  },

  setStreaming: (value) => set({ isStreaming: value }),

  appendEvent: (event) => {
    const { currentTurnEvents, thinkingBuffer } = get()

    if (event.type === "thinking") {
      // Merge streaming thinking chunks into one entry
      const ts = event.timestamp || thinkingBuffer?.timestamp || new Date().toISOString()
      const prev = thinkingBuffer?.content || ""
      set({
        thinkingBuffer: { content: prev + event.content, timestamp: ts },
        currentTurnEvents: [
          ...currentTurnEvents,
          { ...event, content: prev + event.content, timestamp: ts },
        ],
      })
    } else {
      set({ currentTurnEvents: [...currentTurnEvents, event] })
    }
  },

  addMessage: (msg) =>
    set((state) => ({ messages: [...state.messages, msg] })),

  updateMessage: (id, updates) =>
    set((state) => ({
      messages: state.messages.map((m) => (m.id === id ? { ...m, ...updates } : m)),
    })),

  // 工具日志持久累积
  appendToolLog: (log) =>
    set((state) => ({ toolLogs: [...state.toolLogs, log] })),

  // 记忆持久累积
  appendMemory: (mem) =>
    set((state) => ({ memories: [...state.memories, mem] })),

  // 文件变更持久累积
  appendFileChange: (fc) =>
    set((state) => ({ fileChanges: [...state.fileChanges, fc] })),

  // 切换会话时全量清空
  clearCurrentSession: () =>
    set({
      isStreaming: false,
      currentTurnId: null,
      currentTurnEvents: [],
      thinkingBuffer: null,
      messages: [],
      toolLogs: [],
      memories: [],
      fileChanges: [],
    }),

  setMessages: (msgs) => set({ messages: msgs }),
}))
