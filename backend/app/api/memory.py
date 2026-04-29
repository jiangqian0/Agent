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


@router.post("/extract/session")
async def extract_session_memories(session_id: str):
    """手动触发指定会话的记忆提取（刷新按钮）"""
    try:
        from app.memory import MemoryManager
        mm = MemoryManager()
        extracted = mm.extract_knowledge(session_id)
        return {
            "success": True,
            "extracted_count": len(extracted),
            "memories": [m.to_dict() if hasattr(m, "to_dict") else m for m in extracted] if extracted else []
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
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


@router.get("/settings")
async def get_memory_settings(session_id: str | None = None):
    """获取记忆设置（会话级别或全局）"""
    try:
        from app.memory import MemoryManager
        mm = MemoryManager()
        settings = mm.get_memory_settings(session_id)
        return {"success": True, "settings": settings}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post("/settings")
async def save_memory_settings(
    settings: dict,
    session_id: str | None = None,
):
    """保存记忆设置"""
    try:
        from app.memory import MemoryManager
        mm = MemoryManager()
        mm.save_memory_settings(settings, session_id)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/sessions")
async def get_session_list():
    """获取所有会话列表（带记忆数量）"""
    try:
        from app.memory import MemoryManager
        mm = MemoryManager()
        sessions = mm.get_session_list()
        return [
            {
                "id": s["id"],
                "title": s.get("title") or "无标题会话",
                "memoryCount": s.get("memoryCount", 0),
                "lastActiveAt": s.get("lastActiveAt", 0),
            }
            for s in sessions
        ]
    except Exception as e:
        return []


@router.get("/sessions/{session_id}/memories")
async def get_session_memories(session_id: str):
    """获取指定会话的所有记忆"""
    try:
        from app.memory import MemoryManager
        mm = MemoryManager()
        memories = mm.get_session_memories(session_id)
        return [
            {
                "id": m["id"],
                "content": m.get("content", ""),
                "memoryType": m.get("source_type", "reference"),
                "importance": m.get("confidence", 0.5),
                "createdAt": m.get("created_at", 0),
            }
            for m in memories
        ]
    except Exception as e:
        return []


@router.post("/import")
async def import_memories(
    target_session_id: str | None = None,
    memory_ids: list[str] = [],
):
    """从其他会话导入记忆（复制）"""
    try:
        from app.memory import MemoryManager
        mm = MemoryManager()
        imported = mm.import_memories_from_other_session(target_session_id, memory_ids)
        return {"success": True, "imported": imported}
    except Exception as e:
        return {"success": False, "error": str(e)}
