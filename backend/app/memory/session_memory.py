import os
import time
import threading
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass


SESSION_MEMORY_TEMPLATE = """# {title}

## Current State
{current_state}

## Task Specification
{task_spec}

## Files and Functions
{files_functions}

## Workflow
{workflow}

## Errors & Corrections
{errors_corrections}

## Codebase and System Docs
{codebase_docs}

## Learnings
{learnings}

## Key Results
{key_results}

## Worklog
{worklog}
"""


SESSION_MEMORY_UPDATE_PROMPT = """You are updating the Session Memory file for an ongoing conversation.

## Instructions
1. Read the current session memory file
2. Update it based on the recent conversation
3. Maintain the structured format with all sections
4. Keep it concise but informative (max 12000 tokens total)
5. Prioritize Current State and Errors sections if trimming needed

## Recent Conversation Summary
{conversation_summary}

## Current Session Memory
{current_memory}

## Your Task
Update the session memory file, preserving all sections. Focus on:
- What is currently being worked on?
- What decisions have been made?
- What errors or issues have been encountered?
- What are the key results so far?
"""


@dataclass
class SessionMemoryConfig:
    """Session Memory 配置"""
    file_dir: str = None
    min_tokens_between_updates: int = 5000
    tool_calls_between_updates: int = 10
    max_file_tokens: int = 12000
    max_section_tokens: int = 2000
    init_threshold: int = 2000


