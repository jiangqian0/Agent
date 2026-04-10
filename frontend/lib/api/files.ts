import { apiFetch } from "./client"

export interface UploadedFile {
  file_id: string
  original_name: string
  stored_path: string
  stored_filename: string
  size: number
  upload_time: string
  mime_type: string
  exists?: boolean
}

export interface UploadResponse {
  success: boolean
  file_id?: string
  path?: string
  original_name?: string
  session_id?: string
  error?: string
}

export interface SessionFilesResponse {
  session_id: string
  files: UploadedFile[]
  total: number
}

export interface CleanupResponse {
  success: boolean
  deleted_count: number
  deleted_files: Array<{
    filename: string
    size?: number
    modified: string
    type?: string
  }>
  errors: Array<{ filename: string; error: string }>
  days: number
  dry_run: boolean
}

export interface StorageStats {
  success?: boolean
  upload_dir?: string
  total_files?: number
  total_size_bytes?: number
  total_size_mb?: number
  session_maps?: number
  files?: Array<{
    filename: string
    size: number
    modified: string
  }>
  error?: string
}

export const filesApi = {
  upload: async (file: File, sessionId?: string): Promise<UploadResponse> => {
    const formData = new FormData()
    formData.append("file", file)
    if (sessionId) {
      formData.append("session_id", sessionId)
    }
    const token = localStorage.getItem("access_token")
    const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api"}/files/upload`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      body: formData,
    })
    if (!response.ok) {
      const err = await response.json().catch(() => ({}))
      throw new Error((err as { detail?: string }).detail || `上传失败: ${response.status}`)
    }
    return response.json()
  },

  getSessionFiles: async (sessionId: string): Promise<SessionFilesResponse> => {
    return apiFetch<SessionFilesResponse>(`/files/session/${sessionId}`)
  },

  deleteFile: async (sessionId: string, fileId: string): Promise<{ success: boolean; error?: string }> => {
    return apiFetch<{ success: boolean; error?: string }>(`/files/session/${sessionId}/${fileId}`, {
      method: "DELETE",
    })
  },

  cleanup: async (days: number = 7, dryRun: boolean = false): Promise<CleanupResponse> => {
    return apiFetch<CleanupResponse>(`/files/cleanup?days=${days}&dry_run=${dryRun}`, {
      method: "DELETE",
    })
  },

  getStats: async (): Promise<StorageStats> => {
    return apiFetch<StorageStats>("/files/stats")
  },
}

export interface QuickCommand {
  id: string
  label: string
  description: string
  icon: string
  action: () => void | Promise<{ message: string; details?: string[] }>
  variant?: "default" | "destructive" | "outline"
}

export const QUICK_COMMANDS: QuickCommand[] = [
  {
    id: "cleanup-7days",
    label: "清理 7 天前文件",
    description: "删除 7 天前的上传文件",
    icon: "🧹",
    action: async () => {
      const result = await filesApi.cleanup(7, false)
      if (result.success) {
        return { message: `已删除 ${result.deleted_count} 个文件` }
      }
      throw new Error(result.errors?.[0]?.error || "清理失败")
    },
    variant: "destructive",
  },
  {
    id: "cleanup-30days",
    label: "清理 30 天前文件",
    description: "删除 30 天前的上传文件",
    icon: "🗑️",
    action: async () => {
      const result = await filesApi.cleanup(30, false)
      if (result.success) {
        return { message: `已删除 ${result.deleted_count} 个文件` }
      }
      throw new Error(result.errors?.[0]?.error || "清理失败")
    },
    variant: "destructive",
  },
  {
    id: "dry-run-cleanup",
    label: "预览可清理文件",
    description: "查看即将被删除的文件（不实际删除）",
    icon: "👁️",
    action: async () => {
      const result = await filesApi.cleanup(7, true)
      return {
        message: `可清理 ${result.deleted_count} 个文件`,
        details: result.deleted_files?.map((f) => f.filename),
      }
    },
    variant: "outline",
  },
  {
    id: "storage-stats",
    label: "存储统计",
    description: "查看当前存储使用情况",
    icon: "📊",
    action: async () => {
      const stats = await filesApi.getStats()
      if (stats.success) {
        return {
          message: `共 ${stats.total_files} 个文件，占用 ${stats.total_size_mb} MB`,
          details: stats.files?.slice(0, 5).map((f) => f.filename),
        }
      }
      throw new Error(stats.error || "获取统计失败")
    },
    variant: "default",
  },
]