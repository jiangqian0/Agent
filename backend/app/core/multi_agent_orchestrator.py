"""
MultiAgentOrchestrator - 多 Agent 编排器。

负责在 SUB_AGENT 或 TEAM 模式下：
1. 将用户任务分解为多个子任务
2. 创建并并行调度 SubAgent 实例
3. 处理 Agent 间数据传递（agent_transfer 事件）
4. 聚合各 Agent 结果为最终回复
5. 通过 yield_fn 实时推送 SSE 事件到前端
"""

import json
import time
import uuid
import asyncio
import concurrent.futures
from dataclasses import dataclass
from typing import Generator, Optional, Dict, Any, List, Callable
from enum import Enum

from app.core.sub_agent import SubAgent, SubAgentResult, ROLE_PROMPTS


class CollabMode(Enum):
    SUB_AGENT = "sub_agent"   # 并行子任务模式
    TEAM = "team"            # 流水线团队模式


@dataclass
class TaskUnit:
    """单个子任务单元"""
    agent_id: str
    role: str
    sub_task: str
    context: Optional[Dict] = None


@dataclass
class AgentState:
    """追踪单个 Agent 的运行状态"""
    agent_id: str
    role: str
    status: str  # registered | running | waiting | complete | error
    current_task: str = ""
    output: str = ""
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    result: Optional[SubAgentResult] = None


