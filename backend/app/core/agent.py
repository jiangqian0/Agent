import json
import os
import uuid
import time
from typing import List, Dict, Any, Optional, Generator
from app.memory import MemoryManager

# ─────────────────────────────────────────────────────────────────────────────
# [标准协议] 导入统一协议定义
# ─────────────────────────────────────────────────────────────────────────────
# from app.core.protocols import (
#     AgentStatus,        # 生命周期状态（THINKING / TOOL_CALLING 等）
#     AgentMessage,       # 统一消息格式
#     ConfirmRequest,     # 确认请求
#     ConfirmResponse,    # 确认响应
#     AsyncStateManager,  # 异步状态管理器（Phase 1 重构目标）
#     make_event,         # SSE 事件工厂函数
#     make_tool_call_event,
#     make_tool_result_event,
#     make_complete_event,
#     make_mode_selection_event,
# )
#
# 使用示例（重构后）：
#     from app.core.protocols import AgentStatus, AsyncStateManager
#     state_manager = AsyncStateManager()
#     state_manager.state = AgentStatus.THINKING
#     response = await state_manager.wait_for_confirm(request)


class Agent:
    """
    AI Agent 核心类 - ReAct + Reflection 推理模式。

    实现了 IAgent 协议（见 protocols.py）。

    生命周期状态流转：
        IDLE → THINKING → TOOL_CALLING → WAITING_CONFIRM → THINKING → COMPLETE

    属性遵循 IAgent 协议：
        - name: Agent 名称
        - role: Agent 角色描述（默认 "Assistant"）
        - status: 当前运行状态（AgentStatus 枚举）
        - tools: 可用工具列表（从 SkillEngine 动态获取）
        - memory: MemoryManager 实例
    """
    """AI Agent 核心类 - ReAct + Reflection 推理模式"""

    def __init__(self, name: str = "Assistant", model: str = "deepseek-chat"):
        self.name = name
        self.model = model
        self.memory = MemoryManager()
        self.client = None
        self.skills_dir = os.path.join(os.path.dirname(__file__), "..", "skills")
        self.current_session = None
        self._interrupted = False
        self._waiting_for_tool_confirm = False
        self._pending_tool_action = None
        self._tool_confirm_result = None
        self._mode_confirm_result = None
        self._mode_confirm_event = None  # 事件驱动，用于无轮询等待确认
        self.tool_log = []
        self.file_changes = []
        self.collab_events = []
        self.hook_events = []
        self.mcp_manager = None
        self.mcp_tools = {}

        self.config = {
            'max_iterations': 30,
            'max_retries': 1,
            'iteration_timeout': 60,
            'confidence_threshold': 0.8,
            'consecutive_failures_limit': 3
        }

        self.soul = ""
        self.user_profile = ""
        self.user_experience = ""
        self._custom_temperature: Optional[float] = None

        # 每个 Agent 独立的文件目录（相对于 agents_dir）
        self.agents_dir = os.path.join(os.path.dirname(__file__), "agents")
        self.current_agent_slug = "main"  # 主 Agent 默认使用 main 目录

        self._load_docs()
        self._init_llm_client()
        self._init_mcp()
        self._start_session()

    def _get_docs_dir(self) -> str:
        """获取当前 Agent 的文档目录（独立空间）"""
        return os.path.join(self.agents_dir, self.current_agent_slug)

    @property
    def current_session_id(self):
        return self.current_session['id'] if self.current_session else None

    def switch_session(self, session_id: str) -> bool:
        """切换到指定会话"""
        session = self.memory.get_session(session_id)
        if not session:
            return False
        self.current_session = session
        self.memory.set_current_session(session_id)
        return True

    def interrupt(self):
        """设置中断标志，让 run_stream 在下次迭代检测到后停止"""
        self._interrupted = True

    def set_tool_waiting(self, tool: str, instruction: str):
        """设置等待工具确认状态"""
        self._waiting_for_tool_confirm = True
        self._pending_tool_action = {"tool": tool, "instruction": instruction}
        self._tool_confirm_result = None

    def get_tool_confirm_status(self):
        """获取工具确认状态"""
        return {
            "waiting": self._waiting_for_tool_confirm,
            "pending": self._pending_tool_action,
            "result": self._tool_confirm_result
        }

    def resolve_tool_confirm(self, result: dict):
        """解决工具确认等待"""
        self._tool_confirm_result = result
        self._waiting_for_tool_confirm = False

    def log_tool(self, tool: str, instruction: str, result: str, success: bool = True):
        """记录工具执行日志到当前 session"""
        session_id = self.current_session_id
        if session_id:
            self.memory.save_session_tool_log(
                session_id=session_id,
                tool=tool,
                instruction=instruction,
                result=result,
                success=success
            )
        entry = {
            'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
            'tool': tool,
            'instruction': instruction[:200] + '...' if len(instruction) > 200 else instruction,
            'result': result[:500] + '...' if len(result) > 500 else result,
            'success': success
        }
        self.tool_log.append(entry)
        if len(self.tool_log) > 100:
            self.tool_log = self.tool_log[-100:]

    def get_tool_log(self, session_id: str = None) -> List[Dict]:
        """获取工具执行日志，如果指定 session_id 则从数据库获取，否则返回内存中的"""
        if session_id:
            return self.memory.get_session_tool_logs(session_id)
        return self.tool_log

    def clear_tool_log(self):
        """清空工具执行日志"""
        self.tool_log = []

    def log_file_change(self, path: str, action: str, old_content: str = None, new_content: str = None):
        """记录文件变更到当前 session"""
        session_id = self.current_session_id
        if session_id:
            self.memory.save_session_file_change(
                session_id=session_id,
                path=path,
                action=action,
                old_content=old_content,
                new_content=new_content
            )
        entry = {
            'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
            'path': path,
            'action': action,
            'old_content': old_content,
            'new_content': new_content
        }
        self.file_changes.append(entry)
        if len(self.file_changes) > 100:
            self.file_changes = self.file_changes[-100:]

    def get_file_changes(self, session_id: str = None) -> List[Dict]:
        """获取文件变更记录，如果指定 session_id 则从数据库获取"""
        if session_id:
            return self.memory.get_session_file_changes(session_id)
        return self.file_changes

    def clear_file_changes(self):
        """清空文件变更记录"""
        self.file_changes = []

    def log_collab_event(self, event_type: str, content: str = "", data: Dict[str, Any] = None):
        """记录协作事件到当前 session"""
        session_id = self.current_session_id
        if session_id:
            self.memory.save_session_collab_event(
                session_id=session_id,
                event_type=event_type,
                content=content,
                data=data
            )
        entry = {
            'type': event_type,
            'content': content,
            'data': data,
            'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
        }
        self.collab_events.append(entry)
        if len(self.collab_events) > 200:
            self.collab_events = self.collab_events[-200:]

    def get_collab_events(self, session_id: str = None) -> List[Dict]:
        """获取协作事件，如果指定 session_id 则从数据库获取"""
        if session_id:
            return self.memory.get_session_collab_events(session_id)
        return self.collab_events

    def clear_collab_events(self):
        """清空协作事件"""
        self.collab_events = []

    def log_hook_event(self, event_type: str, level: str, hook: str, message: str, skill: str, data: Dict[str, Any] = None):
        """记录 Hook 事件到当前 session"""
        session_id = self.current_session_id
        if session_id:
            self.memory.save_session_hook_event(
                session_id=session_id,
                event_type=event_type,
                level=level,
                hook=hook,
                message=message,
                skill=skill,
                data=data
            )
        entry = {
            'type': event_type,
            'level': level,
            'hook': hook,
            'message': message,
            'skill': skill,
            'data': data,
            'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
        }
        self.hook_events.append(entry)
        if len(self.hook_events) > 200:
            self.hook_events = self.hook_events[-200:]

    def get_hook_events(self, session_id: str = None) -> List[Dict]:
        """获取 Hook 事件，如果指定 session_id 则从数据库获取"""
        if session_id:
            return self.memory.get_session_hook_events(session_id)
        return self.hook_events

    def clear_hook_events(self):
        """清空 Hook 事件"""
        self.hook_events = []

    def load_config(self, config: dict):
        """动态加载 AgentConfig 配置，切换人格和技能。

        当 chat 请求传入 agent_slug 时，从 DB 加载配置后调用此方法。
        """
        self.name = config.get("name", self.name)
        self.soul = config.get("soul", self.soul)
        self.user_profile = config.get("user_context", self.user_profile)
        self.user_experience = config.get("user_experience", self.user_experience)

        if config.get("model"):
            self.model = config["model"]
        if config.get("temperature") is not None:
            # 暂存用户指定的温度（流式方法中用）
            self._custom_temperature = config["temperature"]
        if config.get("max_iterations") is not None:
            self.config["max_iterations"] = config["max_iterations"]

        print(f"[Agent] 已加载配置: name={self.name}, soul长度={len(self.soul)}")

    def inject_knowledge_context(self, context: str):
        """注入知识库检索上下文到 Agent。

        用于 RAG（检索增强生成）：在 run_stream 过程中，
        将检索到的相关文档片段注入到 system prompt 或工作记忆中。
        """
        self._knowledge_context = context
        if context:
            print(f"[Agent] 已注入知识库上下文（{len(context)} 字符）")

    def get_knowledge_context(self) -> str:
        """获取当前注入的知识库上下文"""
        return getattr(self, "_knowledge_context", "") or ""

    def clear_knowledge_context(self):
        """清除当前注入的知识库上下文"""
        self._knowledge_context = ""

    def reset_to_default_config(self):
        """重置为主 Agent（main）的配置"""
        self.soul = ""
        self.user_profile = ""
        self.user_experience = ""
        self.current_agent_slug = "main"  # 切回主 Agent 独立目录
        self._load_docs()
        print("[Agent] 已重置为默认配置（main）")

    # ── 动态人格更新（运行时写文件 + 热更新）─────────────────────────────

    def update_soul(self, new_soul: str) -> bool:
        """运行时更新 SOUL.md 并热加载。写入当前 Agent 独立目录 → 更新内存 → 通知前端。"""
        docs_dir = self._get_docs_dir()
        os.makedirs(docs_dir, exist_ok=True)
        path = os.path.join(docs_dir, "SOUL.md")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new_soul)
            self.soul = new_soul
            self._emit_persona_change("soul", new_soul)
            print(f"[Agent] SOUL.md 已更新到 {path}，长度={len(new_soul)}")
            return True
        except Exception as e:
            print(f"[Agent] 更新 SOUL.md 失败: {e}")
            return False

    def update_user_profile(self, new_profile: str) -> bool:
        docs_dir = self._get_docs_dir()
        os.makedirs(docs_dir, exist_ok=True)
        path = os.path.join(docs_dir, "USER.md")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new_profile)
            self.user_profile = new_profile
            self._emit_persona_change("user_profile", new_profile)
            print(f"[Agent] USER.md 已更新到 {path}，长度={len(new_profile)}")
            return True
        except Exception as e:
            print(f"[Agent] 更新 USER.md 失败: {e}")
            return False

    def update_user_experience(self, new_exp: str) -> bool:
        docs_dir = self._get_docs_dir()
        os.makedirs(docs_dir, exist_ok=True)
        path = os.path.join(docs_dir, "USER_EXPERIENCE.md")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new_exp)
            self.user_experience = new_exp
            self._emit_persona_change("user_experience", new_exp)
            print(f"[Agent] USER_EXPERIENCE.md 已更新到 {path}，长度={len(new_exp)}")
            return True
        except Exception as e:
            print(f"[Agent] 更新 USER_EXPERIENCE.md 失败: {e}")
            return False

    _persona_listeners: list = []

    @classmethod
    def register_persona_listener(cls, callback):
        cls._persona_listeners.append(callback)

    @classmethod
    def unregister_persona_listener(cls, callback):
        if callback in cls._persona_listeners:
            cls._persona_listeners.remove(callback)

    def _emit_persona_change(self, field: str, content: str):
        """通知前端指定 Agent 的人格文件已变更"""
        for cb in self._persona_listeners:
            try:
                cb(field, content, self.current_agent_slug)
            except Exception as e:
                print(f"[Agent] persona listener 异常: {e}")

    def _read_file_content(self, file_path: str) -> str:
        """读取文件内容"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            print(f"[Agent] 读取文件失败 {file_path}: {e}")
            return ""

    # ── 文件加载 ─────────────────────────────────────────────────────

    def _load_docs(self):
        """加载 SOUL.md, USER.md, USER_EXPERIENCE.md（从当前 Agent 的独立目录）"""
        docs_dir = self._get_docs_dir()

        doc_files = {
            'soul': 'SOUL.md',
            'user_profile': 'USER.md',
            'user_experience': 'USER_EXPERIENCE.md'
        }

        for key, filename in doc_files.items():
            path = os.path.join(docs_dir, filename)
            try:
                if os.path.exists(path):
                    with open(path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        if key == 'soul':
                            self.soul = content
                        elif key == 'user_profile':
                            self.user_profile = content
                        elif key == 'user_experience':
                            self.user_experience = content
                        print(f"[Agent] 加载 {path} 成功")
                else:
                    print(f"[Agent] {path} 不存在，跳过")
            except Exception as e:
                print(f"[Agent] 加载 {filename} 失败: {e}")

    def _build_system_prompt(self) -> str:
        """构建系统提示词，包含人格和用户信息"""
        parts = []
        if self.soul:
            parts.append(f"# 角色定义 (SOUL.md)\n{self.soul}")
        if self.user_profile:
            parts.append(f"# 用户信息 (USER.md)\n{self.user_profile}")
        if self.user_experience:
            parts.append(f"# 交互规则 (USER_EXPERIENCE.md)\n{self.user_experience}")
        return "\n\n".join(parts) if parts else "你是一个有用的AI助手。"

    def _init_llm_client(self):
        """Initialize LLM client via the shared llm/client.py."""
        try:
            from app.llm.client import get_llm_client
            self.client = get_llm_client()._client
        except Exception as e:
            print(f"[Agent] LLM 客户端初始化失败: {e}")

    def _init_mcp(self):
        """初始化 MCP 管理器和动态加载工具"""
        try:
            from app.mcp import get_mcp_manager
            self.mcp_manager = get_mcp_manager()
            print(f"[Agent] MCP 管理器初始化完成，已配置 {len(self.mcp_manager.servers)} 个服务器")
        except Exception as e:
            print(f"[Agent] MCP 初始化失败: {e}")

    def _discover_mcp_tools(self):
        """从配置的 MCP 服务器动态发现工具"""
        if not self.mcp_manager:
            return

        self.mcp_tools = {}
        for server_name, server in self.mcp_manager.servers.items():
            if not server.enabled:
                continue
            print(f"[Agent] 发现 MCP 服务器: {server_name} ({server.server_type})")
            self.mcp_tools[server_name] = server

    def _get_mcp_tools_prompt(self) -> str:
        """获取 MCP 工具列表用于提示"""
        if not self.mcp_manager:
            return ""

        tools_list = self.mcp_manager.get_tools_for_prompt()
        if tools_list == "无可用工具":
            return ""

        return f"\n\n# MCP 工具 (Model Context Protocol)\n{tools_list}\n\n提示：可以使用上述 MCP 工具来完成任务。格式：mcp:服务器名:工具名|参数JSON"

    def _start_session(self):
        """启动新会话"""
        self.current_session = self.memory.create_session()
        self.memory.add_working(f"[会话开始] Session ID: {self.current_session['id']}", role='system')

    def _get_skills_index(self) -> str:
        """获取技能索引（使用新的 SkillEngine）"""
        try:
            from app.skills import get_skill_engine
            engine = get_skill_engine()
            return engine.get_all_skills_prompt()
        except ImportError:
            pass

        skills_md_path = os.path.join(self.skills_dir, "SKILLS.md")
        try:
            if os.path.exists(skills_md_path):
                with open(skills_md_path, 'r', encoding='utf-8') as f:
                    return f.read()
        except Exception as e:
            print(f"[Agent] 读取技能索引失败: {e}")
        return ""

    def _get_session_files(self) -> list:
        """获取当前会话关联的上传文件列表"""
        try:
            import json
            session_id = self.current_session['id']
            session_files_dir = os.path.join(os.path.dirname(__file__), "..", "memory_files", "session_files")
            map_path = os.path.join(session_files_dir, f"{session_id}_files.json")
            if os.path.exists(map_path):
                with open(map_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data.get("files", [])
        except Exception as e:
            print(f"[Agent] 读取会话文件列表失败: {e}")
        return []

    def _format_session_files_for_prompt(self) -> str:
        """格式化会话文件列表供 prompt 使用"""
        files = self._get_session_files()
        if not files:
            return ""
        lines = ["\n## 当前会话上传的文件"]
        for f in files:
            lines.append(f"- {f.get('original_name', '未知')} → 路径: {f.get('stored_path', '')}")
        lines.append("\n提示：使用技能处理文件时，可直接引用上述路径。")
        return "\n".join(lines)

    def _get_skill_doc(self, skill_name: str) -> str:
        """读取单个技能的完整文档"""
        try:
            from app.skills import get_skill_engine
            engine = get_skill_engine()
            return engine.get_skill_prompt(skill_name)
        except ImportError:
            pass

        full_path = os.path.join(self.skills_dir, skill_name, "SKILL.md")
        try:
            if os.path.exists(full_path):
                with open(full_path, 'r', encoding='utf-8') as f:
                    return f.read()
        except Exception as e:
            print(f"[Agent] 读取技能文档失败: {e}")
        return ""

    def _get_triggered_skills(self, user_input: str) -> list:
        """获取被用户输入触发的技能"""
        try:
            from app.skills import get_skill_engine
            engine = get_skill_engine()
            return engine.get_triggered_skills(user_input)
        except ImportError:
            return []

    def _think(self, prompt: str, system_prompt: str = None, include_history: bool = True) -> str:
        """调用 LLM 思考"""
        if not self.client:
            return "[错误] LLM 客户端未初始化"

        if include_history:
            messages = self._build_messages_with_history(prompt, system_prompt)
        else:
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

        temperature = self._custom_temperature if self._custom_temperature is not None else 0.5

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=4096
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            return f"[思考过程出错] {e}"

    def _think_stream(self, prompt: str, system_prompt: str = None, include_history: bool = True):
        """流式调用 LLM"""
        if not self.client:
            yield "[错误] LLM 客户端未初始化"
            return

        if include_history:
            messages = self._build_messages_with_history(prompt, system_prompt)
        else:
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

        temperature = self._custom_temperature if self._custom_temperature is not None else 0.5

        try:
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=4096,
                stream=True
            )
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            yield f"[思考过程出错] {e}"

    def _think_with_context(self, task: str, context: Dict[str, Any]) -> str:
        """带上下文的思考"""
        prompt = f"""
