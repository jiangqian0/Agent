"""
Agent 标准化协议定义 (Protocols)。

本模块定义了 AI Agent 系统的核心接口协议，
确保主 Agent、SubAgent、Orchestrator 等组件遵循统一标准。

协议设计原则：
1. 使用 Python Protocol（结构化子类型）而非 ABC，保持灵活性
2. 提供静态类型检查支持
3. 所有接口附带详细文档字符串
4. 数据结构使用 dataclass，确保一致性

参考文档：docs/agent-architecture-standard.md
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from abc import ABC
from typing import (
    Protocol, 
    AsyncIterator, 
    Dict, 
    Any, 
    Optional, 
    List, 
    Callable,
    runtime_checkable,
    Iterator,
    Generator,
    Union,
)
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime


# ═══════════════════════════════════════════════════════════════════════════════
# 第一部分：枚举与常量
# ═══════════════════════════════════════════════════════════════════════════════

class AgentStatus(Enum):
    """
    Agent 生命周期状态。
    
    状态流转图：
    
        IDLE → THINKING → TOOL_CALLING → WAITING_CONFIRM → THINKING
         ↑                    ↓
         └────────────────────┘
              （重置）
    """
    IDLE = "idle"                      # 空闲/未启动
    THINKING = "thinking"               # 推理中
    TOOL_CALLING = "tool_calling"       # 调用工具中
    WAITING_CONFIRM = "waiting_confirm" # 等待用户确认
    WAITING_MODE_CONFIRM = "waiting_mode_confirm"  # 等待模式确认
    RUNNING = "running"                 # 运行中（SubAgent 专用）
    COMPLETE = "complete"              # 完成
    ERROR = "error"                    # 错误
    INTERRUPTED = "interrupted"         # 被中断


class CollabMode(Enum):
    """多 Agent 协作模式"""
    SUB_AGENT = "sub_agent"   # 并行子任务模式
    TEAM = "team"            # 流水线团队模式
    SINGLE = "single"        # 单 Agent 模式


class ToolProvider(Enum):
    """工具提供者类型"""
    SKILL = "skill"    # 技能系统
    MCP = "mcp"       # MCP 协议
    NATIVE = "native"  # 原生内置


class HookPoint(Enum):
    """Hook 执行点"""
    BEFORE_EXECUTE = "before_execute"
    AFTER_EXECUTE = "after_execute"
    AROUND_EXECUTE = "around_execute"
    ON_ERROR = "on_error"


# ═══════════════════════════════════════════════════════════════════════════════
# 第二部分：数据结构
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class AgentMessage:
    """
    统一消息格式。
    
    所有 Agent 间、Agent 与前端的消息均遵循此格式。
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "message"
    sender: str = "agent"
    timestamp: str = field(default_factory=lambda: time.strftime('%Y-%m-%dT%H:%M:%S'))
    content: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    reply_to: Optional[str] = None

    def to_json(self) -> str:
        """序列化为 JSON 字符串"""
        return json.dumps({
            "id": self.id,
            "type": self.type,
            "sender": self.sender,
            "timestamp": self.timestamp,
            "content": self.content,
            "data": self.data,
            "metadata": self.metadata,
            "reply_to": self.reply_to,
        })

    @classmethod
    def from_json(cls, json_str: str) -> "AgentMessage":
        """从 JSON 字符串反序列化"""
        data = json.loads(json_str)
        return cls(**data)


@dataclass
class ConfirmRequest:
    """
    确认请求标准数据结构。
    
    用于危险命令、模式选择等需要用户确认的场景。
    """
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    confirm_type: str = "tool"  # "tool" | "mode"
    content: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    timeout_seconds: int = 120

    def to_event(self) -> str:
        """转换为 SSE 事件字符串"""
        return json.dumps({
            "type": "needs_confirmation" if self.confirm_type == "tool" else "mode_selection",
            "content": self.content,
            "data": self.data,
            "timestamp": self.created_at.strftime('%Y-%m-%dT%H:%M:%S'),
        })


@dataclass
class ConfirmResponse:
    """确认响应标准数据结构"""
    request_id: str
    approved: bool
    result: Optional[Dict[str, Any]] = None
    skipped: bool = False
    error: Optional[str] = None


