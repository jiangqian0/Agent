"""
数据库模型包
"""
from app.models.user import User, UserRole, UserCreate, UserUpdate
from app.models.chat import ChatRequest, ChatResponse, Message, ToolCall, ConfirmationRequest
from app.models.session import Session, SessionCreate, SessionResponse, SessionListResponse
from app.models.knowledge import (
    KnowledgeBase, KnowledgeBaseCreate, KnowledgeBaseUpdate, KnowledgeBaseListResponse,
    KBDocument, KBDocumentResponse, KBUploadResponse,
    KBChunk,
    RAGResult, RAGQueryRequest, RAGQueryResponse,
    build_rag_system_prompt,
)
from app.models.knowledge_orm import (
    KnowledgeBase as KnowledgeBaseORM,
    KBDocument as KBDocumentORM,
    KBChunk as KBChunkORM,
    KBEmbedding as KBEmbeddingORM,
    ChunkStrategy as ChunkStrategyEnum,
    KBDocStatus as KBDocStatusEnum,
)

__all__ = [
    # 用户
    "User", "UserRole", "UserCreate", "UserUpdate",
    # 聊天
    "ChatRequest", "ChatResponse", "Message", "ToolCall", "ConfirmationRequest",
    # 会话
    "Session", "SessionCreate", "SessionResponse", "SessionListResponse",
    # 知识库（Pydantic）
    "KnowledgeBase", "KnowledgeBaseCreate", "KnowledgeBaseUpdate", "KnowledgeBaseListResponse",
    "KBDocument", "KBDocumentResponse", "KBUploadResponse",
    "KBChunk",
    "RAGResult", "RAGQueryRequest", "RAGQueryResponse",
    "build_rag_system_prompt",
    # 知识库（ORM）
    "KnowledgeBaseORM", "KBDocumentORM", "KBChunkORM", "KBEmbeddingORM",
    "ChunkStrategyEnum", "KBDocStatusEnum",
]