## 任务
{task}

## 相关记忆
{context.get('memories', '无')}

## 失败教训
{context.get('failures', '无')}

## 当前对话
{context.get('working', '')}

请分析任务，结合相关记忆和教训，给出你的决策。
"""
        return self._think(prompt)

    def _retrieve_memories(self, query: str, limit: int = 5) -> str:
        """混合检索相关记忆（Markdown + Vector + SQLite）"""
        project_context = self.memory.get_project_context_from_markdown()
        hybrid_results = self.memory.retrieve_hybrid(query, limit)

        combined = hybrid_results.get('combined', [])
        if not combined and not project_context:
            return "无相关记忆"

        result = ""

        if project_context:
            result += f"[项目上下文]\n{project_context[:300]}...\n\n"

        if combined:
            result += "[相关记忆]\n"
            for m in combined:
                source = m.get('source', 'unknown')
                content = m.get('content', m.get('title', ''))[:100]
                result += f"- [{source}] {content}...\n"
        else:
            result += "[相关记忆]\n无相关记忆\n"

        return result

    def _get_failures(self, limit: int = 3) -> str:
        """获取相关失败教训"""
        failures = self.memory.get_recent_failures(limit)
        if not failures:
            return "无相关失败教训"

        result = "[相关失败教训]\n"
        for f in failures:
            result += f"- {f.get('reflection', '')[:80]}...\n"
        return result

    def _build_messages_with_history(
        self,
        user_prompt: str,
        system_prompt: str = None,
        max_history_tokens: int = 8000,
    ) -> List[Dict[str, Any]]:
        """构建带会话历史的消息列表，支持自动压缩。

        从数据库加载会话历史，如果超过 max_history_tokens 阈值则自动压缩。
        """
        messages = []

        # 1. 构建基础 system prompt
        base_system_prompt = system_prompt or self._build_system_prompt()

        # 2. 注入知识库上下文（如果存在）
        knowledge_context = self.get_knowledge_context()
        if knowledge_context:
            base_system_prompt = f"{base_system_prompt}\n\n{knowledge_context}"

        messages.append({"role": "system", "content": base_system_prompt})

        session_id = self.current_session.get('id') if self.current_session else None
        if not session_id:
            messages.append({"role": "user", "content": user_prompt})
            return messages

        history = self.memory.get_session_messages(session_id)

        if history:
            estimated_tokens = sum(len(m.get('content', '')) // 4 for m in history)
            if estimated_tokens > max_history_tokens:
                compaction_result = self._compact_history(history)
                if compaction_result and compaction_result.get('summary'):
                    history_text = compaction_result['summary']
                else:
                    recent = history[-10:]
                    history_text = self._format_history_as_text(recent)
            else:
                history_text = self._format_history_as_text(history)

            if history_text.strip():
                messages.append({"role": "system", "content": f"[对话历史]\n{history_text}\n\n---当前对话---"})

        messages.append({"role": "user", "content": user_prompt})
        return messages

    def _format_history_as_text(self, history: List[Dict[str, Any]]) -> str:
        """将会话历史格式化为文本"""
        if not history:
            return ""

        lines = []
        for msg in history:
            role = msg.get('role', 'unknown')
            content = msg.get('content', '')
            tool_used = msg.get('tool_used')
            tool_result = msg.get('tool_result')

            if role == 'user':
                lines.append(f"[用户]: {content[:200]}")
            elif role == 'assistant':
                if tool_used:
                    lines.append(f"[助手]: 使用工具 {tool_used}")
                    if tool_result:
                        lines.append(f"  -> {tool_result[:100]}")
                elif content:
                    lines.append(f"[助手]: {content[:200]}")

        return "\n".join(lines[-20:])

    def _compact_history(self, history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """压缩会话历史"""
        try:
            recent_msgs = history[-20:] if len(history) > 20 else history
            recent_text = self._format_history_as_text(recent_msgs)

            summary_prompt = f"""请简要总结以下对话历史，保留关键信息、决策和结论：

