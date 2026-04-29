# AI Agent 架构标准化技术文档

> **文档版本**: v1.0  
> **编写日期**: 2026-04-09  
> **状态**: 草稿（Draft）

---

## 一、系统概述

### 1.1 项目定位

本项目是一个**透明、可观测、权限可控、高度解耦的多智能体协作平台**，基于 FastAPI 后端 + Next.js 前端构建，核心采用 ReAct + Reflection 推理模式，支持单 Agent、多 Sub-Agent 并行、Team 流水线等多种执行模式。

### 1.2 技术栈概览

| 层级 | 技术选型 |
|------|---------|
| 前端框架 | Next.js 14 (App Router) + React 18 |
| UI 组件 | Shadcn/UI + Tailwind CSS + Radix UI |
| 状态管理 | Zustand (持久化) |
| 后端框架 | FastAPI + Pydantic v2 |
| Agent 框架 | AgentLoop (Plan-Act) + ContextEngine + ReflectionLayer |
| LLM | OpenAI / Anthropic / Azure / Ollama / DeepSeek |
| 数据库 | PostgreSQL + pgvector (向量记忆) |
| ORM | SQLAlchemy 2.0 (async) |
| 认证 | JWT (python-jose) + bcrypt |
| 实时通信 | SSE (Server-Sent Events) |
| 工具集成 | MCP (Model Context Protocol) |

### 1.3 整体架构图

```mermaid
graph TB
    subgraph Frontend["Frontend (Next.js)"]
        UI[Chat UI + SSE]
        Panels[ToolLogs Panel | DiffView | Memory Panel]
    end

    subgraph Backend["Backend (FastAPI)"]
        API[API Router]
        
        subgraph AgentCore["Agent 核心层"]
            Orch[MultiAgentOrchestrator]
            MS[ModeSelector]
            MD[ModeDecisionHandler]
            
            subgraph MainAgent["主 Agent"]
                AL[Agent Loop<br/>ReAct + Reflection]
                CE[ContextEngine]
                RL[Reflection Layer]
            end
            
            subgraph SubAgents["SubAgent 池"]
                SA1[architect]
                SA2[developer]
                SA3[reviewer]
                SA4[explorer]
                SA5[documenter]
                SAG[general]
            end
        end

        subgraph MemorySystem["记忆系统"]
            MM[MemoryManager]
            WM[Working Memory]
            SM[Session Memory]
            PM[Persistent Memory]
            RM[Reflection Memory]
        end

        subgraph SkillSystem["技能系统"]
            SE[SkillEngine]
            HM[HookManager]
            SK[Skill Registry]
        end

        subgraph ToolSystem["工具系统"]
            MCP[MCP Manager]
            MCP_SRV[MCP Servers]
        end
    end

    subgraph DataLayer["Data Layer"]
        PG[(PostgreSQL)]
        PV[(pgvector)]
    end

    UI <-->|"SSE / REST"| API
    API --> Orch
    Orch <--> MS
    Orch <--> MD
    Orch --> MainAgent
    MainAgent --> SubAgents
    MainAgent <--> MemorySystem
    MainAgent <--> SkillSystem
    SkillSystem <--> ToolSystem
    ToolSystem <--> MCP
    API <--> DataLayer
```

### 1.4 模块依赖关系

```
main.py (FastAPI 入口)
├── chat.router
│   └── Agent.run_stream()
│       ├── ModeSelector.analyze_task()
│       ├── ModeDecisionHandler (待标准化)
│       └── MultiAgentOrchestrator.run_parallel()
│           └── SubAgent.run() × N
│
├── memory.router
│   └── MemoryManager
│
├── skills.router
│   └── SkillEngine
│
└── mcp.router
    └── MCPManager
```

---

## 二、Agent 接口标准

### 2.1 IAgent 协议定义

所有 Agent（主 Agent、SubAgent）均应遵循 `IAgent` 接口协议，确保接口一致性：

