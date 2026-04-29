"use client"

import * as React from "react"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { LayoutDashboard, LogOut, Settings, User as UserIcon } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Badge } from "@/components/ui/badge"
import { useAuthStore } from "@/lib/stores/auth-store"

interface TopBarProps {
  className?: string
}

export function TopBar({ className }: TopBarProps) {
  const router = useRouter()
  const pathname = usePathname()
  const { user, clearUser } = useAuthStore()
  const isChatRoute = pathname?.startsWith("/chat/")

  const handleLogout = () => {
    localStorage.removeItem("access_token")
    clearUser()
    router.push("/login")
  }

  const initials = user?.fullName
    ? user.fullName
        .split(" ")
        .map((n) => n[0])
        .join("")
        .toUpperCase()
        .slice(0, 2)
    : user?.username?.slice(0, 2).toUpperCase() || "??"

  const roleLabel: Record<string, string> = {
    super_admin: "超级管理员",
    admin: "管理员",
    user: "用户",
  }

  return (
    <header
      className={className}
    >
      <div className="flex w-full items-center justify-between gap-3 px-4">
        {isChatRoute ? (
          <Button variant="ghost" size="sm" className="gap-1.5 text-muted-foreground" asChild>
            <Link href="/dashboard">
              <LayoutDashboard className="h-4 w-4" />
              工作台
            </Link>
          </Button>
        ) : (
          <span className="min-w-0 flex-1" aria-hidden />
        )}
      <div className="ml-auto flex shrink-0 items-center gap-3">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" className="flex items-center gap-2 px-2">
              <Avatar className="h-8 w-8">
                <AvatarFallback className="text-xs bg-gradient-to-br from-slate-300 to-slate-400 text-slate-700 shadow-sm">
                  {initials}
                </AvatarFallback>
              </Avatar>
              <div className="hidden flex-col items-start md:flex">
                <span className="text-sm font-medium">{user?.fullName || user?.username}</span>
                <Badge variant="secondary" className="text-xs bg-gradient-to-r from-slate-100 to-slate-200 text-slate-600 border border-slate-300">
                  {roleLabel[user?.role || "user"] || user?.role}
                </Badge>
              </div>
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-48">
            <DropdownMenuLabel>
              <div className="flex flex-col">
                <span>{user?.fullName || user?.username}</span>
                <span className="text-xs font-normal text-muted-foreground">{user?.email}</span>
              </div>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem onClick={() => router.push("/settings")}>
              <UserIcon className="mr-2 h-4 w-4" />
              个人设置
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => router.push("/settings")}>
              <Settings className="mr-2 h-4 w-4" />
              设置
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem onClick={handleLogout} className="text-destructive">
              <LogOut className="mr-2 h-4 w-4" />
              退出登录
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
      </div>
    </header>
  )
}
