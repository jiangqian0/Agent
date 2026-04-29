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
    │   │   ├── thinking-chain.tsx      # 思维链可视化
    │   │   ├── tool-log-panel.tsx      # 工具调用日志
    │   │   ├── memory-panel.tsx        # 记忆视图
    │   │   ├── file-change-panel.tsx   # 文件变更视图
    │   │   ├── diff-viewer.tsx        # 差异对比组件
    │   │   ├── chat-input.tsx         # 输入框
    │   │   ├── collab-panel.tsx       # 多 Agent 协作面板
    │   │   ├── hook-panel.tsx         # Hook 告警面板
    │   │   ├── persona-panel.tsx      # 人格配置面板
    │   │   ├── tool-badge-panel.tsx   # 工具徽章面板
    │   │   ├── quick-commands.tsx     # 快捷命令
    │   │   └── stream-indicator.tsx   # 流式状态指示器
    │   ├── layout/                    # 布局组件
    │   │   ├── sidebar.tsx            # 侧边栏 (会话列表)
    │   │   ├── top-bar.tsx            # 顶栏
    │   │   └── resizable-splitter.tsx # 可拖拽分隔条
    │   ├── ui/                        # Shadcn UI 组件
    │   └── api-key-config-modal.tsx   # API Key 配置弹窗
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
- **MultiAgentOrchestrator** — 支持 SUB_AGENT 并行模式和 TEAM 流水线模式
- **SubAgent 角色系统** — 12 种专业角色：

| 角色 | 名称 | 职责 |
|------|------|------|
| architect | 架构师 | 系统设计和架构规划 |
| developer | 开发者 | 代码实现 |
| reviewer | 审查员 | 代码审查和质量把控 |
| explorer | 探索者 | 代码库结构和逻辑分析 |
| documenter | 文档工程师 | 技术文档编写 |
| planner | 规划师 | 任务拆解和进度规划 |
| tester | 测试工程师 | 测试用例生成和验证 |
| security | 安全专家 | 安全审计和漏洞检测 |
| data-analyst | 数据分析师 | 数据处理和可视化 |
| devops | DevOps工程师 | CI/CD 和部署自动化 |
| researcher | 研究员 | 信息检索和文献整理 |
| general | 通用助手 | 通用任务处理 |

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

**内置 Skill 列表（25+）：**

| 类别 | Skill | 描述 |
|------|-------|------|
| 代码生成 | `test-generator` | 自动生成单元测试、集成测试、E2E测试 |
| 代码生成 | `file-write` | 文件写入和创建 |
| 代码质量 | `security-scanner` | 代码安全扫描和漏洞检测 |
| 版本控制 | `git-operations` | Git 分支管理、提交、合并操作 |
| 文档 | `docx` / `pdf` / `pptx` / `xlsx` | Office 文档处理 |
| 前端 | `frontend-design` / `canvas-design` | UI 设计和可视化 |
| 搜索 | `search` / `documentation-lookup` | Web 搜索和文档查询 |
| API | `claude-api` / `mcp-builder` | API 集成和 MCP 开发 |
| 部署 | `deployment-patterns` / `webapp-testing` | 部署和测试模式 |
| 创意 | `algorithmic-art` / `slack-gif-creator` / `theme-factory` | 艺术和主题生成 |

### 7. 管理后台
- **用户管理**: 增删改查，角色分配
- **审计日志**: 筛选、导出 CSV
- **统计看板**: Recharts 图表 (会话趋势、Token 消耗、活跃用户)

### 8. 多模型支持与 API Key 配置

支持多模型一键切换，每个模型可独立配置 API Key。当检测到余额不足或 Key 无效时，自动弹出配置窗口：

- **前端切换模型** → 侧边栏 Select 控件，选完立即提示「已切换到 xxx」
- **余额不足自动弹出** → 检测到 402 / Insufficient Balance / API Key 错误时自动弹窗
- **Key 本地存储** → 保存在浏览器 localStorage，不经过后端
- **保存即自动重试** → 填写 Key 后点保存，自动用新 Key 重发上次失败的消息

核心实现：
- `frontend/components/api-key-config-modal.tsx` — 配置弹窗
- `frontend/lib/stores/model-store.ts` — 模型 + Key 状态（含 MODEL_BASE_URLS）
- `backend/app/api/chat.py` — `_run_with_model` 接收前端 `api_key` + `base_url` 参数

### 9. 知识库 RAG 功能

支持创建知识库、上传文档、自动切片和 RAG 检索，在对话时注入相关上下文：

