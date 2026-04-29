from fastapi import FastAPI, UploadFile, File, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.api import chat, sessions, skills, memory, mcp, auth, agent_config, files, knowledge

# ─────────────────────────────────────────────────────────────────────────────
# [标准协议] SSE 事件协议说明
# ─────────────────────────────────────────────────────────────────────────────
# 本模块所有 SSE 事件遵循 AgentMessage 统一格式（见 protocols.py）。
#
# 标准 SSE 事件格式：
#     {
#         "type": "thinking" | "tool_call" | "tool_result" | "complete" | ...
#         "content": str,
#         "data": dict,
#         "timestamp": "YYYY-MM-DDTHH:MM:SS"
#     }
#
# 完整事件类型定义见：
#     - backend/app/core/protocols.py（第 3 节：消息协议标准）
#     - docs/agent-architecture-standard.md（第 3 节：SSE 事件类型规范）
#
# SSE 事件来源：
#     1. Agent.run_stream()  -> backend/app/core/agent.py
#     2. SubAgent.run()      -> backend/app/core/sub_agent.py
#     3. MultiAgentOrchestrator -> backend/app/core/multi_agent_orchestrator.py
#
# 前端消费：frontend/components/chat/chat-panel.tsx

from app.api.agent_templates import list_templates, render_template
from app.api.endpoints import admin
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description="AI Agent API - ReAct + Reflection 推理模式"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.server.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

print(f"[CORS] allow_origins={settings.server.cors_origins}")

