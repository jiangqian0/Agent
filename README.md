# AI Agent System - 企业级多智能体协作平台

> 一个透明、可观测、权限可控、高度解耦的多智能体协作系统。

## 架构概览

```
┌─────────────────────────────────────────────────────────────────┐
│                        Frontend (Next.js)                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────────┐ │
│  │  Chat UI  │  │Tool Logs │  │ Diff View │  │  Admin Dashboard │ │
│  │  + SSE    │  │  Panel   │  │           │  │  (Stats/Logs)    │ │
│  └──────────┘  └──────────┘  └──────────┘  └──────────────────┘ │
│           State: Zustand | UI: Shadcn/UI + Tailwind CSS          │
└───────────────────────────┬─────────────────────────────────────┘
                            │ SSE / WebSocket / REST
┌───────────────────────────┴─────────────────────────────────────┐
│                      Backend (FastAPI)                           │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │  Auth API  │  Session API  │  Agent API  │  Admin API     │  │
│  │  (JWT)     │  (CRUD)       │  (SSE)      │  (RBAC)        │  │
│  └────────────────────────────────────────────────────────────┘  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │              AgentLoop (Plan-Act Orchestrator)              │  │
│  │                                                           │  │
│  │  ┌─ IntentRouter ──────────────────────────────────┐   │  │
│  │  │  Keyword match → LLM fallback (swappable)        │   │  │
│  │  └──────────────────────────────────────────────────┘   │  │
│  │                                                           │  │
│  │  ┌─ Execution ────────────────────────────────────────┐   │  │
│  │  │  CoderAgent  │  ReviewerAgent  │  Memory  │ LLM  │   │  │
│  │  └──────────────────────────────────────────────────┘   │  │
│  │                                                           │  │
│  │  ┌─ ReflectionLayer ─────────────────────────────────┐   │  │
│  │  │  Self-critique → Contract check → Revise (loop)  │   │  │
│  │  └──────────────────────────────────────────────────┘   │  │
│  │                                                           │  │
│  │  ┌─ ContextEngine (pluggable) ───────────────────────┐   │  │
│  │  │  bootstrap → ingest → assemble → compact → afterTurn│  │  │
│  │  │  Strategy: SlidingWindow | Summarizing | (custom) │   │  │
│  │  └──────────────────────────────────────────────────┘   │  │
│  └────────────────────────────────────────────────────────────┘  │
│  ┌────────────────┐  ┌────────────────┐  ┌────────────────────┐  │
│  │  Skill Loader  │  │  MCP Tools    │  │  Vector Memory    │  │
│  │  (.md files)   │  │  (filesystem/ │  │  (pgvector)       │  │
│  │                │  │   web/DB)     │  │                   │  │
│  └────────────────┘  └────────────────┘  └────────────────────┘  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │         RBAC Middleware  │  Audit Logger  │  Rate Limit  │  │
│  └────────────────────────────────────────────────────────────┘  │
└───────────────────────────┬─────────────────────────────────────┘
                            │
┌───────────────────────────┴─────────────────────────────────────┐
│                     Data Layer                                   │
│     ┌──────────────────┐         ┌─────────────────────────┐    │
│     │  PostgreSQL      │  +      │  pgvector              │    │
│     │  (业务数据)        │         │  (向量记忆)              │    │
│     └──────────────────┘         └─────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

## Agent 循环阶段详解

```
User Message
    │
    ▼ Intent Recognition     IntentRouter — 关键词优先，LLM 回退
    │
    ▼ Planning               决定路由到 Coder / Reviewer / Memory / LLM
    │
    ▼ Execution              调用对应 sub-agent 或直接 LLM
    │
    ▼ Reflection             Self-critique + OutputContract 检查
    │                              │
    │    ┌─ needs_revision? ─┐     │
    │    │ Yes → Revise ─────┴─► 再审查（最多 max_iterations 次）
    │    └─ No → 继续
    │
    ▼ Memory Save            可选：自动保存交互摘要到 pgvector
    │
    ▼ Response               StreamOutput 推送 SSE 事件到前端