class MultiAgentOrchestrator:
    """
    多 Agent 并行编排器。

    SUB_AGENT 模式：所有 SubAgent 同时启动，各自独立处理一个子任务，
                    最终聚合所有结果。

    TEAM 模式：按角色流水线执行，后一个 Agent 接收前一个的输出作为上下文，
               形成 architect → developer → reviewer 的协作链。
    """

    def __init__(
        self,
        model: str = "deepseek-chat",
        max_concurrent: int = 4,
        team_timeout: int = 180,
    ):
        self.model = model
        self.max_concurrent = max_concurrent
        self.team_timeout = team_timeout
        self._agents: Dict[str, SubAgent] = {}
        self._states: Dict[str, AgentState] = {}
        self._interrupted = False
        self._results: Dict[str, SubAgentResult] = {}

    def interrupt(self):
        """中断所有 SubAgent"""
        self._interrupted = True
        for agent in self._agents.values():
            agent.interrupt()

    def _now(self) -> str:
        return time.strftime('%Y-%m-%dT%H:%M:%S')

    # ── 任务分解 ─────────────────────────────────────────────────────────

    def _decompose_sub_agent_mode(
        self,
        user_task: str,
        mode_selection: Dict[str, Any],
    ) -> List[TaskUnit]:
        """SUB_AGENT 模式：将任务按模块/文件维度拆分"""
        suggested = mode_selection.get("suggested_sub_agents", [])
        tasks = []

        if suggested:
            role_map = {
                "explorer": "explorer",
                "developer": "developer",
                "reviewer": "reviewer",
                "documenter": "documenter",
                "general": "general",
            }
            for i, suggestion in enumerate(suggested[:self.max_concurrent]):
                # 格式: "explorer - 代码结构探索" 或 "explorer"
                parts = suggestion.split(" - ")
                role_key = parts[0].strip()
                role = role_map.get(role_key, "general")
                task_desc = parts[1] if len(parts) > 1 else f"子任务 {i + 1}"

                # 将主任务按模块拆分给每个 agent
                sub_task = f"用户原始任务：{user_task}\n\n请专注于以下子任务：{task_desc}"
                tasks.append(TaskUnit(
                    agent_id=f"subagent-{i + 1}",
                    role=role,
                    sub_task=sub_task,
                    context={"shared_context": user_task},
                ))
        else:
            # 默认：按探索 + 开发 + 审查三阶段处理
            tasks.append(TaskUnit(
                agent_id="subagent-1",
                role="explorer",
                sub_task=f"探索并分析以下任务需求：{user_task}",
                context=None,
            ))
            tasks.append(TaskUnit(
                agent_id="subagent-2",
                role="developer",
                sub_task=f"根据分析结果实现代码：{user_task}",
                context={"input_from_previous": "[等待 explorer 结果]"},
            ))

        return tasks[:self.max_concurrent]

    def _decompose_team_mode(
        self,
        user_task: str,
        mode_selection: Dict[str, Any],
    ) -> List[TaskUnit]:
        """TEAM 模式：按角色流水线分解"""
        team_members = mode_selection.get("team_members", [])

        if team_members:
            tasks = []
            for i, member in enumerate(team_members[:self.max_concurrent]):
                role = member.get("agent_type", "general-purpose")
                # 映射 agent_type 到内部 role key
                role_key_map = {
                    "planner": "architect",
                    "developer": "developer",
                    "reviewer": "reviewer",
                    "general-purpose": "general",
                }
                role = role_key_map.get(role, "general")
                tasks.append(TaskUnit(
                    agent_id=f"team-{member.get('name', role)}",
                    role=role,
                    sub_task=user_task,
                    context={"constraints": member.get("description", "")},
                ))
        else:
            # 默认团队：架构师 → 开发者 → 审查员
            tasks = [
                TaskUnit(
                    agent_id="team-architect",
                    role="architect",
                    sub_task=user_task,
                    context={"constraints": "专注于系统设计和架构规划"},
                ),
                TaskUnit(
                    agent_id="team-developer",
                    role="developer",
                    sub_task=user_task,
                    context={"input_from_previous": "[等待 architect 设计文档]"},
                ),
                TaskUnit(
                    agent_id="team-reviewer",
                    role="reviewer",
                    sub_task=user_task,
                    context={"input_from_previous": "[等待 developer 实现代码]"},
                ),
            ]

        return tasks[:self.max_concurrent]

    def _decompose_task(
        self,
        user_task: str,
        mode_info: Dict[str, Any],
    ) -> List[TaskUnit]:
        """根据模式类型分发到对应分解策略"""
        mode = mode_info.get("mode", "sub_agent")
        if mode == "team":
            return self._decompose_team_mode(user_task, mode_info)
        else:
            return self._decompose_sub_agent_mode(user_task, mode_info)

    # ── 单个 SubAgent 执行（在独立线程中运行）────────────────────────────

    def _run_single_agent(
        self,
        task_unit: TaskUnit,
    ) -> List[str]:
        """在独立线程中运行单个 SubAgent，yield SSE 事件字符串列表"""
        agent = SubAgent(
            agent_id=task_unit.agent_id,
            role=task_unit.role,
            model=self.model,
            max_iterations=3,
        )
        self._agents[task_unit.agent_id] = agent

        self._states[task_unit.agent_id] = AgentState(
            agent_id=task_unit.agent_id,
            role=task_unit.role,
            status="running",
            current_task=task_unit.sub_task[:100],
            started_at=time.time(),
        )

        events = []
        for item in agent.run(task_unit.sub_task, task_unit.context):
            if isinstance(item, SubAgentResult):
                self._results[task_unit.agent_id] = item
                self._states[task_unit.agent_id].status = "complete"
                self._states[task_unit.agent_id].result = item
                self._states[task_unit.agent_id].completed_at = time.time()
                self._states[task_unit.agent_id].output = item.output
            else:
                events.append(item)
                # 同步状态
                try:
                    data = json.loads(item)
                    if data.get("type") == "agent_status":
                        status_data = data.get("data", {})
                        state = self._states.get(task_unit.agent_id)
                        if state:
                            state.status = status_data.get("status", state.status)
                except (json.JSONDecodeError, TypeError):
                    pass

        return events

    # ── 核心并行执行入口 ─────────────────────────────────────────────────

    def run_parallel(
        self,
        user_task: str,
        mode_info: Dict[str, Any],
    ) -> Generator[str, None, None]:
        """
        主入口。并行执行所有 SubAgent，yield SSE 事件字符串。
        替代 run_stream 中的 ReAct 循环。
        """
        start_time = time.time()

        # 1. 任务分解
        tasks = self._decompose_task(user_task, mode_info)

        # 2. 并行调度（使用线程池，asyncio 在 FastAPI 同步上下文中更复杂）
        with concurrent.futures.ThreadPoolExecutor(
            max_workers=min(len(tasks), self.max_concurrent)
        ) as executor:
            futures = {
                executor.submit(self._run_single_agent, task): task
                for task in tasks
            }

            # 收集所有事件（按完成顺序产出）
            all_events: List[str] = []
            agent_outputs: Dict[str, str] = {}

            # 等待所有任务完成
            for future in concurrent.futures.as_completed(futures):
                task = futures[future]
                try:
                    events = future.result()
                    all_events.extend(events)
                    if task.agent_id in self._results:
                        agent_outputs[task.agent_id] = (
                            self._results[task.agent_id].output
                        )
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    error_event = json.dumps({
                        "type": "error",
                        "content": f"[Orchestrator] Agent {task.agent_id} 执行异常: {e}",
                        "data": {
                            "agentId": task.agent_id,
                            "status": "error",
                            "error": str(e),
                        },
                        "timestamp": self._now(),
                    })
                    all_events.append(error_event)

        # 3. TEAM 模式：在相邻 Agent 之间插入 agent_transfer 事件
        if mode_info.get("mode") == "team" and len(tasks) > 1:
            all_events = self._inject_transfer_events(all_events, tasks, agent_outputs)

        # 4. 产出所有收集到的事件
        for event in all_events:
            yield event

        # 5. 聚合结果并产出 collab_complete
        aggregated = self._aggregate_results(agent_outputs, start_time)
        yield json.dumps({
            "type": "collab_complete",
            "content": aggregated["summary"],
            "data": aggregated,
            "timestamp": self._now(),
        }) + "\n"

    # ── Agent 间数据传递 ────────────────────────────────────────────────

    def _inject_transfer_events(
        self,
        events: List[str],
        tasks: List[TaskUnit],
        outputs: Dict[str, str],
    ) -> List[str]:
        """
        TEAM 模式下，在相邻 Agent 之间注入 agent_transfer 事件。
        events 中的 agent_result 按 agent_id 出现顺序排列。
        """
        # 构建任务顺序
        ordered_ids = [t.agent_id for t in tasks]

        # 从 events 中提取 agent_result 的顺序
        result_order = []
        for event_str in events:
            try:
                ev = json.loads(event_str)
                if ev.get("type") == "agent_result":
                    aid = ev.get("data", {}).get("agentId")
                    if aid and aid not in result_order:
                        result_order.append(aid)
            except:
                continue

        # 按结果出现顺序，在相邻 Agent 间插入 transfer 事件
        inserted_events: List[str] = []
        transfer_idx = 0

        for i, event_str in enumerate(events):
            inserted_events.append(event_str)

            ev_data = {}
            try:
                ev_data = json.loads(event_str)
            except:
                pass

            # 在 agent_result 之后插入向下一个 Agent 的 transfer 事件
            if ev_data.get("type") == "agent_result":
                aid = ev_data.get("data", {}).get("agentId")
                if aid in result_order:
                    pos = result_order.index(aid)
                    if pos < len(result_order) - 1:
                        next_aid = result_order[pos + 1]
                        next_task = next((t for t in tasks if t.agent_id == next_aid), None)
                        output = outputs.get(aid, "")
                        preview = output[:150] + ("..." if len(output) > 150 else "")

                        # 推测数据类型
                        data_type = "summary"
                        if "架构" in output or "设计" in output:
                            data_type = "spec"
                        elif "代码" in output or "实现" in output:
                            data_type = "code"
                        elif "审查" in output or "建议" in output:
                            data_type = "review"

                        inserted_events.append(json.dumps({
                            "type": "agent_transfer",
                            "content": f"数据从 {aid} 传递到 {next_aid}",
                            "data": {
                                "fromAgentId": aid,
                                "toAgentId": next_aid,
                                "nextAgentRole": next_task.role if next_task else "unknown",
                                "dataType": data_type,
                                "preview": preview,
                                "fullContent": output,
                            },
                            "timestamp": self._now(),
                        }) + "\n")
                        transfer_idx += 1

        return inserted_events

    # ── 结果聚合 ────────────────────────────────────────────────────────

    def _aggregate_results(
        self,
        outputs: Dict[str, str],
        start_time: float,
    ) -> Dict[str, Any]:
        """将多个 SubAgent 的输出聚合成最终回复"""
        total_duration_ms = (time.time() - start_time) * 1000

        if not outputs:
            return {
                "aggregatedResult": "（无有效输出）",
                "summary": "所有 Agent 均未产生有效结果",
                "totalDurationMs": round(total_duration_ms, 1),
                "agents": [],
            }

        # 按 agent_id 排序，保持展示一致性
        sorted_outputs = sorted(outputs.items(), key=lambda x: x[0])

        agent_summaries = []
        for agent_id, output in sorted_outputs:
            role = self._results.get(agent_id, None)
            agent_summaries.append({
                "agentId": agent_id,
                "role": role.role if role else "unknown",
                "summary": output[:200] + ("..." if len(output) > 200 else ""),
                "fullContent": output,
                "durationMs": round(role.duration_ms, 1) if role else 0,
            })

        # 合并所有输出
        combined = "\n\n---\n\n".join(
            f"**{aid}**:\n{output[:1000]}"
            for aid, output in sorted_outputs
        )

        return {
            "aggregatedResult": combined,
            "summary": f"多 Agent 协作完成，共 {len(outputs)} 个 Agent 参与，耗时 {total_duration_ms / 1000:.1f} 秒",
            "totalDurationMs": round(total_duration_ms, 1),
            "agents": agent_summaries,
        }
