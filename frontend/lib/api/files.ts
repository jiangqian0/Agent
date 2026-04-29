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