"use client"

import * as React from "react"
import { useRouter } from "next/navigation"
import { Sidebar } from "@/components/layout/sidebar"
import { TopBar } from "@/components/layout/top-bar"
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
    <div className="flex h-screen overflow-hidden bg-background">
      <Sidebar
        className="hidden md:flex w-64 shrink-0"
        currentAgentSlug={currentAgentSlug}
        onAgentChange={setAgentSlug}
      />
      <div className="flex flex-1 flex-col overflow-hidden">
        <TopBar className="h-14 border-b shrink-0" />
        <main className="flex min-h-0 flex-1 flex-col overflow-hidden">{children}</main>
      </div>
    </div>
  )
}