@dataclass
class ToolSpec:
    """
    工具规范。
    
    统一工具注册格式。
    """
    name: str
    description: str
    provider: ToolProvider = ToolProvider.SKILL
    danger_level: str = "safe"  # "safe" | "caution" | "dangerous"
    schema: Optional[Dict[str, Any]] = None
    executor: Optional[Callable] = None
    
    # MCP 专用字段
    mcp_server: Optional[str] = None
    mcp_tool_name: Optional[str] = None


@dataclass
class SubAgentResult:
    """
    SubAgent 执行结果。
    
    多 Agent 协作完成后返回的标准结果格式。
    """
    agent_id: str
    role: str
    status: str = "complete"  # "complete" | "error" | "timeout"
    output: str = ""
    summary: str = ""
    duration_ms: float = 0.0
    error: Optional[str] = None


@dataclass
class AgentState:
    """
    Agent 运行状态快照。
    
    用于监控和调试。
    """
    agent_id: str
    role: str
    status: AgentStatus = AgentStatus.IDLE
    current_task: str = ""
    output: str = ""
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    result: Optional[SubAgentResult] = None
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "agentId": self.agent_id,
            "role": self.role,
            "status": self.status.value,
            "currentTask": self.current_task,
            "output": self.output[:500] if self.output else "",
            "startedAt": datetime.fromtimestamp(self.started_at).isoformat() if self.started_at else None,
            "completedAt": datetime.fromtimestamp(self.completed_at).isoformat() if self.completed_at else None,
            "error": self.error,
        }


@dataclass
class SharedContext:
    """
    多 Agent 共享上下文。
    
    在多 Agent 协作时，所有 SubAgent 共享此上下文。
    """
    task_goal: str = ""
    shared_memory: List[Any] = field(default_factory=list)
    tool_pool: Dict[str, ToolSpec] = field(default_factory=dict)
    session_summary: str = ""
    current_phase: str = "planning"
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)


# ═══════════════════════════════════════════════════════════════════════════════
# 第三部分：核心协议（Protocols）
# ═══════════════════════════════════════════════════════════════════════════════

@runtime_checkable
class IAgent(Protocol):
    """
    Agent 基类协议。
    
    定义所有 Agent 必须实现的核心属性和方法。
    
    采用 Protocol（结构化子类型）而非 ABC，
    以保持灵活性同时提供静态类型检查支持。
    
    属性：
        name: Agent 名称
        role: Agent 角色描述
        status: 当前运行状态
        tools: 可用工具列表
        memory: 记忆管理器实例
    """

    @property
    def name(self) -> str:
        """Agent 名称"""
        ...

    @property
    def role(self) -> str:
        """Agent 角色描述"""
        ...

    @property
    def status(self) -> AgentStatus:
        """当前运行状态"""
        ...

    @property
    def tools(self) -> List[str]:
        """可用工具列表"""
        ...

    @property
    def current_session_id(self) -> Optional[str]:
        """当前会话 ID"""
        ...

    def interrupt(self) -> None:
        """
        打断当前任务。
        
        设置中断标志，使 Agent 尽快停止当前工作。
        子类实现应支持在下次 yield 点检查此标志。
        """
        ...

    def reset_interrupt(self) -> None:
        """
        重置中断标志。
        
        在重新开始新任务前调用。
        """
        ...

    def run(self, user_task: str) -> Dict[str, Any]:
        """
        同步执行任务。
        
        Args:
            user_task: 用户输入的任务描述
            
        Returns:
            执行结果字典，包含：
            - success: bool
            - response: str
            - iterations: int
            - thoughts: list[str]
            - actions: list[str]
            - tool_result: str
            - needs_confirmation: bool
            - confirmation_info: dict | None
            - error: str | None
        """
        ...

    def run_stream(self, user_task: str) -> Generator[str, None, None]:
        """
        流式执行任务，yield SSE 事件字符串。
        
        这是推荐的主要执行入口，支持：
        - 实时流式输出思考过程
        - 工具调用状态推送
        - 模式选择确认交互
        - 多 Agent 协作事件
        
        Args:
            user_task: 用户输入的任务描述
            
        Yields:
            SSE 格式的事件字符串，JSON 序列化后以换行符结尾
        """
        ...