{recent_text}

格式要求：
- 用简洁的段落描述主要讨论内容
- 列出关键决定或结论
- 标注涉及的重要工具或操作

总结："""

            summary = self._think(summary_prompt, system_prompt="你是一个助手，负责总结对话。简洁回答。")

            self.memory.save_memory({
                'type': 'session_summary',
                'content': summary,
                'importance': 3,
                'tags': ['对话总结', '会话压缩'],
            })

            return {'summary': summary, 'success': True}
        except Exception as e:
            print(f"[Agent] 压缩历史失败: {e}")
            return {'summary': None, 'success': False}

    def _plan_task(self, user_task: str) -> Dict[str, Any]:
        """任务规划阶段：将复杂任务分解为步骤计划

        Returns:
            {
                "steps": [{"tool": "...", "instruction": "..."}, ...],
                "summary": "任务概要",
                "estimated_steps": 3
            }
        """
        prompt = f"""分析以下用户任务，将其分解为具体的执行步骤。

用户任务：{user_task}

要求：
1. 分析任务类型（创建文件、运行命令、研究分析等）
2. 确定执行顺序（先创建目录，再写文件，最后运行等）
3. 识别需要多次执行的重复操作
4. 考虑依赖关系和最佳顺序

请返回 JSON 格式（只返回 JSON）：
{{
    "summary": "任务概要（1-2句话）",
    "estimated_steps": 预计步骤数,
    "steps": [
        {{"tool": "技能名或无", "instruction": "具体执行指令", "reason": "为什么需要这个步骤"}},
        ...
    ]
}}
"""
        result = self._think(prompt, system_prompt="你是一个任务规划专家，擅长将复杂任务分解为可执行的步骤。")
        try:
            parsed = json.loads(result)
            return parsed
        except:
            return {
                "summary": user_task[:50],
                "estimated_steps": 1,
                "steps": [{"tool": "无", "instruction": user_task, "reason": "直接执行用户任务"}]
            }

    def _parse_json_response(self, text: str) -> Dict[str, Any]:
        """解析 JSON 响应"""
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            result = {"thought": "", "tool": "无", "instruction": "", "confidence": 0.5}
            lines = [line.strip() for line in text.split('\n') if line.strip()]
            for line in lines:
                if line.startswith("工具："):
                    result["tool"] = line.replace("工具：", "").strip()
                elif line.startswith("指令："):
                    result["instruction"] = line.replace("指令：", "").strip()
                elif line.startswith("置信度："):
                    try:
                        result["confidence"] = float(line.replace("置信度：", "").strip())
                    except ValueError:
                        pass
            return result

    def _is_dangerous_operation(self, tool_name: str, instruction: str) -> bool:
        """判断是否为危险操作"""
        dangerous_patterns = [
            ('rm', '-rf'), ('delete', 'force'), ('drop', 'table'),
            ('format', 'disk'), ('shutdown'), ('reboot'),
            ('chmod', '777'), ('chown', 'root')
        ]

        instruction_lower = instruction.lower()
        for pattern in dangerous_patterns:
            if all(p in instruction_lower for p in pattern):
                return True

        dangerous_tools = ['rm', 'del', 'format', 'drop', 'shutdown']
        return any(tool.lower() in instruction_lower for tool in dangerous_tools)

    def _execute_skill(self, skill_name: str, instruction: str) -> tuple[str, bool, bool]:
        """执行技能。

        Returns:
            (result, is_dangerous, needs_confirm)
        """
        skill_lower = skill_name.lower()

        if skill_lower.startswith("mcp:"):
            result, is_dangerous = self._execute_mcp_tool(skill_lower, instruction)
            self.log_tool(skill_name, instruction, result, not is_dangerous and not result.startswith("[错误]"))
            return result, is_dangerous, False

        if self.mcp_manager and skill_name in self.mcp_manager.tools:
            result, is_dangerous = self._execute_mcp_by_name(skill_name, instruction)
            self.log_tool(skill_name, instruction, result, not is_dangerous and not result.startswith("[错误]"))
            return result, is_dangerous, False

        exec_result = self._execute_skill_via_engine(skill_name, instruction)
        if exec_result is not None:
            result, is_dangerous, needs_confirm = exec_result
            self.log_tool(skill_name, instruction, result, not is_dangerous and not result.startswith("[错误]"))
            return result, is_dangerous, needs_confirm

        result = f"[系统] 未知技能：{skill_name}"
        self.log_tool(skill_name, instruction, result, False)
        return result, False, False

    def _execute_skill_via_engine(
        self,
        skill_name: str,
        instruction: str,
    ) -> Optional[tuple[str, bool, bool]]:
        """通过 SkillEngine 执行技能。

        Returns:
            (result, is_dangerous, needs_user_confirm) 或 None（未找到）
        """
        try:
            from app.skills import get_skill_engine
            engine = get_skill_engine()
            print(f"[DEBUG] SkillEngine loaded, skills: {list(engine.skills.keys())}")
            print(f"[DEBUG] has_executor('{skill_name}'): {engine.has_executor(skill_name)}")
            if engine.has_executor(skill_name):
                exec_result = engine.execute_skill(skill_name, instruction)
                print(f"[DEBUG] execute_skill result: {exec_result}")
                if exec_result.get("success"):
                    return exec_result.get("result", ""), False, False
                elif exec_result.get("needs_user_confirm"):
                    dangerous = exec_result.get("dangerous_pattern", "")
                    return (
                        f"[⚠️ 危险命令确认] 检测到危险模式 '{dangerous}'，命令：{instruction}\n\n请在UI中确认是否执行。",
                        True,
                        True,
                    )
                else:
                    error = exec_result.get("error", "Unknown error")
                    return f"[Skill执行失败] {error}", True, False
        except ImportError as e:
            print(f"[Agent] SkillEngine ImportError: {e}")
            pass
        except Exception as e:
            print(f"[Agent] SkillEngine 执行错误: {e}")
        return None

    def _execute_file_write(self, instruction: str) -> tuple[str, bool]:
        """执行文件写入"""
        try:
            if '|' not in instruction:
                return "[文件写入] 格式错误，请使用：文件路径|内容", False

            parts = instruction.split('|', 1)
            file_path = parts[0].strip()
            content = parts[1].strip() if len(parts) > 1 else ""

            file_path = os.path.expanduser(file_path)

            if not os.path.isabs(file_path):
                return "[文件写入] 请使用绝对路径", False

            target_dir = os.path.dirname(file_path)
            if not target_dir:
                target_dir = os.path.dirname(file_path.rstrip('/\\'))

            if target_dir and not os.path.exists(target_dir):
                os.makedirs(target_dir, exist_ok=True)

            old_content = None
            if os.path.exists(file_path) and not os.path.isdir(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    old_content = f.read()

            if os.path.isdir(file_path):
                return f"[错误] 路径是目录，请指定文件名，如：{file_path}/文件名", False

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)

            from datetime import datetime
            self.log_file_change(
                path=file_path,
                action="create" if old_content is None else "modify",
                old_content=old_content,
                new_content=content
            )

            return f"[成功] 文件已保存到：{file_path}", False
        except PermissionError:
            return "[错误] 权限不足，请检查路径或尝试其他位置", False
        except Exception as e:
            return f"[错误] 写入失败：{str(e)}", False

    def _execute_command(self, instruction: str) -> tuple[str, bool]:
        """执行命令行"""
        import subprocess
        import os
        dangerous = self._is_dangerous_operation("command", instruction)

        cmd = instruction
        if os.name == 'nt':
            cmd = instruction.replace('ls -la', 'dir /a')
            cmd = cmd.replace('ls -l', 'dir')
            cmd = cmd.replace('ls ', 'dir ')
            cmd = cmd.replace('cat ', 'type ')
            cmd = cmd.replace('&&', '&')
            cmd = cmd.replace('||', '|')
            cmd = cmd.replace('rm ', 'del /f ')
            cmd = cmd.replace('rmdir ', 'rmdir /s /q ' if 'rmdir' in cmd else cmd)

        try:
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                timeout=30
            )
            stdout = result.stdout.decode('utf-8', errors='replace') if result.stdout else ''
            stderr = result.stderr.decode('utf-8', errors='replace') if result.stderr else ''
            output = stdout if stdout else stderr
            if not output.strip():
                output = "[命令执行成功，无输出]"
            return output, dangerous
        except subprocess.TimeoutExpired:
            return "[错误] 命令执行超时（30秒）", False
        except Exception as e:
            return f"[错误] {str(e)}", False

    def _execute_web_search(self, instruction: str) -> tuple[str, bool]:
        """执行网页搜索"""
        try:
            import requests
            response = requests.get(
                "https://api.duckduckgo.com/",
                params={"q": instruction, "format": "json"},
                timeout=10
            )
            data = response.json()
            if data.get("AbstractText"):
                return data["AbstractText"][:500], False
            elif data.get("RelatedTopics"):
                topics = [t.get("Text", "") for t in data["RelatedTopics"][:3] if t.get("Text")]
                return " ".join(topics)[:500], False
            return "[未找到相关结果]", False
        except Exception as e:
            return f"[搜索失败] {str(e)}", False

    def _execute_mcp_tool(self, skill_lower: str, instruction: str) -> tuple[str, bool]:
        """执行 MCP 工具调用"""
        try:
            parts = skill_lower.split(":", 2)
            if len(parts) < 3:
                return "[MCP 调用错误] 格式应为 mcp:服务器名:工具名|参数JSON", False

            server_name = parts[1].strip()
            tool_name = parts[2].strip()

            params = {}
            if "|" in instruction:
                param_str = instruction.split("|", 1)[1].strip()
                if param_str:
                    try:
                        params = json.loads(param_str)
                    except json.JSONDecodeError:
                        return f"[MCP 参数错误] JSON 解析失败: {param_str}", False

            if not self.mcp_manager:
                return "[MCP 错误] MCP 管理器未初始化", False

            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(
                    self.mcp_manager.call_tool(tool_name, params)
                )
            finally:
                loop.close()

            if "error" in result:
                return f"[MCP 执行错误] {result['error']}", True

            content = result.get("content", result)
            if isinstance(content, list):
                content = "\n".join([c.get("text", str(c)) for c in content if c])
            elif isinstance(content, dict):
                content = json.dumps(content, ensure_ascii=False, indent=2)

            return str(content)[:2000], False
        except Exception as e:
            return f"[MCP 执行异常] {str(e)}", True

    def _execute_mcp_by_name(self, tool_name: str, instruction: str) -> tuple[str, bool]:
        """直接通过工具名调用 MCP 工具"""
        try:
            params = {}
            if "|" in instruction:
                param_str = instruction.split("|", 1)[1].strip()
                if param_str:
                    try:
                        params = json.loads(param_str)
                    except json.JSONDecodeError:
                        return f"[MCP 参数错误] JSON 解析失败: {param_str}", False

            if not self.mcp_manager:
                return "[MCP 错误] MCP 管理器未初始化", False

            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(
                    self.mcp_manager.call_tool(tool_name, params)
                )
            finally:
                loop.close()

            if "error" in result:
                return f"[MCP 执行错误] {result['error']}", True

            content = result.get("content", result)
            if isinstance(content, list):
                content = "\n".join([c.get("text", str(c)) for c in content if c])
            elif isinstance(content, dict):
                content = json.dumps(content, ensure_ascii=False, indent=2)

            return str(content)[:2000], False
        except Exception as e:
            return f"[MCP 执行异常] {str(e)}", True

    def _check_iteration_timeout(self, start_time: float, timeout: float) -> bool:
        """检查迭代是否超时"""
        elapsed = time.time() - start_time
        return elapsed > timeout

    def _reflect(self, task: str, thought: str, action: str, result: str) -> Dict[str, Any]:
        """反思机制 - 分析执行结果"""
        success_indicators = ['success', '完成', 'done', '成功', 'ok', 'correct', '[成功]', '[计算结果]', '[返回码: 0]']
        failure_indicators = ['fail', 'error', '错误', '失败', 'wrong', 'incorrect', '[错误]', '[计算错误]', '[系统] 未知技能']
        path_failure_patterns = ['not found', 'cannot', 'denied', '不存在', '拒绝访问', 'invalid path', '无效路径', '不存在', '路径不对', 'no such file']
        multi_step_keywords = ['创建', '项目', '网站', '购物', '前端', 'html', 'css', 'js', '文件', '生成', 'build', 'create', 'project', 'website', 'shopping', 'frontend']

        result_lower = result.lower()
        is_success = any(ind in result_lower for ind in success_indicators)
        is_failure = any(ind in result_lower for ind in failure_indicators)
        reflection = ""
        task_complete = False

        # 检查是否是复杂多步骤任务
        is_complex_task = any(kw in task.lower() for kw in multi_step_keywords)

        # 检查 frontend-design 技能（没有 executor）
        if 'frontend-design' in action.lower():
            is_failure = True
            reflection = "frontend-design 技能没有执行器，不能使用！应该用 file-write 直接写入文件。"
            return {
                'is_success': False,
                'reflection': reflection,
                'confidence_boost': -0.5,
                'needs_retry': True,
                'task_complete': False
            }

        # 检查 mkdir 命令
        if 'mkdir' in action.lower():
            import re
            # 尝试从结果中提取路径
            path_match = re.search(r'([A-Za-z]:[^\s\'"]+|[/~][^\s\'"]+)', action)
            if path_match:
                path = path_match.group(1).strip('"\'')
                # 处理 ~ 路径
                if path.startswith('~'):
                    is_failure = True
                    reflection = f"~ 路径在 Windows 上不支持，请使用绝对路径如 C:\\Users\\..."
                    return {
                        'is_success': False,
                        'reflection': reflection,
                        'confidence_boost': -0.3,
                        'needs_retry': True,
                        'task_complete': False
                    }
                # 验证目录是否存在
                if os.path.exists(path):
                    is_success = True
                    reflection = f"成功：目录 {path} 已创建或已存在"
                    if not is_complex_task:
                        task_complete = True
                elif any(p in result_lower for p in path_failure_patterns):
                    is_failure = True
                    reflection = f"失败：{result[:80]}"
            else:
                # 没有找到路径，检查结果中是否有错误
                if any(p in result_lower for p in path_failure_patterns):
                    is_failure = True
                    reflection = f"失败：{result[:80]}"

        # 检查 file-write 是否真正成功写入
        if 'file-write' in action.lower():
            import re
            # 从 action 中提取文件路径（格式：路径|内容）
            path_match = re.search(r'([A-Za-z]:[^\s|]+|[^\s|]+\.[a-zA-Z]+)', action)
            if path_match:
                path = path_match.group(1).strip()
                if os.path.isfile(path):
                    is_success = True
                    reflection = f"成功：文件 {path} 已写入"
                    if not is_complex_task:
                        task_complete = True
                elif any(p in result_lower for p in path_failure_patterns):
                    is_failure = True
                    reflection = f"失败：{result[:80]}"

        # 如果没有明确的成功/失败判定，使用通用逻辑
        if not is_success and not is_failure:
            if any(p in result_lower for p in path_failure_patterns):
                is_failure = True
                reflection = f"失败：{result[:80]}"
            else:
                is_success = True
                reflection = f"成功：{action[:50]} 执行完成"
                if not is_complex_task:
                    task_complete = True

        # 复杂任务：单个步骤成功不代表整个任务完成
        if is_complex_task and is_success and not is_failure:
            if 'mkdir' not in action.lower() and 'file-write' not in action.lower():
                task_complete = True
            else:
                task_complete = False
                reflection = f"部分完成：{action[:50]}，需要继续执行更多步骤"

        if is_success and not is_failure:
            if not reflection:
                reflection = f"成功：{action[:50]} 达成了目标"
            confidence_boost = 0.1
        elif is_failure:
            if not reflection:
                reflection = f"失败：{result[:80]}。需要调整方案重试。"
            confidence_boost = -0.1
        else:
            reflection = f"不确定：{result[:80]}。需要进一步分析。"
            confidence_boost = 0

        return {
            'is_success': is_success and not is_failure,
            'reflection': reflection,
            'confidence_boost': confidence_boost,
            'needs_retry': is_failure,
            'task_complete': task_complete
        }

    def _reflect_on_goal(self, task: str, completed_actions: List[str], results: List[str]) -> Dict[str, Any]:
        """第二层反思 - 检查整个目标是否完成"""
        task_lower = task.lower()
        completed_lower = [a.lower() for a in completed_actions]
        results_text = " ".join(results).lower()

        goal_indicators = {
            '网站': ['index.html', '.html'],
            '购物': ['shopping', '购物', 'cart', '商品'],
            '前端': ['html', 'css', 'js', '.html', '.css', '.js'],
            '项目': ['index.html', 'package.json', 'src'],
            '文件': ['.html', '.css', '.js', '.py', '.json'],
        }

        simple_task_indicators = ['偏好', '喜欢', '记录', '告诉', '说明', 'remember', 'prefer', 'note', 'remember that', '用户信息', 'user profile']
        is_simple_task = any(kw in task_lower for kw in simple_task_indicators)

        if is_simple_task and any('file-write' in a for a in completed_lower):
            return {
                'goal_achieved': True,
                'reflection': f"目标已达成！已完成：{', '.join(completed_actions[-3:])}",
                'confidence': 1.0
            }

        relevant_indicators = []
        for key, keywords in goal_indicators.items():
            if key in task_lower:
                relevant_indicators.extend(keywords)

        missing = []
        for indicator in set(relevant_indicators):
            if indicator not in results_text and indicator not in " ".join(completed_lower):
                missing.append(indicator)

        if not missing:
            return {
                'goal_achieved': True,
                'reflection': f"目标已达成！已完成：{', '.join(completed_actions[-3:])}",
                'confidence': 1.0
            }
        else:
            return {
                'goal_achieved': False,
                'reflection': f"目标未完成，还缺少：{', '.join(missing[:3])}",
                'confidence': 0.5,
                'missing': missing
            }

    def _generate_response(self, user_task: str, thought: str, tool_used: str, tool_result: str, reflection: str) -> str:
        """生成最终回复"""
        prompt = f"""
