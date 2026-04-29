"""
知识库 SQLAlchemy 数据库模型

注意：后端 API 请求/响应 使用 Pydantic 模型（app/models/knowledge.py），
ORM 模型在这里定义。
"""
import enum
from datetime import datetime
from sqlalchemy import (
    Column, String, Integer, DateTime, Enum as SQLEnum, ForeignKey, Text, Boolean, Float
)
from sqlalchemy.orm import relationship
from app.db.session import Base


# ── 枚举 ────────────────────────────────────────────────────────────
class ChunkStrategy(str, enum.Enum):
    """切片策略"""
    NAIVE = "naive"
    SEMANTIC = "semantic"
    RECURSIVE = "recursive"
    MARKDOWN = "markdown"
    PDF_HEADING = "pdf_heading"


class KBDocStatus(str, enum.Enum):
    """文档处理状态"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


# ── 知识库表 ────────────────────────────────────────────────────────
class KnowledgeBase(Base):
    """知识库"""
    __tablename__ = "knowledge_bases"

    id = Column(String(64), primary_key=True, nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)

    # 切片策略
    chunk_strategy = Column(
        SQLEnum(ChunkStrategy),
        default=ChunkStrategy.NAIVE,
        nullable=False,
    )
    chunk_size = Column(Integer, default=512, nullable=False)
    chunk_overlap = Column(Integer, default=50, nullable=False)

    # 统计
    document_count = Column(Integer, default=0, nullable=False)
    chunk_count = Column(Integer, default=0, nullable=False)
    embedding_used = Column(String(50), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # 关联文档
    documents = relationship("KBDocument", back_populates="kb", cascade="all, delete-orphan")


# ── 文档表 ─────────────────────────────────────────────────────────
class KBDocument(Base):
    """知识库文档（文件）"""
    __tablename__ = "kb_documents"

    id = Column(String(64), primary_key=True, nullable=False)
    kb_id = Column(String(64), ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(200), nullable=False)          # 原始文件名
    file_path = Column(String(500), nullable=False)     # 存储路径
    file_size = Column(Integer, nullable=False)         # 文件大小（字节）
    file_type = Column(String(50), nullable=False)      # 文件类型（pdf/txt/md/docx）

    status = Column(SQLEnum(KBDocStatus), default=KBDocStatus.PENDING, nullable=False)
    chunk_count = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # 关联
    kb = relationship("KnowledgeBase", back_populates="documents")
    chunks = relationship("KBChunk", back_populates="document", cascade="all, delete-orphan")


# ── 切片表 ─────────────────────────────────────────────────────────
class KBChunk(Base):
    """文本切片"""
    __tablename__ = "kb_chunks"

    id = Column(String(64), primary_key=True, nullable=False)
    kb_id = Column(String(64), ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False)
    document_id = Column(String(64), ForeignKey("kb_documents.id", ondelete="CASCADE"), nullable=False)

    content = Column(Text, nullable=False)               # 原始文本内容
    content_length = Column(Integer, nullable=False)     # 字符数
    position = Column(Integer, default=0, nullable=False)  # 在原文档中的位置顺序

    # 元数据（JSON 字符串存储）
    metadata_json = Column(Text, nullable=True)  # 例如：{"page": 1, "heading": "Chapter 1"}

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # 关联
    document = relationship("KBDocument", back_populates="chunks")


# ── Embedding 向量表（可选：用于语义检索） ────────────────────────────
class KBEmbedding(Base):
    """切片 embedding 向量（支持 OpenAI / DeepSeek embedding）"""
    __tablename__ = "kb_embeddings"

    id = Column(String(64), primary_key=True, nullable=False)
    chunk_id = Column(String(64), ForeignKey("kb_chunks.id", ondelete="CASCADE"), nullable=False, unique=True)
    model = Column(String(50), nullable=False)           # embedding 模型名称
    vector = Column(String, nullable=False)              # base64 或 pgvector 存储（简化为文本）
    # 如果使用 pgvector，可改为 Column(ARRAY(Float), nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
