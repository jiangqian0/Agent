import time
from typing import Callable, Dict, Any, Optional, List
from dataclasses import dataclass, field
from enum import Enum


class HookType(Enum):
    BEFORE = "before"
    AFTER = "after"
    AROUND = "around"


@dataclass
class Hook:
    name: str
    func: Callable
    hook_type: HookType
    skill_names: List[str] = field(default_factory=list)
    description: str = ""


class HookManager:
    _instance = None
    _hooks: Dict[str, List[Hook]] = {
        "before_execute": [],
        "after_execute": [],
        "around_execute": []
    }

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = HookManager()
        return cls._instance

    def register(self, hook_name: str, hook: Hook):
        if hook_name not in self._hooks:
            self._hooks[hook_name] = []
        self._hooks[hook_name].append(hook)

    def unregister(self, hook_name: str, hook_func_name: str):
        if hook_name in self._hooks:
            self._hooks[hook_name] = [
                h for h in self._hooks[hook_name] if h.name != hook_func_name
            ]

    def get_hooks(self, hook_name: str, skill_name: str = None) -> List[Hook]:
        hooks = self._hooks.get(hook_name, [])
        if skill_name:
            return [h for h in hooks if not h.skill_names or skill_name in h.skill_names]
        return hooks

    def clear(self):
        self._hooks = {
            "before_execute": [],
            "after_execute": [],
            "around_execute": []
        }


class SkillContext:
    def __init__(self, skill_name: str, instruction: str, context: Dict[str, Any] = None):
        self.skill_name = skill_name
        self.instruction = instruction
        self.context = context or {}
        self.start_time = time.time()
        self.hook_data = {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "skill_name": self.skill_name,
            "instruction": self.instruction,
            "context": self.context,
            "duration": time.time() - self.start_time,
            "hook_data": self.hook_data
        }


def before_skill(skill_names: List[str] = None, name: str = None, description: str = ""):
    def decorator(func: Callable):
        hook = Hook(
            name=name or func.__name__,
            func=func,
            hook_type=HookType.BEFORE,
            skill_names=skill_names or [],
            description=description
        )
        HookManager.get_instance().register("before_execute", hook)
        return func
    return decorator


def after_skill(skill_names: List[str] = None, name: str = None, description: str = ""):
    def decorator(func: Callable):
        hook = Hook(
            name=name or func.__name__,
            func=func,
            hook_type=HookType.AFTER,
            skill_names=skill_names or [],
            description=description
        )
        HookManager.get_instance().register("after_execute", hook)
        return func
    return decorator


def around_skill(skill_names: List[str] = None, name: str = None, description: str = ""):
    def decorator(func: Callable):
        hook = Hook(
            name=name or func.__name__,
            func=func,
            hook_type=HookType.AROUND,
            skill_names=skill_names or [],
            description=description
        )
        HookManager.get_instance().register("around_execute", hook)
        return func
    return decorator


def get_hook_manager() -> HookManager:
    return HookManager.get_instance()


def create_default_hooks():
    @before_skill(name="log_before", description="记录技能执行前状态")
    def log_before(ctx: SkillContext):
        ctx.hook_data["before_time"] = time.strftime("%Y-%m-%d %H:%M:%S")
        ctx.hook_data["before_timestamp"] = time.time()

    @after_skill(name="log_after", description="记录技能执行后状态")
    def log_after(ctx: SkillContext, result: Dict[str, Any]):
        ctx.hook_data["after_time"] = time.strftime("%Y-%m-%d %H:%M:%S")
        ctx.hook_data["after_timestamp"] = time.time()
        ctx.hook_data["duration"] = ctx.hook_data.get("after_timestamp", 0) - ctx.hook_data.get("before_timestamp", 0)
        result["hook_info"] = {
            "skill_name": ctx.skill_name,
            "duration": ctx.hook_data.get("duration", 0),
            "before_time": ctx.hook_data.get("before_time"),
            "after_time": ctx.hook_data.get("after_time")
        }

    @before_skill(skill_names=["command"], name="dangerous_detector", description="检测危险命令")
    def dangerous_detector(ctx: SkillContext):
        dangerous_patterns = ["rm -rf", "del /f", "del /s", "del /q", "format ", "> /dev/null", "curl .* \\| sh", "mkfs", "fdisk"]
        import re
        for pattern in dangerous_patterns:
            if re.search(pattern, ctx.instruction, re.IGNORECASE):
                ctx.hook_data["dangerous_detected"] = True
                ctx.hook_data["dangerous_pattern"] = pattern

    @after_skill(skill_names=["command"], name="command_log", description="命令执行日志")
    def command_log(ctx: SkillContext, result: Dict[str, Any]):
        if result.get("success"):
            ctx.hook_data["execution_status"] = "success"
        else:
            ctx.hook_data["execution_status"] = "failed"
            ctx.hook_data["error"] = result.get("error")


create_default_hooks()