```

## 目录结构

```
Agent/
├── backend/                          # FastAPI 后端
│   ├── app/
│   │   ├── api/endpoints/            # API 路由
│   │   │   ├── auth.py               # 认证接口 (登录/注册/修改密码)
│   │   │   ├── sessions.py           # 会话管理 (CRUD)
│   │   │   ├── agent.py              # Agent 流式对话 + SSE
│   │   │   ├── admin.py              # 管理后台 API
│   │   │   └── websocket.py          # WebSocket 实时通信
│   │   ├── core/
│   │   │   ├── config.py             # 配置管理 (环境变量)
│   │   │   ├── security.py           # JWT + 密码加密
│   │   │   ├── rbac.py               # RBAC 权限系统
│   │   │   ├── llm.py                # LLM 客户端工厂 (OpenAI/Anthropic/Ollama)
│   │   │   └── audit.py              # 审计日志
│   │   ├── db/
│   │   │   └── session.py            # SQLAlchemy 异步会话
│   │   ├── models/                   # 数据库模型
│   │   │   ├── user.py               # User / Role / Permission
│   │   │   └── agent.py              # Session / Message / Memory / ToolLog
│   │   ├── schemas/                  # Pydantic DTO
│   │   ├── services/                 # 业务服务层
│   │   │   ├── auth_service.py        # 认证服务
│   │   │   ├── agent_service.py       # Agent 对话服务 (SSE 推送)
│   │   │   └── vector_service.py      # pgvector 记忆服务
│   │   ├── agents/                   # Agent 核心（解耦架构）
│   │   │   ├── agent_loop.py          # Plan-Act 主循环（取代 LangGraph）
│   │   │   ├── context_engine.py      # 可插拔上下文管理（OpenClaw ContextEngine）
│   │   │   ├── reflection.py           # 自省层：批判→修订→重复
│   │   │   ├── state.py               # StreamOutput + AgentState
│   │   │   ├── tools.py               # MCP 工具定义
│   │   │   ├── master_agent.py        # [已弃用] LangGraph 版本
│   │   │   ├── skills/                # Skill 文件
│   │   │   │   ├── loader.py           # 动态 Skill 加载器
│   │   │   │   ├── coding.md           # 编码技能知识
│   │   │   │   └── code_review.md      # 审查技能知识
│   │   │   └── sub_agents/            # 子 Agent（无状态，可替换）
│   │   │       ├── coder/              # CoderAgent
│   │   │       └── reviewer/           # ReviewerAgent
│   │   ├── middlewares/               # 中间件
│   │   │   ├── rbac.py                 # 权限拦截中间件
│   │   │   └── rate_limit.py           # 限流中间件
│   │   └── main.py                    # FastAPI 应用入口
│   ├── scripts/
│   │   └── init_db.py                 # 数据库初始化脚本
│   ├── tests/
│   │   ├── test_auth.py
│   │   └── test_agent.py
│   ├── requirements.txt
│   └── .env.example
│
└── frontend/                        # Next.js 前端
    ├── app/                         # App Router 页面
    │   ├── (auth)/                  # 认证组
    │   │   ├── login/               # 登录页
    │   │   └── register/            # 注册页
    │   └── (dashboard)/             # 仪表盘组
    │       ├── dashboard/           # 首页
    │       ├── chat/[sessionId]/    # 主对话界面 (4 栏布局)
    │       └── admin/               # 管理后台
    │           ├── users/            # 用户管理
    │           ├── logs/             # 审计日志
    │           └── stats/            # 统计看板
    ├── components/
    │   ├── chat/                    # 对话组件
    │   │   ├── chat-panel.tsx       # 主聊天面板 (SSE 逻辑)
    │   │   ├── message-list.tsx     # 消息列表
    │   │   ├── message-item.tsx     # 单条消息
    │   │   ├── thinking-chain.tsx   # 思维链可视化
    │   │   ├── tool-log-panel.tsx   # 工具调用日志
    │   │   ├── memory-panel.tsx     # 记忆视图
    │   │   ├── file-change-panel.tsx# 文件变更视图
    │   │   ├── diff-viewer.tsx      # 差异对比组件
    │   │   └── chat-input.tsx       # 输入框
    │   ├── layout/                  # 布局组件
    │   │   ├── sidebar.tsx          # 侧边栏 (会话列表)
    │   │   └── top-bar.tsx          # 顶栏
    │   └── ui/                      # Shadcn UI 组件
    ├── lib/
    │   ├── types/index.ts           # TypeScript 类型定义
    │   ├── stores/                  # Zustand 状态管理
    │   │   ├── auth-store.ts        # 认证状态
    │   │   ├── session-store.ts     # 会话状态
    │   │   └── stream-store.ts      # 实时流状态
    │   └── api/                     # API 客户端
    │       ├── client.ts            # Fetch 封装 + SSE 迭代器
    │       ├── auth.ts              # 认证 API
    │       ├── agent.ts             # Agent API
    │       └── admin.ts            # 管理 API
    ├── hooks/
    │   ├── use-auth.ts              # 认证 Hook
    │   └── use-streaming.ts         # SSE 流式 Hook
    ├── package.json
    └── tailwind.config.ts
