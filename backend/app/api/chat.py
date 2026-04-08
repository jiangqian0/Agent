from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from typing import Optional
import json
import sys
import os
import contextlib
import asyncio

from app.models.chat import ChatRequest, ChatResponse
from app.core.agent import get_agent, _load_agent_config_from_db

router = APIRouter(prefix="/chat", tags=["chat"])

_token_usage = {"total_tokens": 0, "total_cost": 0.0}


def _run_with_model(agent, user_task: str, model: Optional[str]):
    """Run agent stream, temporarily overriding the model if requested."""
    if model:
        original = agent.model
        agent.model = model
        try:
            yield from agent.run_stream(user_task)
        finally:
            agent.model = original
    else:
        yield from agent.run_stream(user_task)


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
    """根据 agent_slug 加载并应用 AgentConfig 到 agent 实例。
    
    同时切换 Agent 的独立目录空间，互不干扰。
    """
    config = await _load_agent_config_from_db(agent_slug)
    if config:
        agent.current_agent_slug = agent_slug  # 切换到子 Agent 的独立目录
        agent.load_config(config)
    else:
        print(f"[Chat] 未找到 AgentConfig: {agent_slug}，使用默认配置")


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

    async def generate():
        nonlocal full_response
        try:
            for chunk in _run_with_model(agent, request.message, request.model):
                if chunk:
                    yield f"data: {chunk}\n\n"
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
