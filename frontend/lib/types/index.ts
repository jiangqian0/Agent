/**
 * AI Agent 系统 TypeScript 类型定义
 *
 * 本文件与后端协议对齐，参考文档：
 *   - backend/app/core/protocols.py（Python 协议定义）
 *   - docs/agent-architecture-standard.md（第 3 节：消息协议标准）
 *
 * 协议对齐状态：
 *   - [x] StreamEvent / StreamEventType - 已对齐
 *   - [x] SubAgentInfo / AgentTransfer / AgentResult - 已对齐
 *   - [x] CollabComplete - 已对齐
 *   - [x] AgentStatus - 已对齐（见下方 AgentStatus 类型）
 *   - [x] ToolSpec / ToolProvider - 已对齐（见下方 ToolSpec / ToolProviderType）
 *   - [x] ConfirmRequest / ConfirmResponse - 已对齐（见下方 ConfirmRequest / ConfirmResponse）
 *   - [x] ModeSelection - 已对齐（见下方 ModeSelection）
 *   - [x] AgentState - 已对齐（见下方 AgentState）
 *   - [x] AgentMessage - 已对齐（见下方 AgentMessage）
 *
 * 重要约束：
 *   1. 所有 SSE 事件遵循 AgentMessage 统一格式
 *   2. 前端与后端共享相同的事件 type 和 data 结构
 *   3. 变更类型时需同步更新 backend/app/core/protocols.py
 */

export type StreamEventType =
  | "thinking"
  | "tool_call"
  | "tool_result"
  | "memory_read"
  | "memory_write"
  | "file_change"
  | "sub_agent_start"
  | "sub_agent_end"
  | "agent_register"     // Sub-Agent 注册加入协作
  | "agent_status"       // Sub-Agent 状态变化
  | "agent_transfer"     // 数据在 Sub-Agent 之间传输
  | "agent_result"       // Sub-Agent 执行完成
  | "collab_complete"    // 多 Agent 协作全部完成
  | "hook_alert"         // Hook 检测到告警（危险命令、PII、监管合规等）
  | "hook_log"           // Hook 操作日志（文件写入、命令执行等）
  | "error"
  | "complete"
  | "metadata"
  | "needs_confirmation"
  | "mode_selection"
  | "planning"         // 任务规划中
  | "plan_ready"       // 任务计划已生成
  | "stopped"          // Agent 被用户打断
  | "hook_performance"

export interface StreamEvent {
  type: StreamEventType
  content: string
  data?: Record<string, unknown>
  timestamp: string
}

// ── 多 Agent 协作相关类型 ───────────────────────────────────────────────

export interface SubAgentInfo {
  agentId: string
  name: string
  role: "architect" | "developer" | "reviewer" | "explorer" | "documenter" | "general"
  status: "registered" | "running" | "waiting" | "complete" | "error" | "interrupted"
  currentTask?: string
  thinking?: string
  output?: string
  toolName?: string
  progress?: number
  startedAt?: string
  completedAt?: string
}

export interface AgentTransfer {
  id: string
  fromAgentId: string
  toAgentId: string
  nextAgentRole?: string
  dataType: "spec" | "code" | "review" | "summary" | "context"
  preview: string
  fullContent?: string
  timestamp: string
}

export interface AgentResult {
  agentId: string
  role: string
  summary: string
  fullContent: string
  durationMs: number
  status: "complete" | "error" | "timeout"
}