```python
# backend/app/core/protocols.py
from typing import Protocol, AsyncIterator, Dict, Any, Optional
from enum import Enum

class AgentStatus(Enum):
    """Agent 生命周期状态"""
    IDLE = "idle"           # 空闲/未启动
    THINKING = "thinking"   # 推理中
    TOOL_CALLING = "tool_calling"  # 调用工具中
    WAITING_CONFIRM = "waiting_confirm"  # 等待用户确认
    WAITING_MODE_CONFIRM = "waiting_mode_confirm"  # 等待模式确认
    RUNNING = "running"     # 运行中（SubAgent 专用）
    COMPLETE = "complete"    # 完成
    ERROR = "error"         # 错误
    INTERRUPTED = "interrupted"  # 被中断

class IAgent(Protocol):
    """
    Agent 基类协议。
    
    定义所有 Agent 必须实现的核心属性和方法。
    采用 Protocol（结构化子类型）而非 ABC，
    以保持灵活性同时提供静态类型检查支持。
    """
    
    # ── 核心属性 ───────────────────────────────────────────────
    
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
    def tools(self) -> list[str]:
        """可用工具列表"""
        ...
    
    @property
    def memory(self) -> Any:
        """记忆管理器实例"""
        ...
    
    # ── 生命周期方法 ────────────────────────────────────────────
    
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
    
    # ── 核心执行方法 ───────────────────────────────────────────
    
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
    
    def run_stream(self, user_task: str) -> AsyncIterator[str]:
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
```

### 2.2 ISubAgent 协议

轻量级子智能体标准，用于多 Agent 并行/流水线场景：

```python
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
    ) -> AsyncIterator[str]:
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
```

### 2.3 IOrchestrator 协议

编排器标准，负责子智能体生命周期和上下文分发：

```python
@dataclass
class SubAgentResult:
    """SubAgent 执行结果数据结构"""
    agent_id: str
    role: str
    status: str  # "complete" | "error" | "timeout"
    output: str
    summary: str
    duration_ms: float
    error: Optional[str] = None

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
    ) -> AsyncIterator[str]:
        """
        并行执行模式入口。
        
        Args:
            user_task: 用户原始任务
            mode_info: 模式信息字典，包含：
                - mode: "sub_agent" | "team"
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
```

### 2.4 Agent 生命周期状态机

```mermaid
stateDiagram-v2
    [*] --> IDLE: 初始化
    IDLE --> THINKING: 接收任务
    THINKING --> TOOL_CALLING: 决定调用工具
    TOOL_CALLING --> WAITING_CONFIRM: 危险命令需确认
    WAITING_CONFIRM --> THINKING: 用户确认后继续
    TOOL_CALLING --> THINKING: 工具执行完成
    THINKING --> COMPLETE: 任务完成
    THINKING --> ERROR: 发生异常
    THINKING --> IDLE: 用户中断
    COMPLETE --> IDLE: 重置
    ERROR --> IDLE: 错误恢复
```

---

## 三、消息协议标准

### 3.1 AgentMessage 数据结构

所有 Agent 间、Agent 与前端的消息均遵循统一的数据结构：

```json
{
  "id": "msg_uuid_xxx",
  "type": "thinking",
  "sender": "agent" | "subagent:architect" | "system",
  "timestamp": "2026-04-09T10:30:00",
  "content": "实际内容",
  "data": {
    // 可选字段，根据 type 不同而变化
  },
  "metadata": {
    "session_id": "xxx",
    "agent_slug": "main",
    "iteration": 1
  },
  "reply_to": null
}
```

**字段说明**：

| 字段 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `id` | string | 是 | 全局唯一消息 ID |
| `type` | string | 是 | 消息类型（见下节） |
| `sender` | string | 是 | 发送者标识 |
| `timestamp` | string | 是 | ISO 8601 时间戳 |
| `content` | string | 是 | 文本内容 |
| `data` | object | 否 | 类型相关数据 |
| `metadata` | object | 否 | 元信息 |
| `reply_to` | string | 否 | 回复的消息 ID |

### 3.2 SSE 事件类型规范

#### 基础事件

| 事件类型 | 说明 | content | data 字段 |
|----------|------|---------|-----------|
| `thinking` | LLM 思考中 | 思考片段 | - |
| `content` | 最终回复 | 回复内容 | - |
| `complete` | 流结束 | 最终回复 | success, iterations, error |
| `error` | 错误 | 错误信息 | error_type, details |

#### 工具相关事件

| 事件类型 | 说明 | content | data 字段 |
|----------|------|---------|-----------|
| `tool_call` | 工具调用发起 | - | toolName, params, provider |
| `tool_result` | 工具执行结果 | 结果摘要 | toolName, result, error |
| `needs_confirmation` | 需用户确认 | 确认提示 | toolName, instruction, message |
| `file_change` | 文件变更 | - | filePath, changeType, oldContent, newContent |

#### 记忆相关事件

| 事件类型 | 说明 | content | data 字段 |
|----------|------|---------|-----------|
| `memory_read` | 读取记忆 | 记忆内容 | memory_id, source_type |
| `memory_write` | 写入记忆 | - | memory_id, importance |