@runtime_checkable
class ISubAgent(Protocol):
    """
    SubAgent 协议。
    
    轻量级子智能体，拥有独立角色定义，
    复用主 Agent 的工具池，在独立循环中运行。
    """

    @property
    def agent_id(self) -> str:
        """唯一标识符"""
        ...

    @property
    def role(self) -> str:
        """角色类型：architect | developer | reviewer | explorer | documenter | general"""
        ...

    @property
    def status(self) -> AgentStatus:
        """当前状态"""
        ...

    def interrupt(self) -> None:
        """中断子任务执行"""
        ...

    def run(
        self, 
        sub_task: str, 
        context: Optional[Dict[str, Any]] = None
    ) -> Generator[str, None, SubAgentResult]:
        """
        执行子任务。
        
        Args:
            sub_task: 子任务描述
            context: 可选的上下文字典，可能包含：
                - shared_context: 共享上下文
                - input_from_previous: 前序 Agent 输出
                - constraints: 约束条件
                
        Yields:
            SSE 事件字符串序列，最后一个为 SubAgentResult
        """
        ...


@runtime_checkable
class IOrchestrator(Protocol):
    """
    Orchestrator 协议。
    
    负责多 Agent 场景下的：
    - 任务分解与分发
    - SubAgent 生命周期管理
    - Agent 间上下文传递
    - 结果聚合与汇总
    """

    def run_parallel(
        self,
        user_task: str,
        mode_info: Dict[str, Any]
    ) -> Generator[str, None, None]:
        """
        并行执行模式入口。
        
        Args:
            user_task: 用户原始任务
            mode_info: 模式信息字典，包含：
                - mode: "sub_agent" | "team" | "single"
                - suggested_sub_agents: list[str]
                - team_members: list[dict]
                - estimated_time_saved: str
                
        Yields:
            SSE 事件字符串，包括：
            - agent_register
            - agent_status
            - agent_transfer
            - agent_result
            - collab_complete
        """
        ...

    def interrupt(self) -> None:
        """中断所有 SubAgent"""
        ...

    def get_states(self) -> Dict[str, AgentState]:
        """获取所有 SubAgent 的当前状态"""
        ...


@runtime_checkable
class IModeSelector(Protocol):
    """
    模式选择器协议。
    
    负责分析任务特征，推荐合适的执行模式。
    """

    def analyze_task(
        self, 
        user_input: str, 
        context: Optional[Dict[str, Any]] = None
    ) -> "ModeSelection":
        """
        分析用户输入，推荐执行模式。
        
        Args:
            user_input: 用户输入文本
            context: 可选的上下文信息
            
        Returns:
            模式选择结果
        """
        ...

    def format_confirmation_message(self, selection: "ModeSelection") -> str:
        """
        格式化确认消息供前端显示。
        
        Args:
            selection: 模式选择结果
            
        Returns:
            格式化的确认消息文本
        """
        ...


@dataclass
class ModeSelection:
    """
    模式选择结果。
    
    由 ModeSelector 返回，描述推荐的执行模式。
    """
    mode: CollabMode
    confidence: float  # 0.0 - 1.0
    reason: str
    suggested_sub_agents: Optional[List[str]] = None
    team_members: Optional[List[Dict[str, Any]]] = None
    estimated_time_saved: Optional[str] = None


# ═══════════════════════════════════════════════════════════════════════════════
# 第四部分：异步状态管理器（待实现）
# ═══════════════════════════════════════════════════════════════════════════════

