import { create } from "zustand"
import { persist } from "zustand/middleware"

// Shared model selection state accessible from both sidebar and chat panel
export const MODEL_OPTIONS = [
  { label: "DeepSeek V3", value: "deepseek-chat" },
  { label: "Qwen3-Max (国际版)", value: "qwen3-max" },
  { label: "GPT-4o", value: "gpt-4o" },
  { label: "GPT-4o-mini", value: "gpt-4o-mini" },
  { label: "Claude 3.5 Sonnet", value: "claude-3-5-sonnet" },
  { label: "Gemini 2.0 Flash", value: "gemini-2.0-flash" },
  { label: "o3-mini", value: "o3-mini" },
]

/** 各模型对应的 API Base URL（前端 Key 模式时使用） */
export const MODEL_BASE_URLS: Record<string, string> = {
  "deepseek-chat": "https://api.deepseek.com/v1",
  "qwen3-max": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
  "gpt-4o": "https://api.openai.com/v1",
  "gpt-4o-mini": "https://api.openai.com/v1",
  "claude-3-5-sonnet": "https://api.anthropic.com/v1",
  "gemini-2.0-flash": "https://generativelanguage.googleapis.com/v1beta/openai/",
  "o3-mini": "https://api.openai.com/v1",
}

interface ModelState {
  selectedModel: string
  setModel: (model: string) => void
  /** 手动配置的 API Keys（模型名 -> key） */
  apiKeys: Record<string, string>
  /** 更新某个模型的 API Key */
  setApiKey: (model: string, key: string) => void
  /** 批量设置 API Keys */
  setApiKeys: (keys: Record<string, string | undefined>) => void
}

export const useModelStore = create<ModelState>()(
  persist(
    (set) => ({
      selectedModel: MODEL_OPTIONS[0].value,
      setModel: (model) => set({ selectedModel: model }),
      apiKeys: {},
      setApiKey: (model, key) =>
        set((state) => ({ apiKeys: { ...state.apiKeys, [model]: key } })),
      setApiKeys: (keys: Record<string, string | undefined>) => set({ apiKeys: keys }),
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
