import { create } from "zustand"
import { persist } from "zustand/middleware"

// Shared model selection state accessible from both sidebar and chat panel
export const MODEL_OPTIONS = [
  { label: "DeepSeek V3", value: "deepseek-chat" },
  { label: "GPT-4o", value: "gpt-4o" },
  { label: "GPT-4o-mini", value: "gpt-4o-mini" },
  { label: "Claude 3.5 Sonnet", value: "claude-3-5-sonnet" },
  { label: "Gemini 2.0 Flash", value: "gemini-2.0-flash" },
  { label: "o3-mini", value: "o3-mini" },
]

interface ModelState {
  selectedModel: string
  setModel: (model: string) => void
}

export const useModelStore = create<ModelState>()(
  persist(
    (set) => ({
      selectedModel: MODEL_OPTIONS[0].value,
      setModel: (model) => set({ selectedModel: model }),
    }),
    {
      name: "model-storage",
    }
  )
)

// Current active agent slug (null = main/default agent)
interface AgentState {
  currentAgentSlug: string | null
  setAgentSlug: (slug: string | null) => void
}

export const useAgentStore = create<AgentState>()(
  persist(
    (set) => ({
      currentAgentSlug: null,
      setAgentSlug: (slug) => set({ currentAgentSlug: slug }),
    }),
    {
      name: "agent-storage",
    }
  )
)
