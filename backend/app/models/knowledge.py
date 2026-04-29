"""
知识库数据模型（Pydantic）

与数据库表结构对齐，参考 docs/agent-architecture-standard.md
"""
from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Optional, List, Literal, Any
from datetime import datetime


def to_camel(string: str) -> str:
    """将 snake_case 转换为 camelCase"""
    components = string.split('_')
    return components[0] + ''.join(x.title() for x in components[1:])


# ── 切片策略 ──────────────────────────────────────────────────────
class ChunkStrategy(str):
    """支持的切片策略"""
    NAIVE = "naive"           # 固定字符数切分
    SEMANTIC = "semantic"     # 语义切分（按句子/段落）
    RECURSIVE = "recursive"   # 递归字符切分（更细粒度）
    MARKDOWN = "markdown"     # Markdown 标题结构切分
    PDF_HEADING = "pdf_heading"  # PDF 按标题层级切分


CHUNK_STRATEGY_OPTIONS = [
    {"label": "固定字符切分（Naive）", "value": "naive", "description": "按固定字符数切分，速度快，适合结构简单的文档"},
    {"label": "语义切分（Semantic）", "value": "semantic", "description": "按句子和段落切分，保持语义完整性"},
    {"label": "递归字符切分（Recursive）", "value": "recursive", "description": "递归减小块大小，适合代码和复杂文档"},
    {"label": "Markdown 结构切分", "value": "markdown", "description": "按 Markdown 标题层级切分，适合技术文档"},
    {"label": "PDF 标题切分", "value": "pdf_heading", "description": "按 PDF 标题层级切分，适合 PDF 文档"},
]


# ── 知识库 ────────────────────────────────────────────────────────
class KnowledgeBase(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=to_camel,
    )

    id: str
    name: str
    description: Optional[str] = None
    # 切片参数
    chunk_strategy: Literal[
        "naive", "semantic", "recursive", "markdown", "pdf_heading"
    ] = "naive"
    chunk_size: int = Field(default=512, ge=100, le=2000, description="目标 chunk 字符数")
    chunk_overlap: int = Field(default=50, ge=0, le=500, description="相邻 chunk 重叠字符数")
    # 统计
    document_count: int = 0
    chunk_count: int = 0
    embedding_used: Optional[str] = None  # "text-embedding-3-small" / "text-embedding-ada-002" / "deepseek"
    created_at: int  # Unix timestamp (ms)
    updated_at: int


class KnowledgeBaseCreate(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=to_camel,
    )

    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    chunk_strategy: Literal[
        "naive", "semantic", "recursive", "markdown", "pdf_heading"
    ] = "naive"
    chunk_size: int = Field(default=512, ge=100, le=2000)
    chunk_overlap: int = Field(default=50, ge=0, le=500)


class KnowledgeBaseUpdate(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=to_camel,
    )

    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    chunk_strategy: Optional[Literal[
        "naive", "semantic", "recursive", "markdown", "pdf_heading"
    ]] = None
    chunk_size: Optional[int] = Field(None, ge=100, le=2000)
    chunk_overlap: Optional[int] = Field(None, ge=0, le=500)


class KnowledgeBaseListResponse(BaseModel):
    items: List[KnowledgeBase]
    total: int


# ── 文档 ──────────────────────────────────────────────────────────
class KBDocumentStatus(str):
    """文档处理状态"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class KBDocument(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=to_camel,
    )

    id: str
    kb_id: str
    name: str                    # 原始文件名
    file_path: str               # 存储路径
    file_size: int               # 文件大小（字节）
    file_type: str               # 文件类型（pdf/txt/md/docx/html 等）
    status: Literal[
        "pending", "processing", "completed", "failed"
    ] = "pending"
    chunk_count: int = 0         # 该文档产生的 chunk 数
    error_message: Optional[str] = None
    created_at: int
    updated_at: int


class KBDocumentResponse(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=to_camel,
    )

    id: str
    kb_id: str
    name: str
    file_size: int
    file_type: str
    status: str
    chunk_count: int
    error_message: Optional[str] = None
    created_at: int


class KBUploadResponse(BaseModel):
    document: KBDocumentResponse
    message: str


# ── 切片（Chunk）───────────────────────────────────────────────────
class KBChunk(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=to_camel,
    )

    id: str
    kb_id: str
    document_id: str
    content: str                 # 原始文本内容
    content_length: int          # 字符数
    position: int                # 在原文档中的位置顺序
    metadata: dict = Field(default_factory=dict)  # 额外元数据（页码、章节等）
    created_at: int


# ── RAG 检索结果 ──────────────────────────────────────────────────
class RAGResult(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=to_camel,
    )

    chunk_id: str
    content: str
    document_id: str
    document_name: str
    score: float = Field(..., ge=0.0, le=1.0)  # 相似度分数
    position: int


class RAGQueryRequest(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=to_camel,
    )

    query: str = Field(..., min_length=1, max_length=2000)
    kb_ids: List[str] = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)
    score_threshold: float = Field(default=0.5, ge=0.0, le=1.0)


class RAGQueryResponse(BaseModel):
    results: List[RAGResult]
    query: str
    total_chunks_searched: int


# ── 检索增强的系统提示生成 ────────────────────────────────────────
def build_rag_system_prompt(kb_ids: List[str], results: List[RAGResult]) -> str:
    """根据检索结果生成 RAG 系统提示片段"""
    if not results:
        return ""

    kb_result_map = {}
    for r in results:
        kb_result_map.setdefault(r.document_name, []).append(r.content)

    lines = [
        "【参考知识】以下是从知识库中检索到的相关资料，请结合这些内容回答用户问题：\n"
    ]
    for doc_name, chunks in kb_result_map.items():
        lines.append(f"\n## 📄 {doc_name}")
        for i, chunk in enumerate(chunks, 1):
            lines.append(f"\n【片段 {i}】{chunk}")
    lines.append("\n⚠️ 注意：回答时请基于以上知识库内容，如果知识库没有相关信息，请如实告知。")

    return "\n".join(lines)
