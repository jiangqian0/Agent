# AI Agent System - 项目演示

> **版本：** v1.0.0 | **日期：** 2026-04-10 | **状态：** 功能开发阶段

---

## 第一部分：产品概览

### 1.1 我们是什么

**AI Agent System** 是一个企业级多智能体协作平台，能够：

- 让 AI 自动执行复杂的多步骤任务
- 多个 AI Agent 像团队一样协作分工
- 全程透明可观测：每一步推理、每一个工具调用都清晰可见
- 权限严格管控：危险操作必须人工确认

### 1.2 核心价值

| 价值点 | 说明 |
|--------|------|
| **透明可观测** | 思维链可视化、工具日志、文件变更 Diff |
| **多模型支持** | DeepSeek / Qwen / GPT-4o / Claude / Gemini 一键切换 |
| **多 Agent 协作** | 并行执行、流水线协作、团队分工 |
| **安全可控** | RBAC 权限、危险命令 Hook 拦截、审计日志 |
| **灵活部署** | Docker / Kubernetes，单机 / 分布式 |

---

## 第二部分：系统架构

### 2.1 整体架构

```
┌──────────────────────────────────────────────┐
│            前端 (Next.js 14 App Router)       │
│  Chat UI  │ 工具日志 │ Diff对比 │ 管理后台   │
│         Zustand + Shadcn/UI + Tailwind       │
└─────────────────────┬────────────────────────┘
                      SSE / WebSocket / REST
┌─────────────────────┴────────────────────────┐
│            后端 (FastAPI + Pydantic v2)       │
│  认证 │ 会话 │ Agent │ Admin │ 权限 │ 限流  │
│     AgentLoop (Plan-Act) + ReflectionLayer   │
│     Skill引擎 (21个技能) + MCP工具集成        │
└─────────────────────┬────────────────────────┘
                      │
┌─────────────────────┴────────────────────────┐
│              数据层                           │
│  PostgreSQL (业务数据) + pgvector (向量记忆)  │
└──────────────────────────────────────────────┘
```

### 2.2 Agent 执行循环

```
用户输入
   │
   ▼ 意图识别（关键词 + LLM 回退）
   │
   ▼ 任务规划（单Agent / 子Agent / 后台 / 团队）
   │
   ▼ 执行（调用 Skill / MCP 工具 / LLM）
   │
   ▼ 自省（Self-critique → 评级 → 修订 → 再审）
   │
   ▼ 记忆保存（会话 + 持久化 + 向量化）
   │
   ▼ 响应（SSE 流式推送至前端）
```

---

## 第三部分：核心功能演示

### 3.1 聊天界面

- 实时流式输出，AI 思考过程清晰可见
- 模型切换（DeepSeek / Qwen3-Max / GPT-4o / Claude 等）
- 多会话管理，每个会话独立上下文
- 追加问题：拼接内容继续对话

### 3.2 工具面板

| 面板 | 功能 |
|------|------|
| **思维链** | 可视化 Agent 的推理过程 |
| **工具日志** | 实时展示每个工具的调用输入/输出 |
| **记忆面板** | 查看和管理会话记忆 |
| **文件变更** | 展示 AI 创建/修改了哪些文件，含 Diff 对比 |
| **Hook 告警** | 危险命令拦截确认 |
| **协作面板** | 多 Agent 并行执行状态 |

### 3.3 模型切换与 API Key 配置

支持多个模型，每个模型独立配置 API Key：

- **DeepSeek V3** → api.deepseek.com
- **Qwen3-Max（国际版）** → dashscope.aliyuncs.com
- **GPT-4o / GPT-4o-mini** → api.openai.com
- **Claude 3.5 Sonnet** → api.anthropic.com
- **Gemini 2.0 Flash** → generativelanguage.googleapis.com

当 API Key 无效或余额不足时，**自动弹出配置窗口**，填写 Key 后保存并自动重试。

### 3.4 模式选择

系统自动分析任务特征，推荐执行模式：

| 模式 | 适用场景 |
|------|----------|
| **Single** | 简单问答、直接执行 |
| **Sub-Agent** | 可并行分解的子任务 |
| **Background** | 长时运行的监控任务 |
| **Team** | 复杂多角色协作（规划+执行+审查） |

高置信度非 Single 模式会弹出确认对话框，用户可批准或拒绝。

### 3.5 技能系统

内置 21 个 Skill，覆盖：

- 文件操作（读/写/搜索/批处理）
- 文档处理（Word / Excel / PDF / PPT）
- Web 能力（搜索 / 抓取 / API 调用）
- 代码能力（代码生成 / 审查 / 重构）
- 创意生成（算法艺术 / 主题工厂 / GIF 创建）
- 部署工具（MCP 服务器构建 / Web 测试）

### 3.6 安全体系

- **RBAC 权限**：5 角色 × 16 权限，细粒度工具级拦截
- **Hook 告警**：自动检测 `rm -rf`、`DROP TABLE` 等危险操作
- **审计日志**：所有关键操作记录时间、用户、操作内容
- **JWT 认证**：Token 过期 24 小时，支持密码修改

### 3.7 管理后台

- 用户管理（注册/启用/禁用/角色分配）
- 审计日志查看（按用户/时间/操作类型筛选）
- 统计看板（会话数 / 消息数 / Token 消耗 / 活跃用户）

---

## 第四部分：部署架构

### 4.1 Docker Compose 一键部署

```bash
# 4 服务：PostgreSQL + Backend + Frontend + Nginx
docker compose up -d
```

### 4.2 Kubernetes 分布式部署

支持水平扩展，多副本高可用。

### 4.3 Nginx 反向代理

- HTTPS 自动跳转
- WebSocket 支持
- 100MB 文件上传

---

## 第五部分：技术栈

| 层级 | 技术选型 |
|------|----------|
| 前端框架 | Next.js 14 (App Router) + React 18 |
| UI 组件 | Shadcn/UI + Tailwind CSS + Radix UI |
| 状态管理 | Zustand（持久化） |
| 后端框架 | FastAPI + Pydantic v2 |
| Agent 框架 | AgentLoop（Plan-Act）+ ReflectionLayer |
| LLM 支持 | OpenAI / Anthropic / Azure / Ollama / DeepSeek |
| 数据库 | PostgreSQL 15 + pgvector 向量存储 |
| ORM | SQLAlchemy 2.0 (异步) |
| 认证 | JWT (python-jose) + bcrypt |
| 通信协议 | SSE (text/event-stream) + WebSocket |
| 容器化 | Docker + Docker Compose + Kubernetes |

---

## 第六部分：未来路线图

详见 `任务进度报告.md`

---

*本演示文档由 AI Agent System 自动生成*
