"""
文档解析与切片服务

支持多种文件格式：
- 文本文件（.txt, .md, .json）
- PDF 文件（使用 pdfplumber / PyPDF2）
- Markdown 文件（使用 mdformat / 结构化解析）
- 未来扩展：.docx, .html, .csv 等

切片策略：
- naive：固定字符数切分
- semantic：按句子切分（使用 nltk 或 langchain）
- recursive：递归字符切分
- markdown：按标题层级切分
- pdf_heading：按 PDF 标题/章节切分
"""
import os
import uuid
import json
import re
from typing import List, Tuple, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone
import logging

from app.models.knowledge_orm import (
    KBDocument as KBDocumentORM,
    KBChunk as KBChunkORM,
    KBDocStatus,
    KnowledgeBase as KnowledgeBaseORM,
)
from app.services.knowledge_retriever import KnowledgeRetriever

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """文档处理器"""

    # 支持的文件类型
    SUPPORTED_EXTENSIONS = {
        "txt", "md", "markdown",
        "pdf",
        "docx",
        "html", "htm",
        "json", "csv", "tsv",
        "py", "js", "ts", "java", "go", "rs", "cpp", "c", "h",
    }

    def __init__(self, db: AsyncSession):
        self.db = db
        self.retriever = KnowledgeRetriever(db)

    # ── 主流程 ────────────────────────────────────────────────────────

    async def process_document(
        self,
        doc_id: str,
        kb_id: str,
        chunk_strategy: str = "naive",
        chunk_size: int = 512,
        chunk_overlap: int = 50,
    ) -> bool:
        """
        处理单个文档：读取 → 解析 → 切片 → 入库

        Returns:
            bool: 处理是否成功
        """
        # 查询文档记录
        stmt = select(KBDocumentORM).where(KBDocumentORM.id == doc_id)
        result = await self.db.execute(stmt)
        doc = result.scalar_one_or_none()
        if not doc:
            logger.error("Document %s not found", doc_id)
            return False

        try:
            # 更新状态：处理中
            doc.status = KBDocStatus.PROCESSING
            doc.updated_at = datetime.now(timezone.utc)
            await self.db.commit()

            # 读取原始内容
            raw_text = await self._read_file(doc.file_path, doc.file_type)
            if not raw_text:
                raise ValueError("文件内容为空或无法解析")

            # 执行切片策略
            chunks = self._chunk_text(
                text=raw_text,
                strategy=chunk_strategy,
                chunk_size=chunk_size,
                overlap=chunk_overlap,
            )

            # 保存切片到数据库
            await self._save_chunks(doc_id, kb_id, chunks)

            # 生成并保存 embeddings（异步）
            # 这里可以改为后台任务
            await self._generate_embeddings_for_chunks(doc_id, kb_id, chunks)

            # 更新文档状态
            doc.status = KBDocStatus.COMPLETED
            doc.chunk_count = len(chunks)
            doc.updated_at = datetime.now(timezone.utc)
            await self.db.commit()

            # 更新 KB 统计
            kb_stmt = select(KnowledgeBaseORM).where(KnowledgeBaseORM.id == kb_id)
            kb_result = await self.db.execute(kb_stmt)
            kb_record = kb_result.scalar_one_or_none()
            if kb_record:
                kb_record.chunk_count = (kb_record.chunk_count or 0) + len(chunks)
                kb_record.updated_at = datetime.now(timezone.utc)
                await self.db.commit()

            logger.info("Document %s processed: %d chunks", doc_id, len(chunks))
            return True

        except Exception as e:
            logger.exception("Document processing failed: %s", e)
            doc.status = KBDocStatus.FAILED
            doc.error_message = str(e)
            doc.updated_at = datetime.now(timezone.utc)
            await self.db.commit()
            return False

    # ── 文件读取 ──────────────────────────────────────────────────────

    async def _read_file(self, file_path: str, file_type: str) -> str:
        """根据文件类型读取内容"""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"文件未找到: {file_path}")

        # 文本类文件
        if file_type in ("txt", "md", "markdown", "json", "csv", "tsv", "py", "js", "ts", "java", "go", "rs", "cpp", "c", "h"):
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()

        # PDF 文件
        elif file_type == "pdf":
            return await self._read_pdf(file_path)

        # DOCX 文件
        elif file_type == "docx":
            return await self._read_docx(file_path)

        # HTML 文件
        elif file_type in ("html", "htm"):
            return await self._read_html(file_path)

        else:
            raise ValueError(f"不支持的文件类型: {file_type}")

    @staticmethod
    async def _read_pdf(file_path: str) -> str:
        """读取 PDF 文件（需要安装 pdfplumber 或 PyPDF2）"""
        try:
            import pdfplumber
            text_parts = []
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        text_parts.append(text)
            return "\n\n".join(text_parts)
        except ImportError:
            raise ImportError("请安装 pdfplumber: pip install pdfplumber")

    @staticmethod
    async def _read_docx(file_path: str) -> str:
        """读取 DOCX 文件（需要安装 python-docx）"""
        try:
            import docx
            doc = docx.Document(file_path)
            return "\n".join([para.text for para in doc.paragraphs if para.text.strip()])
        except ImportError:
            raise ImportError("请安装 python-docx: pip install python-docx")

    @staticmethod
    async def _read_html(file_path: str) -> str:
        """读取 HTML 文件（去除标签）"""
        try:
            from bs4 import BeautifulSoup
            with open(file_path, "r", encoding="utf-8") as f:
                soup = BeautifulSoup(f.read(), "html.parser")
            return soup.get_text(separator="\n", strip=True)
        except ImportError:
            raise ImportError("请安装 beautifulsoup4: pip install beautifulsoup4")

    # ── 切片策略 ──────────────────────────────────────────────────────

    def _chunk_text(
        self,
        text: str,
        strategy: str = "naive",
        chunk_size: int = 512,
        overlap: int = 50,
    ) -> List[str]:
        """
        执行文本切片

        Args:
            text: 原始文本
            strategy: 切片策略（naive / semantic / recursive / markdown / pdf_heading）
            chunk_size: 目标切片大小（字符数）
            overlap: 相邻切片重叠字符数

        Returns:
            List[str]: 切片列表
        """
        if not text.strip():
            return []

        if strategy == "naive":
            return self._chunk_naive(text, chunk_size, overlap)

        elif strategy == "semantic":
            return self._chunk_semantic(text, chunk_size, overlap)

        elif strategy == "recursive":
            return self._chunk_recursive(text, chunk_size, overlap)

        elif strategy == "markdown":
            return self._chunk_markdown(text, chunk_size, overlap)

        elif strategy == "pdf_heading":
            # PDF heading 切片需要在 _read_pdf 时保留标题信息
            # 这里暂用 naive 作为 fallback
            return self._chunk_naive(text, chunk_size, overlap)

        else:
            return self._chunk_naive(text, chunk_size, overlap)

    @staticmethod
    def _chunk_naive(text: str, chunk_size: int, overlap: int) -> List[str]:
        """固定字符切分（最基础）"""
        chunks = []
        start = 0
        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end]
            chunks.append(chunk)
            start = end - overlap  # 回退 overlap 字符
        return chunks

    @staticmethod
    def _chunk_semantic(text: str, chunk_size: int, overlap: int) -> List[str]:
        """
        语义切分：按句子切分，合并到 chunk_size 以内

        需要 nltk 或 simpler 的句子分割
        """
        try:
            import nltk
            # 下载 punkt 模型（首次使用）
            try:
                nltk.data.find("tokenizers/punkt")
            except LookupError:
                nltk.download("punkt")

            sentences = nltk.sent_tokenize(text)
        except ImportError:
            # 降级方案：按标点分割
            sentences = re.split(r"(?<=[.!?。！？])\s+", text)

        chunks = []
        current_chunk = []
        current_len = 0

        for sent in sentences:
            sent_len = len(sent)
            if current_len + sent_len > chunk_size and current_chunk:
                chunks.append("".join(current_chunk))
                # 保留最后 overlap 字符的内容（简化处理）
                keep = "".join(current_chunk)[-overlap:]
                current_chunk = [keep] if keep else []
                current_len = len(current_chunk[0]) if current_chunk else 0

            current_chunk.append(sent)
            current_len += sent_len

        if current_chunk:
            chunks.append("".join(current_chunk))

        return chunks

    @staticmethod
    def _chunk_recursive(text: str, chunk_size: int, overlap: int) -> List[str]:
        """
        递归字符切分：先按双换行符切分，再按句号/换行切分
        适合代码和复杂文档
        """
        separators = ["\n\n", "\n", " ", ""]

        def split_text_recursive(text: str, separators: List[str]) -> List[str]:
            if len(text) <= chunk_size:
                return [text]

            sep = separators[0] if separators else ""
            if sep:
                splits = text.split(sep)
            else:
                splits = [text[i:i + chunk_size] for i in range(0, len(text), chunk_size)]

            chunks = []
            for split in splits:
                if len(split) <= chunk_size:
                    chunks.append(split)
                else:
                    chunks.extend(split_text_recursive(split, separators[1:]))
            return chunks

        raw_chunks = split_text_recursive(text, separators)
        # 应用 overlap
        if overlap <= 0:
            return raw_chunks

        result = []
        for i, chunk in enumerate(raw_chunks):
            if i > 0:
                prev = raw_chunks[i - 1]
                overlap_text = prev[-overlap:] if len(prev) > overlap else prev
                chunk = overlap_text + chunk
            result.append(chunk)
        return result

    @staticmethod
    def _chunk_markdown(text: str, chunk_size: int, overlap: int) -> List[str]:
        """
        Markdown 结构切分：按标题（# ## ###）切分

        保持章节完整性，如果章节超过 chunk_size 则降级为 recursive
        """
        # 提取标题行
        heading_pattern = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)
        matches = list(heading_pattern.finditer(text))

        if not matches:
            # 无标题，降级为 naive
            return DocumentProcessor._chunk_naive(text, chunk_size, overlap)

        chunks = []
        for i, match in enumerate(matches):
            start = match.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            section = text[start:end]

            if len(section) <= chunk_size:
                chunks.append(section)
            else:
                # 章节过大，内部递归切分
                sub_chunks = DocumentProcessor._chunk_recursive(section, chunk_size, overlap)
                chunks.extend(sub_chunks)

        return chunks

    # ── 保存切片 ──────────────────────────────────────��───────────────

    async def _save_chunks(
        self,
        doc_id: str,
        kb_id: str,
        chunks: List[str],
    ) -> None:
        """将切片保存到数据库"""
        for idx, content in enumerate(chunks):
            chunk = KBChunkORM(
                id=str(uuid.uuid4()),
                kb_id=kb_id,
                document_id=doc_id,
                content=content,
                content_length=len(content),
                position=idx,
                metadata_json=json.dumps({"index": idx}),
                created_at=datetime.now(timezone.utc),
            )
            self.db.add(chunk)

        await self.db.commit()

    # ── Embedding 生成 ─────────────────────────────────────────────────

    async def _generate_embeddings_for_chunks(
        self,
        doc_id: str,
        kb_id: str,
        chunks: List[str],
    ) -> None:
        """为所有切片生成 embedding 并保存"""
        if not chunks:
            return

        # 批量生成 embeddings
        embeddings = await self.retriever._get_embedding(chunks)
        if not embeddings:
            logger.warning("Failed to generate embeddings for doc %s", doc_id)
            return

        # 查询该文档的所有 chunk
        stmt = select(KBChunkORM).where(KBChunkORM.document_id == doc_id).order_by(KBChunkORM.position)
        result = await self.db.execute(stmt)
        chunk_orms = result.scalars().all()

        # 保存 embeddings
        model = self.retriever.settings.DEEPSEEK_EMBEDDING_MODEL
        for chunk_orm, vec in zip(chunk_orms, embeddings):
            await self.retriever.save_embedding(chunk_orm.id, model, vec)


