"""
智能记忆提取器 - Smart Memory Extractor

1. 主动提取 (Proactive Extraction)
   - 从用户消息中提取偏好、约束、项目信息
   - 从工具执行结果中提取成功模式

2. 层次化重要性评分
   - 用户明确说明 > 隐含提及
   - 具体细节 > 泛泛而谈
   - 反复出现 > 偶然提及

3. 遗忘策略 (Forgetting)
   - confidence 低于阈值且长期未使用 → soft delete
   - usage_count = 0 且超过 7 天 → 降权
   - 高价值记忆定期被访问 → 增强 confidence

4. 记忆类型扩展
   - user_profile: 用户身份、能力、偏好
   - project_knowledge: 项目背景、架构、约束
   - decision: 关键决策及其原因
   - pattern: 成功/失败模式（从工具结果提取）
   - reference: 技术笔记、API 使用方式
"""
import json
import uuid
import time
import re
from typing import List, Dict, Any, Optional
from dataclasses import dataclass


# ── 记忆类型定义 ─────────────────────────────────────────────────────────────

MEMORY_TYPES = {
    "project_knowledge": "项目背景、架构、技术栈与业务规则",
    "pattern_error": "失败教训和避坑指南",
    "pattern_success": "成功的操作模式和步骤",
    "reference": "技术笔记、工具/API 使用方式",
    "working": "当前工作进展、正在处理的任务状态",
}

# 记忆提取优先级（数字越大越值得记忆）
PRIORITY_PATTERNS = [
    # 明确偏好 / 约束（优先级最高）
    (r"我是.+[,，].+不是", "user_profile", 0.95),
    (r"我(的)?\w+偏好(.+)?", "user_profile", 0.90),
    (r"(不要|别|禁止|不能|不可以)[做用].+", "user_profile", 0.85),
    (r"只能|必须|一定(.+)?要", "user_profile", 0.80),
    # 项目知识
    (r"项目(叫|名|是).+", "project_knowledge", 0.85),
    (r"技术栈|框架|用的(.+)", "project_knowledge", 0.80),
    (r"(架构|目录|结构|设计).+是", "project_knowledge", 0.75),
    # 关键决策
    (r"决定(.+)?用|选(.+)?用|采用", "decision", 0.90),
    (r"因为(.+)?所以|原因是", "decision", 0.85),
    # 成功模式
    (r"成功了|搞定|完成|可以工作", "pattern_success", 0.70),
    # 错误教训
    (r"错误|失败|不行|不能用", "pattern_error", 0.75),
]


@dataclass
class ExtractionCandidate:
    """待评估的提取候选"""
    content: str
    memory_type: str
    priority: float
    source: str          # 'user_message' | 'tool_result' | 'reflection'
    keywords: List[str]


