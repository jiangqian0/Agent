"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { Sidebar } from "@/components/layout/sidebar"
import { TopBar } from "@/components/layout/top-bar"
import { ResizableSplitter } from "@/components/layout/resizable-splitter"
import { useAuthStore } from "@/lib/stores/auth-store"
import { useAgentStore } from "@/lib/stores/model-store"
import { authApi } from "@/lib/api/auth"
import { TooltipProvider } from "@/components/ui/tooltip"

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter()
  const { user, isAuthenticated, setUser, clearUser } = useAuthStore()
  const { currentAgentSlug, setAgentSlug } = useAgentStore()
  const [isValidating, setIsValidating] = React.useState(true)

  React.useEffect(() => {
    const validateSession = async () => {
      const storedToken = localStorage.getItem("access_token")
      if (storedToken && !user) {
        try {
          const me = await authApi.getMe()
          setUser(me, storedToken)
        } catch {
          clearUser()
          localStorage.removeItem("access_token")
        }
      } else if (!storedToken) {
        setIsValidating(false)
        return
      }
      setIsValidating(false)
    }

    validateSession()
  }, [])

  React.useEffect(() => {
    if (!isValidating && !isAuthenticated) {
      router.replace("/login")
    }
  }, [isValidating, isAuthenticated, router])

  if (!isValidating && !isAuthenticated) return null

  if (isValidating) {
    return (
      <div className="flex items-center justify-center h-screen">
        <div className="animate-pulse">加载中...</div>
      </div>
    )
  }

  return (
    <ResizableSplitter
      direction="horizontal"
      side="first"
      adjustable="first"
      defaultSize={240}
      minSize={180}
      maxSize={400}
      className="h-screen overflow-hidden"
      panel={
        <div className="flex flex-col h-full overflow-hidden">
          <TopBar className="h-12 border-b shrink-0 bg-card" />
          <main className="flex-1 min-h-0">{children}</main>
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
