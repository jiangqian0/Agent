import { apiFetch } from "./client"
import type {
  KnowledgeBase,
  KnowledgeBaseCreate,
  KnowledgeBaseUpdate,
  KnowledgeBaseListResponse,
  KBDocumentResponse,
  KBUploadResponse,
  RAGResult,
  RAGQueryRequest,
  RAGQueryResponse,
} from "@/lib/types"

export const knowledgeApi = {
  // ── 知识库管理 ────────────────────────────────────────────

  list: async (skip = 0, limit = 20) => {
    const res = await apiFetch<any>(`/knowledge?skip=${skip}&limit=${limit}`)
    return {
      items: res.items.map((kb: any) => ({
        id: kb.id,
        name: kb.name,
        description: kb.description,
        chunkStrategy: kb.chunkStrategy,
        chunkSize: kb.chunkSize,
        chunkOverlap: kb.chunkOverlap,
        documentCount: kb.documentCount,
        chunkCount: kb.chunkCount,
        embeddingUsed: kb.embeddingUsed,
        createdAt: kb.createdAt,
        updatedAt: kb.updatedAt,
      })),
      total: res.total,
    }
  },

  get: async (kbId: string) => {
    const kb = await apiFetch<any>(`/knowledge/${kbId}`)
    return {
      id: kb.id,
      name: kb.name,
      description: kb.description,
      chunkStrategy: kb.chunkStrategy,
      chunkSize: kb.chunkSize,
      chunkOverlap: kb.chunkOverlap,
      documentCount: kb.documentCount,
      chunkCount: kb.chunkCount,
      embeddingUsed: kb.embeddingUsed,
      createdAt: kb.createdAt,
      updatedAt: kb.updatedAt,
    }
  },

  create: async (data: KnowledgeBaseCreate) => {
    const kb = await apiFetch<any>("/knowledge", {
      method: "POST",
      body: JSON.stringify(data),
      headers: { "Content-Type": "application/json" },
    })
    return {
      id: kb.id,
      name: kb.name,
      description: kb.description,
      chunkStrategy: kb.chunkStrategy,
      chunkSize: kb.chunkSize,
      chunkOverlap: kb.chunkOverlap,
      documentCount: kb.documentCount,
      chunkCount: kb.chunkCount,
      embeddingUsed: kb.embeddingUsed,
      createdAt: kb.createdAt,
      updatedAt: kb.updatedAt,
    }
  },

  update: async (kbId: string, data: KnowledgeBaseUpdate) => {
    const kb = await apiFetch<any>(`/knowledge/${kbId}`, {
      method: "PUT",
      body: JSON.stringify(data),
      headers: { "Content-Type": "application/json" },
    })
    return {
      id: kb.id,
      name: kb.name,
      description: kb.description,
      chunkStrategy: kb.chunkStrategy,
      chunkSize: kb.chunkSize,
      chunkOverlap: kb.chunkOverlap,
      documentCount: kb.documentCount,
      chunkCount: kb.chunkCount,
      embeddingUsed: kb.embeddingUsed,
      createdAt: kb.createdAt,
      updatedAt: kb.updatedAt,
    }
  },

  delete: async (kbId: string) => {
    return await apiFetch<void>(`/knowledge/${kbId}`, {
      method: "DELETE",
    })
  },

  // ── 文档管理 ───────────────────────────────────────────────

  upload: async (kbId: string, file: File) => {
    const formData = new FormData()
    formData.append("file", file)

    const res = await apiFetch<any>(`/knowledge/${kbId}/upload`, {
      method: "POST",
      body: formData,
      headers: {},
    })
    const d = res.document
    return {
      document: {
        id: d.id,
        kbId: d.kbId,
        name: d.name,
        fileSize: d.fileSize,
        fileType: d.fileType,
        status: d.status,
        chunkCount: d.chunkCount,
        errorMessage: d.errorMessage,
        createdAt: d.createdAt,
      },
      message: res.message,
    }
  },

  listDocuments: async (kbId: string) => {
    const docs = await apiFetch<any[]>(`/knowledge/${kbId}/documents`)
    return docs.map(d => ({
      id: d.id,
      kbId: d.kbId,
      name: d.name,
      fileSize: d.fileSize,
      fileType: d.fileType,
      status: d.status,
      chunkCount: d.chunkCount,
      errorMessage: d.errorMessage,
      createdAt: d.createdAt,
    }))
  },

  deleteDocument: async (kbId: string, docId: string) => {
    return await apiFetch<void>(`/knowledge/${kbId}/documents/${docId}`, {
      method: "DELETE",
    })
  },

  // ── RAG 检索 ───────────────────────────────────────────────

  query: async (req: RAGQueryRequest) => {
    return await apiFetch<RAGQueryResponse>("/knowledge/query", {
      method: "POST",
      body: JSON.stringify(req),
      headers: { "Content-Type": "application/json" },
    })
  },
}
