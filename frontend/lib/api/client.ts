import type { StreamEvent } from "@/lib/types"

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api"
const MAX_RETRIES = 3
const RETRY_DELAY_MS = 1000

async function getAccessToken(): Promise<string | null> {
  if (typeof window === "undefined") return null
  return localStorage.getItem("access_token")
}

export async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const token = await getAccessToken()
  const finalHeaders = {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...options?.headers,
  }
  if (options?.body instanceof FormData) {
    delete finalHeaders["Content-Type"]
  }
  console.log("[apiFetch]", path, "headers:", finalHeaders)
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: finalHeaders,
  })
  if (!res.ok) {
    let msg = `HTTP ${res.status}`
    try {
      const err = await res.json()
      const detail = (err as { detail?: unknown }).detail
      if (typeof detail === "string" && detail) {
        msg = detail
      } else if (Array.isArray(detail)) {
        msg = detail.map((e: { msg?: string }) => e.msg || JSON.stringify(e)).join("; ")
      } else if (detail) {
        msg = JSON.stringify(detail)
      } else {
        // fallback: read raw text
        const raw = await res.text()
        if (raw.length < 200) msg = raw
      }
    } catch {
      // json parse failed, keep default msg
    }
    throw new Error(msg)
  }
  if (res.status === 204 || res.status === 205) {
    return undefined as T
  }
  const text = await res.text()
  if (!text.trim()) {
    return undefined as T
  }
  return JSON.parse(text) as T
}

export async function* streamSSE(
  path: string,
  body: object,
  onEvent: (event: StreamEvent) => void,
  onError?: (err: Error) => void
): AsyncGenerator<StreamEvent> {
  let lastError: Error | null = null

  for (let attempt = 0; attempt <= MAX_RETRIES; attempt++) {
    if (attempt > 0) {
      await new Promise((resolve) => setTimeout(resolve, RETRY_DELAY_MS * attempt))
    }

    const token = await getAccessToken()
    const apiKey = (body as { api_key?: string })?.api_key
    const bodyWithoutKey = apiKey
      ? { ...body, api_key: undefined } as object
      : body
    const res = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(apiKey ? { Authorization: `Bearer ${apiKey}` } : {}),
        ...(token && !apiKey ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(bodyWithoutKey),
    })

    if (!res.ok) {
      let msg = `HTTP ${res.status}`
      try {
        const detail = await res.json()
        // 标准 FastAPI 格式：{ detail: "..." }
        const fastapiDetail = (detail as { detail?: unknown }).detail
        // OpenAI 格式：{ error: { message: "...", code: "..." } }
        const openaiError = (detail as { error?: { message?: string; code?: string } }).error
        if (typeof fastapiDetail === "string" && fastapiDetail) {
          msg = fastapiDetail
        } else if (openaiError?.message) {
          msg = openaiError.code ? `${openaiError.code}: ${openaiError.message}` : openaiError.message
        } else if (fastapiDetail && typeof JSON.stringify(fastapiDetail).length < 200) {
          msg = JSON.stringify(fastapiDetail)
        }
      } catch { /* json parse failed, keep default msg */ }
      const err = new Error(msg)
      lastError = err
      onError?.(err)
      if (attempt < MAX_RETRIES) continue
      throw err
    }

    const reader = res.body?.getReader()
    if (!reader) {
      const err = new Error("No response body")
      onError?.(err)
      throw err
    }

    const decoder = new TextDecoder()
    let buffer = ""

    try {
      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split("\n")
        buffer = lines.pop() || ""

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            try {
              const event: StreamEvent = JSON.parse(line.slice(6))
              onEvent(event)
              yield event
            } catch { /* skip malformed */ }
          }
        }
      }
      return
    } catch (err) {
      lastError = err instanceof Error ? err : new Error(String(err))
      onError?.(lastError)
      if (attempt < MAX_RETRIES && lastError.name !== "AbortError") {
        continue
      }
      throw lastError
    }
  }
}
