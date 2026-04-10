"use client"

import * as React from "react"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { AlertTriangle, Eye, EyeOff, Save, RefreshCw } from "lucide-react"
import { cn } from "@/lib/utils"

interface ApiKeyConfigModalProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  /** 触发配置的错误信息 */
  errorMessage?: string
  /** 保存回调 */
  onSave: (configs: ModelApiKeyConfig) => void
}

export interface ModelApiKeyConfig {
  "deepseek-chat"?: string
  "gpt-4o"?: string
  "gpt-4o-mini"?: string
  "claude-3-5-sonnet"?: string
  "gemini-2.0-flash"?: string
  "o3-mini"?: string
  [key: string]: string | undefined
}

const MODEL_LABELS: Record<string, string> = {
  "deepseek-chat": "DeepSeek V3",
  "gpt-4o": "GPT-4o",
  "gpt-4o-mini": "GPT-4o-mini",
  "claude-3-5-sonnet": "Claude 3.5 Sonnet",
  "gemini-2.0-flash": "Gemini 2.0 Flash",
  "o3-mini": "o3-mini",
}

export function ApiKeyConfigModal({ open, onOpenChange, errorMessage, onSave }: ApiKeyConfigModalProps) {
  const [configs, setConfigs] = React.useState<ModelApiKeyConfig>({})
  const [visibleKeys, setVisibleKeys] = React.useState<Set<string>>(new Set())
  const [saving, setSaving] = React.useState(false)

  // 打开时从 store 加载已有配置
  React.useEffect(() => {
    if (open) {
      const stored = localStorage.getItem("model-api-keys")
      if (stored) {
        try {
          setConfigs(JSON.parse(stored))
        } catch {
          setConfigs({})
        }
      } else {
        setConfigs({})
      }
      setVisibleKeys(new Set())
    }
  }, [open])

  const toggleVisible = (model: string) => {
    setVisibleKeys((prev) => {
      const next = new Set(prev)
      if (next.has(model)) next.delete(model)
      else next.add(model)
      return next
    })
  }

  const updateKey = (model: string, value: string) => {
    setConfigs((prev) => ({ ...prev, [model]: value }))
  }

  const handleSave = async () => {
    setSaving(true)
    try {
      localStorage.setItem("model-api-keys", JSON.stringify(configs))
      onSave(configs)
      onOpenChange(false)
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl max-h-[85vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <AlertTriangle className="h-5 w-5 text-amber-500" />
            API Key 配置
          </DialogTitle>
          <DialogDescription>
            为需要的模型配置 API Key。Key 仅保存在本地浏览器中。
          </DialogDescription>
        </DialogHeader>

        {/* 错误提示 */}
        {errorMessage && (
          <div className="bg-destructive/10 border border-destructive/30 rounded-md px-3 py-2 text-sm text-destructive">
            {errorMessage}
          </div>
        )}

        <div className="space-y-3">
          {Object.entries(MODEL_LABELS).map(([model, label]) => (
            <div key={model} className="flex items-center gap-3">
              <Label className="w-44 shrink-0 text-sm font-medium">
                {label}
              </Label>
              <div className="relative flex-1">
                <Input
                  type={visibleKeys.has(model) ? "text" : "password"}
                  placeholder={`输入 ${label} API Key`}
                  value={configs[model] ?? ""}
                  onChange={(e) => updateKey(model, e.target.value)}
                  className="pr-10 font-mono text-xs"
                />
                <button
                  type="button"
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                  onClick={() => toggleVisible(model)}
                >
                  {visibleKeys.has(model) ? (
                    <EyeOff className="h-4 w-4" />
                  ) : (
                    <Eye className="h-4 w-4" />
                  )}
                </button>
              </div>
            </div>
          ))}
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            取消
          </Button>
          <Button onClick={handleSave} disabled={saving}>
            {saving ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            保存并重试
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}