```

## 核心功能

### 1. 多智能体协作系统
- **AgentLoop** — 意图识别 → 任务执行 → 自省 → 修订 → 响应，无 DAG 依赖
- **CoderAgent** — 专用代码编写 Agent，加载 `coding.md` Skill
- **ReviewerAgent** — 专用代码审查 Agent，加载 `code_review.md` Skill
- **MemoryAgent** — 长期记忆读写，通过 pgvector 语义搜索
- **上下文隔离** — 每个子 Agent 独立状态，互不干扰

### 2. 自省层（Reflection Pattern）
每次 sub-agent 输出必经自省循环：

1. **Generate** — Agent 输出初始结果
2. **Reflect** — 自批判（LLM 评分 + OutputContract 检查）
3. **Revise** — 若评级为 `needs_revision`，自动修订后再审
4. **Repeat** — 最多 `max_iterations` 次迭代，质量门控

实测可提升代码质量 **20% 以上**（AIMon Labs 基准测试）。

### 3. 可插拔上下文引擎（ContextEngine）
灵感来自 OpenClaw ContextEngine，暴露完整生命周期钩子：

| 钩子 | 触发时机 |
|------|---------|
| `bootstrap` | 会话启动或新轮次开始 |
| `ingest` | 注入新消息到上下文 |
| `assemble` | 构建最终 Prompt 上下文 |
| `compact` | Token 不足时压缩历史 |
| `after_turn` | 轮次结束后后处理 |

内置策略：`SlidingWindowStrategy`（默认）、`SummarizingStrategy`（自动压缩）。

### 4. 透明化与可观测性
所有 Agent 操作实时推送 SSE 事件到前端：

| 事件类型 | 前端展示 |
|---------|---------|
| `thinking` | 思维链面板，展开推理步骤 |
| `tool_call` | 工具日志面板，显示工具名+参数 |
| `tool_result` | 工具日志面板，显示返回结果 |
| `memory_read` | 记忆面板，绿色高亮 |
| `memory_write` | 记忆面板，蓝���高亮 |
| `file_change` | 文件变更面板，点击查看 diff |
| `sub_agent_start/end` | 面板标题变化，指示当前 Agent |
| `complete` | 流结束，生成最终消息 |

### 5. RBAC 权限体系
- **5 个内置角色**: super_admin > admin > advanced > standard > viewer
- **16 个内置权限**: 细粒度到每个工具和资源
- **工具级拦截**: 调用 MCP 工具前检查 `tool:filesystem:read` 等权限
- **文件级拦截**: 访问敏感目录需 `file:sensitive:read` 权限
- **审计日志**: 所有关键操作均记录到 `audit_logs` 表

### 6. Skill 与 MCP 解耦
- **Skills** — Markdown 文件，Agent 动态加载指导行为
- **MCP Tools** — 标准化工具接口：文件系统、Web 搜索、数据库查询
- **可扩展**: 新增 Skill 只需在 `skills/` 目录添加 .md 文件

### 7. 管理后台
- **用户管理**: 增删改查，角色分配
- **审计日志**: 筛选、导出 CSV
- **统计看板**: Recharts 图表 (会话趋势、Token 消耗、活跃用户)

## 快速启动

### 前置条件
- Python 3.11+
- Node.js 18+
- PostgreSQL 15+ (启用 pgvector 扩展)
- Git

### 1. 克隆并安装后端

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env 填入 DATABASE_URL, SECRET_KEY, OPENAI_API_KEY 等
```