**核心文件：**
- `backend/app/api/knowledge.py` — 知识库 CRUD API
- `backend/app/models/knowledge_orm.py` — 数据库 ORM 模型
- `backend/app/services/knowledge_retriever.py` — RAG 检索服务
- `backend/app/api/chat.py` — `_retrieve_knowledge_context()` 注入上下文
- `frontend/components/chat/knowledge-base-selector.tsx` — 前端知识库选择器

**API 端点：**

| 方法 | 路径 | 描述 |
|------|------|------|
| GET | `/api/knowledge` | 列出知识库（分页） |
| POST | `/api/knowledge` | 创建知识库 |
| GET | `/api/knowledge/{kbId}` | 获取知识库详情 |
| PUT | `/api/knowledge/{kbId}` | 更新知识库 |
| DELETE | `/api/knowledge/{kbId}` | 删除知识库 |
| POST | `/api/knowledge/{kbId}/upload` | 上传文档 |
| GET | `/api/knowledge/{kbId}/documents` | 列出文档 |
| DELETE | `/api/knowledge/{kbId}/documents/{docId}` | 删除文档 |
| POST | `/api/knowledge/query` | RAG 检索 |

**使用方式：**
1. 在对话顶部「知识库」下拉菜单选择知识库
2. 发送消息时自动检索相关切片并注入到 system prompt
3. Agent 可基于知识库内容准确回答问题

**切片策略：** naive / semantic / recursive / markdown / pdf_heading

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

## 多 Agent 模式选择与确认机制

### 概述

系统实现了 **Agent 自动判断 + 用户确认** 的多 Agent 模式选择机制。当用户提交任务时，Agent 会自动分析任务特征，判断是否需要使用 Sub-Agent、Background Agent 或 Team 协作模式，并通过前端对话框让用户确认后再执行。

### 模式类型

| 模式 | 说明 | 触发条件 |
|------|------|---------|
| **SINGLE** | 单 Agent 直接执行 | 简单任务，置信度 < 0.3 |
| **SUB_AGENT** | Sub-Agent 并行执行 | 可拆解的并行任务（如分析多个模块） |
| **BACKGROUND** | 后台异步执行 | 长时运行任务（如监控、定时任务） |
| **TEAM** | Team 协作模式 | 复杂多角色任务（规划+执行+审查） |

### 工作流程

```
用户输入 → ModeSelector 分析任务特征
              │
              ▼
    ┌─────────────────────┐
    │  置信度 >= 0.3      │
    │  && mode != SINGLE  │
    └─────────────────────┘
              │
       ┌──────┴──────┐
       │ Yes         │ No
       ▼             ▼
   发送确认事件    直接执行
       │
       ▼
  弹出确认对话框
       │
       ├── 用户批准 → 启动多Agent模式
       │
       └── 用户拒绝 → 回退到单Agent模式
```

### 核心组件

| 文件 | 功能 |
|------|------|
| `backend/app/core/mode_selector.py` | 模式选择引擎，基于任务特征分析 |
| `backend/app/core/mode_decision.py` | 模式决策确认处理器 |
| `backend/app/core/agent.py` | Agent 集成模式选择逻辑 |
| `backend/app/core/multi_agent_orchestrator.py` | 多 Agent 编排器，支持并行和流水线模式 |
| `frontend/components/chat/chat-panel.tsx` | 前端确认对话框组件 |

### 默认团队配置

**TEAM 模式默认流水线：**
```
planner → architect → developer → tester → security
```
规划师 → 架构师 → 开发者 → 测试工程师 → 安全专家

**SUB_AGENT 默认并行：**
```
explorer + developer + reviewer（并行处理各自子任务）
```

### API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/mode-confirm` | POST | 用户确认或拒绝模式选择 |
| `/api/pending-mode` | GET | 查询待确认的模式 |

### 前端事件

Agent 发送的 SSE 事件类型：

| 事件类型 | 说明 | data 字段 |
|----------|------|----------|
| `mode_selection` | 模式选择确认请求 | mode, reason, confidence, suggestedSubAgents, teamMembers, estimatedTimeSaved |
| `mode_approved` | 用户批准多Agent模式 | mode |
| `mode_fallback` | 用户拒绝，回退到单Agent | mode |

### 使用示例

当用户输入包含多个关键词时（如"分析代码库的多个模块"），系统会自动：

1. 分析任务特征 → 识别为可并行任务
2. 计算置信度 → 0.6（中等置信度）
3. 发送确认事件 → 前端弹出确认对话框
4. 用户确认 → 启动 Sub-Agent 并行执行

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

## 生产环境部署指南

### 服务器要求

| 配置 | 最低 | 推荐 |
|------|------|------|
| CPU | 2 核 | 4 核+ |
| 内存 | 4 GB | 8 GB+ |
| 磁盘 | 50 GB | 100 GB+ |
| 系统 | Ubuntu 20.04+ / CentOS 8+ |  |

