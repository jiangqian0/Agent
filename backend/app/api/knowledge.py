"""
知识库 API 路由

提供知识库、文档、切片、RAG 检索等完整 CRUD 接口
"""
from fastapi import APIRouter, HTTPException, UploadFile, File, Depends
from typing import List, Optional
import os
import uuid
from datetime import datetime
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db, Base
from app.models.knowledge import (
    KnowledgeBase, KnowledgeBaseCreate, KnowledgeBaseUpdate, KnowledgeBaseListResponse,
    KBDocumentResponse, KBUploadResponse,
    RAGQueryRequest, RAGQueryResponse, RAGResult,
    build_rag_system_prompt,
)
from app.models.knowledge_orm import (
    KnowledgeBase as KnowledgeBaseORM,
    KBDocument as KBDocumentORM,
    KBChunk as KBChunkORM,
    ChunkStrategy,
    KBDocStatus,
)
from app.services.knowledge_retriever import KnowledgeRetriever

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

# ── 知识库管理 ──────────────────────────────────────────────────────

@router.get("", response_model=KnowledgeBaseListResponse)
async def list_knowledge_bases(
    skip: int = 0,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """列出所有知识库（分页）"""
    stmt = select(KnowledgeBaseORM).order_by(desc(KnowledgeBaseORM.updated_at)).offset(skip).limit(limit)
    result = await db.execute(stmt)
    items = result.scalars().all()

    # 转换为 Pydantic 模型
    kb_list = [
        KnowledgeBase(
            id=kb.id,
            name=kb.name,
            description=kb.description,
            chunk_strategy=kb.chunk_strategy.value,
            chunk_size=kb.chunk_size,
            chunk_overlap=kb.chunk_overlap,
            document_count=kb.document_count,
            chunk_count=kb.chunk_count,
            embedding_used=kb.embedding_used,
            created_at=int(kb.created_at.timestamp() * 1000),
            updated_at=int(kb.updated_at.timestamp() * 1000),
        )
        for kb in items
    ]

    # 总数
    count_stmt = select(func.count()).select_from(KnowledgeBaseORM)
    count_result = await db.execute(count_stmt)
    total = count_result.scalar() or 0

    return KnowledgeBaseListResponse(items=kb_list, total=total)


@router.post("", response_model=KnowledgeBase)
async def create_knowledge_base(
    kb_in: KnowledgeBaseCreate,
    db: AsyncSession = Depends(get_db),
):
    """创建新知识库"""
    kb_id = str(uuid.uuid4())
    now = datetime.utcnow()

    kb = KnowledgeBaseORM(
        id=kb_id,
        name=kb_in.name,
        description=kb_in.description,
        chunk_strategy=ChunkStrategy(kb_in.chunk_strategy),
        chunk_size=kb_in.chunk_size,
        chunk_overlap=kb_in.chunk_overlap,
        document_count=0,
        chunk_count=0,
        created_at=now,
        updated_at=now,
    )
    db.add(kb)
    await db.commit()
    await db.refresh(kb)

    return KnowledgeBase(
        id=kb.id,
        name=kb.name,
        description=kb.description,
        chunk_strategy=kb.chunk_strategy.value,
        chunk_size=kb.chunk_size,
        chunk_overlap=kb.chunk_overlap,
        document_count=kb.document_count,
        chunk_count=kb.chunk_count,
        embedding_used=kb.embedding_used,
        created_at=int(kb.created_at.timestamp() * 1000),
        updated_at=int(kb.updated_at.timestamp() * 1000),
    )


@router.get("/{kb_id}", response_model=KnowledgeBase)
async def get_knowledge_base(
    kb_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取单个知识库详情"""
    stmt = select(KnowledgeBaseORM).where(KnowledgeBaseORM.id == kb_id)
    result = await db.execute(stmt)
    kb = result.scalar_one_or_none()

    if not kb:
        raise HTTPException(status_code=404, detail="知识库不存在")

    return KnowledgeBase(
        id=kb.id,
        name=kb.name,
        description=kb.description,
        chunk_strategy=kb.chunk_strategy.value,
        chunk_size=kb.chunk_size,
        chunk_overlap=kb.chunk_overlap,
        document_count=kb.document_count,
        chunk_count=kb.chunk_count,
        embedding_used=kb.embedding_used,
        created_at=int(kb.created_at.timestamp() * 1000),
        updated_at=int(kb.updated_at.timestamp() * 1000),
    )


@router.put("/{kb_id}", response_model=KnowledgeBase)
async def update_knowledge_base(
    kb_id: str,
    kb_in: KnowledgeBaseUpdate,
    db: AsyncSession = Depends(get_db),
):
    """更新知识库配置"""
    stmt = select(KnowledgeBaseORM).where(KnowledgeBaseORM.id == kb_id)
    result = await db.execute(stmt)
    kb = result.scalar_one_or_none()

    if not kb:
        raise HTTPException(status_code=404, detail="知识库不存在")

    update_data = kb_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if field == "chunk_strategy":
            setattr(kb, field, ChunkStrategy(value))
        else:
            setattr(kb, field, value)

    kb.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(kb)

    return KnowledgeBase(
        id=kb.id,
        name=kb.name,
        description=kb.description,
        chunk_strategy=kb.chunk_strategy.value,
        chunk_size=kb.chunk_size,
        chunk_overlap=kb.chunk_overlap,
        document_count=kb.document_count,
        chunk_count=kb.chunk_count,
        embedding_used=kb.embedding_used,
        created_at=int(kb.created_at.timestamp() * 1000),
        updated_at=int(kb.updated_at.timestamp() * 1000),
    )


@router.delete("/{kb_id}")
async def delete_knowledge_base(
    kb_id: str,
    db: AsyncSession = Depends(get_db),
):
    """删除知识库（级联删除所有文档和切片）"""
    stmt = select(KnowledgeBaseORM).where(KnowledgeBaseORM.id == kb_id)
    result = await db.execute(stmt)
    kb = result.scalar_one_or_none()

    if not kb:
        raise HTTPException(status_code=404, detail="知识库不存在")

    await db.delete(kb)
    await db.commit()
    return {"status": "success", "message": f"知识库 '{kb.name}' 已删除"}


# ── 文档管理 ────────────────────────────────────────────────────────

@router.post("/{kb_id}/upload", response_model=KBUploadResponse)
async def upload_document(
    kb_id: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """上传文档到知识库"""
    # 验证知识库存在
    stmt = select(KnowledgeBaseORM).where(KnowledgeBaseORM.id == kb_id)
    result = await db.execute(stmt)
    kb = result.scalar_one_or_none()
    if not kb:
        raise HTTPException(status_code=404, detail="知识库不存在")

    # 保存文件到本地（可替换为 S3/OSS）
    upload_dir = os.path.join("knowledge_files", kb_id)
    os.makedirs(upload_dir, exist_ok=True)
    file_ext = os.path.splitext(file.filename)[1]
    doc_id = str(uuid.uuid4())
    save_name = f"{doc_id}{file_ext}"
    save_path = os.path.join(upload_dir, save_name)

    try:
        content = await file.read()
        with open(save_path, "wb") as f:
            f.write(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件保存失败: {e}")

    # 创建文档记录
    doc = KBDocumentORM(
        id=doc_id,
        kb_id=kb_id,
        name=file.filename,
        file_path=save_path,
        file_size=len(content),
        file_type=file_ext.lstrip(".").lower(),
        status=KBDocStatus.PENDING,
        chunk_count=0,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(doc)
    # 立即更新知识库的文档计数
    kb.document_count += 1
    await db.commit()

    # 异步触发文档解析和切片（可改为 Celery 任务）
    # 这里简化为直接处理
    from app.services.knowledge_processor import process_document_async
    await process_document_async(doc_id, kb_id, save_path, kb.chunk_strategy.value, kb.chunk_size, kb.chunk_overlap)

    return KBUploadResponse(
        document=KBDocumentResponse(
            id=doc.id,
            kb_id=doc.kb_id,
            name=doc.name,
            file_size=doc.file_size,
            file_type=doc.file_type,
            status=doc.status.value,
            chunk_count=doc.chunk_count,
            error_message=doc.error_message,
            created_at=int(doc.created_at.timestamp() * 1000),
        ),
        message="文件上传成功，正在处理",
    )


@router.get("/{kb_id}/documents", response_model=List[KBDocumentResponse])
async def list_documents(
    kb_id: str,
    db: AsyncSession = Depends(get_db),
):
    """列出知识库中的所有文档"""
    stmt = select(KBDocumentORM).where(KBDocumentORM.kb_id == kb_id).order_by(desc(KBDocumentORM.created_at))
    result = await db.execute(stmt)
    docs = result.scalars().all()

    return [
        KBDocumentResponse(
            id=d.id,
            kb_id=d.kb_id,
            name=d.name,
            file_size=d.file_size,
            file_type=d.file_type,
            status=d.status.value,
            chunk_count=d.chunk_count,
            error_message=d.error_message,
            created_at=int(d.created_at.timestamp() * 1000),
        )
        for d in docs
    ]


@router.delete("/{kb_id}/documents/{doc_id}")
async def delete_document(
    kb_id: str,
    doc_id: str,
    db: AsyncSession = Depends(get_db),
):
    """删除文档（级联删除切片）"""
    stmt = select(KBDocumentORM).where(
        KBDocumentORM.kb_id == kb_id,
        KBDocumentORM.id == doc_id,
    )
    result = await db.execute(stmt)
    doc = result.scalar_one_or_none()

    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")

    await db.delete(doc)
    await db.commit()
    return {"status": "success", "message": f"文档 '{doc.name}' 已删除"}


# ── RAG 检索 ────────────────────────────────────────────────────────

@router.post("/query", response_model=RAGQueryResponse)
async def query_knowledge(
    req: RAGQueryRequest,
    db: AsyncSession = Depends(get_db),
):
    """从指定知识库中检索相关切片"""
    retriever = KnowledgeRetriever(db)
    results = await retriever.retrieve(
        query=req.query,
        kb_ids=req.kb_ids,
        top_k=req.top_k,
        score_threshold=req.score_threshold,
    )
    return RAGQueryResponse(
        results=results,
        query=req.query,
        total_chunks_searched=len(results),
    )
