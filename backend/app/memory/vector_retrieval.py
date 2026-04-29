import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal, is_db_available
from app.models.agent import AgentMemory
from app.llm.client import get_llm_client


class VectorRetrievalService:
    def __init__(self):
        self._embedding_cache: Dict[str, List[float]] = {}
        self._llm_client = None
        self._dimension = 1536

    def _get_llm_client(self):
        if self._llm_client is None:
            self._llm_client = get_llm_client()
        return self._llm_client

    async def _get_embedding_async(self, text: str) -> Optional[List[float]]:
        if text in self._embedding_cache:
            return self._embedding_cache[text]

        client = self._get_llm_client()
        if not client:
            return None

        loop = asyncio.get_event_loop()
        embedding = await loop.run_in_executor(None, lambda: client.get_embedding(text))

        if embedding:
            self._embedding_cache[text] = embedding
        return embedding

    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = sum(x * x for x in a) ** 0.5
        norm_b = sum(x * x for x in b) ** 0.5
        return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0

    async def search_memories(
        self,
        query: str,
        user_id: str = None,
        session_id: str = None,
        memory_type: str = None,
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        if not is_db_available():
            return []

        query_embedding = await self._get_embedding_async(query)
        if not query_embedding:
            return []

        try:
            async with AsyncSessionLocal() as db:
                base_sql = """
                    SELECT id, memory_type, content, importance, tags
                    FROM agent_memories
                    WHERE is_deleted = 0
                """
                params = {}
                conditions = []

                if user_id:
                    conditions.append("user_id = :user_id")
                    params["user_id"] = user_id

                if session_id:
                    conditions.append("session_id = :session_id")
                    params["session_id"] = session_id

                if memory_type:
                    conditions.append("memory_type = :memory_type")
                    params["memory_type"] = memory_type

                if conditions:
                    base_sql += " AND " + " AND ".join(conditions)

                sql = text(base_sql + " ORDER BY importance DESC LIMIT :limit")
                params["limit"] = limit * 2

                result = await db.execute(sql, params)
                rows = result.fetchall()

                memories = []
                for row in rows:
                    memory = {
                        "id": str(row.id),
                        "memory_type": row.memory_type,
                        "content": row.content,
                        "importance": row.importance,
                        "tags": row.tags or []
                    }

                    if row.tags and isinstance(row.tags, list):
                        emb_text = f"{row.content} {' '.join(row.tags)}"
                    else:
                        emb_text = row.content

                    emb = await self._get_embedding_async(emb_text)
                    if emb:
                        memory["_vector_score"] = self._cosine_similarity(query_embedding, emb)
                    else:
                        memory["_vector_score"] = 0.0

                    memories.append(memory)

                memories.sort(key=lambda m: m.get("_vector_score", 0), reverse=True)
                return memories[:limit]

        except Exception as e:
            print(f"[VectorRetrieval] Search error: {e}")
            return []

    def search_memories_sync(
        self,
        query: str,
        user_id: str = None,
        session_id: str = None,
        memory_type: str = None,
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """Synchronous wrapper for search_memories - avoids event loop issues."""
        if not is_db_available():
            return []

        query_embedding = self._get_embedding_sync(query)
        if not query_embedding:
            return []

        try:
            from sqlalchemy import text
            with self._get_sync_session() as conn:
                base_sql = """
                    SELECT id, memory_type, content, importance, tags
                    FROM agent_memories
                    WHERE is_deleted = 0
                """
                params = {}
                conditions = []

                if user_id:
                    conditions.append("user_id = :user_id")
                    params["user_id"] = user_id

                if session_id:
                    conditions.append("session_id = :session_id")
                    params["session_id"] = session_id

                if memory_type:
                    conditions.append("memory_type = :memory_type")
                    params["memory_type"] = memory_type

                if conditions:
                    base_sql += " AND " + " AND ".join(conditions)

                sql = text(base_sql + " ORDER BY importance DESC LIMIT :limit")
                params["limit"] = limit * 2

                result = conn.execute(sql, params)
                rows = result.fetchall()

                memories = []
                for row in rows:
                    memory = {
                        "id": str(row.id),
                        "memory_type": row.memory_type,
                        "content": row.content,
                        "importance": row.importance,
                        "tags": row.tags or []
                    }

                    emb_text = row.content
                    emb = self._get_embedding_sync(emb_text)
                    if emb:
                        memory["_vector_score"] = self._cosine_similarity(query_embedding, emb)
                    else:
                        memory["_vector_score"] = 0.0

                    memories.append(memory)

                memories.sort(key=lambda m: m.get("_vector_score", 0), reverse=True)
                return memories[:limit]

        except Exception as e:
            print(f"[VectorRetrieval] Sync search error: {e}")
            return []

    def _get_embedding_sync(self, text: str) -> Optional[List[float]]:
        """Synchronous embedding lookup."""
        if text in self._embedding_cache:
            return self._embedding_cache[text]

        client = self._get_llm_client()
        if not client:
            return None

        try:
            embedding = client.get_embedding(text)
            if embedding:
                self._embedding_cache[text] = embedding
            return embedding
        except Exception as e:
            print(f"[VectorRetrieval] Embedding error: {e}")
            return None

    def _get_sync_session(self):
        """Get a synchronous database session."""
        from app.db.session import SyncSessionLocal
        return SyncSessionLocal()

    async def save_memory(
        self,
        user_id: str,
        session_id: str,
        content: str,
        memory_type: str,
        importance: int = 5,
        tags: List[str] = None,
        extra_data: Dict[str, Any] = None
    ) -> Optional[str]:
        if not is_db_available():
            return None

        try:
            embedding = await self._get_embedding_async(content)
            memory_id = str(uuid.uuid4())

            async with AsyncSessionLocal() as db:
                await db.execute(
                    text("""
                        INSERT INTO agent_memories
                        (id, user_id, session_id, memory_type, content, embedding,
                         importance, tags, extra_data, created_at, updated_at)
                        VALUES
                        (:id, :user_id, :session_id, :memory_type, :content, :embedding,
                         :importance, :tags, :extra_data, :created_at, :updated_at)
                    """),
                    {
                        "id": memory_id,
                        "user_id": user_id,
                        "session_id": session_id,
                        "memory_type": memory_type,
                        "content": content,
                        "embedding": embedding,
                        "importance": importance,
                        "tags": tags or [],
                        "extra_data": extra_data or {},
                        "created_at": datetime.now(timezone.utc),
                        "updated_at": datetime.now(timezone.utc)
                    }
                )
                await db.commit()
                return memory_id

        except Exception as e:
            print(f"[VectorRetrieval] Save error: {e}")
            return None

    async def delete_memory(self, memory_id: str) -> bool:
        if not is_db_available():
            return False

        try:
            async with AsyncSessionLocal() as db:
                await db.execute(
                    text("UPDATE agent_memories SET is_deleted = 1 WHERE id = :id"),
                    {"id": memory_id}
                )
                await db.commit()
                return True
        except Exception as e:
            print(f"[VectorRetrieval] Delete error: {e}")
            return False


_vector_service: Optional[VectorRetrievalService] = None


def get_vector_service() -> VectorRetrievalService:
    global _vector_service
    if _vector_service is None:
        _vector_service = VectorRetrievalService()
    return _vector_service