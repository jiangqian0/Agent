import { apiFetch } from "./client"
import type { User } from "@/lib/types"

export const authApi = {
  login: (username: string, password: string) =>
    apiFetch<{ access_token: string; token_type: string }>("/auth/login/json", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  register: (data: {
    username: string
    email: string
    password: string
    full_name?: string
  }) =>
    apiFetch<User>("/auth/register", { method: "POST", body: JSON.stringify(data) }),
  getMe: () => apiFetch<User>("/auth/me"),
  updateMe: (data: Partial<User>) =>
    apiFetch<User>("/auth/me", { method: "PUT", body: JSON.stringify(data) }),
  changePassword: (old_password: string, new_password: string) =>
    apiFetch<{ message: string }>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ old_password, new_password }),
    }),
}
