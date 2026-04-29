import os
import json
import yaml
import importlib.util
import subprocess
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from pathlib import Path
import time

from app.skills.hooks import SkillContext


class SkillLifecycleEvent(str):
    """Skill lifecycle events for plugin-style extensibility."""
    LOADED = "skill_loaded"
    UNLOADED = "skill_unloaded"
    BEFORE_EXECUTE = "before_execute"
    AFTER_EXECUTE = "after_execute"
    EXECUTE_ERROR = "execute_error"


@dataclass
class SkillMetadata:
    name: str
    description: str
    version: str = "1.0.0"
    trigger_keywords: List[str] = field(default_factory=list)
    trigger_patterns: List[str] = field(default_factory=list)
    mcp_servers: List[str] = field(default_factory=list)
    required_tools: List[str] = field(default_factory=list)
    danger_level: str = "safe"
    examples: List[str] = field(default_factory=list)


@dataclass
class Skill:
    metadata: SkillMetadata
    documentation: str
    executor_path: Optional[str] = None
    skill_path: str = ""


class SkillParser:
    @staticmethod
    def parse_yaml(content: str) -> Dict:
        try:
            return yaml.safe_load(content) or {}
        except yaml.YAMLError:
            return {}

    @staticmethod
    def parse_frontmatter(content: str) -> tuple[Dict, str]:
        lines = content.split('\n')
        if lines[0].strip() != '---':
            return {}, content

        end_idx = -1
        for i, line in enumerate(lines[1:], 1):
            if line.strip() == '---':
                end_idx = i
                break

        if end_idx > 0:
            yaml_content = '\n'.join(lines[1:end_idx])
            body = '\n'.join(lines[end_idx + 1:])
            metadata = yaml.safe_load(yaml_content) or {}
            return metadata, body

        return {}, content