#### 模式选择事件

| 事件类型 | 说明 | content | data 字段 |
|----------|------|---------|-----------|
| `mode_selection` | 模式选择确认 | 确认消息 | mode, reason, confidence, suggested_sub_agents, team_members |
| `mode_approved` | 用户批准 | - | mode |
| `mode_fallback` | 回退单 Agent | - | mode, reason |

#### 多 Agent 协作事件

| 事件类型 | 说明 | content | data 字段 |
|----------|------|---------|-----------|
| `agent_register` | Agent 注册 | - | agentId, name, role, status, description |
| `agent_status` | 状态变化 | 状态描述 | agentId, status, thinking, toolName, progress |
| `agent_transfer` | 数据传输 | - | fromAgentId, toAgentId, nextAgentRole, dataType, preview, fullContent |
| `agent_result` | 单个结果 | 摘要 | agentId, role, summary, fullContent, durationMs, status |
| `collab_complete` | 协作完成 | 摘要 | aggregatedResult, summary, totalDurationMs, agents |

### 3.3 事件数据 Schema 详解

#### complete 事件

```json
{
  "type": "complete",
  "content": "这是最终回复内容...",
  "data": {
    "success": true,
    "iterations": 2,
    "error": null,
    "tool_used": "file-write",
    "tool_result": "[成功] 文件已保存"
  },
  "timestamp": "2026-04-09T10:30:00"
}
```

#### tool_call 事件

```json
{
  "type": "tool_call",
  "content": "",
  "data": {
    "toolName": "file-write",
    "params": {
      "instruction": "path/to/file.txt|文件内容"
    },
    "provider": "skill"
  },
  "timestamp": "2026-04-09T10:30:01"
}
```

#### mode_selection 事件

```json
{
  "type": "mode_selection",
  "content": "🔄 **模式建议**: Sub-Agent 并行\n\n**原因**: 检测到可并行处理的内容，适合启动 3 个子任务并行执行",
  "data": {
    "mode": "sub_agent",
    "reason": "检测到可并行处理的内容，适合启动 3 个子任务并行执行",
    "confidence": 0.75,
    "suggested_sub_agents": [
      "explorer - 代码结构探索",
      "developer - 代码开发",
      "reviewer - 代码审查"
    ],
    "team_members": null,
    "estimated_time_saved": "预计节省 30% 时间（并行执行）"
  },
  "timestamp": "2026-04-09T10:30:02"
}
```

#### agent_transfer 事件

```json
{
  "type": "agent_transfer",
  "content": "数据从 subagent-1 传递到 subagent-2",
  "data": {
    "fromAgentId": "subagent-1",
    "toAgentId": "subagent-2",
    "nextAgentRole": "developer",
    "dataType": "spec",
    "preview": "已设计以下架构：\n1. 前端使用 Next.js\n2. 后端...",
    "fullContent": "（完整设计文档内容，完整传输）"
  },
  "timestamp": "2026-04-09T10:30:30"
}
```

#### collab_complete 事件

```json
{
  "type": "collab_complete",
  "content": "多 Agent 协作完成，共 3 个 Agent 参与，耗时 12.5 秒",
  "data": {
    "aggregatedResult": "**subagent-1**:\n架构设计内容...\n\n---\n\n**subagent-2**:\n代码实现内容...",
    "summary": "多 Agent 协作完成，共 3 个 Agent 参与，耗时 12.5 秒",
    "totalDurationMs": 12500,
    "agents": [
      {
        "agentId": "subagent-1",
        "role": "explorer",
        "summary": "已完成代码结构探索，发现...",
        "fullContent": "（完整探索报告）",
        "durationMs": 3200
      },
      {
        "agentId": "subagent-2",
        "role": "developer",
        "summary": "已实现核心功能代码...",
        "fullContent": "（完整代码）",
        "durationMs": 5500
      },
      {
        "agentId": "subagent-3",
        "role": "reviewer",
        "summary": "代码审查完成，发现 1 处可优化点",
        "fullContent": "（完整审查报告）",
        "durationMs": 3800
      }
    ]
  },
  "timestamp": "2026-04-09T10:30:45"
}
```

---

## 四、多智能体上下文共享机制

### 4.1 共享上下文层（SharedContext）

多 Agent 协作时，所有 SubAgent 共享以下上下文：

