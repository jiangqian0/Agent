"use client"

import * as React from "react"
import { useParams } from "next/navigation"
import { ChatPanel } from "@/components/chat/chat-panel"
import { Button } from "@/components/ui/button"
import { ArrowLeft } from "lucide-react"
import Link from "next/link"
import { useModelStore, useAgentStore } from "@/lib/stores/model-store"
import { useI18n } from "@/lib/stores/i18n-store"

export default function ChatPage() {
  const params = useParams()
  const sessionId = params.sessionId as string
  const { selectedModel } = useModelStore()
  const { currentAgentSlug } = useAgentStore()
  const t = useI18n((s) => s.t)

  if (!sessionId) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-4">
        <p className="text-muted-foreground">{t("invalidSession", "无效的会话 ID")}</p>
        <Link href="/dashboard">
          <Button variant="outline">
            <ArrowLeft className="mr-2 h-4 w-4" />
            {t("back", "返回仪表板")}
          </Button>
        </Link>
      </div>
    )
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
      <ChatPanel
        sessionId={sessionId}
        selectedModel={selectedModel}
        agentSlug={currentAgentSlug ?? undefined}
      />
    </div>
  )
}