# ── 异步处理入口 ────────────────────────────────────────────────────────

async def process_document_async(
    doc_id: str,
    kb_id: str,
    file_path: str,
    chunk_strategy: str = "naive",
    chunk_size: int = 512,
    chunk_overlap: int = 50,
) -> None:
    """
    异步文档处理入口（用于 FastAPI 后台任务）

    Args:
        doc_id: 文档 ID
        kb_id: 知识库 ID
        file_path: 文件路径
        chunk_strategy: 切片策略
        chunk_size: 切片大小
        chunk_overlap: 重叠字符数
    """
    from app.db.session import get_db_context

    async with get_db_context() as db:
        processor = DocumentProcessor(db)

        # 查询知识库的 chunk_strategy
        from app.models.knowledge_orm import KnowledgeBase as KnowledgeBaseORM
        stmt = select(KnowledgeBaseORM).where(KnowledgeBaseORM.id == kb_id)
        result = await db.execute(stmt)
        kb = result.scalar_one_or_none()
        if not kb:
            logger.error("Knowledge base %s not found", kb_id)
            return

        strategy = chunk_strategy or kb.chunk_strategy.value
        size = chunk_size or kb.chunk_size
        overlap = chunk_overlap or kb.chunk_overlap

        await processor.process_document(
            doc_id=doc_id,
            kb_id=kb_id,
            chunk_strategy=strategy,
            chunk_size=size,
            chunk_overlap=overlap,
        )