class AsyncStateManager:
    """
    异步状态管理器。
    
    替代原有的同步轮询模式，使用 asyncio.Event 实现事件驱动。
    
    使用示例：
    
        manager = AsyncStateManager()
        
        # 在 API 层，等待确认
        async def handle_confirm(confirm_response: ConfirmResponse):
            manager.resolve_confirm(confirm_response)
        
        # 在 Agent 中，等待确认
        async def agent_loop():
            request = ConfirmRequest(
                confirm_type="tool",
                content="确认执行危险命令?",
                data={"tool": "rm", "instruction": "-rf /"}
            )
            response = await manager.wait_for_confirm(request, timeout=120)
            
            if response.approved:
                # 执行危险命令
                pass
    
    当前状态：[待实现] 计划在重构第一阶段完成
    """

    def __init__(self):
        self._state = AgentStatus.IDLE
        self._confirm_event = asyncio.Event()
        self._interrupt_event = asyncio.Event()
        self._pending_confirm: Optional[ConfirmRequest] = None
        self._confirm_response: Optional[ConfirmResponse] = None
        
        self._state_listeners: List[Callable[[AgentStatus], None]] = []

    @property
    def state(self) -> AgentStatus:
        return self._state
    
    @state.setter
    def state(self, new_state: AgentStatus):
        old_state = self._state
        self._state = new_state
        for listener in self._state_listeners:
            listener(new_state)

    def add_state_listener(self, listener: Callable[[AgentStatus], None]):
        """添加状态变化监听器"""
        self._state_listeners.append(listener)

    async def wait_for_confirm(
        self, 
        request: ConfirmRequest,
        timeout: Optional[float] = None
    ) -> ConfirmResponse:
        """
        等待确认响应。
        
        使用 asyncio.Event 实现异步等待，不再阻塞线程。
        
        Args:
            request: 确认请求
            timeout: 超时时间（秒）
            
        Returns:
            确认响应
        """
        self._pending_confirm = request
        self._confirm_event.clear()
        
        try:
            if timeout:
                await asyncio.wait_for(
                    self._confirm_event.wait(),
                    timeout=timeout
                )
            else:
                await self._confirm_event.wait()
                
            return self._confirm_response
        except asyncio.TimeoutError:
            return ConfirmResponse(
                request_id=request.request_id,
                approved=False,
                skipped=True,
                error="confirm_timeout"
            )
        finally:
            self._pending_confirm = None

    def resolve_confirm(self, response: ConfirmResponse):
        """
        解决等待中的确认请求。
        
        由 API 层调用，触发 wait_for_confirm 返回。
        """
        self._confirm_response = response
        self._confirm_event.set()

    def request_interrupt(self):
        """请求中断"""
        self._interrupt_event.set()

    async def wait_for_interrupt(self):
        """等待中断信号"""
        await self._interrupt_event.wait()
        self._interrupt_event.clear()


# ═══════════════════════════════════════════════════════════════════════════════
# 第五部分：类型别名
# ═══════════════════════════════════════════════════════════════════════════════

# SSE 事件字符串
SSEEvent = str

# 工具参数
ToolParams = Dict[str, Any]

# 执行上下文
ExecutionContext = Dict[str, Any]

# Hook 处理函数
HookHandler = Callable[["HookContext"], "HookResult"]


@dataclass
class HookContext:
    """Hook 执行上下文"""
    agent_id: str
    tool_name: str
    params: ToolParams
    skill_name: Optional[str] = None
    session_id: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class HookResult:
    """Hook 执行结果"""
    proceed: bool = True
    modified_result: Any = None
    error: Optional[str] = None


@dataclass
class Hook:
    """Hook 定义"""
    name: str
    point: HookPoint
    handler: HookHandler
    description: str = ""
    skill_names: List[str] = field(default_factory=list)
    priority: int = 0


# ═══════════════════════════════════════════════════════════════════════════════
# 第六部分：SSE 事件工厂函数
# ═══════════════════════════════════════════════════════════════════════════════

def make_event(
    event_type: str,
    content: str = "",
    data: Optional[Dict[str, Any]] = None,
    **extra_fields
) -> str:
    """
    创建标准 SSE 事件字符串。
    
    Args:
        event_type: 事件类型（如 "thinking", "tool_call"）
        content: 事件内容
        data: 事件数据
        **extra_fields: 额外字段
        
    Returns:
        JSON 格式的 SSE 事件字符串（末尾带换行符）
        
    示例：
        event = make_event(
            "tool_call",
            data={"toolName": "file-write", "params": {"path": "a.txt"}}
        )
    """
    payload = {
        "type": event_type,
        "content": content,
        "data": data or {},
        "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
        **extra_fields
    }
    return json.dumps(payload) + "\n"


def make_thinking_event(content: str) -> str:
    """创建 thinking 事件"""
    return make_event("thinking", content=content)


