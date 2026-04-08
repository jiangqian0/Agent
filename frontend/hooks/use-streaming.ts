import { useEffect } from "react"
import { useStreamStore } from "@/lib/stores/stream-store"

export function useStreaming(sessionId: string) {
  const {
    isStreaming,
    currentTurnEvents,
    messages,
    toolLogs,
    memories,
    fileChanges,
    setStreaming,
    appendEvent,
    addMessage,
    appendToolLog,
    appendMemory,
    appendFileChange,
    clearCurrentSession,
    setMessages,
  } = useStreamStore()

  useEffect(() => {
    clearCurrentSession()
  }, [sessionId, clearCurrentSession])

  return {
    isStreaming,
    currentEvents: currentTurnEvents,
    messages,
    toolLogs,
    memories,
    fileChanges,
    setStreaming,
    appendEvent,
    addMessage,
    appendToolLog,
    appendMemory,
    appendFileChange,
    clearCurrentSession,
    setMessages,
  }
}
