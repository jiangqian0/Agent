/**
 * Agent Config types - 低代码 Agent Builder
 */
export interface AgentConfig {
  id: string
  name: string
  slug: string
  description?: string
  soul?: string
  user_context?: string
  user_experience?: string
  bound_skills: string[]
  bound_mcp_tools: string[]
  enable_global_fallback: boolean
  config_path?: string
  memory_path?: string
  model?: string
  temperature?: number
  max_iterations?: number
  layer: string
  visibility: string
  created_by?: string
  created_at: string
  updated_at: string
}

export interface AgentTemplate {
  id: string
  name: string
  description: string
  soul_template?: string
}

export interface CreateAgentConfigPayload {
  name: string
  slug: string
  description?: string
  soul?: string
  user_context?: string
  user_experience?: string
  bound_skills?: string[]
  bound_mcp_tools?: string[]
  enable_global_fallback?: boolean
  config_path?: string
  memory_path?: string
  model?: string
  temperature?: number
  max_iterations?: number
  layer?: string
  visibility?: string
}

export interface SkillInfo {
  name: string
  description: string
  version: string
  danger_level: string
}

export interface AgentSkillPreview {
  agent_slug: string
  bound_skills: string[]
  skill_details: SkillInfo[]
  global_fallback: boolean
}
