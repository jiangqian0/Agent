from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from typing import Optional
import json
import sys
import os
import contextlib
import asyncio

from app.models.chat import ChatRequest, ChatResponse
from app.core.agent import get_agent
from app.skills.hooks import get_hook_manager

router = APIRouter(prefix="/chat", tags=["chat"])

_token_usage = {"total_tokens": 0, "total_cost": 0.0}


def _run_with_model(agent, user_task: str, model: Optional[str], api_key: Optional[str] = None, base_url: Optional[str] = None):
    """Run agent stream, temporarily overriding the model/client if requested."""
    # 临时替换 API Key（前端配置优先于环境变量）
    original_client = None
    if api_key:
        try:
            from openai import OpenAI
            # base_url 优先用前端的，其次用后端配置的
            final_base_url = base_url or "https://api.deepseek.com/v1"
            original_client = agent.client
            agent.client = OpenAI(api_key=api_key, base_url=final_base_url)
            print(f"[Chat] 使用前端配置的 API Key（model={model}, base_url={final_base_url}）")
        except Exception as e:
            print(f"[Chat] 创建临时 API Key 客户端失败: {e}")

    if model:
        original = agent.model
        agent.model = model
        try:
            yield from agent.run_stream(user_task)
        finally:
            agent.model = original
            if api_key and original_client:
                agent.client = original_client
    else:
        try:
            yield from agent.run_stream(user_task)
        finally:
            if api_key and original_client:
                agent.client = original_client


