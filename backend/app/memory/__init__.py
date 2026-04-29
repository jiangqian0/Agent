import asyncio
import json
import time
import uuid
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass

from app.memory.events import EventBus, MemoryEventType, get_event_bus
from app.memory.config import MemoryConfig


class WorkingMemory:
    CONTEXT_THRESHOLD = 3000

    def __init__(self, limit: Optional[int] = None):
        self._memory: List[Dict[str, Any]] = []
        self.limit = limit
        self._last_summary: str = ""

    def add(self, content: str, role: str = 'user') -> None:
        self._memory.append({
            'content': content,
            'role': role,
            'timestamp': int(time.time() * 1000)
        })

    def get_context(self, limit: int = 10, max_length: int = 4000) -> str:
        self._maybe_compress()

        if self._last_summary:
            context = f"[对话摘要]\n{self._last_summary}\n\n[最近消息]\n"
        else:
            context = "[当前对话]\n"

        recent = self._memory[-limit:] if len(self._memory) > limit else self._memory
        if not recent:
            return context + "(暂无)"

        for entry in recent:
            role = "用户" if entry.get('role') == 'user' else "助手"
            content = entry['content']
            if entry.get('role') == 'system':
                truncated = content[:200] if len(content) > 200 else content
            else:
                truncated = content[:150] if len(content) > 150 else content
            if len(context) + len(truncated) > max_length:
                context += f"{role}：{truncated[:max_length-len(context)-20]}...\n"
                break
            context += f"{role}：{truncated}\n"
        return context

    def get_execution_summary(self, limit: int = 5) -> str:
        """获取执行历史摘要（AgentScope 风格），提取关键工具调用和结果"""
        recent = self._memory[-limit:] if len(self._memory) > limit else self._memory
        summary_parts = []

        for entry in recent:
            role = entry.get('role', '')
            content = entry.get('content', '')

            if entry.get('role') == 'system':
                if '[步骤结果]' in content:
                    summary_parts.append(content[:100])
                elif '[文件变更]' in content:
                    summary_parts.append(content[:80])
            elif entry.get('role') == 'assistant' and content:
                summary_parts.append(f"助手：{content[:80]}")

        return "\n".join(summary_parts[-8:]) if summary_parts else "无执行记录"

    def _maybe_compress(self) -> None:
        total_len = sum(len(entry['content']) for entry in self._memory)
        if total_len > self.CONTEXT_THRESHOLD:
            self._compress()

    def _compress(self) -> None:
        if len(self._memory) <= 4:
            return

        recent = self._memory[-4:]
        summary_parts = []

        for entry in self._memory[:-4]:
            role = "用户" if entry.get('role') == 'user' else "助手"
            content = entry['content']
            summary_parts.append(f"{role}：{content[:150]}")

        self._last_summary = "\n".join(summary_parts[-8:])
        self._memory = recent

    def clear(self) -> None:
        self._memory = []
        self._last_summary = ""

    def get_all(self) -> List[Dict[str, Any]]:
        return self._memory.copy()

    def __len__(self) -> int:
        return len(self._memory)