app.include_router(chat.router, prefix="/api")
app.include_router(sessions.router, prefix="/api")
app.include_router(skills.router, prefix="/api")
app.include_router(memory.router, prefix="/api")
app.include_router(mcp.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(agent_config.router, prefix="/api")
app.include_router(files.router, prefix="/api")
app.include_router(admin, prefix="/api")
app.include_router(knowledge.router, prefix="/api")


# ── Global agent state helpers ─────────────────────────────────────────────────

_token_usage = {"total_tokens": 0, "total_cost": 0.0}

_pending_command_confirm: dict = {}

_pending_tool_confirm: dict = {}

_pending_mode_confirm: dict = {}

# ─────────────────────────────────────────────────────────────────────────────
# [标准协议] 全局状态与协议对齐
# ─────────────────────────────────────────────────────────────────────────────
# 当前确认机制（待重构为 AsyncStateManager）：
#     - _pending_command_confirm: 危险命令确认队列
#     - _pending_tool_confirm: 工具确认队列
#     - _pending_mode_confirm: 模式选择确认队列
#
# 重构目标（Phase 1）：
#     - 统一使用 AsyncStateManager 管理所有确认请求
#     - 确认请求/响应使用 ConfirmRequest / ConfirmResponse 数据结构
#     - 移除 time.sleep 同步轮询，改用 asyncio.Event 异步等待


def _get_agent():
    from app.core.agent import get_agent
    return get_agent()


def _get_skill_engine():
    from app.skills import get_skill_engine
    return get_skill_engine()


# ── System-level endpoints ──────────────────────────────────────────────────────

@app.get("/api/token-usage")
async def get_token_usage():
    return _token_usage


@app.get("/api/tool-log")
async def get_tool_log():
    agent = _get_agent()
    return {"logs": agent.get_tool_log()}


@app.delete("/api/tool-log")
async def clear_tool_log():
    agent = _get_agent()
    agent.clear_tool_log()
    return {"status": "success"}


@app.post("/api/stop")
async def stop_generation():
    agent = _get_agent()
    agent.interrupt()
    return {"status": "stopped"}


@app.post("/api/tool-waiting")
async def get_tool_waiting():
    agent = _get_agent()
    return agent.get_tool_confirm_status()


# ── Tool confirm / execute (dangerous command flow) ────────────────────────────

@app.post("/api/confirm-command")
async def confirm_command(tool: str, instruction: str, approved: bool):
    """
    危险命令确认。

    [标准协议] 此端点解决 ConfirmRequest，确认结果通过
    AsyncStateManager.resolve_confirm() 触发 Agent 继续执行。

    产出的 SSE 事件：
        - needs_confirmation: 需要用户确认（前端弹出确认对话框）
        - tool_result: 工具执行结果
        - complete: 流结束

    标准化待办：
        - 参数改为 ConfirmResponse 结构
        - 调用 AsyncStateManager.resolve_confirm() 替代直接写实例变量
    """
    agent = _get_agent()
    key = f"{id(agent)}"
    _pending_command_confirm[key] = {
        "approved": approved,
        "tool": tool,
        "instruction": instruction,
    }
    if approved:
        engine = _get_skill_engine()
        result = engine.execute_skill(tool, instruction)
        if result.get("success"):
            agent.resolve_tool_confirm({
                "executed": True,
                "result": result.get("result", ""),
            })
        else:
            agent.resolve_tool_confirm({
                "executed": False,
                "result": result.get("error", "Unknown error"),
            })
    else:
        agent.resolve_tool_confirm({
            "executed": False,
            "result": "[跳过] 用户拒绝了命令执行",
            "skipped": True,
        })
    return {"status": "approved" if approved else "rejected"}


@app.get("/api/pending-command")
async def get_pending_command():
    """Poll for pending dangerous command confirmations from the current agent."""
    agent = _get_agent()
    status = agent.get_tool_confirm_status()
    if status["waiting"] and status["pending"]:
        return {
            "waiting": True,
            "tool": status["pending"].get("tool"),
            "instruction": status["pending"].get("instruction"),
        }
    return {"waiting": False}


@app.post("/api/tool-execute")
async def execute_tool_action(
    tool: str = None,
    instruction: str = None,
    action: str = "execute",
    result: str = None,
):
    """
    Direct tool execution from the UI (bypasses dangerous-command hook).
    action: 'execute' | 'skip'
    """
    agent = _get_agent()
    if action == "skip":
        agent.resolve_tool_confirm({
            "executed": False,
            "result": result or "[跳过] 用户跳过了工具执行",
            "skipped": True,
        })
        return {"status": "ok"}
    if action == "execute":
        engine = _get_skill_engine()
        exec_result = engine.execute_skill(tool, instruction)
        if exec_result.get("success"):
            agent.resolve_tool_confirm({
                "executed": True,
                "result": exec_result.get("result", ""),
            })
        else:
            agent.resolve_tool_confirm({
                "executed": False,
                "result": exec_result.get("error", "Unknown error"),
            })
        return {"status": "ok", "result": exec_result}
    return {"status": "error", "message": "Unknown action"}


@app.post("/api/execute-tool")
async def execute_tool(tool: str, instruction: str, approved: bool = True):
    """Direct skill execution (dangerous commands need confirm-command first)."""
    if not approved:
        return {"status": "skipped", "result": "用户跳过了工具执行"}
    engine = _get_skill_engine()
    if not engine.has_executor(tool):
        return {"status": "error", "result": f"Unknown tool: {tool}"}
    result = engine.execute_skill(tool, instruction)
    if result.get("success"):
        return {"status": "success", "result": result.get("result", "")}
    return {"status": "error", "result": result.get("error", "Unknown error")}


@app.post("/api/confirm")
async def confirm_action():
    """Legacy stub — resolves any pending tool confirm."""
    agent = _get_agent()
    return {"result": "confirmed"}


@app.post("/api/mode-confirm")
async def confirm_mode(mode: str, approved: bool):
    """
    模式选择确认。

    [标准协议] 当 Agent 检测到复杂任务时，发送 mode_selection 事件
    到前端，用户通过此端点批准或拒绝多 Agent 模式。

    产出的 SSE 事件：
        - mode_selection: 模式选择确认请求
        - mode_approved: 用户批准多 Agent 模式
        - mode_fallback: 用户拒绝，回退单 Agent 模式

    模式类型（CollbMode）：
        - single: 单 Agent 直接执行
        - sub_agent: Sub-Agent 并行执行
        - background: 后台异步执行
        - team: Team 流水线协作

    参考：backend/app/core/mode_selector.py ModeSelector
    """
    agent = _get_agent()
    key = f"{id(agent)}"
    _pending_mode_confirm[key] = {
        "approved": approved,
        "mode": mode,
    }
    agent._mode_confirm_result = "approved" if approved else "rejected"
    # 确认处理完成后清理待确认记录
    if key in _pending_mode_confirm:
        del _pending_mode_confirm[key]
    return {"status": "approved" if approved else "rejected", "mode": mode}


@app.get("/api/pending-mode")
async def get_pending_mode():
    """Poll for pending mode confirmations from the current agent."""
    agent = _get_agent()
    key = f"{id(agent)}"
    if key in _pending_mode_confirm:
        return {"waiting": True, "mode": _pending_mode_confirm[key].get("mode")}
    return {"waiting": False}


# ── Hook / skill system endpoints ─────────────────────────────────────────────

@app.get("/api/hook-log")
async def get_hook_log():
    from app.skills.hooks import get_hook_manager
    hm = get_hook_manager()
    logs = []
    for name, hooks in [
        ("before", hm.get_hooks("before_execute")),
        ("after", hm.get_hooks("after_execute")),
        ("around", hm.get_hooks("around_execute")),
    ]:
        for h in hooks:
            logs.append({
                "type": name,
                "name": h.name,
                "description": h.description,
                "skills": h.skill_names,
            })
    return {"hooks": logs}


# ── File / upload endpoints ────────────────────────────────────────────────────

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    import os
    import uuid

    try:
        upload_dir = os.path.join(os.path.dirname(__file__), "..", "uploads")
        os.makedirs(upload_dir, exist_ok=True)

        file_id = str(uuid.uuid4())
        ext = os.path.splitext(file.filename)[1] if file.filename else ""
        file_path = os.path.join(upload_dir, f"{file_id}{ext}")

        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)

        return {"success": True, "path": file_path, "file_id": file_id}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ── Health / persona ────────────────────────────────────────────────────────────