```python
@dataclass
class SharedContext:
    """多 Agent 共享上下文"""
    
    # 任务目标（只读）
    task_goal: str
    
    # 共享记忆（可写）
    shared_memory: List[MemoryEntry] = field(default_factory=list)
    
    # 工具池（统一注册）
    tool_pool: Dict[str, ToolSpec] = field(default_factory=dict)
    
    # 会话历史摘要
    session_summary: str = ""
    
    # 当前阶段
    current_phase: str = "planning"
    
    # 上下文锁（防止并发写冲突）
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)
```

### 4.2 上下文传递协议

`agent_transfer` 事件格式规范：

```
sender → recipient → data payload → intent
```

传递时机：

| 时机 | 触发条件 | 数据类型 |
|------|----------|----------|
| 任务开始 | 所有 SubAgent 启动 | context |
| 阶段切换 | architect → developer | spec |
| 代码传递 | developer → reviewer | code |
| 审查结果 | reviewer → developer | review |
| 任务完成 | 汇总所有输出 | summary |

### 4.3 隔离机制

| 维度 | 主 Agent | SubAgent |
|------|----------|----------|
| 文件系统 | 全局可写 | 仅工作目录 |
| 工具权限 | 全部可用 | 角色限定 |
| 记忆系统 | 四层记忆 | 共享 + 私有 |
| 会话状态 | 独立会话 | 共享会话 |

### 4.4 上下文压缩策略

当多 Agent 并行导致总 token 超过阈值时，自动触发摘要压缩：

```python
class ContextCompressor:
    """上下文压缩器"""
    
    DEFAULT_TOKEN_LIMIT = 128000  # DeepSeek Chat 上限
    
    def should_compress(
        self, 
        agent_count: int,
        current_tokens: int
    ) -> bool:
        """
        判断是否需要压缩上下文。
        
        经验公式：当 (agent_count × 平均上下文) > 阈值时触发
        """
        per_agent_estimate = current_tokens / max(agent_count, 1)
        return (
            current_tokens > self.DEFAULT_TOKEN_LIMIT * 0.7
            or per_agent_estimate > 40000
        )
    
    def compress(
        self, 
        context: SharedContext
    ) -> SharedContext:
        """
        执行上下文压缩。
        
        策略：
        1. 优先压缩 shared_memory（保留高重要性条目）
        2. 精简 session_summary
        3. 标记可丢弃的工具调用细节
        """
        ...
```

---

## 五、状态管理标准

### 5.1 当前问题分析

当前架构存在的问题：

1. **同步轮询模式**：`run_stream` 中使用 `time.sleep()` + 轮询 `_mode_confirm_result`：

```python
# 问题代码（当前实现）
import time as _time
elapsed = 0
while self._mode_confirm_result is None and elapsed < 120:
    _time.sleep(0.5)  # 同步阻塞
    elapsed += 0.5
```

2. **两套确认机制并存**：
   - `Agent._mode_confirm_result`（实例变量）
   - `ModeDecisionHandler.pending_decisions`（类变量）

3. **状态分散**：多个地方维护状态，难以追踪

### 5.2 标准化状态机设计

使用 `asyncio.Event` / `asyncio.Queue` 替代同步轮询：

```python
import asyncio
from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, Callable
from datetime import datetime

class AgentState(Enum):
    IDLE = "idle"
    THINKING = "thinking"
    TOOL_CALLING = "tool_calling"
    WAITING_CONFIRM = "waiting_confirm"
    RUNNING = "running"      # SubAgent 专用
    COMPLETE = "complete"
    ERROR = "error"
    INTERRUPTED = "interrupted"

@dataclass
class ConfirmRequest:
    """确认请求标准数据结构"""
    request_id: str
    confirm_type: str  # "tool" | "mode"
    content: str       # 确认提示内容
    data: Dict[str, Any]  # 类型相关数据
    created_at: datetime = field(default_factory=datetime.now)
    timeout_seconds: int = 120
    
@dataclass
class ConfirmResponse:
    """确认响应标准数据结构"""
    request_id: str
    approved: bool
    result: Optional[Dict[str, Any]] = None
    skipped: bool = False
    error: Optional[str] = None

class AsyncStateManager:
    """
    异步状态管理器。
    
    替代原有的同步轮询模式，使用 asyncio.Event 实现事件驱动。
    """
    
    def __init__(self):
        self._state = AgentState.IDLE
        self._confirm_event = asyncio.Event()
        self._interrupt_event = asyncio.Event()
        self._pending_confirm: Optional[ConfirmRequest] = None
        self._confirm_response: Optional[ConfirmResponse] = None
        
        # 状态变化监听器
        self._state_listeners: list[Callable[[AgentState], None]] = []
    
    @property
    def state(self) -> AgentState:
        return self._state
    
    @state.setter
    def state(self, new_state: AgentState):
        old_state = self._state
        self._state = new_state
        for listener in self._state_listeners:
            listener(new_state)
    
    def add_state_listener(self, listener: Callable[[AgentState], None]):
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
```

