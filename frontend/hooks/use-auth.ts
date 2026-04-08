import { useRouter } from "next/navigation"
import { useCallback } from "react"
import { useAuthStore } from "@/lib/stores/auth-store"
import { authApi } from "@/lib/api/auth"

export function useAuth() {
  const router = useRouter()
  const { user, setUser, clearUser } = useAuthStore()

  const login = useCallback(
    async (username: string, password: string) => {
      const result = await authApi.login(username, password)
      localStorage.setItem("access_token", result.access_token)
      const me = await authApi.getMe()
      setUser(me)
      return me
    },
    [setUser]
  )

  const logout = useCallback(() => {
    localStorage.removeItem("access_token")
    clearUser()
    router.push("/login")
  }, [clearUser, router])

  const refreshUser = useCallback(async () => {
    try {
      const me = await authApi.getMe()
      setUser(me)
    } catch {
      clearUser()
    }
  }, [setUser, clearUser])

  return { user, isAuthenticated: !!user, login, logout, refreshUser }
}