def estimate_tokens(text: str) -> int:
    """估算文本的 token 数（按中文字符约 0.5 token，英文字符约 1 token 估算）"""
    if not text:
        return 0
    chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    other_chars = len(text) - chinese_chars
    return chinese_chars + (other_chars // 4)


def calculate_cost(tokens: int) -> float:
    """计算成本（DeepSeek 约 $0.0014/1M tokens）"""
    return (tokens / 1_000_000) * 1.4


async def _apply_agent_config(agent, agent_slug: str):
    """根据 agent_slug 加载并应用配置到 agent 实例。
    
    仅从 Agent 独立目录（core/agents/{slug}/）读取人格文件，
    不依赖数据库，确保数据库未连接时仍可正常工作。
    """
    if not agent_slug:
        return
    
    agent.current_agent_slug = agent_slug

    agent_dir = os.path.join(os.path.dirname(__file__), "core", "agents", agent_slug)
    
    def load_doc(name: str) -> str:
        path = os.path.join(agent_dir, name)
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        return ""

    soul = load_doc("SOUL.md")
    user_context = load_doc("USER.md")
    user_experience = load_doc("USER_EXPERIENCE.md")

    if soul or user_context or user_experience:
        agent.load_config({
            "soul": soul,
            "user_context": user_context,
            "user_experience": user_experience,
        })
        print(f"[Chat] 已从文件加载 Agent 配置: {agent_slug}")
    else:
        print(f"[Chat] Agent 目录不存在或为空: {agent_slug}，跳过配置加载")


@router.post("")
async def chat(request: ChatRequest):
    if not request.message:
        raise HTTPException(status_code=400, detail="消息不能为空")

    agent = get_agent()

    # 按 agent_slug 加载配置
    if request.agent_slug:
        await _apply_agent_config(agent, request.agent_slug)

    if request.session_id and request.session_id != agent.current_session_id:
        success = agent.switch_session(request.session_id)
        if not success:
            raise HTTPException(status_code=404, detail="会话不存在")

    full_response = ""
    tool_used = None
    tool_result = None
    iterations = 0

    for chunk in _run_with_model(agent, request.message, request.model):
        if chunk.startswith("data: "):
            chunk = chunk[6:]
        try:
            data = json.loads(chunk)
            if data.get("type") == "content":
                full_response += data.get("content", "")
            elif data.get("type") == "act":
                tool_used = data.get("tool")
                tool_result = data.get("instruction")
            elif data.get("type") == "done":
                iterations = data.get("iterations", 0)
        except:
            pass

    input_tokens = estimate_tokens(request.message)
    output_tokens = estimate_tokens(full_response)
    total_tokens = input_tokens + output_tokens
    cost = calculate_cost(total_tokens)

    _token_usage["total_tokens"] += total_tokens
    _token_usage["total_cost"] += cost

    return {
        "type": "response",
        "data": {
            "response": full_response,
            "tool_used": tool_used,
            "tool_result": tool_result,
            "iterations": iterations,
            "session_id": agent.current_session_id or ""
        },
        "token_info": {
            "prompt_tokens": input_tokens,
            "completion_tokens": output_tokens,
            "total_tokens": _token_usage["total_tokens"],
            "total_cost": _token_usage["total_cost"]
        }
    }


@router.post("/stream")
async def chat_stream(request: ChatRequest):
    if not request.message:
        raise HTTPException(status_code=400, detail="消息不能为空")

    agent = get_agent()

    # 按 agent_slug 加载配置
    if request.agent_slug:
        await _apply_agent_config(agent, request.agent_slug)

    if request.session_id and request.session_id != agent.current_session_id:
        success = agent.switch_session(request.session_id)
        if not success:
            raise HTTPException(status_code=404, detail="会话不存在")

    full_response = ""
    input_tokens = estimate_tokens(request.message)
    hook_mgr = get_hook_manager()
    hook_mgr.clear_queue()  # 清空上一轮的 Hook 事件

    async def generate():
        nonlocal full_response
        try:
            for chunk in _run_with_model(agent, request.message, request.model, request.api_key, request.base_url):
                if chunk:
                    yield f"data: {chunk}\n\n"

                    # 每次从 agent 收到事件后，立即轮询 Hook 队列
                    for hook_ev in hook_mgr.pop_pending_events():
                        hook_ev_str = json.dumps(hook_ev)
                        yield f"data: {hook_ev_str}\n\n"

                    try:
                        if chunk.startswith("data: "):
                            data = json.loads(chunk[6:])
                        else:
                            data = json.loads(chunk)
                        if data.get("type") == "content":
                            full_response += data.get("content", "")
                    except Exception:
                        pass

            output_tokens = estimate_tokens(full_response)
            total_tokens = input_tokens + output_tokens
            cost = calculate_cost(total_tokens)

            _token_usage["total_tokens"] += total_tokens
            _token_usage["total_cost"] += cost
        except Exception as exc:
            import traceback
            traceback.print_exc()
            error_event = json.dumps({
                "type": "error",
                "content": f"后端处理出错：{type(exc).__name__}: {exc}",
                "timestamp": __import__("datetime").datetime.now().isoformat(),
            })
            yield f"data: {error_event}\n\n"
            # Do NOT re-raise — let the stream end normally so the client
            # receives the error event before the connection closes.

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.post("/interrupt")
async def chat_interrupt():
    """打断当前正在进行的 Agent 流。
    
    设置 agent._interrupted = True，让 run_stream 在下次迭代检测到后停止。
    """
    agent = get_agent()
    agent._interrupted = True
    print("[Chat] 打断信号已发送")
    return {"status": "ok", "message": "打断信号已发送"}


@router.post("/append")
async def chat_append(request: dict):
    """追加问题：用户在不中断当前回复的情况下追加额外的问题。

    将追加内容拼接到原始问题后面，以 [用户追加问题] 分隔，
    存入记忆并继续对话上下文。
    """
    from app.memory import MemoryManager
    message = request.get("message", "")
    original = request.get("original_message", "")
    session_id = request.get("session_id")

    if not message:
        raise HTTPException(status_code=400, detail="追加内容不能为空")

    agent = get_agent()
    mm = MemoryManager()

    if session_id and session_id != agent.current_session_id:
        agent.switch_session(session_id)

    # 将追加内容追加到工作记忆
    combined = f"{original}\n\n[用户追加问题]\n{message}" if original else message
    agent.memory.add_working(f"[追加问题] {message}", role="user")
    mm.save_session_message(
        session_id=agent.current_session_id,
        role="user",
        content=f"[追加问题] {message}"
    )

    print(f"[Chat] 追加问题已记录（session={agent.current_session_id}）")
    return {"status": "ok", "message": "追加问题已接收"}


@router.get("/interrupt/poll")
async def chat_interrupt_poll():
    """轮询打断状态（供前端确认打断是否生效）"""
    agent = get_agent()
    return {
        "interrupted": agent._interrupted,
        "session_id": agent.current_session_id,
    }