### 5.3 状态流转图

```mermaid
flowchart TD
    Start([开始]) --> Idle{IDLE}
    
    Idle -->|接收任务| Thinking{THINKING}
    
    Thinking -->|调用工具| ToolCall{TOOL_CALLING}
    ToolCall -->|危险操作| WaitConfirm{WAITING_CONFIRM}
    WaitConfirm -->|确认通过| ToolCall
    WaitConfirm -->|拒绝/超时| Thinking
    
    ToolCall -->|完成| Thinking
    ToolCall -->|完成| Complete{COMPLETE}
    
    Thinking -->|决定多Agent| ModeConfirm{MODE_CONFIRM}
    ModeConfirm -->|批准| Running{RUNNING}
    ModeConfirm -->|拒绝| Thinking
    
    Running -->|SubAgent完成| Collab{协作中}
    Collab -->|全部完成| Complete
    
    AnyState -->|中断| Interrupted{INTERRUPTED}
    Interrupted -->|恢复| Idle
    
    Complete -->|重置| Idle
    Error -->|错误恢复| Idle
```

---

## 六、技能 / 工具系统标准

### 6.1 Tool 接口

统一工具注册格式：

```python
from typing import Dict, Any, Callable, Optional
from dataclasses import dataclass
from enum import Enum

class ToolProvider(Enum):
    SKILL = "skill"
    MCP = "mcp"
    NATIVE = "native"

@dataclass
class ToolSpec:
    """工具规范"""
    name: str
    description: str
    provider: ToolProvider
    danger_level: str = "safe"  # "safe" | "caution" | "dangerous"
    schema: Optional[Dict[str, Any]] = None
    executor: Optional[Callable] = None
    
    # MCP 专用字段
    mcp_server: Optional[str] = None
    mcp_tool_name: Optional[str] = None

class ToolRegistry:
    """
    统一工具注册表。
    
    管理所有可用工具（Skill/MCP/Native），
    提供统一的查询和执行接口。
    """
    
    def __init__(self):
        self._tools: Dict[str, ToolSpec] = {}
        self._mcp_adapter = MCPToolAdapter()
    
    def register(self, tool: ToolSpec):
        """注册工具"""
        self._tools[tool.name] = tool
    
    def get(self, name: str) -> Optional[ToolSpec]:
        """获取工具规范"""
        return self._tools.get(name)
    
    def list_by_provider(self, provider: ToolProvider) -> list[ToolSpec]:
        """按提供者筛选工具"""
        return [t for t in self._tools.values() if t.provider == provider]
    
    async def execute(
        self, 
        name: str, 
        params: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        执行工具。
        
        Args:
            name: 工具名
            params: 执行参数
            context: 执行上下文（包含 agent_id、session_id 等）
        """
        tool = self.get(name)
        if not tool:
            return {"success": False, "error": f"Unknown tool: {name}"}
        
        # 危险命令检查
        if tool.danger_level == "dangerous":
            return {
                "success": False,
                "needs_user_confirm": True,
                "dangerous_pattern": "detected"
            }
        
        # 根据提供者分发执行
        if tool.provider == ToolProvider.SKILL:
            return await self._execute_skill(tool, params, context)
        elif tool.provider == ToolProvider.MCP:
            return await self._execute_mcp(tool, params, context)
        else:
            return await self._execute_native(tool, params, context)
```

### 6.2 Skill 注册表

标准化元数据格式（YAML frontmatter）：

```yaml
# SKILL.md
---
name: file-write
version: "1.0"
description: 在指定路径创建或覆盖文件
provider: skill
danger_level: caution  # safe | caution | dangerous
tags:
  - file
  - write
  - storage
examples:
  - "path/to/file.txt|这是文件内容"
  - "path/to/config.json|{\"key\": \"value\"}"
trigger_keywords:
  - 写文件
  - 创建文件
  - 保存文件
required_permissions:
  - file:write
dependencies:
  - python 3.8+
mcp_servers: []
---

# 技能描述（YAML frontmatter 之后的内容）

## 功能说明

此技能用于在指定路径创建新文件或覆盖现有文件。

## 使用约束

1. 路径必须是绝对路径
2. 内容过长时建议分批写入
3. 危险操作需用户确认

## 执行流程

1. 解析路径和内容
2. 验证路径合法性
3. 创建目录结构（如需要）
4. 写入文件
5. 返回执行结果
```

