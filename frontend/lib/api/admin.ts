import { apiFetch } from "./client"
import type { User, SystemStats, AuditLog } from "@/lib/types"

export const adminApi = {
  listUsers: (page = 1, pageSize = 20) =>
    apiFetch<{ users: User[]; total: number }>(
      `/admin/users?page=${page}&page_size=${pageSize}`
    ),
  getUser: (userId: string) => apiFetch<User>(`/admin/users/${userId}`),
  updateUser: (userId: string, data: Partial<User>) =>
    apiFetch<User>(`/admin/users/${userId}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  deleteUser: (userId: string) =>
    apiFetch<{ message: string }>(`/admin/users/${userId}`, {
      method: "DELETE",
    }),
  getStats: () => apiFetch<SystemStats>("/admin/stats"),
  getAuditLogs: (page = 1, pageSize = 50, action?: string) =>
    apiFetch<{ logs: AuditLog[]; total: number }>(
      `/admin/audit-logs?page=${page}&page_size=${pageSize}${action ? `&action=${action}` : ""}`
    ),
}
