from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from typing import Optional, List
import json
import sys
import os
import contextlib
import asyncio

# 线程池，用于在不阻塞 uvicorn 主线程的情况下运行 Agent
from concurrent.futures import ThreadPoolExecutor
_agent_executor = ThreadPoolExecutor(max_workers=4)

from app.models.chat import ChatRequest, ChatResponse
from app.core.agent import get_agent
from app.skills.hooks import get_hook_manager

router = APIRouter(prefix="/chat", tags=["chat"])

_token_usage = {"total_tokens": 0, "total_cost": 0.0}


def _run_with_model(agent, user_task: str, model: Optional[str], api_key: Optional[str] = None, base_url: Optional[str] = None, forced_tools: Optional[List[str]] = None, knowledge_context: str = ""):
    """Run agent stream, temporarily overriding the model/client if requested."""
    original_client = None
    original_model = None

    # 当选择了特定模型时，需要配置对应的 client
    if model:
        from app.core.config import get_settings
        settings = get_settings()
        llm_config = settings.get_llm_config()

        # 如果前端传了 api_key，优先使用前端的配置
        # 否则根据选择的模型使用后端配置的对应参数
        final_api_key = api_key if api_key else llm_config.api_key

        # 根据模型选择正确的 base_url
        model_base_urls = {
            "qwen3-max": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
            "deepseek-chat": "https://api.deepseek.com/v1",
            "gpt-4o": "https://api.openai.com/v1",
            "gpt-4o-mini": "https://api.openai.com/v1",
            "claude-3-5-sonnet": "https://api.anthropic.com/v1",
            "gemini-2.0-flash": "https://generativelanguage.googleapis.com/v1beta/openai/",
            "o3-mini": "https://api.openai.com/v1",
        }
        final_base_url = base_url if base_url else model_base_urls.get(model, llm_config.base_url)

        try:
            from openai import OpenAI
            original_client = agent.client
            original_model = agent.model
            agent.client = OpenAI(api_key=final_api_key, base_url=final_base_url)
            agent.model = model
            print(f"[Chat] 使用模型 {model}（base_url={final_base_url}）")
        except Exception as e:
            print(f"[Chat] 创建 API 客户端失败: {e}")
            if original_client:
                agent.client = original_client
            if original_model:
                agent.model = original_model

    try:
        # 注入知识库上下文（如果提供）
        if knowledge_context:
            agent.inject_knowledge_context(knowledge_context)
        yield from agent.run_stream(user_task, forced_tools=forced_tools)
    finally:
        if original_client:
            agent.client = original_client
        if original_model:
            agent.model = original_model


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


async def _rewrite_query_for_retrieval(query: str) -> List[str]:
    """调用 LLM 将用户查询改写为多个优化的检索查询。"""
    try:
        settings = get_settings()
        if not settings.DEEPSEEK_API_KEY:
            return [query]

        import httpx
        rewrite_prompt = f"""你是一个检索查询优化专家。请将以下用户问题改写为3-5个多样化的检索查询，每个查询针对同一语义的不同表达角度。

要求：
1. 覆盖关键词、同义词、常见表达方式
2. 如果原问题是中文，额外生成英文版本；如果原问题是英文，额外生成中文版本
3. 每个查询不超过50字
4. 直接输出查询列表，每行一个，不要其他解释

用户问题：{query}"""

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{settings.DEEPSEEK_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": settings.DEEPSEEK_MODEL,
                    "messages": [{"role": "user", "content": rewrite_prompt}],
                    "temperature": 0.3,
                },
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"].strip()

        lines = [l.strip() for l in text.split("\n") if l.strip()]
        queries = [l for l in lines if len(l) >= 3 and not l.startswith("#") and not l.lower().startswith("query")]
        return queries[:5] if queries else [query]
    except Exception as e:
        print(f"[Chat] 查询改写失败，使用原查询: {e}")
        return [query]