### 6.3 Hook 机制规范

```python
from typing import Callable, Any, Dict
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

class HookPoint(Enum):
    BEFORE_EXECUTE = "before_execute"
    AFTER_EXECUTE = "after_execute"
    AROUND_EXECUTE = "around_execute"
    ON_ERROR = "on_error"

@dataclass
class HookContext:
    """Hook 执行上下文"""
    agent_id: str
    tool_name: str
    params: Dict[str, Any]
    skill_name: Optional[str] = None
    session_id: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)

@dataclass
class HookResult:
    """Hook 执行结果"""
    proceed: bool = True
    modified_result: Any = None
    error: Optional[str] = None

class Hook:
    """Hook 定义"""
    
    def __init__(
        self,
        name: str,
        point: HookPoint,
        handler: Callable[[HookContext], HookResult],
        description: str = "",
        skill_names: list[str] = None,
        priority: int = 0,
    ):
        self.name = name
        self.point = point
        self.handler = handler
        self.description = description
        self.skill_names = skill_names or []
        self.priority = priority

class HookManager:
    """
    Hook 管理器。
    
    支持 before/after/around/on_error 四种执行点。
    """
    
    def __init__(self):
        self._hooks: Dict[HookPoint, list[Hook]] = {
            point: [] for point in HookPoint
        }
    
    def register(self, hook: Hook):
        """注册 Hook"""
        self._hooks[hook.point].append(hook)
        self._hooks[hook.point].sort(key=lambda h: h.priority)
    
    async def execute_before(
        self, 
        ctx: HookContext
    ) -> HookResult:
        """执行 before 钩子"""
        return await self._execute_point(HookPoint.BEFORE_EXECUTE, ctx)
    
    async def execute_after(
        self, 
        ctx: HookContext,
        result: Any
    ) -> Any:
        """执行 after 钩子，可修改结果"""
        hook_result = await self._execute_point(HookPoint.AFTER_EXECUTE, ctx)
        return hook_result.modified_result if hook_result.modified_result else result
    
    async def _execute_point(
        self,
        point: HookPoint,
        ctx: HookContext
    ) -> HookResult:
        """执行指定点的所有钩子"""
        for hook in self._hooks[point]:
            if hook.skill_names and ctx.tool_name not in hook.skill_names:
                continue
            
            result = await hook.handler(ctx)
            if not result.proceed:
                return result
        
        return HookResult()
```

---

## 七、MCP 集成标准

### 7.1 MCP 工具适配层

```python
from typing import Dict, Any, Optional
from dataclasses import dataclass

@dataclass
class MCPToolSpec:
    """MCP 工具规范"""
    server_name: str
    tool_name: str
    description: str
    input_schema: Dict[str, Any]
    output_schema: Optional[Dict[str, Any]] = None

class MCPToolAdapter:
    """
    MCP 工具适配器。
    
    将 MCP 工具转换为内部 Tool 接口格式，
    统一注册到 ToolRegistry。
    """
    
    def __init__(self, mcp_manager):
        self._mcp_manager = mcp_manager
        self._adapted_tools: Dict[str, MCPToolSpec] = {}
    
    def discover_tools(self):
        """从 MCP 服务器发现工具"""
        for server_name, server in self._mcp_manager.servers.items():
            if not server.enabled:
                continue
            
            for tool in server.list_tools():
                spec = MCPToolSpec(
                    server_name=server_name,
                    tool_name=tool.name,
                    description=tool.description,
                    input_schema=tool.input_schema,
                )
                full_name = f"mcp:{server_name}:{tool.name}"
                self._adapted_tools[full_name] = spec
    
    def to_tool_spec(self, full_name: str) -> Optional[ToolSpec]:
        """转换为 ToolSpec"""
        if full_name not in self._adapted_tools:
            return None
        
        mcp_spec = self._adapted_tools[full_name]
        
        return ToolSpec(
            name=full_name,
            description=mcp_spec.description,
            provider=ToolProvider.MCP,
            schema=mcp_spec.input_schema,
            mcp_server=mcp_spec.server_name,
            mcp_tool_name=mcp_spec.tool_name,
        )
    
    async def execute(
        self,
        server_name: str,
        tool_name: str,
        params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """执行 MCP 工具调用"""
        return await self._mcp_manager.call_tool(
            tool_name, 
            params,
            server_name=server_name
        )
```

