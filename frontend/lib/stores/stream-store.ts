import { create } from "zustand"
import type { Message, StreamEvent, ToolLog, Memory, FileChange, SubAgentInfo, AgentTransfer, AgentResult } from "@/lib/types"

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
  // --- 多 Agent 协作状态（不清空）---
  collabAgents: SubAgentInfo[]
  collabTransfers: AgentTransfer[]
  collabResults: AgentResult[]
  collabEvents: StreamEvent[]
  hookEvents: StreamEvent[]

  // --- Actions ---
  startTurn: () => string
  endTurn: () => void
  setStreaming: (value: boolean) => void

  /** Feed a raw SSE event; thinking chunks are buffered and merged. */
  appendEvent: (event: StreamEvent) => void

  addMessage: (msg: Message) => void
  updateMessage: (id: string, updates: Partial<Message>) => void
  appendToolLog: (log: ToolLog) => void
  updateToolLog: (toolName: string, updates: Partial<ToolLog>) => void
  appendMemory: (mem: Memory) => void
  setMemories: (mems: Memory[]) => void
  appendFileChange: (fc: FileChange) => void
  appendCollabAgent: (agent: SubAgentInfo) => void
  updateCollabAgent: (agentId: string, updates: Partial<SubAgentInfo>) => void
  appendCollabTransfer: (transfer: AgentTransfer) => void
  appendCollabResult: (result: AgentResult) => void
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
  collabAgents: [],
  collabTransfers: [],
  collabResults: [],
  collabEvents: [],
  hookEvents: [],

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

  updateToolLog: (toolName, updates) =>
    set((state) => {
      const idx = state.toolLogs.findLastIndex(
        (l) => l.toolName === toolName && l.status === "running"
      )
      if (idx < 0) return state
      const updated = [...state.toolLogs]
      updated[idx] = { ...updated[idx], ...updates }
      return { toolLogs: updated }
    }),

  // 记忆持久累积
  appendMemory: (mem) =>
    set((state) => ({ memories: [...state.memories, mem] })),

  // 替换记忆列表（刷新用）
  setMemories: (mems) =>
    set({ memories: mems }),

  // 文件变更持久累积
  appendFileChange: (fc) =>
    set((state) => ({ fileChanges: [...state.fileChanges, fc] })),

  // 协作 Agent 追加/更新（持久累积）
  appendCollabAgent: (agent) =>
    set((state) => {
      const existing = state.collabAgents.findIndex((a) => a.agentId === agent.agentId)
      if (existing >= 0) {
        const updated = [...state.collabAgents]
        updated[existing] = { ...updated[existing], ...agent }
        return { collabAgents: updated }
      }
      return { collabAgents: [...state.collabAgents, agent] }
    }),

  updateCollabAgent: (agentId, updates) =>
    set((state) => ({
      collabAgents: state.collabAgents.map((a) =>
        a.agentId === agentId ? { ...a, ...updates } : a
      ),
    })),

  appendCollabTransfer: (transfer) =>
    set((state) => ({ collabTransfers: [...state.collabTransfers, transfer] })),

  appendCollabResult: (result: AgentResult) =>
    set((state) => {
      const existing = state.collabResults.findIndex((r) => r.agentId === result.agentId)
      if (existing >= 0) {
        const updated = [...state.collabResults]
        updated[existing] = result
        return { collabResults: updated }
      }
      return { collabResults: [...state.collabResults, result] }
    }),
  appendCollabEvent: (event: StreamEvent) =>
    set((state) => ({ collabEvents: [...state.collabEvents, event] })),
  appendHookEvent: (event: StreamEvent) =>
    set((state) => ({ hookEvents: [...state.hookEvents, event] })),
  setCollabEvents: (events: StreamEvent[]) => set({ collabEvents: events }),
  setHookEvents: (events: StreamEvent[]) => set({ hookEvents: events }),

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
      collabAgents: [],
      collabTransfers: [],
      collabResults: [],
      collabEvents: [],
      hookEvents: [],
    }),

  setMessages: (msgs) => set({ messages: msgs }),
}))