async def _retrieve_knowledge_context(
    query: str,
    kb_ids: List[str],
) -> str:
    """从知识库检索相关上下文。

    流程：查询改写 → 多查询并行检索 → 合并去重
    """
    if not kb_ids:
        return ""

    try:
        # 步骤1：查询改写
        rewritten = await _rewrite_query_for_retrieval(query)
        all_queries = [query] + [q for q in rewritten if q != query]
        print(f"[Chat] 查询改写完成，共 {len(all_queries)} 个查询: {all_queries[:3]}{'...' if len(all_queries) > 3 else ''}")

        # 步骤2：多查询并行检索
        from app.db.session import get_db_context
        from app.services.knowledge_retriever import KnowledgeRetriever

        all_results = []
        seen_ids = set()

        for q in all_queries:
            try:
                async with get_db_context() as db:
                    retriever = KnowledgeRetriever(db)
                    results = await retriever.retrieve(
                        query=q,
                        kb_ids=kb_ids,
                        top_k=10,
                        score_threshold=0.3,
                    )
                    for r in results:
                        if r.chunk_id not in seen_ids:
                            seen_ids.add(r.chunk_id)
                            all_results.append(r)
            except Exception as e:
                print(f"[Chat] 检索查询 '{q[:30]}' 失败: {e}")
                continue

        if not all_results:
            return ""

        # 拼接检索结果为上下文
        context_parts = []
        context_parts.append("\n\n[知识库检索结果]\n")
        for i, r in enumerate(all_results, 1):
            context_parts.append(
                f"--- 来源：{r.document_name} (相关度: {r.score:.2f}) ---\n{r.content}\n"
            )

        return "\n".join(context_parts)

    except Exception as e:
        print(f"[Chat] 知识库检索失败: {e}")
        return ""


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

    # 知识库检索（如果指定了知识库）
    knowledge_context = ""
    if request.knowledge_base_ids:
        knowledge_context = await _retrieve_knowledge_context(
            query=request.message,
            kb_ids=request.knowledge_base_ids,
        )
        if knowledge_context:
            print(f"[Chat] 知识库检索到 {len(knowledge_context)} 字符的上下文")
        else:
            print(f"[Chat] 知识库检索为空（kb_ids={request.knowledge_base_ids}，message=\"{request.message[:50]}\"）")

    full_response = ""
    tool_used = None
    tool_result = None
    iterations = 0

    for chunk in _run_with_model(
        agent,
        request.message,
        request.model,
        request.api_key,
        request.base_url,
        request.forced_tools,
        knowledge_context,
    ):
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

    # 知识库检索（如果指定了知识库）
    knowledge_context = ""
    if request.knowledge_base_ids:
        knowledge_context = await _retrieve_knowledge_context(
            query=request.message,
            kb_ids=request.knowledge_base_ids,
        )
        if knowledge_context:
            print(f"[Chat] 知识库检索到 {len(knowledge_context)} 字符的上下文")
        else:
            print(f"[Chat] 知识库检索为空（kb_ids={request.knowledge_base_ids}，message=\"{request.message[:50]}\"）")

    async def generate():
        nonlocal full_response
        # 用 queue.Queue 在独立线程和异步生成器之间传递 SSE chunk
        import queue
        import threading
        q: queue.Queue = queue.Queue()

        def worker():
            """在工作线程中运行同步生成器，将每个 chunk 放入队列"""
            try:
                for chunk in _run_with_model(
                    agent, request.message, request.model,
                    request.api_key, request.base_url, request.forced_tools,
                    knowledge_context,
                ):
                    q.put(chunk)
            except Exception as e:
                q.put(e)
            finally:
                q.put(None)  # 发送结束信号

        # 启动工作线程（不阻塞 uvicorn 主线程）
        t = threading.Thread(target=worker)
        t.start()

        try:
            loop = asyncio.get_event_loop()
            while True:
                # 用 run_in_executor 让 q.get 在线程中执行，不阻塞 asyncio 事件循环
                # q.get 正常返回数据；超时 50ms 则抛出 queue.Empty，触发 except 继续轮询
                try:
                    item = await loop.run_in_executor(
                        None, lambda: q.get(block=True, timeout=0.05)
                    )
                except queue.Empty:
                    # 队列暂时为空，让出控制权给事件循环，继续等待
                    await asyncio.sleep(0.01)
                    continue

                if item is None:
                    break
                if isinstance(item, Exception):
                    raise item

                chunk = item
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
        finally:
            t.join()
            output_tokens = estimate_tokens(full_response)
            total_tokens = input_tokens + output_tokens
            cost = calculate_cost(total_tokens)
            _token_usage["total_tokens"] += total_tokens
            _token_usage["total_cost"] += cost

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "X-Accel-Buffering": "no",
            "Cache-Control": "no-cache, no-transform",
        },
    )


@router.post("/interrupt")
async def chat_interrupt():
    """打断当前正在进行的 Agent 流。

    设置 agent._interrupted = True，让 run_stream 在下次迭代检测到后停止。
    """
    agent = get_agent()
    agent._interrupted = True
    print("[Chat] 打断信号已发送")
    return {"status": "ok", "message": "打断信号已发送"}


@router.post("/confirm-mode")
async def chat_confirm_mode(request: dict, background_tasks: BackgroundTasks):
    """确认或拒绝多 Agent 模式建议。

    前端弹窗确认后调用此接口，设置 agent._mode_confirm_result，
    让 run_stream 中等待的确认逻辑继续执行。

    使用 BackgroundTasks 确保 HTTP 响应立即返回，
    避免同步处理阻塞 SSE 流。
    """
    agent = get_agent()
    mode = request.get("mode", "single")
    approved = request.get("approved", False)

    def _set_confirm():
        if approved:
            agent._mode_confirm_result = "approved"
            print(f"[Chat] 用户确认多 Agent 模式: {mode}")
        else:
            agent._mode_confirm_result = "rejected"
            print(f"[Chat] 用户拒绝多 Agent 模式，回退到 single")

    # 立即加入后台任务，确保 HTTP 响应不阻塞
    background_tasks.add_task(_set_confirm)
    return {"status": "ok", "mode": mode, "approved": approved}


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
