import sqlite3
import json
import os
import time
import uuid
from typing import List, Dict, Any, Optional
from contextlib import contextmanager


class MemoryStore:
    """记忆存储层 - SQLite 持久化"""

    def __init__(self, db_path: str = None):
        if db_path is None:
            base_dir = os.path.dirname(os.path.dirname(__file__))
            db_dir = os.path.join(base_dir)
            os.makedirs(db_dir, exist_ok=True)
            db_path = os.path.join(db_dir, 'memory.db')

        self.db_path = db_path
        self._init_db()

    @contextmanager
    def _get_conn(self):
        """获取数据库连接的上下文管理器"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self):
        """初始化数据库表"""
        with self._get_conn() as conn:
            cursor = conn.cursor()

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    tags TEXT,
                    confidence REAL DEFAULT 0.5,
                    source_session TEXT,
                    source_type TEXT,
                    usage_count INTEGER DEFAULT 0,
                    created_at INTEGER,
                    last_accessed INTEGER,
                    is_deleted INTEGER DEFAULT 0
                )
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    user_id TEXT,
                    start_time INTEGER,
                    end_time INTEGER,
                    summary TEXT,
                    task_count INTEGER DEFAULT 0,
                    success_count INTEGER DEFAULT 0,
                    is_processed INTEGER DEFAULT 0,
                    settings TEXT
                )
            ''')

            try:
                cursor.execute('ALTER TABLE sessions ADD COLUMN settings TEXT')
            except:
                pass

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS reflections (
                    id TEXT PRIMARY KEY,
                    session_id TEXT,
                    task TEXT,
                    thought TEXT,
                    action TEXT,
                    result TEXT,
                    reflection TEXT,
                    success INTEGER,
                    created_at INTEGER,
                    FOREIGN KEY (session_id) REFERENCES sessions(id)
                )
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS session_messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT,
                    role TEXT,
                    content TEXT,
                    tool_used TEXT,
                    tool_result TEXT,
                    iterations INTEGER DEFAULT 0,
                    created_at INTEGER,
                    FOREIGN KEY (session_id) REFERENCES sessions(id)
                )
            ''')

            # ── Optimized indexes ────────────────────────────────────────────
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_messages_session
                ON session_messages(session_id, created_at)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_messages_role
                ON session_messages(session_id, role)
            ''')

            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_memories_session
                ON memories(source_session)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_memories_type
                ON memories(source_type)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_memories_confidence
                ON memories(confidence DESC)
            ''')
            # Composite index for retrieval: look up by type + confidence + recency
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_memories_retrieval
                ON memories(source_type, is_deleted, confidence DESC, last_accessed DESC)
            ''')

            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_memories_created
                ON memories(created_at)
            ''')

            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_sessions_user
                ON sessions(user_id)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_sessions_time
                ON sessions(start_time DESC)
            ''')

            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_reflections_session
                ON reflections(session_id, created_at DESC)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_reflections_success
                ON reflections(success, created_at DESC)
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS session_tool_logs (
                    id TEXT PRIMARY KEY,
                    session_id TEXT,
                    tool TEXT,
                    instruction TEXT,
                    result TEXT,
                    success INTEGER,
                    duration_ms INTEGER,
                    created_at INTEGER,
                    FOREIGN KEY (session_id) REFERENCES sessions(id)
                )
            ''')

            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_tool_logs_session
                ON session_tool_logs(session_id, created_at DESC)
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS session_file_changes (
                    id TEXT PRIMARY KEY,
                    session_id TEXT,
                    path TEXT,
                    action TEXT,
                    old_content TEXT,
                    new_content TEXT,
                    created_at INTEGER,
                    FOREIGN KEY (session_id) REFERENCES sessions(id)
                )
            ''')

            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_file_changes_session
                ON session_file_changes(session_id, created_at DESC)
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS session_collab_events (
                    id TEXT PRIMARY KEY,
                    session_id TEXT,
                    event_type TEXT,
                    content TEXT,
                    data TEXT,
                    created_at INTEGER,
                    FOREIGN KEY (session_id) REFERENCES sessions(id)
                )
            ''')

            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_collab_events_session
                ON session_collab_events(session_id, created_at DESC)
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS session_hook_events (
                    id TEXT PRIMARY KEY,
                    session_id TEXT,
                    event_type TEXT,
                    level TEXT,
                    hook TEXT,
                    message TEXT,
                    skill TEXT,
                    data TEXT,
                    created_at INTEGER,
                    FOREIGN KEY (session_id) REFERENCES sessions(id)
                )
            ''')

            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_hook_events_session
                ON session_hook_events(session_id, created_at DESC)
            ''')

    def save_memory(self, memory: Dict[str, Any]) -> str:
        """保存记忆"""
        memory_id = memory.get('id') or str(uuid.uuid4())
        now = int(time.time() * 1000)

        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO memories (
                    id, content, tags, confidence, source_session,
                    source_type, usage_count, created_at, last_accessed, is_deleted
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                memory_id,
                memory.get('content', ''),
                json.dumps(memory.get('tags', []), ensure_ascii=False),
                memory.get('confidence', 0.5),
                memory.get('source_session'),
                memory.get('source_type'),
                memory.get('usage_count', 0),
                memory.get('created_at', now),
                memory.get('last_accessed', now),
                1 if memory.get('is_deleted') else 0
            ))

        return memory_id

    def get_memory(self, memory_id: str) -> Optional[Dict[str, Any]]:
        """获取单条记忆"""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT * FROM memories WHERE id = ? AND is_deleted = 0',
                (memory_id,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def update_memory(self, memory_id: str, updates: Dict[str, Any]) -> bool:
        """更新记忆"""
        if not updates:
            return False

        updates['last_accessed'] = int(time.time() * 1000)

        allowed_fields = {'content', 'tags', 'confidence', 'usage_count', 'last_accessed', 'is_deleted'}
        filtered_updates = {k: v for k, v in updates.items() if k in allowed_fields}

        if not filtered_updates:
            return False

        set_clause = ', '.join(f"{k} = ?" for k in filtered_updates.keys())
        values = list(filtered_updates.values()) + [memory_id]

        if 'tags' in filtered_updates and isinstance(filtered_updates['tags'], list):
            filtered_updates['tags'] = json.dumps(filtered_updates['tags'], ensure_ascii=False)

        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                f'UPDATE memories SET {set_clause} WHERE id = ? AND is_deleted = 0',
                values
            )
            return cursor.rowcount > 0

    def delete_memory(self, memory_id: str, soft: bool = True) -> bool:
        """删除记忆"""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            if soft:
                cursor.execute(
                    'UPDATE memories SET is_deleted = 1 WHERE id = ?',
                    (memory_id,)
                )
            else:
                cursor.execute('DELETE FROM memories WHERE id = ?', (memory_id,))
            return cursor.rowcount > 0

    def search_memories(
        self,
        query: str = None,
        tags: List[str] = None,
        source_type: str = None,
        limit: int = 20,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """搜索记忆"""
        conditions = ['is_deleted = 0']
        params = []

        if query:
            conditions.append('(content LIKE ? OR tags LIKE ?)')
            params.extend([f'%{query}%', f'%{query}%'])

        if tags:
            tag_conditions = ' OR '.join(['tags LIKE ?' for _ in tags])
            conditions.append(f'({tag_conditions})')
            params.extend([f'%"{tag}"%' for tag in tags])

        if source_type:
            conditions.append('source_type = ?')
            params.append(source_type)

        where_clause = ' AND '.join(conditions)
        # Use the composite retrieval index order: source_type, is_deleted, confidence, last_accessed
        order_clause = 'ORDER BY confidence DESC, last_accessed DESC'
        if source_type:
            order_clause = 'ORDER BY is_deleted ASC, confidence DESC, last_accessed DESC'

        sql = f'''
            SELECT * FROM memories
            WHERE {where_clause}
            {order_clause}
            LIMIT ? OFFSET ?
        '''
        params.extend([limit, offset])

        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            rows = cursor.fetchall()

            results = []
            for row in rows:
                result = dict(row)
                if result.get('tags'):
                    try:
                        result['tags'] = json.loads(result['tags'])
                    except json.JSONDecodeError:
                        result['tags'] = []
                results.append(result)

            return results

    def increment_usage(self, memory_id: str) -> bool:
        """增加使用计数"""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE memories
                SET usage_count = usage_count + 1, last_accessed = ?
                WHERE id = ? AND is_deleted = 0
            ''', (int(time.time() * 1000), memory_id))
            return cursor.rowcount > 0

    def cleanup_old_memories(
        self,
        max_count: int = 100,
        forget_threshold: float = 0.3,
        forget_days: int = 30,
        forget_usage: int = 3
    ) -> int:
        """清理低价值记忆"""
        now = int(time.time() * 1000)
        forget_ms = forget_days * 24 * 60 * 60 * 1000
        threshold_time = now - forget_ms

        with self._get_conn() as conn:
            cursor = conn.cursor()

            cursor.execute('''
                SELECT COUNT(*) FROM memories
                WHERE is_deleted = 0
            ''')
            total = cursor.fetchone()[0]

            if total <= max_count:
                return 0

            cursor.execute('''
                UPDATE memories SET is_deleted = 1
                WHERE is_deleted = 0
                AND (
                    (confidence < ? AND last_accessed < ?)
                    OR (usage_count < ? AND last_accessed < ?)
                )
            ''', (forget_threshold, threshold_time, forget_usage, threshold_time))

            return cursor.rowcount

    def search_memories_by_session(
        self,
        session_id: str,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """获取指定会话的所有记忆"""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM memories
                WHERE source_session = ? AND is_deleted = 0
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
            ''', (session_id, limit, offset))
            rows = cursor.fetchall()
            results = []
            for row in rows:
                result = dict(row)
                if result.get("tags"):
                    try:
                        result["tags"] = json.loads(result["tags"])
                    except json.JSONDecodeError:
                        result["tags"] = []
                results.append(result)
            return results

    def get_memory_stats(self) -> Dict[str, Any]:
        """获取记忆统计"""
        with self._get_conn() as conn:
            cursor = conn.cursor()

            cursor.execute('SELECT COUNT(*) FROM memories WHERE is_deleted = 0')
            total = cursor.fetchone()[0]

            cursor.execute('''
                SELECT source_type, COUNT(*) as count
                FROM memories
                WHERE is_deleted = 0 AND source_type IS NOT NULL
                GROUP BY source_type
            ''')
            by_type = {row['source_type']: row['count'] for row in cursor.fetchall()}

            cursor.execute('SELECT AVG(confidence) FROM memories WHERE is_deleted = 0')
            avg_confidence = cursor.fetchone()[0] or 0

            cursor.execute('SELECT SUM(usage_count) FROM memories WHERE is_deleted = 0')
            total_usage = cursor.fetchone()[0] or 0

            return {
                'total': total,
                'by_type': by_type,
                'avg_confidence': round(avg_confidence, 2),
                'total_usage': total_usage
            }

    def save_session_message(
        self,
        session_id: str,
        role: str,
        content: str,
        tool_used: str = None,
        tool_result: str = None,
        iterations: int = 0
    ) -> str:
        """保存会话消息"""
        message_id = str(uuid.uuid4())
        now = int(time.time() * 1000)

        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO session_messages (
                    id, session_id, role, content, tool_used,
                    tool_result, iterations, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                message_id,
                session_id,
                role,
                content,
                tool_used,
                tool_result,
                iterations,
                now
            ))
        return message_id

    def get_session_messages(self, session_id: str) -> List[Dict[str, Any]]:
        """获取会话的所有消息"""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM session_messages
                WHERE session_id = ?
                ORDER BY created_at ASC
            ''', (session_id,))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def save_session_tool_log(
        self,
        session_id: str,
        tool: str,
        instruction: str,
        result: str,
        success: bool = True,
        duration_ms: int = None
    ) -> str:
        """保存会话的工具日志"""
        log_id = str(uuid.uuid4())
        now = int(time.time() * 1000)

        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO session_tool_logs (
                    id, session_id, tool, instruction, result,
                    success, duration_ms, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                log_id,
                session_id,
                tool,
                instruction[:500] if instruction else '',
                result[:1000] if result else '',
                1 if success else 0,
                duration_ms,
                now
            ))
        return log_id

    def get_session_tool_logs(self, session_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """获取会话的工具日志"""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM session_tool_logs
                WHERE session_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            ''', (session_id, limit))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def save_session_collab_event(
        self,
        session_id: str,
        event_type: str,
        content: str = "",
        data: Dict[str, Any] = None
    ) -> str:
        """保存会话的协作事件"""
        event_id = str(uuid.uuid4())
        now = int(time.time() * 1000)

        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO session_collab_events (
                    id, session_id, event_type, content, data, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                event_id,
                session_id,
                event_type,
                content,
                json.dumps(data, ensure_ascii=False) if data else None,
                now
            ))
        return event_id

    def get_session_collab_events(self, session_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """获取会话的协作事件"""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM session_collab_events
                WHERE session_id = ?
                ORDER BY created_at ASC
                LIMIT ?
            ''', (session_id, limit))
            rows = cursor.fetchall()
            result = []
            for row in rows:
                d = dict(row)
                if d.get('data'):
                    try:
                        d['data'] = json.loads(d['data'])
                    except:
                        pass
                result.append(d)
            return result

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
        """保存会话的 Hook 事件"""
        event_id = str(uuid.uuid4())
        now = int(time.time() * 1000)

        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO session_hook_events (
                    id, session_id, event_type, level, hook, message, skill, data, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                event_id,
                session_id,
                event_type,
                level,
                hook,
                message,
                skill,
                json.dumps(data, ensure_ascii=False) if data else None,
                now
            ))
        return event_id

    def get_session_hook_events(self, session_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """获取会话的 Hook 事件"""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM session_hook_events
                WHERE session_id = ?
                ORDER BY created_at ASC
                LIMIT ?
            ''', (session_id, limit))
            rows = cursor.fetchall()
            result = []
            for row in rows:
                d = dict(row)
                if d.get('data'):
                    try:
                        d['data'] = json.loads(d['data'])
                    except:
                        pass
                result.append(d)
            return result

    def save_session_file_change(
        self,
        session_id: str,
        path: str,
        action: str,
        old_content: str = None,
        new_content: str = None
    ) -> str:
        """保存会话的文件变更"""
        change_id = str(uuid.uuid4())
        now = int(time.time() * 1000)

        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO session_file_changes (
                    id, session_id, path, action, old_content,
                    new_content, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                change_id,
                session_id,
                path,
                action,
                old_content,
                new_content,
                now
            ))
        return change_id

    def get_session_file_changes(self, session_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """获取会话的文件变更"""
        with self._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM session_file_changes
                WHERE session_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            ''', (session_id, limit))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
