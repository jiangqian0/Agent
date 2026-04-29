"use client"

import * as React from "react"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Tabs } from "@/components/ui/tabs"
import { cn } from "@/lib/utils"
import { useI18n } from "@/lib/stores/i18n-store"
import type { StreamEvent, SubAgentInfo, AgentTransfer, AgentResult, CollabComplete } from "@/lib/types"
import { format } from "date-fns"

interface CollabPanelProps {
  events: StreamEvent[]
  currentEvent?: StreamEvent
}

interface CollabState {
  agents: Map<string, SubAgentInfo>
  transfers: AgentTransfer[]
  results: AgentResult[]
  collabComplete?: CollabComplete
}

function parseAgentRegister(data: Record<string, unknown>): SubAgentInfo | null {
  return {
    agentId: String(data.agentId ?? ""),
    name: String(data.name ?? ""),
    role: (data.role as SubAgentInfo["role"]) ?? "general",
    status: (data.status as SubAgentInfo["status"]) ?? "registered",
    currentTask: data.currentTask as string | undefined,
    thinking: undefined,
    startedAt: data.startedAt as string | undefined,
  }
}

function parseAgentStatus(data: Record<string, unknown>): Partial<SubAgentInfo> {
  return {
    agentId: String(data.agentId ?? ""),
    status: (data.status as SubAgentInfo["status"]) ?? "running",
    thinking: data.thinking as string | undefined,
    toolName: data.toolName as string | undefined,
    output: data.output as string | undefined,
  }
}

function parseAgentTransfer(data: Record<string, unknown>): AgentTransfer {
  return {
    id: `transfer-${Date.now()}-${Math.random()}`,
    fromAgentId: String(data.fromAgentId ?? ""),
    toAgentId: String(data.toAgentId ?? ""),
    nextAgentRole: data.nextAgentRole as string | undefined,
    dataType: (data.dataType as AgentTransfer["dataType"]) ?? "summary",
    preview: String(data.preview ?? ""),
    fullContent: data.fullContent as string | undefined,
    timestamp: "",
  }
}

function parseAgentResult(data: Record<string, unknown>): AgentResult {
  return {
    agentId: String(data.agentId ?? ""),
    role: String(data.role ?? ""),
    summary: String(data.summary ?? ""),
    fullContent: String(data.fullContent ?? ""),
    durationMs: Number(data.durationMs ?? 0),
    status: (data.status as AgentResult["status"]) ?? "complete",
  }
}

const ROLE_LABEL_KEYS: Record<string, string> = {
  architect: "collab_agent_architect",
  developer: "collab_agent_developer",
  reviewer: "collab_agent_reviewer",
  explorer: "collab_agent_explorer",
  documenter: "collab_agent_documenter",
  planner: "collab_agent_planner",
  tester: "collab_agent_tester",
  security: "collab_agent_security",
  "data-analyst": "collab_agent_data_analyst",
  devops: "collab_agent_devops",
  researcher: "collab_agent_researcher",
  general: "collab_agent_general",
}

const STATUS_COLORS: Record<string, string> = {
  registered: "bg-gray-400",
  running: "bg-blue-500 animate-pulse",
  waiting: "bg-yellow-500",
  complete: "bg-green-500",
  error: "bg-red-500",
  interrupted: "bg-orange-500",
}

function AgentCard({ agent, currentEvent, t }: { agent: SubAgentInfo; currentEvent?: StreamEvent; t: (key: string) => string }) {
  const isActive = currentEvent?.type === "agent_status" &&
    (currentEvent.data as Record<string, unknown>)?.agentId === agent.agentId

  return (
    <div className={cn(
      "rounded-lg border p-3 space-y-2 transition-all",
      isActive && "border-blue-300 bg-blue-50/50 dark:bg-blue-950/20"
    )}>
      <div className="flex items-center gap-2">
        <span className={cn("h-2 w-2 rounded-full shrink-0", STATUS_COLORS[agent.status] ?? "bg-gray-400")} />
        <span className="font-medium text-sm">{agent.name}</span>
        <Badge variant="outline" className="text-sm ml-auto">
          {t(ROLE_LABEL_KEYS[agent.role] ?? agent.role)}
        </Badge>
      </div>

      {agent.currentTask && (
        <div className="text-sm text-muted-foreground truncate">
          {agent.currentTask}
        </div>
      )}

      {isActive && String((currentEvent.data as Record<string, unknown>)?.thinking || "") && (
        <div className="text-sm bg-muted rounded p-2 space-y-1 max-h-24 overflow-y-auto">
          <div className="text-muted-foreground font-medium">{t("collab_thinking")}</div>
          <div className="italic whitespace-pre-wrap">{String((currentEvent.data as Record<string, unknown>)?.thinking || "")}</div>
        </div>
      )}

      {currentEvent && String((currentEvent.data as Record<string, unknown>)?.toolName || "") && isActive && (
        <div className="text-sm flex items-center gap-1">
          <Badge variant="orange" className="text-sm">
            {String((currentEvent.data as Record<string, unknown>)?.toolName || "")}
          </Badge>
          <span className="text-muted-foreground">{t("collab_running")}</span>
        </div>
      )}

      <div className="text-sm text-muted-foreground">
        {agent.startedAt ? format(new Date(agent.startedAt), "HH:mm:ss") : ""}
        {agent.completedAt && ` → ${format(new Date(agent.completedAt), "HH:mm:ss")}`}
      </div>
    </div>
  )
}

