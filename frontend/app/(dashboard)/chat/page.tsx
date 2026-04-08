"use client"

import * as React from "react"
import { useSearchParams, useRouter } from "next/navigation"
import { Loader2 } from "lucide-react"
import { agentApi } from "@/lib/api/agent"

export default function ChatRedirectPage() {
  const searchParams = useSearchParams()
  const router = useRouter()
  const [redirected, setRedirected] = React.useState(false)

  React.useEffect(() => {
    if (redirected) return

    const agentSlug = searchParams.get("agent")

    async function init() {
      try {
        const session = await agentApi.createSession()
        let url = `/chat/${session.id}`
        if (agentSlug) {
          url += `?agent=${encodeURIComponent(agentSlug)}`
        }
        setRedirected(true)
        router.replace(url)
      } catch {
        router.replace("/dashboard")
      }
    }

    init()
  }, [searchParams, router, redirected])

  return (
    <div className="flex items-center justify-center h-full">
      <div className="flex flex-col items-center gap-3">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        <p className="text-sm text-muted-foreground">正在初始化会话...</p>
      </div>
    </div>
  )
}
