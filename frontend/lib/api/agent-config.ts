/**
 * Agent Config API client - 低代码 Agent Builder
 */
import { apiFetch } from "./client"
import type {
  AgentConfig,
  AgentTemplate,
  CreateAgentConfigPayload,
  AgentSkillPreview,
} from "@/lib/types/agent"

const BASE = "/agent-configs"

export async function listAgents(): Promise<AgentConfig[]> {
  return apiFetch<AgentConfig[]>(BASE)
}

export async function getAgent(slug: string): Promise<AgentConfig> {
  return apiFetch<AgentConfig>(`${BASE}/${slug}`)
}

export async function createAgent(
  payload: CreateAgentConfigPayload
): Promise<AgentConfig> {
  return apiFetch<AgentConfig>(BASE, {
    method: "POST",
    body: JSON.stringify(payload),
  })
}

export async function updateAgent(
  slug: string,
  payload: Partial<CreateAgentConfigPayload>
): Promise<AgentConfig> {
  return apiFetch<AgentConfig>(`${BASE}/${slug}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  })
}

export async function deleteAgent(slug: string): Promise<void> {
  return apiFetch<void>(`${BASE}/${slug}`, {
    method: "DELETE",
  })
}

export async function getAgentSkills(
  slug: string
): Promise<AgentSkillPreview> {
  return apiFetch<AgentSkillPreview>(`${BASE}/${slug}/skills`)
}

export async function getAgentTemplates(): Promise<{
  templates: AgentTemplate[]
}> {
  return apiFetch<{ templates: AgentTemplate[] }>("/agent-templates")
}