### 7.2 工具发现流程

```mermaid
sequenceDiagram
    participant Agent
    participant ToolRegistry
    participant MCPToolAdapter
    participant MCPServer
    
    Agent->>ToolRegistry: 初始化
    ToolRegistry->>MCPToolAdapter: discover_tools()
    MCPToolAdapter->>MCPServer: 列出工具
    MCPServer-->>MCPToolAdapter: [tool1, tool2, ...]
    
    loop 每个工具
        MCPToolAdapter->>MCPToolAdapter: to_tool_spec()
        MCPToolAdapter->>ToolRegistry: register(tool)
    end
    
    ToolRegistry-->>Agent: 工具列表就绪
```

---

## 八、框架选型建议

### 8.1 主流框架对比

| 框架 | 语言 | 多 Agent | 状态管理 | 中文文档 | MCP 支持 | 生产就绪度 |
|------|------|----------|----------|----------|----------|-----------|
| **AgentScope** | Python | ⭐⭐⭐⭐⭐ | DAG | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ |
| **CrewAI** | Python | ⭐⭐⭐⭐ | 简单 | ⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| **LangGraph** | Python | ⭐⭐⭐⭐ | DAG/Stateful | ⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐⭐ |
| **AutoGen** | Python | ⭐⭐⭐⭐ | 会话 | ⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ |
| **MetaGPT** | Python | ⭐⭐⭐⭐⭐ | SOP | ⭐⭐ | ⭐⭐ | ⭐⭐⭐ |
| **Swarms** | Python | ⭐⭐⭐ | 灵活 | ⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ |
| **当前架构** | Python | ⭐⭐⭐ | 自定义 | 自建 | ⭐⭐⭐⭐ | ⭐⭐⭐ |

### 8.2 推荐方案：AgentScope

**选择理由**：

1. **中文文档完整**：阿里开源，对中文用户友好
2. **FastAPI 原生集成**：与现有架构契合度高
3. **消息协议标准化**：内置 Agent 通信协议
4. **MCP 支持完善**：开箱即用的 MCP 集成
5. **状态机设计**：内置 DAG/状态流引擎

**架构迁移策略**：

```python
# Phase 1: 保留当前架构，仅引入 AgentScope 协议层
from agentscope import Agent, msghub

class LegacyCompatibleAgent(Agent):
    """兼容现有 Agent 的 AgentScope 包装器"""
    
    def __init__(self, legacy_agent: "Agent"):
        self._legacy = legacy_agent
        super().__init__(name=legacy_agent.name)
    
    def reply(self, msg: dict) -> dict:
        """AgentScope 标准接口"""
        result = self._legacy.run_stream(msg["content"])
        return {
            "content": result["response"],
            "stream_events": result.get("events", [])
        }
```

### 8.3 备选方案：CrewAI

**适用场景**：快速生产部署，无需深度定制

**优点**：
- 安装即用，上手简单
- 角色定义直观
- 任务编排清晰

**缺点**：
- 灵活性较低
- 流式输出支持有限

### 8.4 不推荐自行维护的原因

当前架构的优势（分层记忆、技能引擎、Hook 机制）值得保留，但：

1. **状态管理混乱**：同步轮询 vs 异步事件驱动混用
2. **确认机制重复**：两套并存，增加复杂度
3. **多 Agent 协议未标准化**：临时 JSON 结构
4. **缺乏状态持久化**：Agent 崩溃后无法恢复
5. **`run()` 方法 Bug**：`agent.py` 第 880-881 行引用了未定义的 `skills_index` 和 `mcp_tools_prompt` 变量，导致非流式接口调用时抛出 `NameError`
6. **两套技能系统并存**：`SkillRegistry`（旧）和 `SkillEngine`（新）通过 fallback 链共存，增加了维护复杂度和不确定性
7. **MCP 工具发现未自动化**：`MCPServerManager` 初始化后需手动调用 `register_tools_from_server()`，未集成到 Agent 启动流程

---

## 九、重构路线图

### 第一阶段：标准化（接口与协议）

**目标**：定义接口、消息协议、状态机

**任务清单**：