class WorkingMemoryService:
    def __init__(self, config: MemoryConfig, event_bus: EventBus):
        self.config = config
        self.event_bus = event_bus
        self._working_memory = WorkingMemory(config.working_memory_limit)

    def add(self, content: str, role: str = 'user') -> None:
        self._working_memory.add(content, role)
        self.event_bus.emit(MemoryEventType.MEMORY_ADDED, {
            'memory_type': 'working',
            'content': content[:100],
            'role': role
        })

    def get_context(self, limit: int = 10) -> str:
        return self._working_memory.get_context(limit)

    def clear(self) -> None:
        self._working_memory.clear()
        self.event_bus.emit(MemoryEventType.WORKING_MEMORY_CLEARED, {})

    def get_all(self) -> List[Dict[str, Any]]:
        return self._working_memory.get_all()

    def should_compact(self) -> bool:
        total_tokens = sum(len(entry['content']) // 2 for entry in self._working_memory.get_all())
        threshold = self.config.compaction_threshold_percent * (128000 - 4096 - 13000)
        return total_tokens >= threshold


class SessionService:
    def __init__(self, store, event_bus: EventBus):
        self.store = store
        self.event_bus = event_bus

    def create(self, user_id: str = None) -> Dict[str, Any]:
        session_id = str(uuid.uuid4())
        now = int(time.time() * 1000)

        session = {
            'id': session_id,
            'user_id': user_id,
            'start_time': now,
            'end_time': None,
            'summary': None,
            'task_count': 0,
            'success_count': 0,
            'is_processed': False
        }

        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO sessions (id, user_id, start_time, end_time, summary, task_count, success_count, is_processed)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (session['id'], session['user_id'], session['start_time'], session['end_time'],
                  session['summary'], session['task_count'], session['success_count'], 0))

        self.event_bus.emit(MemoryEventType.SESSION_CREATED, {'session': session})
        return session

    def get(self, session_id: str) -> Optional[Dict[str, Any]]:
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM sessions WHERE id = ?', (session_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def end(self, session_id: str, summary: str = None) -> bool:
        now = int(time.time() * 1000)
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'UPDATE sessions SET end_time = ?, summary = ?, is_processed = 0 WHERE id = ?',
                (now, summary, session_id))
            success = cursor.rowcount > 0

        if success:
            self.event_bus.emit(MemoryEventType.SESSION_ENDED, {'session_id': session_id})
        return success

    def increment_task(self, session_id: str, success: bool = False) -> bool:
        session = self.get(session_id)
        if not session:
            return False

        updates = {'task_count': session['task_count'] + 1}
        if success:
            updates['success_count'] = session['success_count'] + 1

        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            set_clause = ', '.join(f"{k} = ?" for k in updates.keys())
            values = list(updates.values()) + [session_id]
            cursor.execute(f'UPDATE sessions SET {set_clause} WHERE id = ?', values)
            return cursor.rowcount > 0

    def get_stats(self) -> Dict[str, Any]:
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) FROM sessions')
            total = cursor.fetchone()[0] or 0
            cursor.execute('SELECT SUM(task_count), SUM(success_count) FROM sessions')
            row = cursor.fetchone()
            tasks = row[0] if row else 0
            success = row[1] if row else 0
            rate = (success / tasks * 100) if tasks > 0 else 0
            return {'total_sessions': total, 'total_tasks': tasks, 'total_success': success, 'success_rate': round(rate, 2)}

    def save_message(
        self,
        session_id: str,
        role: str,
        content: str,
        tool_used: str = None,
        tool_result: str = None,
        iterations: int = 0
    ) -> str:
        return self.store.save_session_message(session_id, role, content, tool_used, tool_result, iterations)

    def get_messages(self, session_id: str) -> List[Dict[str, Any]]:
        return self.store.get_session_messages(session_id)

    def delete(self, session_id: str) -> bool:
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM sessions WHERE id = ?', (session_id,))
            cursor.execute('DELETE FROM session_messages WHERE session_id = ?', (session_id,))
            return cursor.rowcount > 0

    def list_sessions(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT * FROM sessions ORDER BY start_time DESC LIMIT ? OFFSET ?',
                (limit, offset)
            )
            rows = cursor.fetchall()
            return [dict(row) for row in rows]


class ReflectionService:
    def __init__(self, store, event_bus: EventBus):
        self.store = store
        self.event_bus = event_bus

    def save(
        self,
        session_id: str,
        task: str,
        thought: str,
        action: str,
        result: str,
        reflection: str,
        success: bool
    ) -> str:
        reflection_id = str(uuid.uuid4())
        now = int(time.time() * 1000)

        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO reflections (id, session_id, task, thought, action, result, reflection, success, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (reflection_id, session_id, task, thought, action, result, reflection, 1 if success else 0, now))

        self.event_bus.emit(MemoryEventType.REFLECTION_SAVED, {
            'reflection_id': reflection_id,
            'session_id': session_id,
            'success': success
        })

        return reflection_id

    def get_recent(self, limit: int = 20, only_failures: bool = False) -> List[Dict[str, Any]]:
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            if only_failures:
                cursor.execute(
                    'SELECT * FROM reflections WHERE success = 0 ORDER BY created_at DESC LIMIT ?',
                    (limit,))
            else:
                cursor.execute('SELECT * FROM reflections ORDER BY created_at DESC LIMIT ?', (limit,))
            return [dict(row) for row in cursor.fetchall()]


