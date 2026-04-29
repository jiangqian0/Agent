import { apiFetch, streamSSE } from "./client"
import type {
  Session,
  ToolLog,
  Memory,
  FileChange,
  Message,
  ChatRequest,
  StreamEvent,
  ToolWhitelist,
} from "@/lib/types"

/** Raw session row from FastAPI (snake_case). */
type SessionApiRow = {
  id: string
  title?: string | null
  preview?: string | null
  model?: string | null
  status?: string
  start_time?: number | null
  created_at?: string | null
  updated_at?: number | string | null
  message_count?: number
  task_count?: number
  messages?: Message[]
}

function normalizeSession(row: SessionApiRow): Session {
  const ts = row.start_time ?? row.created_at
  const dateStr = typeof ts === "number"
    ? new Date(ts).toISOString()
    : ts ?? ""
  return {
    id: String(row.id),
    title: row.title ?? row.preview ?? "新对话",
    model: row.model ?? undefined,
    status: row.status ?? "active",
    messageCount: row.message_count,
    createdAt: dateStr,
    updatedAt: dateStr,
  }
}

export const agentApi = {
  listSessions: async () => {
    const raw = await apiFetch<SessionApiRow[] | { sessions: SessionApiRow[]; total: number }>(
      "/sessions"
    )
    if (Array.isArray(raw)) {
      const sessions = raw.map(normalizeSession)
      return { sessions, total: sessions.length }
    }
    const sessions = (raw.sessions ?? []).map(normalizeSession)
    return { sessions, total: raw.total ?? sessions.length }
  },
  createSession: async (title?: string) => {
    const row = await apiFetch<{ id: string }>("/sessions", {
      method: "POST",
      body: JSON.stringify(title != null ? { title } : {}),
      headers: { "Content-Type": "application/json" },
    })
    return normalizeSession({ id: row.id, title: title ?? null })
  },
  getSession: async (sessionId: string) => {
    const row = await apiFetch<SessionApiRow & { messages?: Message[] }>(`/sessions/${sessionId}`)
    const { messages, ...rest } = row
    return { ...normalizeSession(rest), messages: messages ?? [] }
  },
  deleteSession: (sessionId: string) =>
    apiFetch<void>(`/sessions/${sessionId}`, {
      method: "DELETE",
    }),

  chat: async function* (
    request: ChatRequest,
    onEvent: (event: StreamEvent) => void,
    onError?: (err: Error) => void
  ): AsyncGenerator<StreamEvent> {
    const body = {
      session_id: request.sessionId ?? undefined,
      message: request.message,
      model: request.model ?? undefined,
      agent_slug: request.agentSlug ?? undefined,
      api_key: request.apiKey ?? undefined,
      base_url: request.baseUrl ?? undefined,
      forced_tools: request.forcedTools ?? undefined,
      knowledge_base_ids: request.knowledgeBaseIds ?? undefined,
    }
    yield* streamSSE("/chat/stream", body, onEvent, onError)
  },

  getMessages: (sessionId: string, skip = 0, limit = 50) =>
    apiFetch<{ messages: Message[]; total: number }>(
      `/sessions/${sessionId}/messages?skip=${skip}&limit=${limit}`
    ),
  getToolLogs: (sessionId: string, skip = 0, limit = 50) =>
    apiFetch<{ logs: ToolLog[]; total: number }>(
      `/sessions/${sessionId}/tool-logs?skip=${skip}&limit=${limit}`
    ),
  getMemories: (sessionId: string, memoryType?: string) =>
    apiFetch<{ memories: Memory[] }>(
      `/sessions/${sessionId}/memories${memoryType ? `?memory_type=${memoryType}` : ""}`
    ),
  getFileChanges: (sessionId: string) =>
    apiFetch<{ changes: FileChange[] }>(`/sessions/${sessionId}/file-changes`),

  getCollabEvents: (sessionId: string) =>
    apiFetch<{ events: unknown[]; total: number }>(`/sessions/${sessionId}/collab-events`),

  getHookEvents: (sessionId: string) =>
    apiFetch<{ events: unknown[]; total: number }>(`/sessions/${sessionId}/hook-events`),

  getPersona: (params?: string) =>
    apiFetch<{
      soul: { name: string; content: string }
      userProfile: { name: string; content: string }
      userExperience: { name: string; content: string }
    }>(`/persona${params ?? ""}`),

  getToolWhitelist: (role: string) =>
    apiFetch<ToolWhitelist>(`/skills/whitelist?role=${encodeURIComponent(role)}`),

  confirmCommand: (params: {
    tool: string
    instruction: string
    approved: boolean
  }) =>
    apiFetch<{ result: string }>("/confirm-command", {
      method: "POST",
      body: JSON.stringify(params),
    }),

  modeConfirm: (mode: string, approved: boolean) =>
    apiFetch<{ status: string; mode: string }>(`/mode-confirm?mode=${mode}&approved=${approved}`, {
      method: "POST",
    }),

  /** 打断当前正在进行的 Agent 流 */
  interruptStream: () =>
    apiFetch<{ status: string }>("/chat/interrupt", { method: "POST" }),

  /** 追加问题（拼接内容继续对话） */
  appendQuestion: (sessionId: string, message: string, originalMessage: string) =>
    apiFetch<{ status: string }>("/chat/append", {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId, message, original_message: originalMessage }),
      headers: { "Content-Type": "application/json" },
    }),

  extractAndForget: () =>
    apiFetch<void>("/memory/extract/forget", { method: "POST" }),

  /** 手动触发会话记忆提取并返回新增记忆（刷新按钮用） */
  extractSessionMemories: (sessionId: string) =>
    apiFetch<{ success: boolean; extracted_count: number; memories: Memory[] }>(
      `/memory/extract/session?session_id=${sessionId}`,
      { method: "POST" }
    ),

  getMemorySettings: (sessionId?: string) =>
    apiFetch<{
      extractInterval: number
      tokenThreshold: number
      compressionMode: string
      compressionPrompt: string
    }>(`/memory/settings${sessionId ? `?session_id=${sessionId}` : ""}`),

  saveMemorySettings: (settings: {
    extractInterval: number
    tokenThreshold: number
      compressionMode: string
      compressionPrompt: string
    }, sessionId?: string) =>
    apiFetch<void>(`/memory/settings${sessionId ? `?session_id=${sessionId}` : ""}`, {
      method: "POST",
      body: JSON.stringify(settings),
      headers: { "Content-Type": "application/json" },
    }),

  getSessionList: () =>
    apiFetch<Array<{
      id: string
      title: string
      memoryCount: number
      lastActiveAt: number
    }>>("/memory/sessions"),

  getSessionMemories: (sessionId: string) =>
    apiFetch<Array<{
      id: string
      content: string
      memoryType: string
      importance: number
      createdAt: number
    }>>(`/memory/sessions/${sessionId}/memories`),

  importMemories: (targetSessionId: string | undefined, memoryIds: string[]) =>
    apiFetch<void>("/memory/import", {
      method: "POST",
      body: JSON.stringify({ target_session_id: targetSessionId, memory_ids: memoryIds }),
      headers: { "Content-Type": "application/json" },
    }),
}