@dataclass
class MemoryEntry:
    """记忆条目"""
    id: str
    content: str
    memory_type: str
    priority: float      # 0.0-1.0，初始等于 priority，后续会随使用情况变化
    tags: List[str]
    source: str
    usage_count: int = 0
    created_at: str = ""
    updated_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "content": self.content,
            "memory_type": self.memory_type,
            "priority": self.priority,
            "tags": self.tags,
            "source": self.source,
            "usage_count": self.usage_count,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class SmartExtractor:
    """智能记忆提取器"""

    def __init__(self, memory_manager):
        self._mm = memory_manager
        self._last_extraction_time = 0

    @property
    def store(self):
        return self._mm.store

    # ── 入口：从会话提取 ─────────────────────────────────────────────────────

    def extract_from_session(self, session_id: str) -> List[Dict[str, Any]]:
        """从会话中提取记忆。

        Args:
            session_id: 会话 ID

        Returns:
            新增的记忆条目列表
        """
        print(f"[SmartExtractor] extract_from_session 开始, session_id={session_id}")
        if not hasattr(self._mm, '_services'):
            print(f"[SmartExtractor] _mm 没有 _services")
            return []

        session_mgr = self._mm._services.get("session")
        if not session_mgr or not hasattr(session_mgr, 'get'):
            print(f"[SmartExtractor] session_mgr 不存在或没有 get")
            return []

        session = session_mgr.get(session_id)
        if not session:
            print(f"[SmartExtractor] session 不存在, session_id={session_id}")
            return []

        messages = session_mgr.get_messages(session_id)
        print(f"[SmartExtractor] 获取到 {len(messages) if messages else 0} 条消息")
        if not messages:
            return []

        all_entries = []
        for msg in messages:
            if msg.get('role') == 'user':
                user_msg = msg.get('content', '')
                tool_result = msg.get('tool_result', '')
                entries = self.extract_from_conversation(
                    user_message=user_msg,
                    tool_result=tool_result,
                    max_new_memories=2,
                    session_id=session_id,
                )
                all_entries.extend(entries)

        return all_entries

    # ── 入口：主动提取 ─────────────────────────────────────────────────────

    def extract_from_conversation(
        self,
        user_message: str,
        tool_result: str = "",
        assistant_response: str = "",
        max_new_memories: int = 3,
        use_ai: bool = True,
        session_id: str = None,
    ) -> List[Dict[str, Any]]:
        """对话轮次结束后调用，提取值得记忆的内容。

        Args:
            user_message: 用户本轮发送的消息
            tool_result: 工具执行结果（如果有）
            assistant_response: 助手回复（可选）
            max_new_memories: 最多新增记忆条数（避免污染）
            use_ai: 是否优先使用 AI 提取（默认 True）

        Returns:
            新增的记忆条目列表
        """
        # 1. 优先使用 AI 提取
        if use_ai:
            ai_memories = self._extract_with_ai(
                user_message=user_message,
                assistant_response=assistant_response or tool_result,
                max_memories=max_new_memories,
                session_id=session_id,
            )

            if ai_memories:
                # 过滤掉重复的
                new_entries = []
                for mem in ai_memories:
                    # 检查是否与已有记忆重复
                    existing = self.store.search_memories(
                        query=mem["content"][:50],
                        limit=3,
                    )
                    is_dup = False
                    for exist in existing:
                        if self._similar(mem["content"], exist.get("content", ""), threshold=0.5):
                            is_dup = True
                            break
                    if not is_dup:
                        if session_id:
                            mem["source_session"] = session_id
                        self.store.save_memory(mem)
                        new_entries.append(mem)
                        if len(new_entries) >= max_new_memories:
                            break

                if new_entries:
                    self._last_extraction_time = int(time.time() * 1000)
                    return new_entries

        # 2. 降级使用正则提取
        candidates = []

        if user_message:
            candidates.extend(self._extract_from_text(user_message, "user_message"))

        if tool_result:
            candidates = self._deduplicate(candidates, tool_result, "tool_result")

        candidates.sort(key=lambda c: c.priority, reverse=True)

        new_entries = []
        for candidate in candidates[:max_new_memories * 2]:
            if self._is_duplicate(candidate):
                continue
            entry = self._create_memory_entry(candidate, session_id)
            self.store.save_memory(entry)
            new_entries.append(entry)
            if len(new_entries) >= max_new_memories:
                break

        self._last_extraction_time = int(time.time() * 1000)
        return new_entries

    # ── 从反思系统提取（保留旧逻辑，增强）────────────────────────────────

    def extract_from_reflection(
        self,
        reflection: Dict[str, Any],
        session: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """从反思记录提取成功/失败模式。"""
        success = reflection.get("success", False)
        memory_type = "pattern_success" if success else "pattern_error"

        if success:
            action = reflection.get("action", "")
            result = reflection.get("result", "")
            if len(action) < 10 or len(result) < 10:
                return None
            content = f"成功路径：{action}\n结果：{result[:200]}"
        else:
            reflection_text = reflection.get("reflection", "")
            action = reflection.get("action", "")
            if len(reflection_text) < 10:
                return None
            content = f"失败教训：{reflection_text[:300]}"

        keywords = self._extract_keywords(action + " " + (reflection.get("result") or "") + " " + reflection_text)
        entry = {
            "id": str(uuid.uuid4()),
            "content": content,
            "tags": keywords,
            "priority": 0.75 if success else 0.65,
            "source": "reflection",
            "source_type": memory_type,
            "usage_count": 0,
            "created_at": int(time.time() * 1000),
            "last_accessed": int(time.time() * 1000),
            "is_deleted": False,
        }
        self.store.save_memory(entry)
        return entry

    # ── 遗忘调度（定时调用）───────────────────────────────────────────────

    def forget_unused(self, days_threshold: int = 14, confidence_threshold: float = 0.4) -> int:
        """遗忘长期未使用且置信度低的记忆。

        策略：
        - confidence < 0.4 且 14 天内未使用 → 降权或删除
        - confidence < 0.2 → 直接 soft delete
        """
        now = int(time.time() * 1000)
        threshold_ms = days_threshold * 24 * 60 * 60 * 1000
        threshold_time = now - threshold_ms

        count = 0
        with self.store._get_conn() as conn:
            cursor = conn.cursor()

            # 极低置信度 → 直接删除
            cursor.execute("""
                UPDATE memories
                SET is_deleted = 1
                WHERE is_deleted = 0
                  AND priority < ?
                  AND last_accessed < ?
            """, (0.2, threshold_time))
            count += cursor.rowcount

            # 低置信度 + 低使用 → 降权后继续观察
            cursor.execute("""
                UPDATE memories
                SET priority = priority * 0.85
                WHERE is_deleted = 0
                  AND priority < ?
                  AND priority >= 0.2
                  AND last_accessed < ?
                  AND usage_count < 2
            """, (confidence_threshold, threshold_time))
            count += cursor.rowcount

        return count

    def boost_frequently_used(self, boost_threshold: int = 5) -> int:
        """增强频繁使用的记忆的优先级。"""
        with self.store._get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE memories
                SET priority = LEAST(1.0, priority + 0.05)
                WHERE is_deleted = 0
                  AND usage_count >= ?
                  AND priority < 0.95
            """, (boost_threshold,))
            return cursor.rowcount

    # ── 内部方法 ─────────────────────────────────────────────────────────

    def _extract_from_text(self, text: str, source: str) -> List[ExtractionCandidate]:
        """从文本中提取候选记忆。"""
        candidates = []

        # 1. 基于正则模式提取
        for pattern, mem_type, base_priority in PRIORITY_PATTERNS:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                snippet = text[max(0, match.start() - 20):min(len(text), match.end() + 50)]
                candidates.append(ExtractionCandidate(
                    content=snippet.strip(),
                    memory_type=mem_type,
                    priority=base_priority,
                    source=source,
                    keywords=self._extract_keywords(snippet),
                ))

        # 2. 检测重复强调（同一事实在文本中出现多次 → 提高优先级）
        seen = {}
        for cand in candidates:
            key = cand.content[:50].lower()
            seen[key] = seen.get(key, 0) + 1

        for cand in candidates:
            key = cand.content[:50].lower()
            if seen[key] > 1:
                cand.priority = min(1.0, cand.priority + 0.1)

        return candidates

    def _deduplicate(
        self,
        existing: List[ExtractionCandidate],
        new_text: str,
        source: str,
    ) -> List[ExtractionCandidate]:
        """工具结果中提取，并去重已有候选。"""
        new_candidates = self._extract_from_text(new_text, source)

        # 去重：移除与已有候选内容相似的新候选
        filtered = []
        for nc in new_candidates:
            is_dup = False
            for ec in existing:
                if self._similar(ec.content, nc.content, threshold=0.6):
                    is_dup = True
                    break
            if not is_dup:
                filtered.append(nc)

        return existing + filtered

    def _similar(self, a: str, b: str, threshold: float = 0.6) -> bool:
        """简单字符串相似度（基于公共子串比例）。"""
        if not a or not b:
            return False
        a_words = set(a.lower().split())
        b_words = set(b.lower().split())
        if not a_words or not b_words:
            return False
        intersection = len(a_words & b_words)
        union = len(a_words | b_words)
        return (intersection / union) >= threshold

    def _is_duplicate(self, candidate: ExtractionCandidate) -> bool:
        """检查是否与已有记忆重复。"""
        existing = self.store.search_memories(
            query=candidate.content[:50],
            limit=3,
        )
        for mem in existing:
            content = mem.get("content", "")
            if self._similar(candidate.content, content, threshold=0.5):
                return True
        return False

    def _create_memory_entry(self, candidate: ExtractionCandidate, session_id: str = None) -> Dict[str, Any]:
        now = int(time.time() * 1000)
        return {
            "id": str(uuid.uuid4()),
            "content": candidate.content,
            "tags": candidate.keywords,
            "priority": candidate.priority,
            "source": candidate.source,
            "source_type": candidate.memory_type,
            "source_session": session_id,
            "usage_count": 0,
            "created_at": now,
            "last_accessed": now,
            "is_deleted": False,
        }

    def _extract_keywords(self, text: str) -> List[str]:
        """提取关键词标签。"""
        keywords = []
        tag_map = {
            "python": ["python", "Python", ".py"],
            "javascript": ["javascript", "js", "node"],
            "react": ["react", "React", "jsx", "tsx"],
            "fastapi": ["fastapi", "FastAPI"],
            "nextjs": ["next.js", "Next.js", "nextjs"],
            "database": ["sql", "database", "db", "postgres", "sqlite"],
            "api": ["api", "API", "endpoint", "接口"],
            "file": ["file", "文件", "read", "write"],
            "web": ["http", "web", "url", "html"],
            "docker": ["docker", "container"],
            "git": ["git", "github", "commit"],
            "error": ["error", "错误", "exception", "bug"],
            "success": ["success", "成功", "done", "完成"],
            "config": ["config", "配置", "env", ".env"],
        }
        text_lower = text.lower()
        for tag, kws in tag_map.items():
            if any(kw.lower() in text_lower for kw in kws):
                keywords.append(tag)
        return list(set(keywords))

    def _extract_with_ai(self, user_message: str, assistant_response: str = "", max_memories: int = 5, session_id: str = None) -> List[Dict[str, Any]]:
        """使用 AI (memory-expert SubAgent) 从对话中提取记忆。

        Args:
            user_message: 用户消息
            assistant_response: 助手回复（可选，用于获取更多上下文）
            max_memories: 最多提取的记忆条数

        Returns:
            提取的记忆条目列表
        """
        try:
            print(f"[SmartExtractor] _extract_with_ai 开始, user_message={user_message[:50]}...")
            from app.core.sub_agent import SubAgent
        except ImportError:
            print(f"[SmartExtractor] 无法导入 SubAgent")
            return []

        # 构建提示
        conversation = f"""## 用户消息
{user_message}"""
        if assistant_response:
            conversation += f"\n\n## 助手回复\n{assistant_response}"

        task = f"""请分析以下对话，提取值得长期记忆的内容。

{conversation}

请提取最多 {max_memories} 条最有价值的记忆。如果对话中没有值得记忆的内容，请返回空数组 []。"""

        try:
            # 创建 memory-expert SubAgent
            agent = SubAgent(
                agent_id=f"memory_extract_{int(time.time() * 1000)}",
                role="memory-expert",
                model="deepseek-chat",
                max_iterations=1,
                timeout_seconds=60,
            )
            print(f"[SmartExtractor] SubAgent 创建成功")

            # 收集响应：优先取 agent_result 的 fullContent，最后兜底取最后一个文本事件
            response_text = ""
            final_result = None
            for event in agent.run(task):
                if isinstance(event, str) and event.strip():
                    try:
                        import json as json_module
                        data = json_module.loads(event)
                        event_type = data.get("type", "")
                        if event_type == "agent_result":
                            final_result = data.get("data", {})
                            response_text = final_result.get("fullContent", "")
                        elif event_type == "agent_status":
                            content = data.get("content", "")
                            if content:
                                response_text = content
                    except Exception:
                        pass
                elif hasattr(event, "output"):
                    # Generator 结束时返回 SubAgentResult 对象
                    final_result = event

            # 兜底：final_result 对象可能有完整输出
            if final_result and hasattr(final_result, "output") and not response_text:
                response_text = final_result.output
            print(f"[SmartExtractor] AI 响应: {response_text[:200] if response_text else '空'}...")

            # 解析 JSON
            memories = self._parse_ai_response(response_text)
            return memories

        except Exception as e:
            print(f"[SmartExtractor] AI 提取失败: {e}")
            return []

    def _parse_ai_response(self, text: str) -> List[Dict[str, Any]]:
        """解析 AI 返回的 JSON 记忆列表。"""
        if not text:
            return []

        text = text.strip()

        # 尝试提取 JSON 数组
        patterns = [
            r'\[[\s\S]*\]',  # 整个数组
            r'```json\s*([\s\S]+?)\s*```',
            r'```\s*([\s\S]+?)\s*```',
        ]

        json_str = None
        for p in patterns:
            m = re.search(p, text)
            if m:
                json_str = m.group(0) if m.group(0).startswith('[') else m.group(1)
                break

        if not json_str:
            return []

        try:
            items = json.loads(json_str)
            if not isinstance(items, list):
                return []

            results = []
            for item in items:
                if not isinstance(item, dict):
                    continue

                # 验证必需字段
                if "content" not in item or "memory_type" not in item:
                    continue

                # 验证 memory_type 合法
                mem_type = item.get("memory_type", "")
                if mem_type not in MEMORY_TYPES:
                    # 尝试模糊匹配
                    mem_type = self._map_memory_type(mem_type)
                    if not mem_type:
                        continue

                results.append({
                    "id": str(uuid.uuid4()),
                    "content": item.get("content", "")[:500],  # 限制长度
                    "memory_type": mem_type,
                    "priority": float(item.get("priority", 0.5)),
                    "tags": item.get("tags", [])[:10],  # 限制标签数量
                    "source": "ai_extraction",
                    "source_type": mem_type,
                    "usage_count": 0,
                    "created_at": int(time.time() * 1000),
                    "last_accessed": int(time.time() * 1000),
                    "is_deleted": False,
                })

            return results

        except json.JSONDecodeError as e:
            print(f"[SmartExtractor] JSON 解析失败: {e}, text: {text[:200]}")
            return []

    def _map_memory_type(self, ai_type: str) -> Optional[str]:
        """将 AI 返回的类型映射到标准类型。"""
        ai_type = ai_type.lower().strip()

        # 直接匹配
        if ai_type in MEMORY_TYPES:
            return ai_type

        # 模糊匹配
        mappings = {
            "user": "user_profile",
            "profile": "user_profile",
            "personal": "user_profile",
            "用户": "user_profile",
            "project": "project_knowledge",
            "knowledge": "project_knowledge",
            "项目": "project_knowledge",
            "decision": "decision",
            "决策": "decision",
            "success": "pattern_success",
            "成功": "pattern_success",
            "error": "pattern_error",
            "failure": "pattern_error",
            "错误": "pattern_error",
            "失败": "pattern_error",
            "reference": "reference",
            "ref": "reference",
            "参考": "reference",
            "working": "working",
            "work": "working",
            "工作": "working",
        }

        for key, value in mappings.items():
            if key in ai_type:
                return value

        return None

    def batch_extract(self, limit: int = 10) -> int:
        """批量处理未提取的会话（由定时任务调用）。"""
        try:
            from app.memory.session import SessionManager
        except ImportError:
            return 0

        if not hasattr(self._mm, "_services"):
            return 0
        session_mgr = self._mm._services.get("session")
        if not session_mgr or not hasattr(session_mgr, "get_unprocessed_sessions"):
            return 0

        unprocessed = session_mgr.get_unprocessed_sessions(limit)
        total = 0
        for session in unprocessed:
            reflections = self._mm._services.get("reflection")
            if reflections:
                recents = reflections.get_recent(limit=100)
                for r in recents:
                    if r.get("session_id") == session["id"]:
                        self.extract_from_reflection(r, session)
                        total += 1
            session_mgr.mark_processed(session["id"])
        return total