用户原始任务：{user_task}
你的思考过程：{thought}
工具执行结果：{tool_result}
反思结果：{reflection}

请生成一段完整的、对用户的最终回复，语言要自然友好。如果成功，简单说明即可。如果失败，说明原因并给出建议。
"""
        return self._think(prompt)

    def run(self, user_task: str, require_confirmation: callable = None) -> Dict[str, Any]:
        """
        [IAgent 协议] 同步执行任务。

        实现了 IAgent.run() 接口。

        Args:
            user_task: 用户输入的任务描述

        Returns:
            Dict，包含：
            - success: bool
            - response: str
            - iterations: int
            - thoughts: list[str]
            - actions: list[str]
            - tool_result: str
            - needs_confirmation: bool
            - confirmation_info: dict | None
            - error: str | None

        标准化待办：
            - 使用 AsyncStateManager 替代实例变量轮询
            - 使用 make_event_* 工厂函数
        """
        self._load_docs()  # 每次对话前从文件热重载人格文件
        result = {
            "success": True,
            "user_task": user_task,
            "iterations": 0,
            "thoughts": [],
            "actions": [],
            "results": [],
            "reflections": [],
            "react_trace": [],
            "tool_used": None,
            "tool_result": None,
            "response": "",
            "needs_confirmation": False,
            "confirmation_info": None,
            "error": None
        }

        self.memory.add_working(user_task, role='user')
        self.memory.save_session_message(
            session_id=self.current_session['id'],
            role='user',
            content=user_task
        )
        self.memory.increment_task_count(self.current_session['id'], success=False)

        # 模式选择逻辑 - 分析任务特征并决定是否需要确认
        from app.core.mode_selector import ModeSelector, AgentMode
        mode_selector = ModeSelector()
        mode_decision = mode_selector.analyze_task(user_task)

        # 如果需要多 Agent 模式，发送确认事件
        if mode_decision.mode != AgentMode.SINGLE and mode_decision.confidence >= 0.3:
            confirm_msg = mode_selector.format_confirmation_message(mode_decision)
            mode_confirm_event = json.dumps({
                "type": "mode_selection",
                "content": "",
                "data": {
                    "mode": mode_decision.mode.value,
                    "reason": mode_decision.reason,
                    "confidence": mode_decision.confidence,
                    "suggested_sub_agents": mode_decision.suggested_sub_agents,
                    "team_members": mode_decision.team_members,
                    "estimated_time_saved": mode_decision.estimated_time_saved,
                    "message": confirm_msg,
                },
                "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
            })
            yield mode_confirm_event

            # 等待用户确认（最多 60 秒）
            import time as _time
            mode_approved = None
            for _ in range(120):  # 60秒超时
                _time.sleep(0.5)
                if self._interrupted:
                    yield "{\"type\": \"stopped\", \"reason\": \"用户中断\"}"
                    return
                if self._mode_confirm_result is not None:
                    mode_approved = self._mode_confirm_result
                    self._mode_confirm_result = None
                    break

            if mode_approved is None or mode_approved == "rejected":
                # 用户拒绝或超时，回退到 Single 模式
                mode_decision.mode = AgentMode.SINGLE
                yield json.dumps({
                    "type": "mode_fallback",
                    "content": "",
                    "data": {"mode": "single", "reason": "用户取消多Agent模式，回退到单Agent执行"},
                    "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
                })
            else:
                yield json.dumps({
                    "type": "mode_approved",
                    "content": "",
                    "data": {"mode": mode_decision.mode.value, "reason": "用户确认启动多Agent模式"},
                    "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
                })

        for iteration in range(self.config['max_iterations']):
            if self._interrupted:
                self._interrupted = False
                return

            result["iterations"] = iteration + 1

            memories = self._retrieve_memories(user_task)
            failures = self._get_failures()
            working_context = self.memory.get_working_context()

            context = {
                'memories': memories,
                'failures': failures,
                'working': working_context
            }

            think_prompt = f"""
