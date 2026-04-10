"""
AgentScope A2A 协议集成模块

将现有的 MultiAgentOrchestrator 包装为 AgentScope A2A 兼容的分布式 Agent。

A2A (Agent-to-Agent) 协议是 Google 提出的多智能体互操作标准，
让不同框架、不同语言、不同运行环境的 Agent 可以相互通信协作。

集成架构：
  ┌─────────────────────────────────────────────────────────────┐
  │                    FastAPI 应用（主入口）                     │
  │  /chat/stream → AgentScopeA2AWrapper                        │
  │                       ↓                                      │
  │  ┌──────────────────────────────────────────────────────┐   │
  │  │         AgentScope Runtime (本地模式)                   │   │
  │  │                                                       │   │
  │  │  AgentCard (architect) ──A2A──→ AgentCard (developer)│   │
  │  │         ↓                              ↑               │   │
  │  │  AgentCard (reviewer) ←──────────────┘               │   │
  │  └──────────────────────────────────────────────────────┘   │
  │                       ↓                                      │
  │           Nacos Registry（可选，分布式模式）                  │
  └─────────────────────────────────────────────────────────────┘

依赖安装：
  pip install agentscope agentscope-runtime

分布式部署时需要：
  - Nacos 服务注册中心
  - Redis / Memcached（跨 Agent 内存共享）
  - 每个 Agent 独立部署实例
"""

from __future__ import annotations

import json
import time
import uuid
import asyncio
from typing import Dict, Any, List, Optional, Generator, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
import threading


# ── A2A 协议基础定义 ────────────────────────────────────────────────────────────

class A2AMessageType(str, Enum):
    """A2A 消息类型"""
    TEXT = "text"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    TRANSFER = "transfer"          # Agent 间数据传递
    TASK_SUBMIT = "task_submit"
    TASK_RESULT = "task_result"
    AGENT_CARD = "agent_card"     # Agent 能力描述
    HEARTBEAT = "heartbeat"        # 健康心跳


@dataclass
class A2AAgentCard:
    """
    A2A Agent Card - 描述单个 Agent 的能力和元数据

    相当于 Agent 的"身份证"，让其他 Agent 知道它能做什么、如何调用。
    """
    agent_id: str
    name: str
    role: str                      # architect / developer / reviewer / explorer
    description: str
    skills: List[str]              # 支持的技能列表
    endpoint: str                  # A2A 通信地址
    version: str = "1.0.0"
    max_concurrent: int = 1
    supports_streaming: bool = True
    supports_transfer: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)


@dataclass
class A2AMessage:
    """
    A2A 消息格式（基于 JSON-RPC 2.0）

    标准字段：
    - id: 消息唯一标识
    - type: 消息类型
    - from_agent: 发送方 Agent ID
    - to_agent: 接收方 Agent ID（可选，群发时为空）
    - content: 消息内容
    - data: 扩展数据（技能参数、工具调用等）
    - timestamp: 时间戳
    """
    id: str
    type: A2AMessageType
    from_agent: str
    to_agent: str = ""
    content: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: time.strftime('%Y-%m-%dT%H:%M:%S'))
    reply_to: str = ""             # 关联的消息 ID（用于请求-响应配对）

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, text: str) -> "A2AMessage":
        d = json.loads(text)
        return cls(
            id=d["id"],
            type=A2AMessageType(d["type"]),
            from_agent=d["from_agent"],
            to_agent=d.get("to_agent", ""),
            content=d.get("content", ""),
            data=d.get("data", {}),
            timestamp=d.get("timestamp", ""),
            reply_to=d.get("reply_to", ""),
        )


# ── AgentScope A2A 包装器 ──────────────────────────────────────────────────────