@app.get("/")
async def root():
    return {
        "app": settings.app_name,
        "version": settings.version,
        "status": "running",
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.get("/api/persona")
async def get_persona(agent_slug: str | None = None):
    """Return Soul.md, USER.md, USER_EXPERIENCE.md as read-only JSON.

    每个 Agent 有独立的目录空间（core/agents/{slug}/）：
    - 主 Agent（无 agent_slug）：从 core/agents/main/ 读取
    - 子 Agent（有 agent_slug）：从 core/agents/{slug}/ 读取（优先）或数据库兜底
    """
    import os
    core_dir = os.path.join(os.path.dirname(__file__), "core")
    agents_dir = os.path.join(core_dir, "agents")

    def read_md_in_dir(target_dir: str, name: str) -> dict:
        """从指定目录读取人格文件"""
        path = os.path.join(target_dir, name)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return {"name": name, "content": f.read()}
        return {"name": name, "content": ""}

    def read_md(name: str) -> dict:
        """从主 Agent 目录读取人格文件"""
        return read_md_in_dir(os.path.join(agents_dir, "main"), name)

    # 主 Agent（�� agent_slug）：始终从 main 目录读取
    if not agent_slug:
        return {
            "soul": read_md("SOUL.md"),
            "userProfile": read_md("USER.md"),
            "userExperience": read_md("USER_EXPERIENCE.md"),
        }

    # 子 Agent（有 agent_slug）：优先从子 Agent 独立目录读取
    sub_agent_dir = os.path.join(agents_dir, agent_slug)

    if os.path.isdir(sub_agent_dir):
        # 子 Agent 有独立目录，优先使用
        return {
            "soul": read_md_in_dir(sub_agent_dir, "SOUL.md"),
            "userProfile": read_md_in_dir(sub_agent_dir, "USER.md"),
            "userExperience": read_md_in_dir(sub_agent_dir, "USER_EXPERIENCE.md"),
        }

    # 无独立目录，从数据库加载
    try:
        from sqlalchemy import select
        from app.db.session import AsyncSessionLocal
        from app.models.agent import AgentConfig

        if AsyncSessionLocal is not None:
            async with AsyncSessionLocal() as db:
                stmt = select(AgentConfig).where(AgentConfig.slug == agent_slug)
                result = await db.execute(stmt)
                agent = result.scalar_one_or_none()
                if agent:
                    def read_field(name: str, content: str | None, file_name: str) -> dict:
                        if content:
                            return {"name": name, "content": content}
                        # fallback to main directory
                        path = os.path.join(agents_dir, "main", file_name)
                        if os.path.exists(path):
                            with open(path, "r", encoding="utf-8") as f:
                                return {"name": name, "content": f.read()}
                        return {"name": name, "content": ""}

                    return {
                        "soul": read_field("soul.md", agent.soul, "SOUL.md"),
                        "userProfile": read_field("user-context.md", agent.user_context, "USER.md"),
                        "userExperience": read_field(
                            "user-experience.md", agent.user_experience, "USER_EXPERIENCE.md"
                        ),
                    }
    except Exception as e:
        print(f"[Persona] DB加载失败: {e}")

    # 最终兜底：从 main 目录
    return {
        "soul": read_md("SOUL.md"),
        "userProfile": read_md("USER.md"),
        "userExperience": read_md("USER_EXPERIENCE.md"),
    }


# ── Persona SSE 实时推送（人格文件变更通知）──────────────────────────

_persona_listeners: set = set()


def _persona_change_callback(field: str, content: str, agent_slug: str = "main"):
    """从 Agent 实例回调中转，发送给所有 SSE 连接。
    
    前端根据 agent_slug 判断是哪个 Agent 的人格变更，
    从而决定是否需要刷新人格面板。
    """
    import asyncio
    event = f"data: {__import__('json').dumps({'type': 'persona_change', 'field': field, 'agent_slug': agent_slug})}\n\n"
    dead = set()
    for q in _persona_listeners:
        try:
            q.put_nowait(event)
        except Exception:
            dead.add(q)
    for q in dead:
        _persona_listeners.discard(q)


@app.on_event("startup")
def _register_persona_listener():
    from app.core.agent import Agent
    Agent.register_persona_listener(_persona_change_callback)


@app.get("/api/persona/stream")
async def persona_stream():
    """
    SSE 端点：前端通过此端点感知人格文件变更。

    [标准协议] 推送 persona_change 事件。

    推送的事件格式：
        {{
            "type": "persona_change",
            "field": "soul" | "userProfile" | "userExperience",
            "agent_slug": "main" | <slug>
        }}

    触发时机：
        Agent 调用 update_soul() / update_user_profile() / update_user_experience()
        时，通过 register_persona_listener 回调推送事件。

    前端收到事件后应重新拉取 /api/persona 获取最新内容。
    """
    import asyncio
    queue: asyncio.Queue = asyncio.Queue()

    async def event_generator():
        _persona_listeners.add(queue)
        try:
            while True:
                event = await queue.get()
                yield event
        except GeneratorExit:
            pass
        finally:
            _persona_listeners.discard(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/persona/last-modified")
async def persona_last_modified(agent_slug: str | None = None):
    """返回人格文件的最后修改时间，前端可据此判断是否需要刷新。"""
    import os, datetime
    base = os.path.dirname(__file__)
    agents_dir = os.path.join(base, "core", "agents")
    target_dir = os.path.join(agents_dir, agent_slug or "main")
    files = {
        "soul": os.path.join(target_dir, "SOUL.md"),
        "userProfile": os.path.join(target_dir, "USER.md"),
        "userExperience": os.path.join(target_dir, "USER_EXPERIENCE.md"),
    }
    result = {}
    for key, path in files.items():
        try:
            mtime = os.path.getmtime(path)
            result[key] = datetime.datetime.fromtimestamp(mtime).isoformat()
        except OSError:
            result[key] = None
    return result


@app.get("/api/agent-templates")
async def get_agent_templates():
    """Return list of available agent prompt templates."""
    return {"templates": list_templates()}


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.server.host,
        port=settings.server.port,
        reload=settings.server.debug,
    )

