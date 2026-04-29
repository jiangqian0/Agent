"use client"

import * as React from "react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Textarea } from "@/components/ui/textarea"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog"
import { Settings, RotateCcw } from "lucide-react"
import { useI18n } from "@/lib/stores/i18n-store"
import { agentApi } from "@/lib/api/agent"

export interface MemorySettings {
  extractInterval: number
  tokenThreshold: number
  compressionMode: "recent" | "important" | "custom"
  compressionPrompt: string
}

const DEFAULT_SETTINGS: MemorySettings = {
  extractInterval: 3,
  tokenThreshold: 8000,
  compressionMode: "custom",
  compressionPrompt: "只保留关键技术细节，删除一般性讨论和重复内容",
}

interface MemorySettingsPanelProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  sessionId?: string
}

export function MemorySettingsPanel({ open, onOpenChange, sessionId }: MemorySettingsPanelProps) {
  const t = useI18n((s) => s.t)
  const [settings, setSettings] = React.useState<MemorySettings>(DEFAULT_SETTINGS)
  const [loading, setLoading] = React.useState(false)

  React.useEffect(() => {
    if (open) {
      loadSettings()
    }
  }, [open, sessionId])

  const loadSettings = async () => {
    try {
      const res = await agentApi.getMemorySettings(sessionId)
      if (res) {
        setSettings({ ...DEFAULT_SETTINGS, ...res })
      }
    } catch {
      setSettings(DEFAULT_SETTINGS)
    }
  }

  const handleSave = async () => {
    setLoading(true)
    try {
      await agentApi.saveMemorySettings(settings, sessionId)
      onOpenChange(false)
    } catch (e) {
      console.error("Failed to save memory settings:", e)
    }
    setLoading(false)
  }

  const handleReset = () => {
    setSettings(DEFAULT_SETTINGS)
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Settings className="h-5 w-5" />
            {t("memory_settings", "记忆设置")}
          </DialogTitle>
        </DialogHeader>

        <div className="space-y-6 py-4">
          {/* Extraction Settings */}
          <div className="space-y-3">
            <Label className="text-sm font-medium flex items-center gap-2">
              <RotateCcw className="h-4 w-4" />
              {t("memory_extract_interval", "提取设置")}
            </Label>
            <div className="flex items-center gap-2">
              <Label className="text-sm text-muted-foreground whitespace-nowrap">
                {t("memory_extract_rounds", "每")}{" "}
              </Label>
              <Input
                type="number"
                min={1}
                max={20}
                value={settings.extractInterval}
                onChange={(e) =>
                  setSettings((s) => ({
                    ...s,
                    extractInterval: Math.min(20, Math.max(1, parseInt(e.target.value) || 1)),
                  }))
                }
                className="w-16 text-center"
              />
              <Label className="text-sm text-muted-foreground whitespace-nowrap">
                {" "}
                {t("memory_extract_rounds_end", "轮对话后触发提取")}
              </Label>
            </div>
          </div>

          {/* Compression Settings */}
          <div className="space-y-3">
            <Label className="text-sm font-medium">
              {t("memory_compression", "压缩设置")}
            </Label>

            <div className="flex items-center gap-2">
              <Label className="text-sm text-muted-foreground whitespace-nowrap">
                {t("memory_token_threshold", "Token 阈值")}:{" "}
              </Label>
              <Input
                type="number"
                min={1000}
                max={50000}
                step={1000}
                value={settings.tokenThreshold}
                onChange={(e) =>
                  setSettings((s) => ({
                    ...s,
                    tokenThreshold: Math.min(50000, Math.max(1000, parseInt(e.target.value) || 8000)),
                  }))
                }
                className="w-24 text-center"
              />
              <Label className="text-sm text-muted-foreground whitespace-nowrap">
                {" "}
                Token
              </Label>
            </div>

            <div className="space-y-2">
              <Label className="text-sm text-muted-foreground">
                {t("memory_compression_mode", "压缩模式")}:
              </Label>
              <RadioGroup
                value={settings.compressionMode}
                onValueChange={(v) =>
                  setSettings((s) => ({ ...s, compressionMode: v as MemorySettings["compressionMode"] }))
                }
                className="space-y-2"
              >
                <div className="flex items-center space-x-2">
                  <RadioGroupItem value="recent" id="mode-recent" />
                  <Label htmlFor="mode-recent" className="text-sm cursor-pointer">
                    {t("memory_compression_recent", "保留最近（按时间）")}
                  </Label>
                </div>
                <div className="flex items-center space-x-2">
                  <RadioGroupItem value="important" id="mode-important" />
                  <Label htmlFor="mode-important" className="text-sm cursor-pointer">
                    {t("memory_compression_important", "保留重要（按 priority）")}
                  </Label>
                </div>
                <div className="flex items-center space-x-2">
                  <RadioGroupItem value="custom" id="mode-custom" />
                  <Label htmlFor="mode-custom" className="text-sm cursor-pointer">
                    {t("memory_compression_custom", "自定义规则")}
                  </Label>
                </div>
              </RadioGroup>
            </div>

            {settings.compressionMode === "custom" && (
              <Textarea
                value={settings.compressionPrompt}
                onChange={(e) =>
                  setSettings((s) => ({ ...s, compressionPrompt: e.target.value }))
                }
                placeholder={t("memory_compression_prompt_placeholder", "例如：只保留关键技术细节，删除一般性讨论和重复内容")}
                rows={3}
                className="text-sm"
              />
            )}
          </div>
        </div>

        <DialogFooter className="flex-row gap-2">
          <Button variant="outline" onClick={handleReset} className="flex-1">
            {t("reset", "重置")}
          </Button>
          <Button onClick={handleSave} disabled={loading} className="flex-1">
            {loading ? t("saving", "保存中...") : t("save", "保存设置")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
