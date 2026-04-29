/**
 * 界面语言状态管理
 *
 * 控制整个前端界面的 UI 文本语言（中/英），
 * AI 回复语言由 Agent 自身决定，不受此影响。
 */
import { create } from "zustand"
import { persist } from "zustand/middleware"
import { translations, Language, TranslationKey } from "@/lib/i18n/translations"

interface I18nState {
  /** 当前界面语言 */
  language: Language
  /** 切换语言 */
  setLanguage: (lang: Language) => void
  /**
   * 获取翻译文本
   * @param key 翻译 key
   * @param fallback 当 key 不存在时的后备文本（默认返回 key 本身）
   */
  t: (key: TranslationKey, fallback?: string) => string
}

export const useI18n = create<I18nState>()(
  persist(
    (set, get) => ({
      language: "zh",

      setLanguage: (lang) => set({ language: lang }),

      t: (key, fallback) => {
        const { language } = get()
        const text = translations[language][key as never] as string | undefined
        return text ?? fallback ?? key
      },
    }),
    {
      name: "i18n-storage",
    }
  )
)

/** 快捷函数 - 无需 hook 直接在组件外使用翻译 */
export function translate(key: TranslationKey, lang: Language, fallback?: string): string {
  const text = translations[lang][key as never] as string | undefined
  return text ?? fallback ?? key
}