def make_tool_call_event(
    tool_name: str,
    params: Dict[str, Any],
    provider: str = "skill"
) -> str:
    """创建 tool_call 事件"""
    return make_event(
        "tool_call",
        data={
            "toolName": tool_name,
            "params": params,
            "provider": provider
        }
    )


def make_tool_result_event(
    tool_name: str,
    result: str,
    provider: str = "skill",
    error: Optional[str] = None
) -> str:
    """创建 tool_result 事件"""
    return make_event(
        "tool_result",
        content=result[:500],
        data={
            "toolName": tool_name,
            "result": result[:500],
            "provider": provider,
            "error": error
        }
    )


def make_complete_event(
    content: str,
    success: bool = True,
    iterations: int = 1,
    error: Optional[str] = None
) -> str:
    """创建 complete 事件"""
    return make_event(
        "complete",
        content=content,
        data={
            "success": success,
            "iterations": iterations,
            "error": error
        }
    )


def make_mode_selection_event(
    mode: str,
    reason: str,
    confidence: float,
    suggested_sub_agents: Optional[List[str]] = None,
    team_members: Optional[List[Dict[str, Any]]] = None,
    estimated_time_saved: Optional[str] = None,
    message: str = ""
) -> str:
    """创建 mode_selection 事件"""
    return make_event(
        "mode_selection",
        content=message,
        data={
            "mode": mode,
            "reason": reason,
            "confidence": confidence,
            "suggested_sub_agents": suggested_sub_agents,
            "team_members": team_members,
            "estimated_time_saved": estimated_time_saved
        }
    )


def make_agent_register_event(
    agent_id: str,
    name: str,
    role: str,
    description: str = ""
) -> str:
    """创建 agent_register 事件"""
    return make_event(
        "agent_register",
        data={
            "agentId": agent_id,
            "name": name,
            "role": role,
            "status": "registered",
            "description": description
        }
    )


def make_agent_status_event(
    agent_id: str,
    status: str,
    thinking: Optional[str] = None,
    tool_name: Optional[str] = None,
    progress: Optional[float] = None
) -> str:
    """创建 agent_status 事件"""
    return make_event(
        "agent_status",
        data={
            "agentId": agent_id,
            "status": status,
            "thinking": thinking,
            "toolName": tool_name,
            "progress": progress
        }
    )


def make_agent_result_event(
    agent_id: str,
    role: str,
    summary: str,
    full_content: str,
    duration_ms: float,
    status: str = "complete"
) -> str:
    """创建 agent_result 事件"""
    return make_event(
        "agent_result",
        content=summary[:200],
        data={
            "agentId": agent_id,
            "role": role,
            "summary": summary[:200],
            "fullContent": full_content,
            "durationMs": round(duration_ms, 1),
            "status": status
        }
    )


def make_agent_transfer_event(
    from_agent_id: str,
    to_agent_id: str,
    data_type: str,
    preview: str,
    full_content: str,
    next_agent_role: Optional[str] = None
) -> str:
    """创建 agent_transfer 事件"""
    return make_event(
        "agent_transfer",
        content=f"数据从 {from_agent_id} 传递到 {to_agent_id}",
        data={
            "fromAgentId": from_agent_id,
            "toAgentId": to_agent_id,
            "nextAgentRole": next_agent_role,
            "dataType": data_type,
            "preview": preview[:150],
            "fullContent": full_content
        }
    )


def make_collab_complete_event(
    aggregated_result: str,
    summary: str,
    total_duration_ms: float,
    agents: List[Dict[str, Any]]
) -> str:
    """创建 collab_complete 事件"""
    return make_event(
        "collab_complete",
        content=summary,
        data={
            "aggregatedResult": aggregated_result,
            "summary": summary,
            "totalDurationMs": round(total_duration_ms, 1),
            "agents": agents
        }
    )


def make_error_event(content: str, error_type: Optional[str] = None) -> str:
    """创建 error 事件"""
    return make_event(
        "error",
        content=content,
        data={"error_type": error_type}
    )


def make_needs_confirmation_event(
    tool_name: str,
    instruction: str,
    message: str = "此操作需要您确认"
) -> str:
    """创建 needs_confirmation 事件"""
    return make_event(
        "needs_confirmation",
        data={
            "toolName": tool_name,
            "instruction": instruction,
            "message": message
        }
    )
