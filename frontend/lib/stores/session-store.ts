import { create } from "zustand"
import type { Session } from "@/lib/types"

interface SessionState {
  sessions: Session[]
  activeSessionId: string | null
  setSessions: (sessions: Session[]) => void
  addSession: (session: Session) => void
  removeSession: (id: string) => void
  setActiveSession: (id: string | null) => void
  updateSession: (id: string, updates: Partial<Session>) => void
}

export const useSessionStore = create<SessionState>((set) => ({
  sessions: [],
  activeSessionId: null,
  setSessions: (sessions) =>
    set({ sessions: Array.isArray(sessions) ? sessions : [] }),
  addSession: (session) =>
    set((state) => ({ sessions: [session, ...(state.sessions ?? [])] })),
  removeSession: (id) =>
    set((state) => ({
      sessions: (state.sessions ?? []).filter((s) => s.id !== id),
      activeSessionId: state.activeSessionId === id ? null : state.activeSessionId,
    })),
  setActiveSession: (id) => set({ activeSessionId: id }),
  updateSession: (id, updates) =>
    set((state) => ({
      sessions: (state.sessions ?? []).map((s) =>
        s.id === id ? { ...s, ...updates } : s
      ),
    })),
}))
