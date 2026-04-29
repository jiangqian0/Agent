from pydantic import BaseModel, Field
from typing import Optional, List, Any, Literal


class Message(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str
    timestamp: Optional[str] = None


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    model: Optional[str] = None
    stream: bool = False
    agent_slug: Optional[str] = None  # 指定要使用的 Agent 配置（从 DB 加载人格/技能）
    api_key: Optional[str] = None  # 前端手动配置的 API Key（优先级高于环境变量）
    base_url: Optional[str] = None  # 前端手动配置的 Base URL（配合 api_key 使用）
    forced_tools: Optional[List[str]] = None  # 强制使用的工具列表
    knowledge_base_ids: Optional[List[str]] = None  # 关联的知识库 ID 列表（用于 RAG）


class ToolCall(BaseModel):
    tool: str
    instruction: str
    result: Optional[str] = None
    success: bool = True


class ChatResponse(BaseModel):
    response: str
    thought: Optional[str] = None
    tool_used: Optional[str] = None
    tool_result: Optional[str] = None
    iterations: int = 0
    session_id: str


class ConfirmationRequest(BaseModel):
    tool: str
    instruction: str
    session_id: Optional[str] = None
