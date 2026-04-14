import { create } from "zustand"
import { persist } from "zustand/middleware"
import type { User } from "@/lib/types"

interface AuthState {
  user: User | null
  isAuthenticated: boolean
  token: string | null
  setUser: (user: User, token?: string) => void
  clearUser: () => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      user: null,
      isAuthenticated: false,
      token: null,
      setUser: (user, token) => {
        if (token) {
          localStorage.setItem("access_token", token)
        }
        set({ user, isAuthenticated: true, token: token || localStorage.getItem("access_token") })
      },
      clearUser: () => {
        localStorage.removeItem("access_token")
        set({ user: null, isAuthenticated: false, token: null })
      },
    }),
    {
      name: "auth-storage",
    }
  )
)
