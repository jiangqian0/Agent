import uuid
import time
from typing import List, Dict, Any, Optional
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.memory.store import MemoryStore


class SessionManager:
    """会话管理器"""

    def __init__(self, store: 'MemoryStore'):
        self.store = store

    def create_session(self, user_id: str = None) -> Dict[str, Any]:
        """创建新会话"""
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
                INSERT INTO sessions (
                    id, user_id, start_time, end_time, summary,
                    task_count, success_count, is_processed
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                session['id'],
                session['user_id'],
                session['start_time'],
                session['end_time'],
                session['summary'],
                session['task_count'],
                session['success_count'],
                0
            ))

        return session

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """获取会话"""
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT * FROM sessions WHERE id = ?',
                (session_id,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def list_sessions(self, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        """列出所有会话"""
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT * FROM sessions ORDER BY start_time DESC LIMIT ? OFFSET ?',
                (limit, offset)
            )
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def save_message(
        self,
        session_id: str,
        role: str,
        content: str,
        tool_used: str = None,
        tool_result: str = None,
        iterations: int = 0
    ) -> str:
        """保存会话消息"""
        return self.store.save_session_message(
            session_id, role, content, tool_used, tool_result, iterations
        )

    def get_messages(self, session_id: str) -> List[Dict[str, Any]]:
        """获取会话消息"""
        return self.store.get_session_messages(session_id)

    def update_session(
        self,
        session_id: str,
        updates: Dict[str, Any]
    ) -> bool:
        """更新会话"""
        allowed_fields = {
            'user_id', 'start_time', 'end_time', 'summary',
            'task_count', 'success_count', 'is_processed'
        }
        filtered_updates = {k: v for k, v in updates.items() if k in allowed_fields}

        if not filtered_updates:
            return False

        if 'is_processed' in filtered_updates:
            filtered_updates['is_processed'] = 1 if filtered_updates['is_processed'] else 0

        set_clause = ', '.join(f"{k} = ?" for k in filtered_updates.keys())
        values = list(filtered_updates.values()) + [session_id]

        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute(
                f'UPDATE sessions SET {set_clause} WHERE id = ?',
                values
            )
            return cursor.rowcount > 0

    def end_session(self, session_id: str, summary: str = None) -> bool:
        """结束会话"""
        now = int(time.time() * 1000)
        return self.update_session(session_id, {
            'end_time': now,
            'summary': summary,
            'is_processed': False
        })

    def increment_task_count(self, session_id: str, success: bool = False) -> bool:
        """增加任务计数"""
        session = self.get_session(session_id)
        if not session:
            return False

        updates = {'task_count': session['task_count'] + 1}
        if success:
            updates['success_count'] = session['success_count'] + 1

        return self.update_session(session_id, updates)

    def mark_processed(self, session_id: str) -> bool:
        """标记会话已处理"""
        return self.update_session(session_id, {'is_processed': True})

    def get_user_sessions(
        self,
        user_id: str,
        limit: int = 10,
        offset: int = 0,
        include_processed: bool = False
    ) -> List[Dict[str, Any]]:
        """获取用户会话列表"""
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            if include_processed:
                cursor.execute('''
                    SELECT * FROM sessions
                    WHERE user_id = ?
                    ORDER BY start_time DESC
                    LIMIT ? OFFSET ?
                ''', (user_id, limit, offset))
            else:
                cursor.execute('''
                    SELECT * FROM sessions
                    WHERE user_id = ? AND is_processed = 0
                    ORDER BY start_time DESC
                    LIMIT ? OFFSET ?
                ''', (user_id, limit, offset))

            return [dict(row) for row in cursor.fetchall()]

    def get_unprocessed_sessions(self, limit: int = 10) -> List[Dict[str, Any]]:
        """获取未处理的会话（用于知识提取）"""
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM sessions
                WHERE is_processed = 0 AND end_time IS NOT NULL
                ORDER BY start_time ASC
                LIMIT ?
            ''', (limit,))

            return [dict(row) for row in cursor.fetchall()]

    def delete_session(self, session_id: str) -> bool:
        """删除会话"""
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM sessions WHERE id = ?', (session_id,))
            return cursor.rowcount > 0

    def get_session_stats(self, user_id: str = None) -> Dict[str, Any]:
        """获取会话统计"""
        with self.store._get_conn() as conn:
            cursor = conn.cursor()

            if user_id:
                cursor.execute(
                    'SELECT COUNT(*) FROM sessions WHERE user_id = ?',
                    (user_id,)
                )
                cursor.execute(
                    'SELECT SUM(task_count), SUM(success_count) FROM sessions WHERE user_id = ?',
                    (user_id,)
                )
            else:
                cursor.execute('SELECT COUNT(*) FROM sessions')
                cursor.execute('SELECT SUM(task_count), SUM(success_count) FROM sessions')

            total_sessions = cursor.fetchone()[0] or 0

            row = cursor.fetchone()
            total_tasks = row[0] if row else 0
            total_success = row[1] if row else 0

            success_rate = (total_success / total_tasks * 100) if total_tasks > 0 else 0

            return {
                'total_sessions': total_sessions,
                'total_tasks': total_tasks,
                'total_success': total_success,
                'success_rate': round(success_rate, 2)
            }


class ReflectionManager:
    """反思记录管理器"""

    def __init__(self, store: 'MemoryStore'):
        self.store = store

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
        """保存反思记录"""
        reflection_id = str(uuid.uuid4())
        now = int(time.time() * 1000)

        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO reflections (
                    id, session_id, task, thought, action, result,
                    reflection, success, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                reflection_id,
                session_id,
                task,
                thought,
                action,
                result,
                reflection,
                1 if success else 0,
                now
            ))

        return reflection_id

    def get_session_reflections(self, session_id: str) -> List[Dict[str, Any]]:
        """获取会话的所有反思记录"""
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM reflections
                WHERE session_id = ?
                ORDER BY created_at ASC
            ''', (session_id,))

            return [dict(row) for row in cursor.fetchall()]

    def get_recent_reflections(
        self,
        limit: int = 20,
        only_failures: bool = False
    ) -> List[Dict[str, Any]]:
        """获取最近的反思记录"""
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            if only_failures:
                cursor.execute('''
                    SELECT * FROM reflections
                    WHERE success = 0
                    ORDER BY created_at DESC
                    LIMIT ?
                ''', (limit,))
            else:
                cursor.execute('''
                    SELECT * FROM reflections
                    ORDER BY created_at DESC
                    LIMIT ?
                ''', (limit,))

            return [dict(row) for row in cursor.fetchall()]

    def get_failure_patterns(self, limit: int = 10) -> List[Dict[str, Any]]:
        """获取失败模式分析"""
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT reflection, COUNT(*) as count
                FROM reflections
                WHERE success = 0
                GROUP BY reflection
                ORDER BY count DESC
                LIMIT ?
            ''', (limit,))

            return [dict(row) for row in cursor.fetchall()]
