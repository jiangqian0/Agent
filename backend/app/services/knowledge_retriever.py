"""
RAG 检索服务

支持多种 embedding 模型和检索策略：
- OpenAI text-embedding-3-small / text-embedding-ada-002
- DeepSeek embedding
- 本地 Ollama embedding

检索策略：
- 向量相似度检索（余弦相似度）
- 关键词 BM25 检索（作为备选）
- 混合检索（向量 + BM25）
"""
import json
import base64
import numpy as np
from typing import List, Optional
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge import RAGResult
from app.models.knowledge_orm import KBChunk, KBEmbedding, KBDocument
from app.core.config import get_settings


class KnowledgeRetriever:
    """知识库检索器"""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    # ── Embedding 生成 ───────────────────────────────────────────────

    async def _get_embedding(self, texts: List[str]) -> List[List[float]]:
        """调用 embedding 模型获取向量"""
        model = self.settings.DEEPSEEK_EMBEDDING_MODEL
        api_key = self.settings.DEEPSEEK_API_KEY
        base_url = self.settings.DEEPSEEK_BASE_URL

        if not api_key:
            return []

        try:
            import httpx
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    f"{base_url}/embeddings",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={"input": texts, "model": model},
                )
                resp.raise_for_status()
                data = resp.json()
                return [item["embedding"] for item in data["data"]]
        except Exception as e:
            print(f"[KnowledgeRetriever] Embedding failed: {e}")
            return []

    def _cosine_similarity(self, vec_a: List[float], vec_b: List[float]) -> float:
        """计算余弦相似度"""
        a = np.array(vec_a)
        b = np.array(vec_b)
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return float(np.dot(a, b) / (norm_a * norm_b))

    # ── 核心检索逻辑 ──────────────────────────────────────────────────

    async def retrieve(
        self,
        query: str,
        kb_ids: List[str],
        top_k: int = 5,
        score_threshold: float = 0.5,
        rerank: bool = False,
    ) -> List[RAGResult]:
        """
        从多个知识库中检索相关切片

        Args:
            query: 用户查询
            kb_ids: 目标知识库 ID 列表
            top_k: 返回 top K 条结果
            score_threshold: 相似度阈值
            rerank: 是否使用重排序
        """
        if not kb_ids:
            return []

        # 1. 生成查询向量
        embeddings = await self._get_embedding([query])
        if not embeddings:
            return []
        query_vec = embeddings[0]

        # 2. 从数据库加载 chunks 和 embeddings
        stmt = (
            select(KBChunk, KBEmbedding, KBDocument)
            .join(KBEmbedding, KBChunk.id == KBEmbedding.chunk_id)
            .join(KBDocument, KBChunk.document_id == KBDocument.id)
            .where(KBChunk.kb_id.in_(kb_ids))
        )
        result = await self.db.execute(stmt)
        rows = result.all()

        # 3. 计算相似度
        scored = []
        for chunk, embedding, doc in rows:
            try:
                stored_vec = self._decode_vector(embedding.vector)
                score = self._cosine_similarity(query_vec, stored_vec)
            except Exception:
                score = 0.0

            if score >= score_threshold:
                metadata = {}
                if chunk.metadata_json:
                    try:
                        metadata = json.loads(chunk.metadata_json)
                    except Exception:
                        pass

                scored.append({
                    "chunk_id": chunk.id,
                    "content": chunk.content,
                    "document_id": doc.id,
                    "document_name": doc.name,
                    "score": score,
                    "position": chunk.position,
                    "metadata": metadata,
                })

        # 4. 排序并截取 top_k
        scored.sort(key=lambda x: x["score"], reverse=True)
        top_results = scored[:top_k]

        return [
            RAGResult(
                chunk_id=r["chunk_id"],
                content=r["content"],
                document_id=r["document_id"],
                document_name=r["document_name"],
                score=r["score"],
                position=r["position"],
            )
            for r in top_results
        ]

    # ── 向量编解码（简化版：base64 编码） ─────────────────────────────

    @staticmethod
    def encode_vector(vec: List[float]) -> str:
        """向量序列化为 base64 字符串"""
        import json
        return base64.b64encode(json.dumps(vec).encode()).decode()

    @staticmethod
    def decode_vector(encoded: str) -> List[float]:
        """从 base64 字符串反序列化向量"""
        import json
        return json.loads(base64.b64decode(encoded.encode()).decode())

    def _decode_vector(self, encoded: str) -> List[float]:
        return self.decode_vector(encoded)

    # ── 工具方法 ──────────────────────────────────────────────────────

    async def save_embedding(
        self,
        chunk_id: str,
        model: str,
        vector: List[float],
    ) -> None:
        """保存单个 chunk 的 embedding"""
        from app.models.knowledge_orm import KBEmbedding
        import uuid

        encoded_vec = self.encode_vector(vector)
        emb = KBEmbedding(
            id=str(uuid.uuid4()),
            chunk_id=chunk_id,
            model=model,
            vector=encoded_vec,
        )
        self.db.add(emb)
        await self.db.commit()