| 任务 | 优先级 | 工时估计 |
|------|--------|----------|
| 修复 `agent.py run()` 方法 Bug（第 880-881 行引用未定义变量） | P0 | 1h |
| 创建 `protocols.py` 定义 IAgent/ISubAgent/IOrchestrator | P0 | 4h |
| 定义 `AgentMessage` JSON Schema | P0 | 2h |
| 编写 SSE 事件类型规范文档 | P0 | 2h |
| 重构 `AsyncStateManager` 替换同步轮询 | P1 | 8h |
| 统一确认机制（删除 ModeDecisionHandler 类变量） | P1 | 4h |
| 合并两套技能系统（废弃 SkillRegistry，统一到 SkillEngine） | P1 | 4h |
| 集成 MCP 工具自动发现到 Agent 初始化流程 | P1 | 2h |
| 更新 `frontend/lib/types/index.ts` 对齐协议 | P0 | 2h |

**输出文件**：
- `backend/app/core/protocols.py`
- `docs/agent-architecture-standard.md`（本文档）

### 第二阶段：集成（框架引入）

**目标**：引入 AgentScope 替换编排层，保留技能引擎和记忆系统

**任务清单**：

| 任务 | 优先级 | 工时估计 |
|------|--------|----------|
| 安装并学习 AgentScope | P0 | 4h |
| 实现 `LegacyCompatibleAgent` 包装器 | P1 | 8h |
| 迁移 `MultiAgentOrchestrator` 到 AgentScope | P1 | 16h |
| 保留 `SkillEngine` 和 `MemoryManager` | P0 | - |
| 迁移 `ModeSelector` 到 AgentScope Pipeline | P2 | 8h |

### 第三阶段：扩展（外部集成）

**目标**：对接外部子智能体（HTTP/MCP 协议）

**任务清单**：

| 任务 | 优先级 | 工时估计 |
|------|--------|----------|
| 实现 HTTP Agent 协议适配器 | P2 | 12h |
| 实现 MCP Agent 协议适配器 | P2 | 12h |
| 添加 Agent 注册中心（Registry） | P2 | 8h |
| 实现 Agent 版本控制和回滚 | P3 | 16h |

---

## 十、附录

### A. 当前 SSE 事件使用情况

| 事件类型 | 产生位置 | 消费位置 |
|----------|----------|----------|
| `thinking` | `agent.py:1121-1123` | `chat-panel.tsx` |
| `tool_call` | `agent.py:1155` | `chat-panel.tsx` |
| `tool_result` | `agent.py:1156` | `chat-panel.tsx` |
| `needs_confirmation` | `agent.py:1182-1192` | `chat-panel.tsx` |
| `complete` | `agent.py:1147` | `chat-panel.tsx` |
| `mode_selection` | `agent.py:1026-1038` | `chat-panel.tsx` |
| `agent_register` | `sub_agent.py:224-235` | `chat-panel.tsx` |
| `agent_status` | `sub_agent.py:238-247` | `chat-panel.tsx` |
| `agent_result` | `sub_agent.py:346-358` | `chat-panel.tsx` |
| `agent_transfer` | `multi_agent_orchestrator.py:376-388` | `chat-panel.tsx` |
| `collab_complete` | `multi_agent_orchestrator.py:309-314` | `chat-panel.tsx` |

### B. 关键文件清单

| 文件路径 | 说明 |
|----------|------|
| `backend/app/core/agent.py` | 主 Agent 实现 |
| `backend/app/core/sub_agent.py` | SubAgent 实现 |
| `backend/app/core/multi_agent_orchestrator.py` | 多 Agent 编排器 |
| `backend/app/core/mode_selector.py` | 模式选择器 |
| `backend/app/core/mode_decision.py` | 模式决策处理器 |
| `backend/app/skills/engine.py` | 技能引擎 |
| `backend/app/skills/hooks.py` | Hook 管理器 |
| `backend/app/mcp/` | MCP 管理器 |
| `backend/app/main.py` | FastAPI 入口 |
| `frontend/lib/types/index.ts` | TypeScript 类型定义 |
| `frontend/components/chat/chat-panel.tsx` | SSE 消费前端组件 |

### C. 术语表

| 术语 | 定义 |
|------|------|
| ReAct | Reasoning + Acting，推理-行动交替模式 |
| Reflection | 自省机制，通过反思改进输出质量 |
| SubAgent | 轻量级子智能体，专注单一角色 |
| Orchestrator | 编排器，负责多 Agent 协调 |
| Tool Registry | 统一工具注册表 |
| Hook | 生命周期钩子，在关键点注入逻辑 |
| MCP | Model Context Protocol，模型上下文协议 |

---

*文档由 AI Agent 架构标准化计划自动生成*
