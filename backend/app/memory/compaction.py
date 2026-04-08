import time
import uuid
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass, field


@dataclass
class CompactionConfig:
    """压缩配置"""
    buffer_tokens: int = 13000
    max_output_tokens: int = 4096
    context_window: int = 128000

    sm_min_tokens: int = 10000
    sm_min_text_messages: int = 5
    sm_max_tokens: int = 40000

    max_retries: int = 3
    consecutive_failure_limit: int = 3

    def get_compact_threshold(self) -> int:
        effective_window = self.context_window - self.max_output_tokens
        return effective_window - self.buffer_tokens


@dataclass
class CompactionState:
    """压缩状态追踪"""
    consecutive_failures: int = 0
    last_compaction_idx: int = 0
    last_compaction_time: float = 0
    sm_file_path: Optional[str] = None
    is_compacting: bool = False


class CompactionResult:
    """压缩结果"""
    def __init__(self, success: bool, level: int, messages_kept: int, tokens_before: int, tokens_after: int, error: str = None):
        self.success = success
        self.level = level
        self.messages_kept = messages_kept
        self.tokens_before = tokens_before
        self.tokens_after = tokens_after
        self.error = error


def estimate_tokens(text: str) -> int:
    """估算 token 数量（中文约 2 字符 ≈ 1 token）"""
    if not text:
        return 0
    return len(text) // 2


def get_messages_token_count(messages: List[Dict[str, Any]]) -> int:
    """计算消息列表的总 token 数"""
    total = 0
    for msg in messages:
        if isinstance(msg.get('content'), str):
            total += estimate_tokens(msg['content'])
        elif isinstance(msg.get('content'), list):
            for block in msg['content']:
                if isinstance(block, dict) and block.get('text'):
                    total += estimate_tokens(block['text'])
                elif isinstance(block, str):
                    total += estimate_tokens(block)
    return total


class AutoCompaction:
    """自动压缩引擎 - Claude Code 风格的三级压缩策略"""

    def __init__(self, config: CompactionConfig = None, session_memory_handler: Callable = None):
        self.config = config or CompactionConfig()
        self.state = CompactionState()
        self.session_memory_handler = session_memory_handler

    def should_compact(self, messages: List[Dict[str, Any]]) -> bool:
        """判断是否需要压缩"""
        if self.state.is_compacting:
            return False

        if self.state.consecutive_failures >= self.config.consecutive_failure_limit:
            return False

        token_count = get_messages_token_count(messages)
        threshold = self.config.get_compact_threshold()

        return token_count >= threshold

    def compact(self, messages: List[Dict[str, Any]], context: Dict[str, Any] = None) -> CompactionResult:
        """执行三级压缩"""
        self.state.is_compacting = True

        try:
            tokens_before = get_messages_token_count(messages)

            result = self._try_sm_compact(messages)
            if result.success:
                self.state.last_compaction_idx = result.messages_kept
                self.state.last_compaction_time = time.time()
                self.state.consecutive_failures = 0
                return result

            result = self._try_full_compact(messages, context)
            if result.success:
                self.state.last_compaction_idx = result.messages_kept
                self.state.last_compaction_time = time.time()
                self.state.consecutive_failures = 0
                return result

            result = self._try_ptl_retry(messages, context)
            if result.success:
                self.state.last_compaction_idx = result.messages_kept
                self.state.last_compaction_time = time.time()
                self.state.consecutive_failures = 0
                return result

            self.state.consecutive_failures += 1
            return CompactionResult(False, 0, 0, tokens_before, tokens_before, "All compaction levels failed")

        finally:
            self.state.is_compacting = False

    def _try_sm_compact(self, messages: List[Dict[str, Any]]) -> CompactionResult:
        """Level 1: Session Memory Compact - 零成本压缩"""
        if not self.state.sm_file_path or not self.session_memory_handler:
            return CompactionResult(False, 1, 0, 0, 0, "No SM file available")

        sm_content = self.session_memory_handler(self.state.sm_file_path)
        if not sm_content:
            return CompactionResult(False, 1, 0, 0, 0, "SM file is empty")

        sm_tokens = estimate_tokens(sm_content)

        keep_start = self._calculate_keep_start(messages)

        result_messages = messages[keep_start:]
        tokens_after = get_messages_token_count(result_messages) + sm_tokens

        if tokens_after >= self.config.sm_max_tokens:
            return CompactionResult(False, 1, 0, 0, 0, "SM compact would exceed max tokens")

        return CompactionResult(True, 1, keep_start, 0, tokens_after)

    def _try_full_compact(self, messages: List[Dict[str, Any]], context: Dict[str, Any] = None) -> CompactionResult:
        """Level 2: Full Compact - 调用 API 生成摘要"""
        return CompactionResult(False, 2, 0, 0, 0, "Not implemented yet")

    def _try_ptl_retry(self, messages: List[Dict[str, Any]], context: Dict[str, Any] = None) -> CompactionResult:
        """Level 3: PTL Retry - 截断最旧消息后重试"""
        return CompactionResult(False, 3, 0, 0, 0, "Not implemented yet")

    def _calculate_keep_start(self, messages: List[Dict[str, Any]]) -> int:
        """计算应该保留的消息起始位置"""
        config = self.config
        start = self.state.last_compaction_idx
        total_tokens = 0
        text_msg_count = 0

        for msg in messages[start:]:
            total_tokens += self._estimate_msg_tokens(msg)
            if self._has_text_content(msg):
                text_msg_count += 1

        if total_tokens >= config.sm_max_tokens:
            return start
        if total_tokens >= config.sm_min_tokens and text_msg_count >= config.sm_min_text_messages:
            return start

        for i in range(start - 1, -1, -1):
            total_tokens += self._estimate_msg_tokens(messages[i])
            if self._has_text_content(messages[i]):
                text_msg_count += 1
            start = i

            if total_tokens >= config.sm_max_tokens:
                break
            if total_tokens >= config.sm_min_tokens and text_msg_count >= config.sm_min_text_messages:
                break

        start = self._adjust_for_tool_pairs(messages, start)

        return max(0, start)

    def _estimate_msg_tokens(self, msg: Dict[str, Any]) -> int:
        """估算单条消息的 token 数"""
        content = msg.get('content', '')
        if isinstance(content, str):
            return estimate_tokens(content)
        elif isinstance(content, list):
            return sum(estimate_tokens(block.get('text', '')) for block in content if isinstance(block, dict))
        return 0

    def _has_text_content(self, msg: Dict[str, Any]) -> bool:
        """检查消息是否包含文本内容"""
        content = msg.get('content', '')
        if isinstance(content, str):
            return len(content.strip()) > 0
        elif isinstance(content, list):
            return any(block.get('text', '').strip() for block in content if isinstance(block, dict))
        return False

    def _adjust_for_tool_pairs(self, messages: List[Dict[str, Any]], start_index: int) -> int:
        """确保 tool_use/tool_result 配对不被拆分"""
        needed_tool_use_ids = set()

        for msg in messages[start_index:]:
            content = msg.get('content', [])
            if isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get('type') == 'tool_result':
                        needed_tool_use_ids.add(block.get('tool_use_id'))

        if not needed_tool_use_ids:
            return start_index

        for i in range(start_index - 1, -1, -1):
            msg = messages[i]
            content = msg.get('content', [])
            if isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get('type') == 'tool_use':
                        if block.get('id') in needed_tool_use_ids:
                            start_index = i
                            break
        return start_index

    def set_sm_file(self, path: str):
        """设置 Session Memory 文件路径"""
        self.state.sm_file_path = path