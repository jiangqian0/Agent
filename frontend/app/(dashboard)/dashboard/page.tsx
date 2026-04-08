"use client"

import * as React from "react"
import Link from "next/link"
import { Bot, MessageSquare, MessageCircle, Zap } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Badge } from "@/components/ui/badge"
import { useSessionStore } from "@/lib/stores/session-store"
import { useAuthStore } from "@/lib/stores/auth-store"
import { agentApi } from "@/lib/api/agent"
import { format } from "date-fns"
import { toast } from "sonner"

export default function DashboardPage() {
  const { sessions, setSessions, addSession } = useSessionStore()
  const { user } = useAuthStore()
  const [loading, setLoading] = React.useState(false)

  React.useEffect(() => {
    agentApi.listSessions().then(({ sessions: s }) => setSessions(s ?? [])).catch(() => {})
  }, [setSessions])

  const recentSessions = (sessions ?? []).slice(0, 6)

  const handleNewChat = async () => {
    setLoading(true)
    try {
      const session = await agentApi.createSession()
      addSession(session)
      window.location.href = `/chat/${session.id}`
    } catch (err) {
      console.error(err)
      const msg =
        err instanceof Error ? err.message : "创建会话失败"
      toast.error(
        `${msg}。请确认后端已启动（默认 http://localhost:8000），且 NEXT_PUBLIC_API_URL 指向正确。`
      )
    } finally {
      setLoading(false)
    }
  }

  const stats = [
    {
      label: "总对话数",
      value: (sessions ?? []).length,
      icon: MessageSquare,
      color: "text-blue-600",
    },
    {
      label: "今日消息",
      value: (sessions ?? []).filter((s) => {
        const today = new Date()
        return new Date(s.updatedAt).toDateString() === today.toDateString()
      }).reduce((acc, s) => acc + (s.messageCount || 0), 0),
      icon: MessageCircle,
      color: "text-green-600",
    },
    {
      label: "Token 消耗",
      value: "—",
      icon: Zap,
      color: "text-yellow-600",
    },
  ]

  return (
    <div className="container mx-auto max-w-5xl min-h-0 flex-1 space-y-8 overflow-y-auto p-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            欢迎, {user?.fullName || user?.username || "用户"} 👋
          </h1>
          <p className="text-muted-foreground mt-1">
            有什么我可以帮您的？今天想创建什么？
          </p>
        </div>
        <Button onClick={handleNewChat} disabled={loading} size="lg">
          <Bot className="mr-2 h-4 w-4" />
          开始新对话
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {stats.map((stat) => (
          <Card key={stat.label}>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">
                {stat.label}
              </CardTitle>
              <stat.icon className={`h-4 w-4 ${stat.color}`} />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{stat.value}</div>
            </CardContent>
          </Card>
        ))}
      </div>

      <div>
        <h2 className="text-xl font-semibold mb-4">最近的对话</h2>
        {recentSessions.length === 0 ? (
          <Card>
            <CardContent className="flex flex-col items-center justify-center py-12 text-muted-foreground">
              <Bot className="h-12 w-12 mb-4 opacity-20" />
              <p>还没有对话记录</p>
              <Button variant="outline" className="mt-4" onClick={handleNewChat}>
                开始第一个对话
              </Button>
            </CardContent>
          </Card>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {recentSessions.map((session) => (
              <Link key={session.id} href={`/chat/${session.id}`}>
                <Card className="hover:border-primary/50 transition-colors cursor-pointer">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-base truncate">{session.title}</CardTitle>
                    <CardDescription>
                      {session.updatedAt ? format(new Date(session.updatedAt), "yyyy-MM-dd HH:mm") : "—"}
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <div className="flex items-center gap-2">
                      {session.model && (
                        <Badge variant="outline" className="text-xs">{session.model}</Badge>
                      )}
                      {session.messageCount !== undefined && (
                        <span className="text-xs text-muted-foreground">
                          {session.messageCount} 条消息
                        </span>
                      )}
                    </div>
                  </CardContent>
                </Card>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