class SkillEngine:
    _instance = None

    def __init__(self, skills_dir: Optional[str] = None):
        self.skills_dir = skills_dir or self._get_default_skills_dir()
        self.skills: Dict[str, Skill] = {}
        self._lifecycle_handlers: Dict[str, List[Callable]] = {}
        self._load_skills()

    @classmethod
    def _get_default_skills_dir(cls) -> str:
        return os.path.join(os.path.dirname(__file__), "..", "skills")

    @classmethod
    def get_instance(cls, skills_dir: Optional[str] = None) -> "SkillEngine":
        if cls._instance is None:
            cls._instance = cls(skills_dir)
        return cls._instance

    def _emit(self, event: str, data: Dict[str, Any]) -> None:
        """Emit a lifecycle event to registered handlers."""
        for handler in self._lifecycle_handlers.get(event, []):
            try:
                handler(data)
            except Exception as e:
                print(f"[SkillEngine] Lifecycle handler error for {event}: {e}")

    def on(self, event: str, handler: Callable) -> None:
        """Register a lifecycle event handler (plugin pattern)."""
        if event not in self._lifecycle_handlers:
            self._lifecycle_handlers[event] = []
        self._lifecycle_handlers[event].append(handler)

    def off(self, event: str, handler: Callable) -> None:
        """Unregister a lifecycle event handler."""
        if event in self._lifecycle_handlers:
            self._lifecycle_handlers[event] = [
                h for h in self._lifecycle_handlers[event] if h != handler
            ]

    def reload_skills(self) -> Dict[str, Any]:
        """Hot-reload all skills from disk (useful for development)."""
        self.skills.clear()
        self._load_skills()
        return {
            "loaded": list(self.skills.keys()),
            "count": len(self.skills)
        }

    def _load_skills(self):
        if not os.path.exists(self.skills_dir):
            print(f"[SkillEngine] Skills directory not found: {self.skills_dir}")
            return

        loaded_count = 0
        for item in os.listdir(self.skills_dir):
            skill_dir = os.path.join(self.skills_dir, item)
            if not os.path.isdir(skill_dir) or item in ['__pycache__', '.git']:
                continue

            skill = self._load_skill(item, skill_dir)
            if skill:
                self.skills[item] = skill
                self._emit(SkillLifecycleEvent.LOADED, {
                    "name": item,
                    "metadata": {
                        "description": skill.metadata.description,
                        "version": skill.metadata.version,
                        "danger_level": skill.metadata.danger_level,
                    }
                })
                loaded_count += 1

        print(f"[SkillEngine] Loaded {loaded_count} skills from {self.skills_dir}")

    def _load_skill(self, name: str, skill_dir: str) -> Optional[Skill]:
        skill_md_path = os.path.join(skill_dir, 'SKILL.md')
        metadata_yaml_path = os.path.join(skill_dir, 'metadata.yaml')
        executor_path = os.path.join(skill_dir, 'executor.py')

        documentation = ""
        metadata_dict = {}

        if os.path.exists(skill_md_path):
            with open(skill_md_path, 'r', encoding='utf-8') as f:
                content = f.read()
                metadata_dict, documentation = SkillParser.parse_frontmatter(content)

        if os.path.exists(metadata_yaml_path):
            with open(metadata_yaml_path, 'r', encoding='utf-8') as f:
                yaml_metadata = SkillParser.parse_yaml(f.read())
                metadata_dict.update(yaml_metadata)

        if not metadata_dict.get('description'):
            metadata_dict['description'] = name

        metadata = SkillMetadata(
            name=name,
            description=metadata_dict.get('description', name),
            version=metadata_dict.get('version', '1.0.0'),
            trigger_keywords=metadata_dict.get('trigger_keywords', []),
            trigger_patterns=metadata_dict.get('trigger_patterns', []),
            mcp_servers=metadata_dict.get('mcp_servers', []),
            required_tools=metadata_dict.get('required_tools', []),
            danger_level=metadata_dict.get('danger_level', 'safe'),
            examples=metadata_dict.get('examples', [])
        )

        return Skill(
            metadata=metadata,
            documentation=documentation,
            executor_path=executor_path if os.path.exists(executor_path) else None,
            skill_path=skill_dir
        )

    def get_skill(self, name: str) -> Optional[Skill]:
        return self.skills.get(name)

    def list_skills(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": name,
                "description": skill.metadata.description,
                "version": skill.metadata.version,
                "mcp_servers": skill.metadata.mcp_servers,
                "danger_level": skill.metadata.danger_level
            }
            for name, skill in self.skills.items()
        ]

    def get_skill_prompt(self, skill_name: str) -> str:
        skill = self.get_skill(skill_name)
        if not skill:
            return ""

        lines = [f"# {skill.metadata.name}"]
        lines.append(f"\n{skill.metadata.description}\n")
        lines.append(skill.documentation)

        return "\n".join(lines)

    def get_all_skills_prompt(self) -> str:
        if not self.skills:
            return "无可用技能"

        lines = ["## 可用技能索引\n"]
        for name, skill in sorted(self.skills.items()):
            lines.append(f"- **{name}**: {skill.metadata.description}")

        return "\n".join(lines)

    def get_triggered_skills(self, user_input: str, bound_skills: list[str] = None,
                            enable_fallback: bool = True) -> tuple[list[Skill], int]:
        """
        双层检索：先在绑定的 skills 中检索，若失败再搜索全局库。

        Args:
            user_input: 用户输入
            bound_skills: Agent 绑定的 skill ID 列表（第一层）
            enable_fallback: 第一层未命中时是否启用全局检索（第二层）

        Returns:
            (triggered_skills, layer): 命中的技能列表 + 命中层数（1 或 2）
        """
        user_input_lower = user_input.lower()
        triggered = []
        layer = 1

        # 第一层：在绑定范围内检索
        if bound_skills:
            for skill_name in bound_skills:
                skill = self.skills.get(skill_name)
                if not skill:
                    continue
                matched = False
                for keyword in skill.metadata.trigger_keywords:
                    if keyword.lower() in user_input_lower:
                        triggered.append(skill)
                        matched = True
                        break
                if not matched:
                    for pattern in skill.metadata.trigger_patterns:
                        if pattern.lower() in user_input_lower:
                            triggered.append(skill)
                            matched = True
                            break

            if triggered:
                return triggered, layer

        # 第二层：全局检索（仅当 enable_fallback=True 且第一层失败）
        if enable_fallback and bound_skills:
            layer = 2
            for skill in self.skills.values():
                if skill in triggered:
                    continue
                for keyword in skill.metadata.trigger_keywords:
                    if keyword.lower() in user_input_lower:
                        triggered.append(skill)
                        break
                else:
                    for pattern in skill.metadata.trigger_patterns:
                        if pattern.lower() in user_input_lower:
                            triggered.append(skill)
                            break

        return triggered, layer

    def get_skill_with_mcp_check(self, skill_name: str, available_mcp_servers: List[str]) -> tuple[Optional[Skill], List[str]]:
        skill = self.get_skill(skill_name)
        if not skill:
            return None, []

        missing_mcp = []
        for mcp_server in skill.metadata.mcp_servers:
            if mcp_server not in available_mcp_servers:
                missing_mcp.append(mcp_server)

        return skill, missing_mcp

    def has_executor(self, skill_name: str) -> bool:
        skill = self.get_skill(skill_name)
        if not skill:
            return False
        if skill.executor_path and os.path.exists(skill.executor_path):
            return True
        scripts_dir = os.path.join(skill.skill_path, 'scripts')
        return os.path.isdir(scripts_dir)

    def get_executor_info(self, skill_name: str) -> Dict[str, Any]:
        skill = self.get_skill(skill_name)
        if not skill:
            return {}

        info = {
            "name": skill_name,
            "has_executor": False,
            "executor_type": None,
            "executor_path": None,
            "scripts": []
        }

        if skill.executor_path and os.path.exists(skill.executor_path):
            info["has_executor"] = True
            info["executor_type"] = "python"
            info["executor_path"] = skill.executor_path

        scripts_dir = os.path.join(skill.skill_path, 'scripts')
        if os.path.isdir(scripts_dir):
            info["has_executor"] = True
            info["executor_type"] = "cli" if not info["executor_path"] else "hybrid"
            scripts = []
            for root, _, files in os.walk(scripts_dir):
                for f in files:
                    if f.endswith('.py') or f.endswith('.js') or f.endswith('.sh'):
                        rel_path = os.path.relpath(os.path.join(root, f), scripts_dir)
                        scripts.append(rel_path)
            info["scripts"] = scripts

        return info

    def execute_skill(
        self,
        skill_name: str,
        instruction: str,
        context: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        skill = self.get_skill(skill_name)
        if not skill:
            self._emit(SkillLifecycleEvent.EXECUTE_ERROR, {
                "skill_name": skill_name, "error": f"Skill '{skill_name}' not found"
            })
            return {"success": False, "error": f"Skill '{skill_name}' not found"}

        executor_info = self.get_executor_info(skill_name)
        if not executor_info["has_executor"]:
            return {"success": False, "error": f"Skill '{skill_name}' has no executor"}

        context = context or {}
        ctx = SkillContext(skill_name, instruction, context)

        from app.skills.hooks import get_hook_manager
        hook_manager = get_hook_manager()

        # 执行所有 before hooks
        for hook in hook_manager.get_hooks("before_execute", skill_name):
            hook.func(ctx)

        # Check for dangerous command detected by hooks
        if ctx.hook_data.get("dangerous_detected") and skill_name == "command":
            dangerous_pattern = ctx.hook_data.get("dangerous_pattern", "")
            dangerous_cmd = instruction
            self._emit(SkillLifecycleEvent.EXECUTE_ERROR, {
                "skill_name": skill_name,
                "error": f"Dangerous pattern detected: {dangerous_pattern}"
            })
            return {
                "success": False,
                "needs_user_confirm": True,
                "skill_name": skill_name,
                "instruction": instruction,
                "dangerous_pattern": dangerous_pattern,
                "dangerous_cmd": dangerous_cmd,
                "error": f"[危险命令] 检测到模式 '{dangerous_pattern}'，需要用户确认才能执行"
            }

        result: Dict[str, Any] = {"success": False, "error": "No suitable executor found"}

        if executor_info["executor_type"] in ["python", "hybrid"]:
            result = self._execute_python_executor(skill.executor_path, instruction, context)
            for hook in hook_manager.get_hooks("after_execute", skill_name):
                hook.func(ctx, result)
            self._emit(SkillLifecycleEvent.AFTER_EXECUTE, {
                "skill_name": skill_name, "result": result
            })
            return result

        if executor_info["executor_type"] in ["cli", "hybrid"]:
            result = self._execute_cli_skill(skill.skill_path, instruction, context)
            for hook in hook_manager.get_hooks("after_execute", skill_name):
                hook.func(ctx, result)
            self._emit(SkillLifecycleEvent.AFTER_EXECUTE, {
                "skill_name": skill_name, "result": result
            })
            return result

        self._emit(SkillLifecycleEvent.EXECUTE_ERROR, {
            "skill_name": skill_name, "error": "No suitable executor found"
        })
        return result

    def _format_hook_alert_message(self, hook_name: str, ctx: SkillContext) -> str:
        """格式化 Hook 告警消息"""
        if hook_name == "fin_dangerous_detector":
            return f"检测到危险系统操作，匹配模式: {ctx.hook_data.get('dangerous_pattern', '')}"
        elif hook_name == "pii_detector":
            items = ctx.hook_data.get("pii_items", [])
            return f"检测到 {len(items)} 类个人敏感信息: {[i['type'] for i in items]}"
        elif hook_name == "compliance_doc_checker":
            keywords = ctx.hook_data.get("compliance_keywords", [])
            return f"监管合规文档操作，涉及关键词: {keywords}"
        elif hook_name == "network_request_guard":
            return "网络请求中检测到敏感凭证字段"
        elif hook_name == "sensitive_file_guard":
            return f"访问敏感文件路径，匹配模式: {ctx.hook_data.get('file_pattern', '')}"
        return ""

    def _execute_python_executor(self, executor_path: str, instruction: str, context: Dict[str, Any]) -> Dict[str, Any]:
        try:
            spec = importlib.util.spec_from_file_location("skill_executor", executor_path)
            if not spec or not spec.loader:
                return {"success": False, "error": "Failed to load executor module"}

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            if hasattr(module, 'execute'):
                result = module.execute(instruction, context)
                return {"success": True, "result": result, "type": "python"}
            else:
                return {"success": False, "error": "Executor has no execute() function"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def _execute_cli_skill(self, skill_path: str, instruction: str, context: Dict[str, Any]) -> Dict[str, Any]:
        scripts_dir = os.path.join(skill_path, 'scripts')
        if not os.path.isdir(scripts_dir):
            return {"success": False, "error": "No scripts directory found"}

        try:
            parts = instruction.strip().split()
            if not parts:
                return {"success": False, "error": "Empty instruction"}

            cmd_type = parts[0].lower()
            args = parts[1:] if len(parts) > 1 else []

            if cmd_type == "python" or cmd_type == "py":
                if not args:
                    return {"success": False, "error": "No Python script specified"}
                script_path = os.path.join(scripts_dir, args[0])
                if not os.path.exists(script_path):
                    return {"success": False, "error": f"Script not found: {args[0]}"}

                cmd = ["python", script_path] + args[1:]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                return {
                    "success": result.returncode == 0,
                    "result": result.stdout,
                    "error": result.stderr if result.returncode != 0 else None,
                    "type": "cli"
                }

            elif cmd_type == "bash" or cmd_type == "sh":
                if not args:
                    return {"success": False, "error": "No bash script specified"}
                script_path = os.path.join(scripts_dir, args[0])
                if not os.path.exists(script_path):
                    return {"success": False, "error": f"Script not found: {args[0]}"}

                cmd = ["bash", script_path] + args[1:]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                return {
                    "success": result.returncode == 0,
                    "result": result.stdout,
                    "error": result.stderr if result.returncode != 0 else None,
                    "type": "cli"
                }

            else:
                return {"success": False, "error": f"Unknown command type: {cmd_type}"}

        except subprocess.TimeoutExpired:
            return {"success": False, "error": "Command timed out"}
        except Exception as e:
            return {"success": False, "error": str(e)}


def get_skill_engine(emit_fn: Callable[[Dict[str, Any]], None] = None) -> SkillEngine:
    instance = SkillEngine.get_instance()
    if emit_fn:
        instance._emit_fn = emit_fn
        from app.skills.hooks import get_hook_manager
        get_hook_manager().register_sse_emitter(
            lambda ev: emit_fn({
                "type": ev.get("type", "hook_event"),
                "level": ev.get("level", "info"),
                "hook": ev.get("hook", ""),
                "message": ev.get("message", ""),
                "skill": ev.get("skill", ""),
                "instruction_preview": ev.get("instruction_preview", ""),
                "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
                "success": ev.get("success"),
                "duration": ev.get("duration"),
                "warning": ev.get("warning"),
                "pii_summary": ev.get("pii_summary"),
                "compliance_keywords": ev.get("compliance_keywords"),
                "dangerous_pattern": ev.get("dangerous_pattern"),
                "file_pattern": ev.get("file_pattern"),
            })
        )
    return instance