# 角色定义 (SOUL.md)
{self.soul}

## 用户信息 (USER.md)
{self.user_profile}

## 交互规则 (USER_EXPERIENCE.md)
{self.user_experience}

# 可用技能
{skills_index}
{mcp_tools_prompt}
{self._format_session_files_for_prompt()}

## 重要规则：
1. 当用户要求"创建项目"、"创建文件夹"、"创建目录"时 → 必须先用 command 工具执行 mkdir 创建目录
2. 当用户要求"创建网页"、"创建前端"、"写HTML"、"写CSS"、"写JS" → 必须用 file-write 直接写入文件
3. 当用户要求"写文件"、"创建文件"、"生成代码"到新目录时 → 必须先 mkdir 创建目录，再用 file-write 写入文件
4. 当用户要求"运行"、"执行命令"时 → 必须使用 command 工具
5. 当用户询问需要最新信息时 → 必须使用 web-search 工具
6. 只有用户进行问答闲聊（如"你好"、"谢谢"）时才能直接回答
7. 只要用户提出任何任务要求（创建、编写、生成、执行），就必须调用工具
8. file-write 格式：文件路径|文件内容（路径必须是完整文件名，不能只是目录）
9. MCP 工具格式：mcp:服务器名:工具名|参数JSON（参数必须是 JSON 格式）
10. frontend-design 技能没有执行器，不要使用！前端代码必须用 file-write 直接写入文件

{context['memories']}
{context['failures']}

## 当前对话
{context['working']}

用户的任务是：{user_task}