class RetrievalService:
    def __init__(self, store, event_bus: EventBus):
        self.store = store
        self.event_bus = event_bus
        self._embedding_cache: Dict[str, List[float]] = {}
        self._llm_client = None

    def _get_llm_client(self):
        if self._llm_client is None:
            try:
                from app.llm.client import get_llm_client
                self._llm_client = get_llm_client()
            except Exception:
                pass
        return self._llm_client

    def _get_embedding(self, text: str) -> Optional[List[float]]:
        if text in self._embedding_cache:
            return self._embedding_cache[text]
        client = self._get_llm_client()
        if not client:
            return None
        embedding = client.get_embedding(text)
        if embedding:
            self._embedding_cache[text] = embedding
        return embedding

    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = sum(x * x for x in a) ** 0.5
        norm_b = sum(x * x for x in b) ** 0.5
        return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0

    def _simple_tokenize(self, text: str) -> List[str]:
        import re
        return re.findall(r'\w+', text.lower())

    def _keyword_score(self, query: str, content: str) -> float:
        query_words = set(self._simple_tokenize(query))
        content_words = set(self._simple_tokenize(content))
        if not query_words:
            return 0.0
        intersection = query_words & content_words
        return len(intersection) / len(query_words)

    def search(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        memories = self.store.search_memories(query=query, limit=limit * 2)

        if not memories:
            return []

        query_embedding = self._get_embedding(query)

        if query_embedding:
            for memory in memories:
                content = memory.get('content', '')
                emb = self._get_embedding(content)
                if emb:
                    memory['_vector_score'] = self._cosine_similarity(query_embedding, emb)
                else:
                    memory['_vector_score'] = 0.0

            memories.sort(key=lambda m: m.get('_vector_score', 0), reverse=True)
        else:
            for memory in memories:
                memory['_vector_score'] = self._keyword_score(query, memory.get('content', ''))

        results = memories[:limit]
        for memory in results:
            self.store.increment_usage(memory['id'])
            self.event_bus.emit(MemoryEventType.MEMORY_RETRIEVED, {'memory_id': memory['id']})
            memory.pop('_vector_score', None)

        return results

    def save(self, memory: Dict[str, Any]) -> str:
        memory_id = self.store.save_memory(memory)
        self.event_bus.emit(MemoryEventType.MEMORY_ADDED, {'memory_id': memory_id, 'source': 'retrieval'})
        return memory_id

    def update_confidence(self, memory_id: str, success: bool) -> bool:
        memory = self.store.get_memory(memory_id)
        if not memory:
            return False

        current = memory.get('confidence', 0.5)
        usage = memory.get('usage_count', 0)

        if success:
            new_confidence = min(1.0, current + (0.1 / (usage + 1)))
        else:
            new_confidence = max(0.0, current - 0.1)

        result = self.store.update_memory(memory_id, {'confidence': new_confidence})

        if result:
            self.event_bus.emit(MemoryEventType.MEMORY_UPDATED, {'memory_id': memory_id, 'confidence': new_confidence})

        return result


class MemoryManager:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, db_path: str = None, project_id: str = "default"):
        if hasattr(self, '_initialized'):
            return

        self._initialized = True
        self._config = MemoryConfig(db_path=db_path, project_id=project_id)
        self._event_bus = get_event_bus()

        from app.memory.store import MemoryStore
        self._store = MemoryStore(self._config.db_path)

        self._services = {
            'session': SessionService(self._store, self._event_bus),
            'reflection': ReflectionService(self._store, self._event_bus),
            'retrieval': RetrievalService(self._store, self._event_bus),
            'working': WorkingMemoryService(self._config, self._event_bus),
        }

        self._persistent_memory = None
        self._compaction = None
        self._session_memory_manager = None
        from app.memory.extraction import SmartExtractor
        self._smart_extractor = SmartExtractor(self)

        self._setup_event_handlers()

    def _setup_event_handlers(self):
        self._event_bus.subscribe(MemoryEventType.SESSION_ENDED, self._on_session_ended)

    def _on_session_ended(self, event):
        session_id = event.data.get('session_id')
        if session_id and self.knowledge_extractor:
            try:
                self.knowledge_extractor.extract_from_session(session_id)
            except Exception as e:
                print(f"[MemoryManager] Knowledge extraction failed: {e}")

    @property
    def config(self) -> MemoryConfig:
        return self._config

    @property
    def event_bus(self) -> EventBus:
        return self._event_bus

    @property
    def store(self):
        return self._store

    @property
    def persistent_memory(self):
        if self._persistent_memory is None:
            from app.memory.persistent_memory import PersistentMemoryManager
            self._persistent_memory = PersistentMemoryManager()
        return self._persistent_memory

    @property
    def compaction(self):
        if self._compaction is None:
            from app.memory.compaction import AutoCompaction, CompactionConfig
            self._compaction = AutoCompaction(config=CompactionConfig())
        return self._compaction

    @property
    def session_memory_manager(self):
        if self._session_memory_manager is None:
            from app.memory.session_memory import SessionMemoryManager, SessionMemoryConfig
            self._session_memory_manager = SessionMemoryManager(config=SessionMemoryConfig())
        return self._session_memory_manager

    @property
    def knowledge_extractor(self):
        return self._smart_extractor

    def add_working(self, content: str, role: str = 'user') -> None:
        self._services['working'].add(content, role)

    def get_working_context(self, limit: int = 10) -> str:
        return self._services['working'].get_context(limit)

    def clear_working(self) -> None:
        self._services['working'].clear()

    def create_session(self, user_id: str = None) -> Dict[str, Any]:
        return self._services['session'].create(user_id)

    def end_session(self, session_id: str, summary: str = None) -> bool:
        return self._services['session'].end(session_id, summary)

    def retrieve(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        results = self._services['retrieval'].search(query, limit)
        return results

    def retrieve_hybrid(self, query: str, limit: int = 5) -> Dict[str, Any]:
        markdown_results = self._get_markdown_results(query, limit)
        vector_results = self._get_vector_results(query, limit)
        sqlite_results = self._services['retrieval'].search(query, limit)

        return {
            'markdown': markdown_results,
            'vector': vector_results,
            'sqlite': sqlite_results,
            'combined': self._merge_results(markdown_results, vector_results, sqlite_results, limit)
        }

    def _get_markdown_results(self, query: str, limit: int) -> List[Dict[str, Any]]:
        try:
            from app.memory.markdown_memory import get_markdown_memory_service
            md_service = get_markdown_memory_service()
            return md_service.search_notes(query)[:limit]
        except Exception as e:
            print(f"[MemoryManager] Markdown search failed: {e}")
            return []

    def _get_vector_results(self, query: str, limit: int) -> List[Dict[str, Any]]:
        try:
            from app.memory.vector_retrieval import get_vector_service
            vector_service = get_vector_service()
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    return []
                results = loop.run_until_complete(
                    vector_service.search_memories(query, limit=limit)
                )
                return results
            except RuntimeError:
                return []
        except Exception as e:
            print(f"[MemoryManager] Vector search failed: {e}")
            return []

    def _merge_results(self, markdown: List, vector: List, sqlite: List, limit: int) -> List[Dict[str, Any]]:
        seen = set()
        merged = []

        for item in markdown:
            key = item.get('content', '')[:50]
            if key not in seen:
                seen.add(key)
                item['source'] = 'markdown'
                merged.append(item)

        for item in vector:
            key = item.get('content', '')[:50]
            if key not in seen:
                seen.add(key)
                item['source'] = 'vector'
                merged.append(item)

        for item in sqlite:
            key = item.get('content', '')[:50]
            if key not in seen:
                seen.add(key)
                item['source'] = 'sqlite'
                merged.append(item)

        return merged[:limit]

    def save_session_summary_to_markdown(
        self,
        task: str,
        completed_actions: List[str],
        tool_results: List[str],
        reflection: str
    ) -> bool:
        try:
            from app.memory.markdown_memory import get_markdown_memory_service
            md_service = get_markdown_memory_service()
            return md_service.save_session_summary(task, completed_actions, tool_results, reflection)
        except Exception as e:
            print(f"[MemoryManager] Save to markdown failed: {e}")
            return False

    def get_project_context_from_markdown(self) -> str:
        try:
            from app.memory.markdown_memory import get_markdown_memory_service
            md_service = get_markdown_memory_service()
            return md_service.get_project_context()
        except Exception as e:
            print(f"[MemoryManager] Get project context failed: {e}")
            return ""

    def save_reflection(
        self,
        session_id: str,
        task: str,
        thought: str,
        action: str,
        result: str,
        reflection: str,
        success: bool
    ) -> str:
        return self._services['reflection'].save(session_id, task, thought, action, result, reflection, success)

    def get_recent_failures(self, limit: int = 5) -> List[Dict[str, Any]]:
        return self._services['reflection'].get_recent(limit=limit, only_failures=True)

    def increment_task_count(self, session_id: str, success: bool = False) -> bool:
        return self._services['session'].increment_task(session_id, success)

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        return self._services['session'].get(session_id)

    def list_sessions(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        return self._services['session'].list_sessions(limit, offset)

    def save_session_message(
        self,
        session_id: str,
        role: str,
        content: str,
        tool_used: str = None,
        tool_result: str = None,
        iterations: int = 0
    ) -> str:
        return self._services['session'].save_message(session_id, role, content, tool_used, tool_result, iterations)

    def get_session_messages(self, session_id: str) -> List[Dict[str, Any]]:
        return self._services['session'].get_messages(session_id)

    def delete_session(self, session_id: str) -> bool:
        return self._services['session'].delete(session_id)

    def save_memory(self, memory: Dict[str, Any]) -> str:
        return self._services['retrieval'].save(memory)

    def update_memory_confidence(self, memory_id: str, success: bool) -> bool:
        return self._services['retrieval'].update_confidence(memory_id, success)

    def should_compact(self) -> bool:
        return self._services['working'].should_compact()

    def compact_if_needed(self) -> Dict[str, Any]:
        if not self.should_compact():
            return {'triggered': False}

        working = self._services['working'].get_all()
        result = self.compaction.compact(working)

        if result.success:
            self._event_bus.emit(MemoryEventType.COMPACTION_TRIGGERED, {
                'level': result.level,
                'tokens_before': result.tokens_before,
                'tokens_after': result.tokens_after
            })

        return {
            'triggered': True,
            'success': result.success,
            'level': result.level,
            'tokens_before': result.tokens_before,
            'tokens_after': result.tokens_after,
            'messages_kept': result.messages_kept
        }

    def update_session_memory(self, session_id: str, llm_callback=None) -> bool:
        return self.session_memory_manager.update(session_id, self._services['working'].get_all(), llm_callback)

    def should_update_session_memory(self, session_id: str) -> bool:
        sm = self.session_memory_manager.get_or_create(session_id)
        return sm.should_update(self._services['working'].get_all())

    def get_session_memory_content(self, session_id: str) -> str:
        return self.session_memory_manager.get_content(session_id)

    def extract_knowledge(self, session_id: str = None) -> List[Dict[str, Any]]:
        if session_id:
            extracted = self.knowledge_extractor.extract_from_session(session_id)
            for memory in extracted:
                self.persistent_memory.add_memory(
                    project_id=self._config.project_id,
                    content=memory.get('content', ''),
                    memory_type=memory.get('source_type', 'reference'),
                    name=memory.get('id', '')[:20],
                    description=memory.get('content', '')[:100],
                    tags=memory.get('tags', []),
                    confidence=memory.get('confidence', 0.5)
                )
                self._store.save_memory({
                    'content': memory.get('content', ''),
                    'source_type': memory.get('source_type', 'reference'),
                    'source_session': session_id,
                    'tags': memory.get('tags', []),
                    'confidence': memory.get('confidence', 0.5),
                })
            return extracted
        return [{'extracted_count': 0}]

    def add_persistent_memory(
        self,
        content: str,
        memory_type: str,
        name: str = None,
        description: str = "",
        tags: List[str] = None,
        confidence: float = 0.7
    ) -> Dict[str, Any]:
        entry = self.persistent_memory.add_memory(
            project_id=self._config.project_id,
            content=content,
            memory_type=memory_type,
            name=name,
            description=description,
            tags=tags,
            confidence=confidence
        )
        self._store.save_memory({
            'content': content,
            'source_type': memory_type,
            'tags': tags or [],
            'confidence': confidence,
        })
        return {
            'id': entry.id,
            'name': entry.name,
            'type': entry.memory_type,
            'content': entry.content
        }

    def get_user_preferences(self) -> List[Dict[str, Any]]:
        entries = self.persistent_memory.get_user_preferences(self._config.project_id)
        return [{'id': e.id, 'name': e.name, 'content': e.content} for e in entries]

    def get_feedback_memories(self) -> List[Dict[str, Any]]:
        entries = self.persistent_memory.get_feedback(self._config.project_id)
        return [{'id': e.id, 'name': e.name, 'content': e.content} for e in entries]

    def cleanup_old_memories(self) -> int:
        return self._store.cleanup_old_memories(
            max_count=self._config.long_term_max,
            forget_threshold=self._config.forget_threshold,
            forget_days=self._config.forget_days,
            forget_usage=self._config.forget_usage
        )

    def get_memory_stats(self) -> Dict[str, Any]:
        store_stats = self._store.get_memory_stats()
        session_stats = self._services['session'].get_stats()

        pm_all = self.persistent_memory.get_all()

        return {
            'working_memory_count': len(self._services['working'].get_all()),
            'store': store_stats,
            'sessions': session_stats,
            'persistent_memory': {
                'total': len(pm_all),
                'by_type': {
                    mem_type: len([e for e in pm_all if e.memory_type == mem_type])
                    for mem_type in ['user', 'feedback', 'project', 'reference']
                }
            },
            'compaction': {
                'consecutive_failures': self.compaction.state.consecutive_failures,
                'is_compacting': self.compaction.state.is_compacting
            }
        }

    def get_all_memories(self) -> Dict[str, Any]:
        return self.get_memory_stats()

    def search(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        return self.retrieve(query, limit)

    def set_current_session(self, session_id: str) -> bool:
        """设置当前会话"""
        session = self.get_session(session_id)
        if not session:
            return False
        self.clear_working()
        messages = self.get_session_messages(session_id)
        for msg in messages:
            self.add_working(msg.get('content', ''), msg.get('role', 'user'))
        return True

    def save_session_tool_log(
        self,
        session_id: str,
        tool: str,
        instruction: str,
        result: str,
        success: bool = True,
        duration_ms: int = None
    ) -> str:
        """保存会话的工具日志到数据库"""
        return self._store.save_session_tool_log(
            session_id, tool, instruction, result, success, duration_ms
        )

    def get_session_tool_logs(self, session_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """获取会话的工具日志"""
        raw_logs = self._store.get_session_tool_logs(session_id, limit)
        return [
            {
                'id': log['id'],
                'tool': log['tool'],
                'instruction': log['instruction'],
                'result': log['result'],
                'success': bool(log['success']),
                'duration_ms': log['duration_ms'],
                'timestamp': log['created_at'],
            }
            for log in raw_logs
        ]

    def save_session_file_change(
        self,
        session_id: str,
        path: str,
        action: str,
        old_content: str = None,
        new_content: str = None
    ) -> str:
        """保存会话的文件变更到数据库"""
        return self._store.save_session_file_change(
            session_id, path, action, old_content, new_content
        )

    def get_session_file_changes(self, session_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """获取会话的文件变更"""
        raw_changes = self._store.get_session_file_changes(session_id, limit)
        return [
            {
                'id': change['id'],
                'path': change['path'],
                'action': change['action'],
                'old_content': change['old_content'],
                'new_content': change['new_content'],
                'timestamp': change['created_at'],
            }
            for change in raw_changes
        ]

    def save_session_collab_event(
        self,
        session_id: str,
        event_type: str,
        content: str = "",
        data: Dict[str, Any] = None
    ) -> str:
        """保存会话的协作事件到数据库"""
        return self._store.save_session_collab_event(
            session_id, event_type, content, data
        )

    def get_session_collab_events(self, session_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """获取会话的协作事件"""
        return self._store.get_session_collab_events(session_id, limit)

    def save_session_hook_event(
        self,
        session_id: str,
        event_type: str,
        level: str,
        hook: str,
        message: str,
        skill: str,
        data: Dict[str, Any] = None
    ) -> str:
        """保存会话的 Hook 事件到数据库"""
        return self._store.save_session_hook_event(
            session_id, event_type, level, hook, message, skill, data
        )

    def get_session_hook_events(self, session_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """获取会话的 Hook 事件"""
        return self._store.get_session_hook_events(session_id, limit)

    def get_memory_settings(self, session_id: str = None) -> Dict[str, Any]:
        """获取记忆设置（会话级别或全局）"""
        if session_id:
            session = self.get_session(session_id)
            if session and session.get('settings'):
                return session['settings']
        return {
            'extractInterval': 3,
            'tokenThreshold': 8000,
            'compressionMode': 'custom',
            'compressionPrompt': '只保留关键技术细节，删除一般性讨论和重复内容',
        }

    def save_memory_settings(self, settings: Dict[str, Any], session_id: str = None) -> bool:
        """保存记忆设置"""
        if session_id:
            session = self.get_session(session_id)
            if session:
                with self._store._get_conn() as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        'UPDATE sessions SET settings = ? WHERE id = ?',
                        (json.dumps(settings), session_id)
                    )
                return True
        return False

    def get_session_list(self) -> List[Dict[str, Any]]:
        """获取所有会话列表（带记忆数量）"""
        sessions = self.list_sessions(limit=100)
        result = []
        for sess in sessions:
            memories = self._store.search_memories_by_session(sess['id'], limit=1000)
            result.append({
                'id': sess['id'],
                'title': sess.get('summary', '无标题会话')[:50] or '无标题会话',
                'memoryCount': len(memories),
                'lastActiveAt': sess.get('end_time', sess.get('start_time', 0)),
            })
        return result

    def get_session_memories(self, session_id: str) -> List[Dict[str, Any]]:
        """获取指定会话的所有记忆"""
        return self._store.search_memories_by_session(session_id, limit=1000)

    def import_memories_from_other_session(
        self,
        target_session_id: str = None,
        memory_ids: List[str] = []
    ) -> int:
        """从其他会话导入记忆（复制）"""
        if not memory_ids:
            return 0

        imported = 0
        for memory_id in memory_ids:
            memory = self._store.get_memory(memory_id)
            if memory and not memory.get('is_deleted', False):
                new_memory = {**memory}
                new_memory['id'] = str(uuid.uuid4())
                new_memory['session_id'] = target_session_id
                new_memory['created_at'] = int(time.time() * 1000)
                new_memory['last_accessed'] = int(time.time() * 1000)
                new_memory['usage_count'] = 0
                self._store.save_memory(new_memory)
                imported += 1

        return imported


import json
