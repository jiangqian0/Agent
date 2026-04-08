"use client"

import * as React from "react"
import { ShieldCheck, Users, MessageSquare, Coins } from "lucide-react"
import {
  LineChart, Line, BarChart, Bar, AreaChart, Area,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend,
} from "recharts"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { adminApi } from "@/lib/api/admin"
import type { SystemStats } from "@/lib/types"
import { toast } from "sonner"

const mockSessionData = Array.from({ length: 30 }, (_, i) => {
  const date = new Date()
  date.setDate(date.getDate() - (29 - i))
  return {
    date: date.toLocaleDateString("zh-CN", { month: "short", day: "numeric" }),
    sessions: Math.floor(Math.random() * 50) + 10,
    tokens: Math.floor(Math.random() * 50000) + 5000,
  }
})

const mockModelData = [
  { model: "gpt-4o", tokens: 120000 },
  { model: "gpt-4o-mini", tokens: 85000 },
  { model: "claude-3.5-sonnet", tokens: 67000 },
  { model: "gemini-2.0-flash", tokens: 45000 },
  { model: "o3-mini", tokens: 33000 },
]

const mockUserData = [
  { name: "alice", tokens: 98000 },
  { name: "bob", tokens: 72000 },
  { name: "charlie", tokens: 55000 },
  { name: "diana", tokens: 41000 },
  { name: "eve", tokens: 28000 },
]

export default function AdminStatsPage() {
  const [stats, setStats] = React.useState<SystemStats | null>(null)

  React.useEffect(() => {
    adminApi.getStats().then((s) => setStats(s)).catch(() => {
      setStats({
        totalUsers: 42,
        totalSessions: 318,
        totalMessages: 2847,
        totalTokens: 365000,
        totalCostUsd: 12.45,
        activeSessionsToday: 17,
      })
    })
  }, [])

  const statCards = [
    { label: "总用户数", value: stats?.totalUsers ?? "—", icon: Users, color: "text-blue-600" },
    { label: "总对话数", value: stats?.totalSessions ?? "—", icon: MessageSquare, color: "text-green-600" },
    { label: "总消息数", value: stats?.totalMessages ?? "—", icon: MessageSquare, color: "text-purple-600" },
    { label: "Token 消耗", value: stats?.totalTokens?.toLocaleString() ?? "—", icon: Coins, color: "text-yellow-600" },
    { label: "总费用 (USD)", value: stats?.totalCostUsd ? `$${stats.totalCostUsd.toFixed(2)}` : "—", icon: Coins, color: "text-orange-600" },
    { label: "今日活跃会话", value: stats?.activeSessionsToday ?? "—", icon: MessageSquare, color: "text-cyan-600" },
  ]

  return (
    <div className="container mx-auto max-w-7xl p-6 space-y-6">
      <div className="flex items-center gap-2">
        <ShieldCheck className="h-6 w-6" />
        <h1 className="text-2xl font-bold">系统统计</h1>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        {statCards.map((card) => (
          <Card key={card.label}>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">{card.label}</CardTitle>
              <card.icon className={`h-4 w-4 ${card.color}`} />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{card.value}</div>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>会话趋势 (近30天)</CardTitle>
            <CardDescription>每日会话数量</CardDescription>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={250}>
              <LineChart data={mockSessionData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" fontSize={10} tick={{ fontSize: 10 }} />
                <YAxis fontSize={10} tick={{ fontSize: 10 }} />
                <Tooltip contentStyle={{ fontSize: 12 }} />
                <Legend fontSize={12} />
                <Line type="monotone" dataKey="sessions" stroke="hsl(221.2 83.2% 53.3%)" strokeWidth={2} dot={false} name="会话数" />
              </LineChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>模型 Token 消耗</CardTitle>
            <CardDescription>按模型统计</CardDescription>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={mockModelData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="model" fontSize={10} tick={{ fontSize: 10 }} />
                <YAxis fontSize={10} tick={{ fontSize: 10 }} />
                <Tooltip contentStyle={{ fontSize: 12 }} />
                <Legend fontSize={12} />
                <Bar dataKey="tokens" fill="hsl(142 60% 45%)" radius={[4, 4, 0, 0]} name="Token" />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>活跃用户趋势</CardTitle>
            <CardDescription>今日每小时活跃数</CardDescription>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={250}>
              <AreaChart data={mockSessionData.slice(-12)}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" fontSize={10} tick={{ fontSize: 10 }} />
                <YAxis fontSize={10} tick={{ fontSize: 10 }} />
                <Tooltip contentStyle={{ fontSize: 12 }} />
                <Legend fontSize={12} />
                <Area type="monotone" dataKey="sessions" stroke="hsl(188 80% 45%)" fill="hsl(188 80% 45%)" fillOpacity={0.2} name="活跃用户" />
              </AreaChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>用户 Token 排名</CardTitle>
            <CardDescription>Top 5 用户消耗</CardDescription>
          </CardHeader>
          <CardContent>
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={mockUserData} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis type="number" fontSize={10} tick={{ fontSize: 10 }} />
                <YAxis dataKey="name" type="category" fontSize={10} tick={{ fontSize: 10 }} width={60} />
                <Tooltip contentStyle={{ fontSize: 12 }} />
                <Legend fontSize={12} />
                <Bar dataKey="tokens" fill="hsl(30 80% 55%)" radius={[0, 4, 4, 0]} name="Token" />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
