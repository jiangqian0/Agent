"use client"

import * as React from "react"
import { FileDown, ShieldCheck } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { adminApi } from "@/lib/api/admin"
import type { AuditLog } from "@/lib/types"
import { toast } from "sonner"
import { format } from "date-fns"

const ACTION_OPTIONS = [
  "login", "logout", "create", "update", "delete", "chat", "tool_call", "memory_access",
]

export default function AdminLogsPage() {
  const [logs, setLogs] = React.useState<AuditLog[]>([])
  const [total, setTotal] = React.useState(0)
  const [page, setPage] = React.useState(1)
  const [action, setAction] = React.useState("")
  const [search, setSearch] = React.useState("")
  const pageSize = 50

  React.useEffect(() => {
    adminApi.getAuditLogs(page, pageSize, action || undefined)
      .then(({ logs: l, total: t }) => {
        setLogs(l)
        setTotal(t)
      })
      .catch(() => toast.error("无法加载审计日志"))
  }, [page, action])

  const filtered = logs.filter((log) =>
    !search ||
    log.username.toLowerCase().includes(search.toLowerCase()) ||
    log.action.toLowerCase().includes(search.toLowerCase()) ||
    log.resource.toLowerCase().includes(search.toLowerCase())
  )

  const handleExport = () => {
    const csv = [
      ["时间", "用户", "操作", "资源", "详情", "IP地址"].join(","),
      ...filtered.map((log) =>
        [
          format(new Date(log.createdAt), "yyyy-MM-dd HH:mm:ss"),
          log.username,
          log.action,
          log.resource,
          `"${(log.details || "").replace(/"/g, '""')}"`,
          log.ipAddress || "",
        ].join(",")
      ),
    ].join("\n")
    const blob = new Blob([csv], { type: "text/csv" })
    const url = URL.createObjectURL(blob)
    const a = document.createElement("a")
    a.href = url
    a.download = `audit-logs-${format(new Date(), "yyyy-MM-dd")}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="container mx-auto max-w-6xl p-6 space-y-6">
      <div className="flex items-center gap-2">
        <ShieldCheck className="h-6 w-6" />
        <h1 className="text-2xl font-bold">审计日志</h1>
      </div>

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between flex-wrap gap-4">
            <div>
              <CardTitle>操作日志</CardTitle>
              <CardDescription>共 {total} 条记录</CardDescription>
            </div>
            <div className="flex items-center gap-2">
              <Select value={action} onValueChange={setAction}>
                <SelectTrigger className="w-40">
                  <SelectValue placeholder="所有操作" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="__all__">所有操作</SelectItem>
                  {ACTION_OPTIONS.map((a) => (
                    <SelectItem key={a} value={a}>{a}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Input
                placeholder="搜索..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="w-48"
              />
              <Button variant="outline" size="sm" onClick={handleExport}>
                <FileDown className="h-4 w-4 mr-1" />
                导出 CSV
              </Button>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b">
                  <th className="text-left py-3 px-4 font-medium">时间</th>
                  <th className="text-left py-3 px-4 font-medium">用户</th>
                  <th className="text-left py-3 px-4 font-medium">操作</th>
                  <th className="text-left py-3 px-4 font-medium">资源</th>
                  <th className="text-left py-3 px-4 font-medium">详情</th>
                  <th className="text-left py-3 px-4 font-medium">IP</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((log) => (
                  <tr key={log.id} className="border-b hover:bg-muted/50">
                    <td className="py-3 px-4 whitespace-nowrap">
                      {format(new Date(log.createdAt), "MM/dd HH:mm:ss")}
                    </td>
                    <td className="py-3 px-4">{log.username}</td>
                    <td className="py-3 px-4">
                      <Badge variant="outline" className="text-xs">{log.action}</Badge>
                    </td>
                    <td className="py-3 px-4 max-w-[200px] truncate">{log.resource}</td>
                    <td className="py-3 px-4 max-w-[200px] truncate text-muted-foreground">
                      {log.details || "—"}
                    </td>
                    <td className="py-3 px-4 text-muted-foreground">{log.ipAddress || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between mt-4">
            <span className="text-sm text-muted-foreground">
              第 {page} 页，共 {Math.ceil(total / pageSize)} 页
            </span>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>上一页</Button>
              <Button variant="outline" size="sm" disabled={page >= Math.ceil(total / pageSize)} onClick={() => setPage((p) => p + 1)}>下一页</Button>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