function TransferItem({ transfer, t }: { transfer: AgentTransfer; t: (key: string) => string }) {
  const [expanded, setExpanded] = React.useState(false)

  const typeLabelKey: Record<string, string> = {
    spec: "collab_transfer_spec",
    code: "collab_transfer_code",
    review: "collab_transfer_review",
    summary: "collab_transfer_summary",
    context: "collab_transfer_context",
  }

  return (
    <div className="border rounded-lg p-2 space-y-1">
      <div className="flex items-center gap-2 text-sm">
        <Badge variant="outline" className="text-sm">{transfer.fromAgentId}</Badge>
        <span className="text-muted-foreground">→</span>
        <Badge variant="outline" className="text-sm">{transfer.toAgentId}</Badge>
        <Badge variant="purple" className="text-sm ml-auto">
          {t(typeLabelKey[transfer.dataType] ?? transfer.dataType)}
        </Badge>
      </div>
      <div className="text-sm text-muted-foreground italic truncate">
        {transfer.preview}
      </div>
      {expanded && transfer.fullContent && (
        <pre className="text-sm bg-muted rounded p-2 whitespace-pre-wrap overflow-x-auto max-h-40">
          {transfer.fullContent}
        </pre>
      )}
      <button
        onClick={() => setExpanded(!expanded)}
        className="text-sm text-primary hover:underline"
      >
        {expanded ? t("collab_collapse") : t("collab_view_details")}
      </button>
    </div>
  )
}