请返回JSON格式（只返回JSON，不要其他内容）：
{{"thought": "你的分析思考", "tool": "技能名或无", "instruction": "执行指令"}}
"""
            thought = self._think(think_prompt)
            result["thoughts"].append(thought)
            result["react_trace"].append({
                "type": "think",
                "content": thought,
                "active": True
            })

            parsed = self._parse_json_response(thought)
            tool_to_use = parsed.get("tool", "无").strip()
            tool_instruction = parsed.get("instruction", "").strip()

            if forced_tools:
                tool_to_use = forced_tools[0]
                tool_instruction = user_task
                forced_tools = forced_tools[1:] if len(forced_tools) > 1 else None

            if tool_to_use == "无" or not tool_to_use:
                final_response = self._think(
                    f"# 角色定义 (SOUL.md)\n{self.soul}\n\n## 用户信息 (USER.md)\n{self.user_profile}\n\n## 交互规则 (USER_EXPERIENCE.md)\n{self.user_experience}\n\n用户任务：{user_task}\n请直接回答。",
                    self.soul
                )
                result["response"] = final_response
                result["success"] = True
                self.memory.add_working(final_response, role='assistant')
                self.memory.save_session_message(
                    session_id=self.current_session['id'],
                    role='assistant',
                    content=final_response,
                    iterations=result["iterations"]
                )
                self.memory.increment_task_count(self.current_session['id'], success=True)
                self.memory.extract_knowledge(self.current_session['id'])
                self.memory.save_session_summary_to_markdown(
                    task=user_task,
                    completed_actions=result["actions"],
                    tool_results=result["results"],
                    reflection=result["reflections"][-1] if result["reflections"] else ""
                )
                break

            tool_result, is_dangerous = self._execute_skill(tool_to_use, tool_instruction)
            result["actions"].append(f"{tool_to_use}: {tool_instruction}")
            result["results"].append(tool_result)
            result["tool_used"] = tool_to_use
            result["tool_result"] = tool_result
            result["react_trace"].append({
                "type": "act",
                "content": f"{tool_to_use}: {tool_instruction}",
                "active": False
            })
            result["react_trace"].append({
                "type": "observe",
                "content": tool_result[:100],
                "active": False
            })

            reflection = self._reflect(user_task, thought, f"{tool_to_use}: {tool_instruction}", tool_result)
            result["reflections"].append(reflection)
            result["react_trace"].append({
                "type": "reflect",
                "content": reflection['reflection'],
                "active": False
            })

            self.memory.save_reflection(
                session_id=self.current_session['id'],
                task=user_task,
                thought=thought,
                action=f"{tool_to_use}: {tool_instruction}",
                result=tool_result,
                reflection=reflection['reflection'],
                success=reflection['is_success']
            )

            if reflection['is_success']:
                if not reflection.get('task_complete', False):
                    continue
                final_response = self._generate_response(
                    user_task, thought, tool_to_use, tool_result, reflection['reflection']
                )
                result["response"] = final_response
                result["success"] = True
                self.memory.add_working(final_response, role='assistant')
                self.memory.save_session_message(
                    session_id=self.current_session['id'],
                    role='assistant',
                    content=final_response,
                    tool_used=tool_to_use,
                    tool_result=tool_result,
                    iterations=result["iterations"]
                )
                self.memory.increment_task_count(self.current_session['id'], success=True)
                self.memory.extract_knowledge(self.current_session['id'])
                self.memory.save_session_summary_to_markdown(
                    task=user_task,
                    completed_actions=result["actions"],
                    tool_results=result["results"],
                    reflection=reflection.get('reflection', '') if isinstance(reflection, dict) else str(reflection)
                )
                break
            elif iteration >= self.config['max_iterations'] - 1:
                result["response"] = f"[抱歉] 经过 {iteration + 1} 次尝试后仍未能完成任务。\n\n最后的结果是：{tool_result[:200]}\n\n建议：您可以尝试简化任务或提供更具体的信息。"
                result["success"] = False
                result["error"] = "max iterations reached"
                self.memory.add_working(result["response"], role='assistant')
                self.memory.save_session_message(
                    session_id=self.current_session['id'],
                    role='assistant',
                    content=result["response"],
                    tool_used=tool_to_use if 'tool_to_use' in locals() else None,
                    tool_result=tool_result,
                    iterations=result["iterations"]
                )
                break

        return result

    def run_stream(self, user_task: str, require_confirmation: callable = None, forced_tools: Optional[List[str]] = None):
        """
        [IAgent 协议] 流式执行任务，yield SSE 事件字符串。

        实现了 IAgent.run_stream() 接口。

        这是推荐的主要执行入口，支持：
            - 实时流式输出思考过程
            - 工具调用状态推送
            - 模式选择确认交互
            - 多 Agent 协作事件

        Args:
            user_task: 用户输入的任务描述

        Yields:
            SSE 格式的事件字符串，JSON 序列化后以换行符结尾

        产出的事件类型（遵循协议）：
            - thinking: LLM 思考片段
            - tool_call: 工具调用
            - tool_result: 工具执行结果
            - needs_confirmation: 需用户确认
            - complete: 流结束
            - mode_selection: 模式选择确认
            - mode_approved: 模式已批准
            - mode_fallback: 回退单 Agent

        标准化待办：
            - 使用 AsyncStateManager.wait_for_confirm() 替代 time.sleep 轮询
            - 使用 protocols.make_event_* 工厂函数替代硬编码 JSON
        """
        self._load_docs()  # 每次对话前从文件热重载人格文件
        self.memory.add_working(user_task, role='user')
        self.memory.save_session_message(
            session_id=self.current_session['id'],
            role='user',
            content=user_task
        )
        self.memory.increment_task_count(self.current_session['id'], success=False)

        skills_index = self._get_skills_index()
        mcp_tools_prompt = self._get_mcp_tools_prompt()

        # ── 多 Agent 模式分析与确认 ─────────────────────────────────────
        from app.core.mode_selector import ModeSelector
        selector = ModeSelector()
        selection = selector.analyze_task(user_task)

        if selection.mode.value != "single":
            # yield 模式选择确认事件，等待前端用户决策
            confirm_msg = selector.format_confirmation_message(selection)
            yield json.dumps({
                "type": "mode_selection",
                "content": confirm_msg,
                "data": {
                    "mode": selection.mode.value,
                    "reason": selection.reason,
                    "confidence": selection.confidence,
                    "suggestedSubAgents": selection.suggested_sub_agents,
                    "teamMembers": selection.team_members,
                    "estimatedTimeSaved": selection.estimated_time_saved,
                },
                "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S')
            }) + "\n"

            # 轮询等待用户确认结果（最多等待 120 秒）
            import time as _time
            elapsed = 0
            while self._mode_confirm_result is None and elapsed < 120:
                _time.sleep(0.5)
                elapsed += 0.5

            result = self._mode_confirm_result
            self._mode_confirm_result = None  # 重置标志

            if result == "approved":
                if selection.mode.value == "sub_agent" or selection.mode.value == "team":
                    try:
                        from app.core.multi_agent_orchestrator import MultiAgentOrchestrator
                        orchestrator = MultiAgentOrchestrator(model=self.model)

                        def check_interrupt():
                            return self._interrupted

                        mode_info = {
                            "mode": selection.mode.value,
                            "suggested_sub_agents": selection.suggested_sub_agents,
                            "team_members": selection.team_members,
                            "estimated_time_saved": selection.estimated_time_saved,
                        }
                        for event in orchestrator.run_parallel(user_task, mode_info, check_interrupt):
                            if self._interrupted:
                                orchestrator.interrupt()
                                break
                            yield event

                        self.memory.increment_task_count(self.current_session['id'], success=True)
                        self.memory.extract_knowledge(self.current_session['id'])
                        return
                    except Exception as e:
                        print(f"[Agent] 多Agent模式启动失败，回退到单Agent: {e}")
                # 回退到单Agent模式继续下方循环
            # else: 用户拒绝或超时 → 回退单 Agent 模式，继续下方循环

        # ── 任务规划阶段（暂时禁用，防止同步阻塞）─────────────────────
        # _plan_task 使用同步 _think() 会阻塞生成器，导致界面卡死
        # 如需启用，应改为异步版本

        # ── 原 ReAct 主循环（单 Agent 模式）──────────────────────────────
        session_id = self.current_session_id
        past_logs = self.memory.get_session_tool_logs(session_id) if session_id else []
        past_logs = list(reversed(past_logs))
        completed_actions = [
            f"{log.get('tool', 'unknown')}: {log.get('instruction', '')[:50]}"
            for log in past_logs[-20:] if log.get('success')
        ]
        tool_results = [log.get('result', '')[:100] for log in past_logs[-20:]]

        consecutive_failures = 0
        iteration_timeout = self.config.get('iteration_timeout', 60)

        for iteration in range(self.config['max_iterations']):
            if self._interrupted:
                self._interrupted = False
                yield "{\"type\": \"stopped\", \"reason\": \"用户中断\"}"
                return

            if consecutive_failures >= self.config.get('consecutive_failures_limit', 3):
                result_text = f"[停止] 连续 {consecutive_failures} 次判断任务未完成，提前结束循环。"
                for chunk in self._think_stream(result_text, self.soul):
                    yield f"{{\"type\": \"content\", \"content\": {json.dumps(chunk)}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                yield f"{{\"type\": \"complete\", \"content\": {json.dumps(result_text)}, \"success\": false, \"error\": \"consecutive_failures_limit\", \"iterations\": {iteration + 1}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                return

            iter_start_time = time.time()

            memories = self._retrieve_memories(user_task)
            failures = self._get_failures()
            working_context = self.memory.get_working_context(limit=20)

            context = {
                'memories': memories,
                'failures': failures,
                'working': working_context
            }

            think_prompt = f"""
# 角色定义 (SOUL.md)
{self.soul}

## 用户信息 (USER.md)
{self.user_profile}