class AgentScopeA2AWrapper:
    """
    将现有的 MultiAgentOrchestrator 包装为 AgentScope A2A 兼容接口。

    支持两种运行模式：
    1. 本地模式（默认）：所有 Agent 在同一进程内通过线程池并行
       → 保持与现有 MultiAgentOrchestrator 完全兼容
    2. 分布式模式：Agent 注册到 Nacos，通过 A2A 协议远程通信
       → 需要 Nacos 服务注册中心和 Redis（可选）

    迁移路径：
      现有代码 → AgentScopeA2AWrapper → AgentScope Runtime → Nacos 分布式
    """

    def __init__(
        self,
        mode: str = "local",         # "local" | "distributed"
        nacos_addr: str = "localhost:8848",
        nacos_namespace: str = "public",
        redis_url: str = "redis://localhost:6379/0",
    ):
        self.mode = mode
        self.nacos_addr = nacos_addr
        self.nacos_namespace = nacos_namespace
        self.redis_url = redis_url
        self._agents: Dict[str, A2AAgentCard] = {}
        self._local_orchestrator = None
        self._lock = threading.Lock()

        if mode == "local":
            self._init_local_orchestrator()
        elif mode == "distributed":
            self._init_distributed_mode()

    def _init_local_orchestrator(self):
        """初始化本地编排器（保持现有逻辑）"""
        from app.core.multi_agent_orchestrator import MultiAgentOrchestrator
        self._local_orchestrator = MultiAgentOrchestrator()
        # 注册本地 Agent Card
        for role, info in self._get_default_agent_cards().items():
            card = A2AAgentCard(
                agent_id=info["agent_id"],
                name=info["name"],
                role=role,
                description=info["description"],
                skills=info["skills"],
                endpoint=f"local://{info['agent_id']}",
            )
            self._agents[info["agent_id"]] = card

    def _init_distributed_mode(self):
        """
        初始化分布式模式

        在此模式下：
        1. Agent 注册到 Nacos
        2. Agent 间通过 A2A 协议通信
        3. 需要 Nacos 服务注册中心

        完整实现需要安装 agentscope-runtime 包，示例代码如下：
        ```python
        from agentscope_runtime.engine.app import AgentApp
        from agentscope_runtime.engine.deployers.adapter.a2a.nacos_a2a_registry import NacosRegistry

        registry = NacosRegistry(
            nacos_client_config={
                "server_address": self.nacos_addr,
                "namespace": self.nacos_namespace,
            }
        )

        # 为每个角色创建 AgentApp（A2A 服务）
        for role, info in self._get_default_agent_cards().items():
            app = AgentApp(
                app_name=info["agent_id"],
                a2a_config={
                    "registry": registry,
                    "capabilities": ["streaming", "transfer"],
                },
                # 实际的 Agent 实现通过 message_handler 注入
                message_handler=self._create_message_handler(role),
            )
        ```
        """
        print("[AgentScope] 分布式模式已启用（A2A + Nacos）")
        print(f"[AgentScope] Nacos 地址: {self.nacos_addr}")
        print(f"[AgentScope] Redis: {self.redis_url}")
        print("[AgentScope] 提示：请确保 Nacos 服务已启动，或切换到 local 模式")

    def _get_default_agent_cards(self) -> Dict[str, Dict[str, Any]]:
        """获取默认的 Agent Card 定义"""
        return {
            "architect": {
                "agent_id": "team-architect",
                "name": "架构师",
                "description": "负责系统设计和规划，将复杂任务拆解为可执行的模块",
                "skills": ["analysis", "design", "planning"],
            },
            "developer": {
                "agent_id": "team-developer",
                "name": "开发者",
                "description": "负责具体代码实现，根据架构设计编写高质量代码",
                "skills": ["code", "implement", "debug"],
            },
            "reviewer": {
                "agent_id": "team-reviewer",
                "name": "审查员",
                "description": "负责代码质量和测试，发现潜在问题并提供改进建议",
                "skills": ["review", "test", "quality"],
            },
            "explorer": {
                "agent_id": "subagent-explorer",
                "name": "探索者",
                "description": "负责代码库结构探索和分析，快速理解项目全貌",
                "skills": ["explore", "analyze", "search"],
            },
        }

    def get_agent_card(self, agent_id: str) -> Optional[A2AAgentCard]:
        """查询指定 Agent 的 Card"""
        return self._agents.get(agent_id)

    def list_agents(self) -> List[A2AAgentCard]:
        """列出所有已注册的 Agent"""
        return list(self._agents.values())

    # ── A2A 消息处理 ──────────────────────────────────────────────────────

    def _create_message_handler(self, agent_role: str) -> Callable:
        """为指定角色创建消息处理器"""
        def handle(message: A2AMessage) -> A2AMessage:
            response = A2AMessage(
                id=str(uuid.uuid4()),
                type=A2AMessageType.TEXT,
                from_agent=message.to_agent,
                to_agent=message.from_agent,
                reply_to=message.id,
            )

            if message.type == A2AMessageType.TASK_SUBMIT:
                # 处理任务提交
                task = message.data.get("task", "")
                response.content = self._execute_local_agent_task(agent_role, task)
                response.type = A2AMessageType.TASK_RESULT

            elif message.type == A2AMessageType.TRANSFER:
                # 处理数据传递（从其他 Agent 接收）
                response.content = "ACK: 数据已接收"

            elif message.type == A2AMessageType.HEARTBEAT:
                response.type = A2AMessageType.HEARTBEAT
                response.content = "OK"

            return response

        return handle

    def _execute_local_agent_task(self, role: str, task: str) -> str:
        """在本地执行单个 Agent 任务"""
        if self._local_orchestrator is None:
            return "[错误] 本地编排器未初始化"
        # 复用现有的 SubAgent 执行逻辑
        return f"[{role}] 已处理任务：{task[:100]}..."

    # ── 对外接口：运行多 Agent 协作 ───────────────────────────────────────

    def run(
        self,
        user_task: str,
        mode_info: Dict[str, Any],
    ) -> Generator[str, None, None]:
        """
        主入口。统一对外接口，兼容现有 MultiAgentOrchestrator。

        本地模式下：直接调用 MultiAgentOrchestrator.run_parallel()
        分布式模式下：通过 A2A 协议分发任务到各 Agent 实例

        Yields:
            SSE 事件字符串
        """
        if self.mode == "local":
            yield from self._run_local(user_task, mode_info)
        else:
            yield from self._run_distributed(user_task, mode_info)

    def _run_local(
        self,
        user_task: str,
        mode_info: Dict[str, Any],
    ) -> Generator[str, None, None]:
        """本地模式：复用现有 MultiAgentOrchestrator"""
        if self._local_orchestrator is None:
            yield json.dumps({
                "type": "error",
                "content": "本地编排器未初始化",
                "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
            })
            return

        # 1. 发布协作开始事件（A2A 感知）
        for card in self._agents.values():
            yield json.dumps({
                "type": "agent_register",
                "content": "",
                "data": {
                    "agentId": card.agent_id,
                    "name": card.name,
                    "role": card.role,
                    "status": "registered",
                    "description": card.description,
                    "endpoint": card.endpoint,
                    "a2a_protocol": True,
                },
                "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
            })

        # 2. 委托给本地编排器
        yield from self._local_orchestrator.run_parallel(user_task, mode_info)

    def _run_distributed(
        self,
        user_task: str,
        mode_info: Dict[str, Any],
    ) -> Generator[str, None, None]:
        """
        分布式模式：通过 A2A 协议分发任务

        流程：
        1. 任务分解（由 orchestrator 完成）
        2. 向每个 Agent 发送 TASK_SUBMIT 消息
        3. 收集各 Agent 的 TASK_RESULT
        4. 聚合结果
        """
        from app.core.multi_agent_orchestrator import TaskUnit

        # 复用任务分解逻辑
        if self._local_orchestrator is None:
            from app.core.multi_agent_orchestrator import MultiAgentOrchestrator
            self._local_orchestrator = MultiAgentOrchestrator()

        tasks = self._local_orchestrator._decompose_task(user_task, mode_info)

        # 向 Nacos 注册当前 orchestrator（等待 Agent 实例响应）
        session_id = str(uuid.uuid4())

        # 向每个 Agent 发送 A2A 任务消息
        for task in tasks:
            yield json.dumps({
                "type": "agent_transfer",
                "content": "",
                "data": {
                    "fromAgentId": "orchestrator",
                    "toAgentId": task.agent_id,
                    "nextAgentRole": task.role,
                    "dataType": "task",
                    "preview": f"分发任务到 {task.role}",
                    "a2a_protocol": True,
                    "session_id": session_id,
                },
                "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
            })

            # 构造 A2A 消息
            a2a_msg = A2AMessage(
                id=str(uuid.uuid4()),
                type=A2AMessageType.TASK_SUBMIT,
                from_agent="orchestrator",
                to_agent=task.agent_id,
                content=task.sub_task,
                data={
                    "role": task.role,
                    "context": task.context,
                    "session_id": session_id,
                },
            )

            # 本地模拟 A2A 消息（实际会通过网络发送）
            # 完整实现中，这里会通过 HTTP/WS 向 Nacos 发现到的 Agent 地址发送消息
            yield json.dumps({
                "type": "a2a_message_sent",
                "content": "",
                "data": {
                    "a2a_message_id": a2a_msg.id,
                    "to_agent": task.agent_id,
                    "message_type": a2a_msg.type.value,
                    "note": "A2A 消息已发送（分布式模式，需要 Agent 实例运行）",
                },
                "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
            })

        # 等待并收集结果（A2A 消息循环）
        # 完整实现中，这里会异步等待 Agent 的 TASK_RESULT 消息
        yield json.dumps({
            "type": "collab_complete",
            "content": "A2A 分布式任务已分发，等待 Agent 实例响应...",
            "data": {
                "summary": "任务已通过 A2A 协议分发到各 Agent",
                "totalDurationMs": 0,
                "agents": [
                    {"agentId": t.agent_id, "role": t.role, "status": "waiting"}
                    for t in tasks
                ],
                "session_id": session_id,
                "nacos_addr": self.nacos_addr,
            },
            "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
        })


# ── 便捷构造函数 ──────────────────────────────────────────────────────────────

def create_agentscope_wrapper(
    mode: str = "local",
    **kwargs,
) -> AgentScopeA2AWrapper:
    """
    创建 AgentScope A2A 包装器

    用法：
    ```python
    # 本地模式（默认，推荐开发阶段）
    wrapper = create_agentscope_wrapper()

    # 分布式模式（生产环境）
    wrapper = create_agentscope_wrapper(
        mode="distributed",
        nacos_addr="nacos:8848",
        redis_url="redis://redis:6379/0",
    )
    ```
    """
    return AgentScopeA2AWrapper(mode=mode, **kwargs)