export function CollabPanel({ events, currentEvent }: CollabPanelProps) {
  const t = useI18n((s) => s.t)
  const [activeTab, setActiveTab] = React.useState("agents")

  const state = React.useMemo<CollabState>(() => {
    const agents = new Map<string, SubAgentInfo>()
    const transfers: AgentTransfer[] = []
    const results: AgentResult[] = []
    let collabComplete: CollabComplete | undefined

    for (const ev of events) {
      const data = ev.data as Record<string, unknown> | undefined

      if (ev.type === "agent_register" && data) {
        const info = parseAgentRegister(data)
        if (info) agents.set(info.agentId, info)
      } else if (ev.type === "agent_status" && data) {
        const partial = parseAgentStatus(data)
        const existing = agents.get(partial.agentId!)
        if (existing && partial.status) {
          if (partial.status === "complete" && !existing.completedAt) {
            existing.completedAt = ev.timestamp
            existing.output = partial.output
          } else if (partial.thinking !== undefined) {
            existing.thinking = partial.thinking
          }
          existing.status = partial.status
        }
      } else if (ev.type === "agent_result" && data) {
        results.push(parseAgentResult(data))
        const existing = agents.get(String(data.agentId))
        if (existing) {
          existing.status = "complete"
          existing.completedAt = ev.timestamp
        }
      } else if (ev.type === "agent_transfer" && data) {
        transfers.push(parseAgentTransfer(data))
      } else if (ev.type === "collab_complete" && data) {
        collabComplete = {
          aggregatedResult: String(data.aggregatedResult ?? ""),
          summary: String(data.summary ?? ""),
          totalDurationMs: Number(data.totalDurationMs ?? 0),
          agents: (data.agents as AgentResult[] | undefined) ?? [],
        }
      }
    }

    return { agents, transfers, results, collabComplete }
  }, [events])

  const isActive = currentEvent?.type?.startsWith("agent_") || currentEvent?.type === "collab_complete"

  const agentList = Array.from(state.agents.values())

  return (
    <div className="flex flex-col h-full">
      <div className="px-3 py-2 border-b flex items-center gap-2">
        <Badge variant="purple" className="text-sm">{t("collab")}</Badge>
        <span className="text-sm text-muted-foreground">
          {agentList.length} {t("collab_agent_count")}
          {state.transfers.length > 0 && ` · ${state.transfers.length} ${t("collab_transfer_count")}`}
        </span>
        {isActive && (
          <span className="ml-auto h-2 w-2 rounded-full bg-purple-500 animate-pulse" />
        )}
      </div>

      <Tabs value={activeTab} onValueChange={setActiveTab} className="flex flex-col flex-1">
        <div className="px-3 pt-2">
          <div className="grid grid-cols-3 gap-1 text-sm">
            <button
              onClick={() => setActiveTab("agents")}
              className={cn(
                "py-1.5 rounded-md text-center transition-colors",
                activeTab === "agents"
                  ? "bg-purple-100 text-purple-700 dark:bg-purple-900/40 dark:text-purple-300 font-medium"
                  : "text-muted-foreground hover:bg-muted"
              )}
            >
              {t("collab_tab_status")}
            </button>
            <button
              onClick={() => setActiveTab("transfers")}
              className={cn(
                "py-1.5 rounded-md text-center transition-colors",
                activeTab === "transfers"
                  ? "bg-purple-100 text-purple-700 dark:bg-purple-900/40 dark:text-purple-300 font-medium"
                  : "text-muted-foreground hover:bg-muted"
              )}
            >
              {t("collab_tab_transfer")} {state.transfers.length > 0 && `(${state.transfers.length})`}
            </button>
            <button
              onClick={() => setActiveTab("summary")}
              className={cn(
                "py-1.5 rounded-md text-center transition-colors",
                activeTab === "summary"
                  ? "bg-purple-100 text-purple-700 dark:bg-purple-900/40 dark:text-purple-300 font-medium"
                  : "text-muted-foreground hover:bg-muted"
              )}
            >
              {t("collab_tab_summary")}
            </button>
          </div>
        </div>

        <ScrollArea className="flex-1 px-3 py-2">
          {activeTab === "agents" && (
            <div className="space-y-2">
              {agentList.length === 0 ? (
                <div className="flex items-center justify-center h-32 text-sm text-muted-foreground">
                  {t("collab_no_agents")}
                </div>
              ) : (
                agentList.map((agent) => (
                  <AgentCard key={agent.agentId} agent={agent} currentEvent={currentEvent} t={t} />
                ))
              )}
            </div>
          )}

          {activeTab === "transfers" && (
            <div className="space-y-2">
              {state.transfers.length === 0 ? (
                <div className="flex items-center justify-center h-32 text-sm text-muted-foreground">
                  {t("collab_no_transfers")}
                </div>
              ) : (
                state.transfers.map((transfer, i) => (
                  <TransferItem key={i} transfer={transfer} t={t} />
                ))
              )}
            </div>
          )}

          {activeTab === "summary" && (
            <div className="space-y-3">
              {state.results.length > 0 && (
                <div className="space-y-2">
                  <div className="text-sm font-medium text-muted-foreground">{t("collab_agent_results")}</div>
                  {state.results.map((r, i) => (
                    <div key={i} className="border rounded-lg p-2 space-y-1">
                      <div className="flex items-center gap-2 text-sm">
                        <Badge variant="outline" className="text-sm">{r.agentId}</Badge>
                        <Badge variant="outline" className="text-sm">{t(ROLE_LABEL_KEYS[r.role] ?? r.role)}</Badge>
                        <Badge
                          variant={r.status === "complete" ? "success" : "destructive"}
                          className="text-sm ml-auto"
                        >
                          {r.status === "complete" ? t("complete") : t("error")}
                        </Badge>
                        {r.durationMs > 0 && (
                          <span className="text-sm text-muted-foreground ml-auto">
                            {(r.durationMs / 1000).toFixed(1)}s
                          </span>
                        )}
                      </div>
                      <div className="text-sm italic text-muted-foreground line-clamp-2">
                        {r.summary}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {state.collabComplete && (
                <div className="border border-purple-200 dark:border-purple-800 rounded-lg p-3 space-y-2 bg-purple-50/50 dark:bg-purple-950/20">
                  <div className="flex items-center gap-2">
                    <Badge variant="purple" className="text-sm">{t("collab_complete_label")}</Badge>
                    <span className="text-sm text-muted-foreground ml-auto">
                      {(state.collabComplete.totalDurationMs / 1000).toFixed(1)}s
                    </span>
                  </div>
                  <div className="text-sm font-medium">{state.collabComplete.summary}</div>
                  <div className="text-sm text-muted-foreground">
                    {t("collab_complete", "")} {state.collabComplete.agents.length} {t("collab_participating")}
                  </div>
                </div>
              )}

              {state.results.length === 0 && !state.collabComplete && (
                <div className="flex items-center justify-center h-32 text-sm text-muted-foreground">
                  {t("collab_not_complete")}
                </div>
              )}
            </div>
          )}
        </ScrollArea>
      </Tabs>
    </div>
  )
}