export interface CollabComplete {
  aggregatedResult: string
  summary: string
  totalDurationMs: number
  agents: AgentResult[]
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
  usageCount?: number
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
  /** 前端手动配置的 API Key（优先级高于后端环境变量） */
  apiKey?: string
  /** 前端手动配置的 Base URL（配合 apiKey 使用） */
  baseUrl?: string
  /** 强制的工具列表（来自用户手动选择） */
  forcedTools?: string[]
  /** 关联的知识库 ID 列表（用于 RAG） */
  knowledgeBaseIds?: string[]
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

// ═══════════════════════════════════════════════════════════════════════════════
// [标准协议] 补充对齐类型
// 与 backend/app/core/protocols.py 保持一致
// ═══════════════════════════════════════════════════════════════════════════════

/**
 * Agent 生命周期状态（与后端 AgentStatus 枚举对齐）
 *
 * 状态流转：IDLE → THINKING → TOOL_CALLING → WAITING_CONFIRM → THINKING → COMPLETE
 */
export type AgentStatus =
  | "idle"
  | "thinking"
  | "tool_calling"
  | "waiting_confirm"
  | "waiting_mode_confirm"
  | "running"
  | "complete"
  | "error"
  | "interrupted"

/**
 * 工具提供者类型（与后端 ToolProvider 枚举对齐）
 */
export type ToolProviderType = "skill" | "mcp" | "native"

/**
 * 工具危险等级
 */
export type DangerLevel = "safe" | "caution" | "dangerous"

/**
 * 工具规范（与后端 ToolSpec 数据类对齐）
 */
export interface ToolSpec {
  name: string
  description: string
  provider: ToolProviderType
  danger_level: DangerLevel
  schema?: Record<string, unknown>
  mcp_server?: string
  mcp_tool_name?: string
}

/**
 * 确认请求（与后端 ConfirmRequest 数据类对齐）
 *
 * 用于危险命令确认、模式选择确认等场景。
 */
export interface ConfirmRequest {
  request_id: string
  confirm_type: "tool" | "mode"
  content: string
  data: Record<string, unknown>
  created_at: string
  timeout_seconds: number
}

/**
 * 确认响应（与后端 ConfirmResponse 数据类对齐）
 */
export interface ConfirmResponse {
  request_id: string
  approved: boolean
  result?: Record<string, unknown>
  skipped: boolean
  error?: string
}

/**
 * 模式选择结果（与后端 ModeSelection 数据类对齐）
 */
export interface ModeSelection {
  mode: "single" | "sub_agent" | "background" | "team"
  confidence: number
  reason: string
  suggested_sub_agents?: string[]
  team_members?: Array<{
    name: string
    role: string
    description: string
    agent_type: string
  }>
  estimated_time_saved?: string
}

/**
 * Agent 状态快照（与后端 AgentState 数据类对齐）
 */
export interface AgentState {
  agent_id: string
  role: string
  status: AgentStatus
  current_task: string
  output: string
  started_at?: string
  completed_at?: string
  error?: string
}

/**
 * 统一 AgentMessage 格式（与后端 AgentMessage 数据类对齐）
 *
 * 所有 Agent 间、Agent 与前端的消息均遵循此格式。
 */
export interface AgentMessage {
  id: string
  type: string
  sender: string
  timestamp: string
  content: string
  data: Record<string, unknown>
  metadata: Record<string, unknown>
  reply_to: string | null
}

// ─────────────────────────────────────────────────────────────────────────────
// 知识库相关类型（RAG）
// ─────────────────────────────────────────────────────────────────────────────

/**
 * 知识库
 */
export interface KnowledgeBase {
  id: string
  name: string
  description?: string
  chunkStrategy: "naive" | "semantic" | "recursive" | "markdown" | "pdf_heading"
  chunkSize: number
  chunkOverlap: number
  documentCount: number
  chunkCount: number
  embeddingUsed?: string  // embedding 模型名称
  createdAt: number  // 毫秒时间戳
  updatedAt: number
}

export interface KnowledgeBaseCreate {
  name: string
  description?: string
  chunkStrategy?: string
  chunkSize?: number
  chunkOverlap?: number
}

export interface KnowledgeBaseUpdate {
  name?: string
  description?: string
  chunkStrategy?: string
  chunkSize?: number
  chunkOverlap?: number
}

export interface KnowledgeBaseListResponse {
  items: KnowledgeBase[]
  total: number
}

/**
 * 知识库文档
 */
export interface KBDocument {
  id: string
  kbId: string
  name: string
  fileSize: number
  fileType: string
  status: "pending" | "processing" | "completed" | "failed"
  chunkCount: number
  errorMessage?: string
  createdAt: number
}

export interface KBDocumentResponse {
  id: string
  kbId: string
  name: string
  fileSize: number
  fileType: string
  status: "pending" | "processing" | "completed" | "failed"
  chunkCount: number
  errorMessage?: string
  createdAt: number
}

export interface KBUploadResponse {
  document: KBDocumentResponse
  message: string
}

/**
 * RAG 检索结果
 */
export interface RAGResult {
  chunkId: string
  content: string
  documentId: string
  documentName: string
  score: number
  position: number
}

export interface RAGQueryRequest {
  query: string
  kbIds: string[]
  topK?: number
  scoreThreshold?: number
}

export interface RAGQueryResponse {
  results: RAGResult[]
  query: string
  totalChunksSearched: number
}

/**
 * 构建系统提示词函数（后端 Python 函数，前端保留类型供参考）
 */
export function buildRagSystemPrompt(context: string): string {
  return `你是一个智能助手。以下是相关的参考资料：

${context}

请基于上述资料回答用户问题。如果资料中不包含答案，请明确告知，不要编造。`
}