### 2. 初始化数据库

```bash
# 确保 PostgreSQL 运行中，且已创建数据库：
# CREATE DATABASE aiagent;

# 初始化表结构和种子数据
python scripts/init_db.py
```

### 3. 启动后端

```bash
uvicorn app.main:app --reload --port 8000
```

API 文档: http://localhost:8000/api/v1/docs

### 4. 安装并启动前端

```bash
cd frontend
npm install
cp .env.example .env.local
# 编辑 .env.local，NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
npm run dev
```

访问: http://localhost:3000

### 5. 默认账号

| 角色 | 用户名 | 密码 |
|-----|--------|------|
| super_admin | admin | Admin@123456 |
| admin | admin2 | Admin@123456 |
| standard | user1 | User@123456 |

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端框架 | Next.js 14 (App Router) + React 18 |
| UI | Shadcn/UI + Tailwind CSS + Radix UI |
| 状态管理 | Zustand (持久化) |
| 后端框架 | FastAPI + Pydantic v2 |
| Agent 框架 | **AgentLoop**（Plan-Act）+ ContextEngine + ReflectionLayer |
| LLM | OpenAI / Anthropic / Azure / Ollama |
| 数据库 | PostgreSQL + pgvector |
| ORM | SQLAlchemy 2.0 (async) |
| 认证 | JWT (python-jose) + bcrypt |
| 通信 | SSE (text/event-stream) + WebSocket |
| 限流 | slowapi |

## 流式 API 示例

```typescript
// 前端 SSE 调用
const res = await fetch("http://localhost:8000/api/v1/agent/chat", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": `Bearer ${token}`,
  },
  body: JSON.stringify({ sessionId, message }),
});

const reader = res.body.getReader();
const decoder = new TextDecoder();

while (true) {
  const { done, value } = await reader.read();
  if (done) break;
  const text = decoder.decode(value, { stream: true });
  for (const line of text.split("\n")) {
    if (line.startsWith("data: ")) {
      const event = JSON.parse(line.slice(6));
      // event.type === "thinking" | "tool_call" | "tool_result" | ...
      // event.content === "Agent 正在分析..."
      // event.data === { tool_name, input, output, ... }
    }
  }
}
```

## 扩展指南

### 替换上下文策略
```python
from app.agents.context_engine import ContextEngine, SummarizingStrategy

# 全局替换策略，不动 AgentLoop
engine = ContextEngine(strategy=SummarizingStrategy(keep_recent=10))
loop = AgentLoop(context_engine=engine)
```

### 自定义 Reflection 强度
```python
from app.agents.reflection import ReflectionLayer, QualityRating

# 增加迭代次数，提高质量门槛
reflector = ReflectionLayer(
    max_iterations=5,
    quality_threshold=QualityRating.EXCELLENT,
)
loop = AgentLoop(reflection_layer=reflector)
```

### 添加新 Skill
在 `backend/app/agents/skills/` 目录添加 `.md` 文件，然后在 `SkillLoader` 中注册即可。

### 添加新 MCP 工具
在 `backend/app/agents/tools.py` 中添加新的 `Tool` 对象，定义 `name`, `description`, `args_schema`, `func`。

### 添加新子 Agent
在 `backend/app/agents/sub_agents/` 下创建新目录，实现 `run()` 方法，然后在 `agent_loop.py` 的 `_execute_task()` 方法中注册。

### 更换 LLM 模型
通过前端模型选择器动态切换，或在 `.env` 中设置默认模型。支持的模型格式见 `OPENAI_MODEL`, `ANTHROPIC_MODEL` 配置。

## 架构设计参考

| 项目 | 关键借鉴 |
|------|---------|
| **OpenClaw** | ContextEngine 生命周期钩子、Plan-Act 循环 |
| **Pi Mono** | 无框架思维、扩展系统、Session Branching |
| **AIMon Labs** | Reflection Pattern：自批判 + OutputContract |
| **LangGraph** | [已弃用] 保留 `master_agent.py` 仅用于参考 |

## 许可证

MIT License