## 交互规则 (USER_EXPERIENCE.md)
{self.user_experience}

# 可用技能
{skills_index}
{mcp_tools_prompt}

## 重要规则：
1. 当用户要求"创建项目"、"创建文件夹"、"创建目录"时 → 必须先用 command 工具执行 mkdir 创建目录
2. 当用户要求"写文件"、"创建文件"、"生成代码"到新目录时 → 必须先 mkdir 创建目录，再用 file-write 写入文件
3. 当用户要求"运行"、"执行命令"时 → 必须使用 command 工具
4. 当用户询问需要最新信息时 → 必须使用 web-search 工具
5. 只有用户进行问答闲聊（如"你好"、"谢谢"）时才能直接回答
6. 只要用户提出任何任务要求（创建、编写、生成、执行），就必须调用工具
7. file-write 格式：文件路径|文件内容（路径必须是完整文件名，不能只是目录）
8. MCP 工具格式：mcp:服务器名:工具名|参数JSON（参数必须是 JSON 格式）

{context['memories']}
{context['failures']}

## 当前对话
{context['working']}

## 本次任务执行历史
已完成操作：{completed_actions}
操作结果：{[r[:80] for r in tool_results]}

用户的任务是：{user_task}

请返回JSON格式（只返回JSON，不要其他内容）：
{{"thought": "你的分析思考", "tool": "技能名或无", "instruction": "执行指令"}}
"""
            thought = ""
            for chunk in self._think_stream(think_prompt):
                thought += chunk
                yield f"{{\"type\": \"thinking\", \"content\": {json.dumps(chunk)}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"

            parsed = self._parse_json_response(thought)
            tool_to_use = parsed.get("tool", "无").strip()
            tool_instruction = parsed.get("instruction", "").strip()

            if forced_tools:
                tool_to_use = forced_tools[0]
                tool_instruction = user_task
                forced_tools = forced_tools[1:] if len(forced_tools) > 1 else None

            if tool_to_use == "无" or not tool_to_use:
                final_response = ""
                for chunk in self._think_stream(
                    f"# 角色定义 (SOUL.md)\n{self.soul}\n\n## 用户信息 (USER.md)\n{self.user_profile}\n\n## 交互规则 (USER_EXPERIENCE.md)\n{self.user_experience}\n\n用户任务：{user_task}\n请直接回答。",
                    self.soul
                ):
                    final_response += chunk
                    yield f"{{\"type\": \"content\", \"content\": {json.dumps(chunk)}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"

                self.memory.add_working(final_response, role='assistant')
                self.memory.save_session_message(
                    session_id=self.current_session['id'],
                    role='assistant',
                    content=final_response,
                    iterations=iteration + 1
                )
                self.memory.increment_task_count(self.current_session['id'], success=True)
                self.memory.extract_knowledge(self.current_session['id'])
                self.memory.save_session_summary_to_markdown(
                    task=user_task,
                    completed_actions=[],
                    tool_results=[final_response],
                    reflection="闲聊任务"
                )
                yield f"{{\"type\": \"complete\", \"content\": {json.dumps(final_response)}, \"success\": true, \"iterations\": {iteration + 1}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                return

            max_retries = self.config.get('max_retries', 1)
            tool_success = False
            last_error = None

            for attempt in range(max_retries + 1):
                try:
                    tool_result, is_dangerous, needs_confirm = self._execute_skill(tool_to_use, tool_instruction)

                    is_error_result = isinstance(tool_result, str) and (tool_result.startswith("[错误]") or tool_result.startswith("[失败]"))
                    if is_error_result:
                        last_error = tool_result
                        if attempt < max_retries:
                            yield f"{{\"type\": \"thinking\", \"content\": {json.dumps(f'工具执行失败，重试 ({attempt + 1}/{max_retries})...')}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                            continue
                    tool_success = not is_error_result
                    break
                except Exception as e:
                    last_error = str(e)
                    if attempt < max_retries:
                        yield f"{{\"type\": \"thinking\", \"content\": {json.dumps(f'工具异常: {e}，重试 ({attempt + 1}/{max_retries})...')}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                        continue
                    tool_result = f"[错误] {e}"

            if self._interrupted:
                self._interrupted = False
                yield "{\"type\": \"stopped\", \"reason\": \"用户中断\"}"
                return

            if not tool_success and last_error:
                tool_result = last_error

            try:
                instruction_params = json.loads(tool_instruction) if tool_instruction.startswith("{") else {"instruction": tool_instruction}
            except:
                instruction_params = {"instruction": tool_instruction}
            tool_call_event = '{"type": "tool_call", "content": "", "data": {"toolName": ' + json.dumps(tool_to_use) + ', "params": ' + json.dumps(instruction_params) + ', "provider": "skill"}, "timestamp": "' + time.strftime('%Y-%m-%dT%H:%M:%S') + '"}'
            tool_result_event = '{"type": "tool_result", "content": ' + json.dumps(tool_result[:500]) + ', "data": {"toolName": ' + json.dumps(tool_to_use) + ', "result": ' + json.dumps(tool_result[:500]) + ', "provider": "skill"}, "timestamp": "' + time.strftime('%Y-%m-%dT%H:%M:%S') + '"}'
            yield tool_call_event
            yield tool_result_event

            # Emit file_change events for successful file-write results
            if tool_to_use == "file-write" and tool_result.startswith("[成功]"):
                ts = time.strftime('%Y-%m-%dT%H:%M:%S')
                import re
                path_match = re.search(r'([A-Za-z]:[\\\/][^\n:*?"<>|]+|/[^\n:*?"<>|]+)', tool_result)
                if path_match:
                    last_change = self.file_changes[-1] if self.file_changes else {}
                    fc = {
                        "type": "file_change",
                        "content": "",
                        "data": {
                            "filePath": path_match.group(1),
                            "changeType": last_change.get("action", "create"),
                            "newContent": last_change.get("new_content"),
                            "oldContent": last_change.get("old_content"),
                        },
                        "timestamp": ts,
                    }
                    yield json.dumps(fc)

            # Emit confirmation request event for dangerous commands blocked by hook
            if needs_confirm:
                confirm_event = json.dumps({
                    "type": "needs_confirmation",
                    "content": "",
                    "data": {
                        "toolName": tool_to_use,
                        "instruction": tool_instruction,
                        "message": "此命令存在风险，需要您确认是否继续执行。",
                    },
                    "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
                })
                yield confirm_event

                # Poll for user confirmation from the API (max ~30 seconds)
                import time as _time
                confirmed_at = None
                for _ in range(60):
                    _time.sleep(0.5)
                    if self._interrupted:
                        yield "{\"type\": \"stopped\", \"reason\": \"用户中断\"}"
                        return
                    if self._tool_confirm_result is not None:
                        confirmed_at = self._tool_confirm_result
                        break

                if confirmed_at is None:
                    # Timeout — treat as skipped
                    result_text = "[超时] 确认超时，已跳过。"
                    for chunk in self._think_stream(result_text, self.soul):
                        yield f"{{\"type\": \"content\", \"content\": {json.dumps(chunk)}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                    self.memory.add_working(result_text, role='assistant')
                    self.memory.save_session_message(
                        session_id=self.current_session['id'],
                        role='assistant',
                        content=result_text,
                        tool_used=tool_to_use,
                        tool_result="[超时跳过]",
                        iterations=iteration + 1,
                    )
                    yield f"{{\"type\": \"complete\", \"content\": {json.dumps(result_text)}, \"success\": false, \"error\": \"confirm_timeout\", \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                    self._tool_confirm_result = None
                    self._waiting_for_tool_confirm = False
                    return

                if confirmed_at.get("skipped"):
                    tool_result = confirmed_at.get("result", "[跳过]")
                    tool_result_event = json.dumps({
                        "type": "tool_result",
                        "content": tool_result,
                        "data": {"toolName": tool_to_use, "result": tool_result, "provider": "skill"},
                        "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
                    })
                    yield tool_result_event
                    result_text = "[跳过] 您选择了不执行危险命令。"
                    for chunk in self._think_stream(result_text, self.soul):
                        yield f"{{\"type\": \"content\", \"content\": {json.dumps(chunk)}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                    self.memory.add_working(result_text, role='assistant')
                    self.memory.save_session_message(
                        session_id=self.current_session['id'],
                        role='assistant',
                        content=result_text,
                        tool_used=tool_to_use,
                        tool_result=tool_result,
                        iterations=iteration + 1,
                    )
                    yield f"{{\"type\": \"complete\", \"content\": {json.dumps(result_text)}, \"success\": false, \"error\": \"user_skipped\", \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                    self._tool_confirm_result = None
                    self._waiting_for_tool_confirm = False
                    return
                else:
                    tool_result = confirmed_at.get("result", tool_result)
                    tool_result_event = json.dumps({
                        "type": "tool_result",
                        "content": tool_result[:500],
                        "data": {"toolName": tool_to_use, "result": tool_result[:500], "provider": "skill"},
                        "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
                    })
                    yield tool_result_event

                self._tool_confirm_result = None
                self._waiting_for_tool_confirm = False

            reflection = self._reflect(user_task, thought, f"{tool_to_use}: {tool_instruction}", tool_result)
            yield f"{{\"type\": \"thinking\", \"content\": {json.dumps(reflection['reflection'])}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
            self.memory.save_reflection(
                session_id=self.current_session['id'],
                task=user_task,
                thought=thought,
                action=f"{tool_to_use}: {tool_instruction}",
                result=str(tool_result)[:500] if isinstance(tool_result, str) else str(tool_result),
                reflection=reflection['reflection'],
                success=reflection['is_success']
            )

            self.memory.add_working(
                f"[步骤结果] {tool_to_use}: {tool_instruction[:50]}... → {tool_result[:100]}",
                role='system'
            )

            if reflection['is_success']:
                completed_actions.append(f"{tool_to_use}: {tool_instruction[:30]}")
                tool_results.append(str(tool_result)[:200] if tool_result else "")
                consecutive_failures = 0

                if tool_to_use == "file-write" and tool_result.startswith("[成功]"):
                    parts = tool_instruction.split('|', 1)
                    file_path = parts[0].strip()
                    persona_field = None
                    if "SOUL.md" in file_path.upper():
                        persona_field = "soul"
                        self.soul = self._read_file_content(file_path)
                    elif "USER.md" in file_path.upper():
                        persona_field = "user_profile"
                        self.user_profile = self._read_file_content(file_path)
                    elif "USER_EXPERIENCE.md" in file_path.upper():
                        persona_field = "user_experience"
                        self.user_experience = self._read_file_content(file_path)

                    if persona_field:
                        self._emit_persona_change(persona_field, getattr(self, persona_field))
                        print(f"[Agent] 人格文件已更新并通知前端: {persona_field}")

                is_action_success = reflection.get('is_success', False)
                if not is_action_success:
                    consecutive_failures += 1
                    fail_msg = "操作失败 (" + str(consecutive_failures) + "/" + str(self.config.get('consecutive_failures_limit', 3)) + ")..."
                    fail_json = json.dumps(fail_msg)
                    ts = time.strftime('%Y-%m-%dT%H:%M:%S')
                    yield '{"type": "thinking", "content": ' + fail_json + ', "timestamp": "' + ts + '"}'
                    if self._interrupted:
                        self._interrupted = False
                        yield "{\"type\": \"stopped\", \"reason\": \"用户中断\"}"
                        return
                    if self._check_iteration_timeout(iter_start_time, iteration_timeout):
                        result_text = f"[超时] 迭代超时（{iteration_timeout}秒），提前结束。"
                        yield f"{{\"type\": \"content\", \"content\": {json.dumps(result_text)}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                        yield f"{{\"type\": \"complete\", \"content\": {json.dumps(result_text)}, \"success\": false, \"error\": \"iteration_timeout\", \"iterations\": {iteration + 1}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                        return
                    continue

                if not reflection.get('task_complete', False):
                    part_msg = "部分完成，继续执行下一步..."
                    part_json = json.dumps(part_msg)
                    ts = time.strftime('%Y-%m-%dT%H:%M:%S')
                    yield '{"type": "thinking", "content": ' + part_json + ', "timestamp": "' + ts + '"}'
                    if self._interrupted:
                        self._interrupted = False
                        yield "{\"type\": \"stopped\", \"reason\": \"用户中断\"}"
                        return
                    if self._check_iteration_timeout(iter_start_time, iteration_timeout):
                        result_text = f"[超时] 迭代超时（{iteration_timeout}秒），提前结束。"
                        yield f"{{\"type\": \"content\", \"content\": {json.dumps(result_text)}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                        yield f"{{\"type\": \"complete\", \"content\": {json.dumps(result_text)}, \"success\": false, \"error\": \"iteration_timeout\", \"iterations\": {iteration + 1}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                        return
                    continue

                goal_reflection = self._reflect_on_goal(user_task, completed_actions, tool_results)
                yield f"{{\"type\": \"thinking\", \"content\": {json.dumps(goal_reflection['reflection'])}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"

                if not goal_reflection['goal_achieved']:
                    consecutive_failures += 1
                    missing = goal_reflection.get('missing', [])
                    yield f"{{\"type\": \"thinking\", \"content\": {json.dumps(f'第二层反思：还缺少 {missing[:3]}，继续执行... (连续未完成: {consecutive_failures})')}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                    if self._interrupted:
                        self._interrupted = False
                        yield "{\"type\": \"stopped\", \"reason\": \"用户中断\"}"
                        return
                    if self._check_iteration_timeout(iter_start_time, iteration_timeout):
                        result_text = f"[超时] 迭代超时（{iteration_timeout}秒），提前结束。"
                        yield f"{{\"type\": \"content\", \"content\": {json.dumps(result_text)}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                        yield f"{{\"type\": \"complete\", \"content\": {json.dumps(result_text)}, \"success\": false, \"error\": \"iteration_timeout\", \"iterations\": {iteration + 1}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                        return
                    continue

                final_response = ""
                for chunk in self._generate_response_stream(
                    user_task, thought, tool_to_use, tool_result, reflection['reflection']
                ):
                    final_response += chunk
                    yield f"{{\"type\": \"content\", \"content\": {json.dumps(chunk)}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"

                self.memory.add_working(final_response, role='assistant')
                self.memory.save_session_message(
                    session_id=self.current_session['id'],
                    role='assistant',
                    content=final_response,
                    tool_used=tool_to_use,
                    tool_result=tool_result,
                    iterations=iteration + 1
                )
                self.memory.increment_task_count(self.current_session['id'], success=True)
                yield f"{{\"type\": \"complete\", \"content\": {json.dumps(final_response)}, \"success\": true, \"iterations\": {iteration + 1}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                return
            elif iteration >= self.config['max_iterations'] - 1:
                result = f"[抱歉] 经过 {iteration + 1} 次尝试后仍未能完成任务。\n\n最后的结果是：{tool_result[:200]}\n\n建议：您可以尝试简化任务或提供更具体的信息。"
                for chunk in self._think_stream(result, self.soul):
                    yield f"{{\"type\": \"content\", \"content\": {json.dumps(chunk)}, \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                self.memory.add_working(result, role='assistant')
                self.memory.save_session_message(
                    session_id=self.current_session['id'],
                    role='assistant',
                    content=result,
                    tool_used=tool_to_use,
                    tool_result=tool_result,
                    iterations=iteration + 1
                )
                yield f"{{\"type\": \"complete\", \"content\": {json.dumps(result)}, \"success\": false, \"error\": \"max iterations reached\", \"timestamp\": \"{time.strftime('%Y-%m-%dT%H:%M:%S')}\"}}"
                return

    def _generate_response_stream(self, user_task: str, thought: str, tool_used: str, tool_result: str, reflection: str):
        """流式生成最终回复"""
        prompt = f"""
