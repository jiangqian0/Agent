from fastapi import APIRouter, HTTPException
from app.memory import MemoryManager

router = APIRouter(prefix="/memory", tags=["memory"])

mm = MemoryManager()


@router.get("")
async def get_memory():
    try:
        stats = mm.get_memory_stats()
        pm = stats.get('persistent_memory', {})
        return {
            "stats": {
                "total_memories": pm.get('total', 0),
                "total_sessions": stats.get('sessions', {}).get('total_sessions', 0),
                "working_memory_count": stats.get('working_memory_count', 0),
                "persistent_memory": pm,
                "by_type": pm.get('by_type', {})
            },
            "recent_memories": [],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/compact")
async def compact_context():
    try:
        result = mm.compact_if_needed()
        return {"success": True, "result": result}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/extract/conversation")
async def extract_from_conversation(
    user_message: str,
    tool_result: str = "",
    session_id: str | None = None,
):
    """对话轮次结束后调用，智能提取值得记忆的内容。

    Args:
        user_message: 用户发送的消息
        tool_result: 工具执行结果（可选）
        session_id: 会话 ID（可选）

    Returns:
        新增的记忆条目
    """
    try:
        from app.memory import MemoryManager
        mm = MemoryManager()
        new_memories = mm.knowledge_extractor.extract_from_conversation(
            user_message=user_message,
            tool_result=tool_result,
            max_new_memories=3,
        )
        return {
            "success": True,
            "extracted": [m.to_dict() if hasattr(m, "to_dict") else m for m in new_memories],
            "count": len(new_memories),
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


@router.post("/extract/forget")
async def trigger_forgetting():
    """定时触发遗忘：清理低价值记忆，增强高频记忆。"""
    try:
        from app.memory import MemoryManager
        mm = MemoryManager()
        forgotten = mm.knowledge_extractor.forget_unused(days_threshold=14, confidence_threshold=0.4)
        boosted = mm.knowledge_extractor.boost_frequently_used(boost_threshold=5)
        return {
            "success": True,
            "forgotten": forgotten,
            "boosted": boosted,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/memories/typed")
async def get_typed_memories(memory_type: str | None = None):
    """按类型获取记忆（支持新的记忆类型）。"""
    try:
        from app.memory import MemoryManager
        mm = MemoryManager()
        store = mm.store
        if memory_type:
            results = store.search_memories(source_type=memory_type, limit=50)
        else:
            results = store.search_memories(limit=50)
        return {"success": True, "memories": results}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/memory/stats")
async def get_memory_stats():
    try:
        from app.memory import MemoryManager
        mm = MemoryManager()
        stats = mm.get_memory_stats()
        return {"success": True, "stats": stats}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/stats")
async def get_memory_stats():
    try:
        stats = mm.get_memory_stats()
        return {"success": True, "stats": stats}
    except Exception as e:
        return {"success": False, "error": str(e)}
