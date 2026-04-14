# Agent 记忆系统设计

## 概述

Agent 记忆系统采用**混合存储架构**，结合文件系统和向量数据库的优势，实现长期记忆和短期记忆的协同工作。

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          用户输入: "继续搭建购物网站"                       │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  1. Working Memory (短期记忆)                                            │
│     - 保留在内存中                                                         │
│     - 对话过程中动态更新                                                    │
│     - 上下文超过阈值时压缩保留摘要                                          │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  2. 混合检索 (Hybrid Retrieval)                                           │
│     ┌───────────────┬──────────────────┬─────────────────────────────┐   │
│     │ .md 文件      │ pgvector          │ SQLite                     │   │
│     │ (人类可读)    │ (向量数据库)       │ (快速检索)                   │   │
│     ├───────────────┼──────────────────┼─────────────────────────────┤   │
│     │ session_notes │ agent_memories   │ memories                   │   │
│     │ project_context│ 表 (PostgreSQL)  │ reflections                │   │
│     └───────────────┴──────────────────┴─────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  3. 知识抽取 (Task 完成后)                                                │
│     - 从 session 提取知识 → 保存到 PostgreSQL (AgentMemory)               │
│     - 同时保存摘要到 session_notes.md                                     │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 模块说明

### 核心文件

| 文件 | 类/组件 | 职责 |
|-----|--------|------|
| `__init__.py` | MemoryManager | 记忆系统总入口，调度各服务 |
| `store.py` | MemoryStore | SQLite 存储，基础 CRUD |
| `session_memory.py` | WorkingMemoryService | 短期记忆，动态上下文 |
| `compaction.py` | AutoCompaction | 自动压缩上下文 |
| `extraction.py` | SmartExtractor | 知识抽取 |
| `markdown_memory.py` | MarkdownMemoryService | .md 文件存储 |
| `vector_retrieval.py` | VectorRetrievalService | pgvector 向量检索 |

### 辅助文件

| 文件 | 职责 |
|-----|------|
| `config.py` | 记忆系统配置 |
| `events.py` | 事件总线 |
| `persistent_memory.py` | 持久化记忆管理（懒加载） |
| `session.py` | Session 辅助工具 |

---

## 存储层级

### Level 1: Working Memory (短期记忆)

```
位置: MemoryManager._services['working']
类型: WorkingMemoryService
存储: 内存 (dict)
```

- 对话过程中的动态上下文
- 自动压缩: 超过阈值时提取摘要
- 支持多轮对话的上下文连贯

### Level 2: Session Memory (会话记忆)

```
位置: SessionService → SQLite (sessions 表)
类型: List[Message]
```

- 当前会话的完整消息记录
- 支持回溯和审计
- 会话结束后可选保存

### Level 3: SQLite Memory (结构化记忆)

```
位置: MemoryStore → SQLite (memories, reflections 表)
```

- 语义检索: 基于关键词 + 简单 embedding
- 反射记录: 任务成功/失败的反思
- 快速检索: 无需外部依赖

### Level 4: Vector Memory (向量记忆)

```
位置: VectorRetrievalService → PostgreSQL (agent_memories 表)
```

- 完整向量检索: 使用 pgvector
- 支持余弦相似度计算
- 存储在 PostgreSQL，可持久化

### Level 5: Markdown Memory (文件记忆)

```
位置: MarkdownMemoryService → memory_files/*.md
```

- 人类可读: 可直接编辑
- 版本控制: 可用 Git 管理
- 项目上下文: 技术栈、规范
- 会话摘要: 自动追加

---

## 检索流程

```python
# 1. 混合检索入口
hybrid_results = memory.retrieve_hybrid(query, limit=5)

# 2. 并行搜索三个来源
markdown_results = _get_markdown_results(query, limit)
vector_results = _get_vector_results(query, limit)
sqlite_results = _services['retrieval'].search(query, limit)

# 3. 合并去重
combined = _merge_results(markdown, vector, sqlite, limit)

# 4. 返回结果带来源标签
# {"content": "...", "source": "markdown|vector|sqlite"}
```

---

## 上下文组装

Agent 在每次决策前组装以下上下文：

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         Prompt 组装流程                                  │
├─────────────────────────────────────────────────────────────────────────┤
│  1. [SOUL.md] 角色定义                                                    │
│  2. [USER.md] 用户信息                                                    │
│  3. [USER_EXPERIENCE.md] 交互规则                                         │
│  4. [技能列表] 可用技能索引                                                │
│  5. [MCP Tools] MCP 工具                                                  │
│  6. [项目上下文] project_context.md (Markdown)                            │
│  7. [相关记忆] retrieve_hybrid() 结果                                     │
│  8. [失败教训] get_recent_failures()                                      │
│  9. [当前对话] Working Memory                                             │
│ 10. [执行历史] get_session_tool_logs()                                   │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 会话生命周期

### 开始会话

```python
session = memory.create_session(user_id)
# → 创建新会话记录
# → 加载历史 tool_logs 到 completed_actions
```

### 进行中

```python
# 每次用户输入
memories = _retrieve_memories(user_task)  # 混合检索
working_context = memory.get_working_context(limit=20)  # 短期记忆
```

### 完成任务

```python
# 自动触发
memory.extract_knowledge(session_id)  # 抽取知识到 pgvector
memory.save_session_summary_to_markdown(
    task=task,
    completed_actions=actions,
    tool_results=results,
    reflection=reflection
)  # 保存到 session_notes.md
```

---

## 与 Claude Code 的对比

| 特性 | Claude Code | 本 Agent |
|-----|-------------|---------|
| 存储方式 | .md 文件 | .md + SQLite + pgvector |
| 语义检索 | 无（全文搜索） | ✅ pgvector 向量检索 |
| 长期记忆 | CLAUDE.md 手动 | 混合自动+手动 |
| 向量检索 | 无 | ✅ pgvector |
| 压缩机制 | /compact 手动 | AutoCompaction 自动 |

---

## 文件位置

```
backend/
├── app/
│   ├── memory/
│   │   ├── __init__.py           # MemoryManager
│   │   ├── markdown_memory.py    # .md 存储
│   │   └── vector_retrieval.py   # pgvector 检索
│   └── core/
│       └── agent.py              # Agent (调用记忆)
└── memory_files/                 # .md 记忆文件
    ├── session_notes.md          # 会话摘要
    └── project_context.md       # 项目上下文
```

---

## 预期效果

### 1. 长期记忆保持

```
会话 1:
  用户: "帮我创建电商网站"
  Agent: 创建了基础结构...
  → 保存摘要到 session_notes.md
  → 抽取知识到 agent_memories

会话 2 (新对话):
  用户: "继续搭建购物网站"
  Agent: 检索到之前的上下文
  → 继续上次的任务
```

### 2. 语义检索

```
用户: "之前做的什么项目来着"
Agent: 检索向量库
→ 找到 "电商网站" 相关记忆
→ 返回 "2024-04-13 - 帮用户创建了电商网站项目..."
```

### 3. 项目上下文

```markdown
# project_context.md
## 技术栈
- React + TypeScript
- FastAPI
- PostgreSQL

## 规范
- 使用 kebab-case 命名文件
- 组件使用 PascalCase
```

---

## 扩展建议

1. **向量索引优化**: 使用 pgvector 的 HNSW 索引加速检索
2. **记忆过期**: 添加 TTL 自动清理旧记忆
3. **记忆分级**: 根据重要性（confidence）决定保留时长
4. **跨项目记忆**: 支持项目间的通用知识共享