用户原始任务：{user_task}
你的思考过程：{thought}
工具执行结果：{tool_result}
反思结果：{reflection}

请生成一段完整的、对用户的最终回复，语言要自然友好。如果成功，简单说明即可。如果失败，说明原因并给出建议。
"""
        for chunk in self._think_stream(prompt):
            yield chunk


_agent_instance = None


def get_agent() -> "Agent":
    """
    Get or create the global Agent singleton.
    
    The singleton pattern ensures:
    - LLM client is only initialized once (avoids API key reload)
    - MCP manager is only initialized once (avoids duplicate server discovery)
    - Memory system shares the same session across all requests
    - Tool log and file change history persists across calls
    """
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = Agent()
    return _agent_instance


def reset_agent() -> None:
    """Reset the agent singleton — useful for testing or re-initialization."""
    global _agent_instance
    _agent_instance = None


async def _load_agent_config_from_db(slug: str) -> dict | None:
    """从数据库加载 AgentConfig，返回配置字典或 None。
    
    每个 Agent 优先从独立的目录空间（core/agents/{slug}/）读取人格文件。
    """
    try:
        from sqlalchemy import select
        from app.db.session import AsyncSessionLocal
        from app.models.agent import AgentConfig

        if AsyncSessionLocal is None:
            print(f"[Agent] 数据库未配置，跳过加载 AgentConfig: {slug}")
            return None

        async with AsyncSessionLocal() as db:
            stmt = select(AgentConfig).where(AgentConfig.slug == slug)
            result = await db.execute(stmt)
            agent = result.scalar_one_or_none()
            if not agent:
                return None

            # 计算 Agent 的独立目录
            agent_dir = os.path.join(os.path.dirname(__file__), "agents", slug)

            def load_doc_from_dir(doc_name: str, fallback_content: str = "") -> str:
                """从 Agent 独立目录加载人格文件"""
                if os.path.isdir(agent_dir):
                    doc_path = os.path.join(agent_dir, doc_name)
                    if os.path.exists(doc_path):
                        with open(doc_path, "r", encoding="utf-8") as f:
                            return f.read()
                return fallback_content

            # 优先从 Agent 独立目录读取（新版方式）
            soul = load_doc_from_dir("SOUL.md", agent.soul or "")
            user_context = load_doc_from_dir("USER.md", agent.user_context or "")
            user_experience = load_doc_from_dir("USER_EXPERIENCE.md", agent.user_experience or "")

            return {
                "name": agent.name,
                "soul": soul,
                "user_context": user_context,
                "user_experience": user_experience,
                "model": agent.model,
                "temperature": agent.temperature,
                "max_iterations": agent.max_iterations,
                "bound_skills": agent.bound_skills or [],
                "bound_mcp_tools": agent.bound_mcp_tools or [],
                "enable_global_fallback": agent.enable_global_fallback,
                "config_path": agent.config_path,
            }
    except Exception as e:
        print(f"[Agent] 从DB加载配置失败: {e}")
        return None