### 快速部署

```bash
# 1. 服务器安装 Docker
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER

# 2. 上传代码
scp -r ./Agent user@your-ecs-ip:/home/ubuntu/

# 3. 配置环境变量
cd /home/ubuntu/Agent
cp backend/.env.example backend/.env
nano backend/.env  # 编辑配置

# 4. 启动服务
chmod +x deploy.sh
./deploy.sh deploy
```

### Docker Compose 服务说明

| 服务 | 端口 | 说明 |
|------|------|------|
| postgres | 5432 | PostgreSQL 数据库 |
| backend | 8000 | FastAPI 后端 |
| frontend | 3000 | Next.js 前端 |
| nginx | 80/443 | 反向代理 + SSL |

### Nginx 配置说明

- HTTP 自动跳转 HTTPS
- 前端静态文件服务
- API 反向代理到后端
- WebSocket 支持（`/ws` 路径）
- 100MB 文件上传限制

### HTTPS 证书配置

使用 Let's Encrypt 免费证书：

```bash
# 1. 先启动服务（临时禁用 SSL）
docker compose up -d nginx

# 2. 获取证书
docker run -ti --rm \
  -v $(pwd)/certbot/conf:/etc/letsencrypt \
  -v $(pwd)/certbot/www:/var/www/certbot \
  certbot/certbot certonly --webroot \
  --webroot-path=/var/www/certbot \
  -d your-domain.com

# 3. 重启服务
docker compose restart nginx
```

### 日常运维

```bash
# 查看状态
./deploy.sh status

# 查看日志
./deploy.sh logs

# 重启服务
./deploy.sh restart

# 停止服务
./deploy.sh stop
```

### 数据持久化

所有数据通过 Docker Volume 持久化：

| Volume | 用途 |
|--------|------|
| postgres_data | 数据库数据 |
| uploads | 用户上传文件 |
| workspace | 工作区文件 |
| certbot_conf | SSL 证书 |

### 6. 多模型支持（API Key 前端配置）

支持多个模型一键切换，每个模型独立配置 API Key。当余额不足或 Key 无效时，自动弹出配置窗口：

```python
# backend/app/core/config.py
# 支持的 LLM Provider：
LLM_PROVIDER=deepseek   # 默认 DeepSeek
LLM_PROVIDER=openai     # OpenAI
LLM_PROVIDER=anthropic   # Anthropic
LLM_PROVIDER=azure       # Azure OpenAI
LLM_PROVIDER=ollama      # 本地 Ollama
```

**前端支持的模型：**

| 模型 | API 地址 | 前端标识 |
|------|----------|----------|
| DeepSeek V3 | `api.deepseek.com` | `deepseek-chat` |
| Qwen3-Max | `dashscope.aliyuncs.com` | `qwen-plus` |
| GPT-4o / mini | `api.openai.com` | `gpt-4o` / `gpt-4o-mini` |
| Claude 3.5 | `api.anthropic.com` | `claude-3-5-sonnet` |
| Gemini 2.0 | `generativelanguage.googleapis.com` | `gemini-2.0-flash` |
| o3-mini | `api.openai.com` | `o3-mini` |

> 注意：当使用前端配置的 API Key 时，系统会使用该模型对应的 API 地址，而非后端默认的 LLM Provider 地址。

**前端配置 Key 的存储位置：** `localStorage`（浏览器本地），不经过后端存储。

### 7. 前端 API Key 配置弹窗

当前端检测到余额不足、API Key 无效等错误时（402 / Insufficient Balance / Invalid Request Error 等），会自动弹出配置窗口：

- 支持为每个模型单独配置 API Key
- Key 以密码形式隐藏，可切换显示
- 保存后自动重试上一次的失败消息
- 已配置 Key 的模型在侧边栏显示 ✓ 标记

核心文件：
- `frontend/components/api-key-config-modal.tsx` — 弹窗组件
- `frontend/lib/stores/model-store.ts` — 模型选择 + API Key 状态（Zustand + localStorage）
- `backend/app/api/chat.py` — `/chat/stream` 接收 `api_key` + `base_url`

### 8. 模式选择与确认

系统自动分析任务特征推荐执行模式，高置信度时弹出确认对话框：

| 模式 | 说明 |
|------|------|
| SINGLE | 单 Agent 直接执行 |
| SUB_AGENT | Sub-Agent 并行执行 |
| BACKGROUND | 后台异步执行 |
| TEAM | 多 Agent 团队协作 |

核心文件：
- `backend/app/core/mode_selector.py` — 模式选择引擎
- `backend/app/core/mode_decision.py` — 决策确认处理器
- `frontend/components/chat/chat-panel.tsx` — 确认对话框组件

## 许可证

MIT License