class SessionMemory:
    """Session Memory - 后台持续摘要引擎

    参考 Claude Code 的 Session Memory 设计：
    - 后台子 Agent 持续更新 Markdown 格式的会话摘要
    - 双阈值触发机制
    - 增量更新而非全量重写
    """

    def __init__(self, session_id: str, config: SessionMemoryConfig = None):
        self.session_id = session_id
        self.config = config or SessionMemoryConfig()

        if self.config.file_dir is None:
            self.config.file_dir = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "memory_files",
                "sessions"
            )

        os.makedirs(self.config.file_dir, exist_ok=True)

        self.file_path = os.path.join(
            self.config.file_dir,
            f"{session_id}.md"
        )

        self._last_extraction_tokens: int = 0
        self._last_extraction_msg_idx: int = 0
        self._tool_calls_since_extraction: int = 0
        self._initialized: bool = False
        self._update_lock = threading.Lock()

    def should_update(self, messages: List[Dict[str, Any]]) -> bool:
        """判断是否应该更新 Session Memory"""
        current_tokens = self._count_tokens(messages)

        if not self._initialized:
            if current_tokens < self.config.init_threshold:
                return False
            self._initialized = True

        token_growth = current_tokens - self._last_extraction_tokens
        token_threshold_met = token_growth >= self.config.min_tokens_between_updates

        tool_call_count = self._count_tool_calls_since(self._last_extraction_msg_idx, messages)
        self._tool_calls_since_extraction = tool_call_count
        tool_threshold_met = tool_call_count >= self.config.tool_calls_between_updates

        at_natural_break = not self._has_tool_calls_in_last_turn(messages)

        return token_threshold_met and (tool_threshold_met or at_natural_break)

    def update(self, messages: List[Dict[str, Any]], llm_callback: Callable[[str], str] = None) -> bool:
        """更新 Session Memory 文件"""
        with self._update_lock:
            if not self.should_update(messages):
                return False

            current_tokens = self._count_tokens(messages)
            self._last_extraction_tokens = current_tokens
            self._last_extraction_msg_idx = len(messages) - 1

            current_content = self._read_file()
            conversation_summary = self._summarize_recent_messages(messages)

            if llm_callback:
                prompt = SESSION_MEMORY_UPDATE_PROMPT.format(
                    conversation_summary=conversation_summary,
                    current_memory=current_content or "(New session - no previous memory)"
                )
                new_content = llm_callback(prompt)
                self._write_file(new_content)
            else:
                new_content = self._generate_update_sync(messages, current_content)
                self._write_file(new_content)

            self._enforce_size_limit()
            return True

    def get_content(self) -> str:
        """获取 Session Memory 内容"""
        return self._read_file()

    def get_file_path(self) -> str:
        """获取文件路径"""
        return self.file_path

    def _read_file(self) -> str:
        """读取 Session Memory 文件"""
        if os.path.exists(self.file_path):
            try:
                with open(self.file_path, 'r', encoding='utf-8') as f:
                    return f.read()
            except:
                pass
        return ""

    def _write_file(self, content: str):
        """写入 Session Memory 文件"""
        try:
            with open(self.file_path, 'w', encoding='utf-8') as f:
                f.write(content)
        except Exception as e:
            print(f"[SessionMemory] Failed to write file: {e}")

    def _count_tokens(self, messages: List[Dict[str, Any]]) -> int:
        """估算消息 token 数"""
        total = 0
        for msg in messages:
            content = msg.get('content', '')
            if isinstance(content, str):
                total += len(content) // 2
            elif isinstance(content, list):
                for block in content:
                    if isinstance(block, dict):
                        text = block.get('text', '') or block.get('content', '')
                        total += len(text) // 2
        return total

    def _count_tool_calls_since(self, start_idx: int, messages: List[Dict[str, Any]]) -> int:
        """计算指定位置之后的消息中工具调用次数"""
        count = 0
        for i in range(start_idx + 1, len(messages)):
            msg = messages[i]
            if msg.get('role') == 'assistant':
                content = msg.get('content', [])
                if isinstance(content, list):
                    for block in content:
                        if isinstance(block, dict) and block.get('type') == 'tool_use':
                            count += 1
        return count

    def _has_tool_calls_in_last_turn(self, messages: List[Dict[str, Any]]) -> bool:
        """检查最后一轮是否有工具调用"""
        if not messages:
            return False
        last_msg = messages[-1]
        if last_msg.get('role') != 'assistant':
            return False
        content = last_msg.get('content', [])
        if isinstance(content, list):
            return any(block.get('type') == 'tool_use' for block in content if isinstance(block, dict))
        return False

    def _summarize_recent_messages(self, messages: List[Dict[str, Any]]) -> str:
        """生成最近消息的摘要"""
        start_idx = self._last_extraction_msg_idx
        recent = messages[start_idx:]

        summary_parts = []
        for msg in recent[-10:]:
            role = msg.get('role', 'unknown')
            content = msg.get('content', '')
            if isinstance(content, list):
                content = ' '.join(
                    block.get('text', '')[:200]
                    for block in content
                    if isinstance(block, dict) and block.get('type') == 'text'
                )
            if isinstance(content, str) and content:
                summary_parts.append(f"[{role}]: {content[:300]}")

        return "\n".join(summary_parts[-5:])

    def _generate_update_sync(self, messages: List[Dict[str, Any]], current: str) -> str:
        """同步生成更新（无 LLM 回调时使用）"""
        recent_summary = self._summarize_recent_messages(messages)

        if not current:
            return SESSION_MEMORY_TEMPLATE.format(
                title=f"Session {self.session_id[:8]}",
                current_state=recent_summary or "Session started",
                task_spec="",
                files_functions="",
                workflow="",
                errors_corrections="",
                codebase_docs="",
                learnings="",
                key_results="",
                worklog=f"- {time.strftime('%Y-%m-%d %H:%M')}: Session started\n"
            )

        lines = current.split('\n')
        updated_lines = []
        in_section = {}

        for i, line in enumerate(lines):
            if line.startswith('## '):
                section_name = line[3:].strip().lower().replace(' ', '_')
                in_section = {'name': section_name, 'line_idx': i, 'content': []}
                updated_lines.append(line)
            elif in_section and not line.startswith('#'):
                if line.strip():
                    in_section['content'].append(line)
            else:
                if in_section:
                    if in_section['name'] == 'current_state' and recent_summary:
                        in_section['content'] = [f"[Updated {time.strftime('%H:%M')}]: {recent_summary[:500]}"]
                    updated_lines.extend(in_section['content'])
                    in_section = {}
                updated_lines.append(line)

        return '\n'.join(updated_lines)

    def _enforce_size_limit(self):
        """强制执行文件大小限制"""
        if not os.path.exists(self.file_path):
            return

        content = self._read_file()
        tokens = len(content) // 2

        if tokens > self.config.max_file_tokens:
            lines = content.split('\n')
            target_lines = int(len(lines) * (self.config.max_file_tokens / tokens * 0.9))
            content = '\n'.join(lines[:max(50, target_lines)])
            content += f"\n\n[... Truncated at {time.strftime('%Y-%m-%d %H:%M')} to stay within size limit ...]"
            self._write_file(content)


class SessionMemoryManager:
    """Session Memory 管理器"""

    def __init__(self, config: SessionMemoryConfig = None):
        self.config = config or SessionMemoryConfig()
        self._memories: Dict[str, SessionMemory] = {}
        self._lock = threading.Lock()

    def get_or_create(self, session_id: str) -> SessionMemory:
        """获取或创建 Session Memory"""
        with self._lock:
            if session_id not in self._memories:
                self._memories[session_id] = SessionMemory(session_id, self.config)
            return self._memories[session_id]

    def update(self, session_id: str, messages: List[Dict[str, Any]], llm_callback: Callable[[str], str] = None) -> bool:
        """更新指定会话的 Session Memory"""
        sm = self.get_or_create(session_id)
        return sm.update(messages, llm_callback)

    def get_content(self, session_id: str) -> str:
        """获取指定会话的 Session Memory 内容"""
        sm = self.get_or_create(session_id)
        return sm.get_content()

    def get_file_path(self, session_id: str) -> str:
        """获取指定会话的 Session Memory 文件路径"""
        sm = self.get_or_create(session_id)
        return sm.get_file_path()

    def cleanup(self, session_id: str):
        """清理指定会话的 Session Memory"""
        with self._lock:
            if session_id in self._memories:
                del self._memories[session_id]