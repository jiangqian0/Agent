"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { Sidebar } from "@/components/layout/sidebar"
import { TopBar } from "@/components/layout/top-bar"
import { ResizableSplitter } from "@/components/layout/resizable-splitter"
import { useAuthStore } from "@/lib/stores/auth-store"
import { useAgentStore } from "@/lib/stores/model-store"

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter()
  const { isAuthenticated } = useAuthStore()
  const { currentAgentSlug, setAgentSlug } = useAgentStore()

  React.useEffect(() => {
    if (!isAuthenticated) {
      router.replace("/login")
    }
  }, [isAuthenticated, router])

  if (!isAuthenticated) return null

  return (
    <ResizableSplitter
      direction="horizontal"
      side="first"
      defaultSize={240}
      minSize={180}
      maxSize={400}
      className="h-screen overflow-hidden"
      panel={
        <div className="flex flex-col h-full overflow-hidden">
          <TopBar className="h-12 border-b shrink-0 bg-card" />
          <main className="flex-1 min-h-0 overflow-hidden">{children}</main>
        </div>
      }
    >
      <Sidebar
        currentAgentSlug={currentAgentSlug}
        onAgentChange={setAgentSlug}
      />
    </ResizableSplitter>
  )
}
