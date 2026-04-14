from fastapi import APIRouter, HTTPException
from typing import List
from app.models.session import Session, SessionCreate, SessionResponse, SessionListResponse
from app.memory import MemoryManager
from app.core.agent import get_agent

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("")
async def list_sessions():
    mm = MemoryManager()
    sessions = mm.list_sessions(limit=50)
    session_list = []
    for s in sessions:
        messages = mm.get_session_messages(s['id'])
        preview = ""
        if messages:
            first_user_msg = next((m for m in messages if m.get('role') == 'user'), None)
            if first_user_msg:
                preview = first_user_msg.get('content', '')[:30]
        session_list.append({
            'id': s['id'],
            'preview': preview or '新对话',
            'start_time': s['start_time'],
            'updated_at': s['start_time'],
            'message_count': len(messages),
            'task_count': s.get('task_count', 0)
        })
    return {"sessions": session_list, "total": len(session_list)}


@router.post("")
async def create_session():
    mm = MemoryManager()
    session = mm.create_session()
    agent = get_agent()
    agent.switch_session(session["id"])
    return {"session_id": session["id"], "id": session["id"]}


@router.get("/{session_id}/messages")
async def get_session_messages_endpoint(session_id: str):
    mm = MemoryManager()
    messages = mm.get_session_messages(session_id)
    return {"messages": messages, "total": len(messages)}


@router.get("/{session_id}")
async def get_session(session_id: str):
    mm = MemoryManager()
    session = mm.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    messages = mm.get_session_messages(session_id)
    message_list = []
    for msg in messages:
        message_list.append({
            'role': msg['role'],
            'content': msg['content'],
            'tool_used': msg.get('tool_used'),
            'tool_result': msg.get('tool_result'),
            'iterations': msg.get('iterations', 0)
        })
    return SessionResponse(
        id=session["id"],
        user_id=session.get("user_id"),
        start_time=session["start_time"],
        messages=message_list
    )


@router.post("/{session_id}/switch")
async def switch_session(session_id: str):
    from app.memory import MemoryManager
    mm = MemoryManager()
    session = mm.get_session(session_id)

    if not session:
        session = mm.create_session()

    agent = get_agent()
    success = agent.switch_session(session['id'])
    if not success:
        raise HTTPException(status_code=404, detail="会话切换失败")
    return {"status": "success", "session_id": session['id']}


@router.delete("/{session_id}")
async def delete_session(session_id: str):
    from app.memory import MemoryManager
    mm = MemoryManager()
    mm.delete_session(session_id)
    return {"status": "success", "message": f"会话 {session_id} 已删除"}


@router.get("/{session_id}/memories")
async def get_session_memories(session_id: str, memory_type: str = None):
    mm = MemoryManager()
    # Retrieve from persistent memories that mention this session
    raw = mm.retrieve(session_id, limit=20)
    if memory_type:
        raw = [m for m in raw if m.get("source_type") == memory_type]
    memories = [
        {
            "id": m.get("id", str(i)),
            "memoryType": m.get("source_type", "general"),
            "content": m.get("content", ""),
            "importance": m.get("confidence", 0.5),
            "tags": m.get("tags", []),
            "createdAt": m.get("created_at", 0),
        }
        for i, m in enumerate(raw)
    ]
    return {"memories": memories, "total": len(memories)}


@router.get("/{session_id}/tool-logs")
async def get_session_tool_logs(session_id: str):
    agent = get_agent()
    logs = agent.get_tool_log(session_id)
    tool_logs = [
        {
            "id": log.get("id", f"tool-{log.get('timestamp', '')}-{i}"),
            "toolName": log.get("tool", "unknown"),
            "toolProvider": "skill",
            "inputParams": {"instruction": log.get("instruction", "")},
            "output": {"result": log.get("result", "")},
            "error": None if log.get("success") else log.get("result", ""),
            "durationMs": log.get("duration_ms"),
            "status": "completed" if log.get("success") else "error",
            "createdAt": log.get("timestamp", 0) if isinstance(log.get("timestamp"), str) else log.get("created_at", 0),
        }
        for i, log in enumerate(logs)
    ]
    return {"logs": tool_logs, "total": len(tool_logs)}


@router.get("/{session_id}/file-changes")
async def get_session_file_changes(session_id: str):
    agent = get_agent()
    changes = agent.get_file_changes(session_id)
    file_changes = [
        {
            "id": change.get("id", f"fc-{change.get('timestamp', '')}-{i}"),
            "filePath": change.get("path", ""),
            "changeType": change.get("action", "modify"),
            "oldContent": change.get("old_content"),
            "newContent": change.get("new_content"),
            "createdAt": change.get("timestamp", 0) if isinstance(change.get("timestamp"), str) else change.get("created_at", 0),
        }
        for i, change in enumerate(changes)
    ]
    return {"changes": file_changes, "total": len(file_changes)}


@router.get("/{session_id}/collab-events")
async def get_session_collab_events(session_id: str):
    agent = get_agent()
    events = agent.get_collab_events(session_id)
    collab_events = [
        {
            "id": event.get("id", f"collab-{event.get('created_at', '')}-{i}"),
            "type": event.get("event_type", event.get("type", "")),
            "content": event.get("content", ""),
            "data": event.get("data", {}),
            "timestamp": event.get("timestamp", "") or (event.get("created_at", 0) if isinstance(event.get("created_at"), int) else ""),
        }
        for i, event in enumerate(events)
    ]
    return {"events": collab_events, "total": len(collab_events)}


@router.get("/{session_id}/hook-events")
async def get_session_hook_events(session_id: str):
    agent = get_agent()
    events = agent.get_hook_events(session_id)
    hook_events = [
        {
            "id": event.get("id", f"hook-{event.get('created_at', '')}-{i}"),
            "type": event.get("event_type", event.get("type", "")),
            "content": event.get("message", ""),
            "data": {
                "level": event.get("level", ""),
                "hook": event.get("hook", ""),
                "skill": event.get("skill", ""),
                **(event.get("data", {}) or {})
            },
            "timestamp": event.get("timestamp", "") or (event.get("created_at", 0) if isinstance(event.get("created_at"), int) else ""),
        }
        for i, event in enumerate(events)
    ]
    return {"events": hook_events, "total": len(hook_events)}
