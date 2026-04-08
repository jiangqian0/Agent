export type StreamEventType =
  | "thinking"
  | "tool_call"
  | "tool_result"
  | "memory_read"
  | "memory_write"
  | "file_change"
  | "sub_agent_start"
  | "sub_agent_end"
  | "error"
  | "complete"
  | "metadata"
  | "needs_confirmation"

export interface StreamEvent {
  type: StreamEventType
  content: string
  data?: Record<string, unknown>
  timestamp: string
}

export interface Message {
  id: string
  role: "user" | "assistant" | "tool" | "system"
  content: string
  streamEvents?: StreamEvent[]
  tokenCount?: number
  model?: string
  createdAt: string
}

export interface Session {
  id: string
  title: string
  model?: string
  status: string
  messageCount?: number
  createdAt: string
  updatedAt: string
}

export interface ToolLog {
  id: string
  toolName: string
  toolProvider: string
  inputParams: Record<string, unknown>
  output?: Record<string, unknown>
  error?: string
  durationMs?: number
  status: string
  createdAt: string
}

export interface Memory {
  id: string
  memoryType: string
  content: string
  importance: number
  tags?: string[]
  createdAt: string
}

export interface FileChange {
  id: string
  filePath: string
  changeType: "create" | "modify" | "delete"
  oldContent?: string
  newContent?: string
  diff?: { added: number; removed: number; lines: string[] }
  createdAt: string
}

export interface User {
  id: string
  username: string
  email: string
  fullName?: string
  role: string
  isActive: boolean
  isVerified: boolean
  selectedModel?: string
  createdAt: string
}

export interface SystemStats {
  totalUsers: number
  totalSessions: number
  totalMessages: number
  totalTokens: number
  totalCostUsd: number
  activeSessionsToday: number
}

export interface ChatRequest {
  sessionId?: string
  message: string
  model?: string
  agentSlug?: string
}

export interface ToolWhitelistItem {
  name: string
  description: string
  version?: string
  mcp_servers?: string[]
  danger_level?: string
  source: "skill" | "mcp"
}

export interface ToolWhitelist {
  role: string
  skills: ToolWhitelistItem[]
  mcp_tools: ToolWhitelistItem[]
  total: number
}

export interface AuditLog {
  id: string
  userId: string
  username: string
  action: string
  resource: string
  details?: string
  ipAddress?: string
  createdAt: string
}
