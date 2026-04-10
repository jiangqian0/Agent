import time
import re
import queue
import threading
from typing import Callable, Dict, Any, Optional, List
from enum import Enum


class HookType(Enum):
    BEFORE = "before"
    AFTER = "after"
    AROUND = "around"


class Hook:
    name: str
    func: Callable
    hook_type: HookType
    skill_names: List[str]
    description: str

    def __init__(
        self,
        name: str,
        func: Callable,
        hook_type: HookType,
        skill_names: Optional[List[str]] = None,
        description: str = ""
    ):
        self.name = name
        self.func = func
        self.hook_type = hook_type
        self.skill_names = skill_names if skill_names is not None else []
        self.description = description


class HookManager:
    _instance = None
    _hooks: Dict[str, List["Hook"]] = {
        "before_execute": [],
        "after_execute": [],
        "around_execute": []
    }
    _sse_queue: queue.Queue = queue.Queue()
    _lock = threading.Lock()

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = HookManager()
        return cls._instance

    def register(self, hook_name: str, hook: Hook):
        with self._lock:
            if hook_name not in self._hooks:
                self._hooks[hook_name] = []
            self._hooks[hook_name].append(hook)

    def unregister(self, hook_name: str, hook_func_name: str):
        with self._lock:
            if hook_name in self._hooks:
                self._hooks[hook_name] = [
                    h for h in self._hooks[hook_name] if h.name != hook_func_name
                ]

    def get_hooks(self, hook_name: str, skill_name: str = None) -> List[Hook]:
        hooks = self._hooks.get(hook_name, [])
        if skill_name:
            return [h for h in hooks if not h.skill_names or skill_name in h.skill_names]
        return hooks

    def emit_sse(self, event: Dict[str, Any]):
        """将 Hook 事件放入队列，供 SSE 端点轮询消费"""
        try:
            self._sse_queue.put_nowait(event)
        except queue.Full:
            pass

    def pop_pending_events(self) -> List[Dict[str, Any]]:
        """取出队列中所有待处理的 Hook 事件（非阻塞）"""
        events = []
        while True:
            try:
                events.append(self._sse_queue.get_nowait())
            except queue.Empty:
                break
        return events

    def clear_queue(self):
        """清空队列（在每个新会话开始时调用）"""
        while not self._sse_queue.empty():
            try:
                self._sse_queue.get_nowait()
            except queue.Empty:
                break

    def register_sse_emitter(self, emitter: Callable):
        """向后兼容的空实现（已改用队列方案）"""
        pass

    def unregister_sse_emitter(self, emitter: Callable):
        pass

    def clear(self):
        with self._lock:
            self._hooks = {
                "before_execute": [],
                "after_execute": [],
                "around_execute": []
            }
        self.clear_queue()


class SkillContext:
    def __init__(self, skill_name: str, instruction: str, context: Dict[str, Any] = None):
        self.skill_name = skill_name
        self.instruction = instruction
        self.context = context or {}
        self.start_time = time.time()
        self.hook_data: Dict[str, Any] = {}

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
    """基础日志 Hook（所有技能通用）"""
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


def create_financial_hooks():
    """金融行业专用 Hook

    适用场景：
    - 涉及交易、清算、结算的敏感操作
    - 客户数据（身份证、银行卡、手机号）的访问与修改
    - 监管报告、内部合规文档的操作
    - 敏感配置文件与密钥访问
    - 跨系统数据同步与接口调用
    """
    hook_mgr = get_hook_manager()

    # ── 1. 危险命令检测（增强版）────────────────────────────────────────────
    @before_skill(skill_names=["command"], name="fin_dangerous_detector",
                  description="金融场景危险命令检测")
    def fin_dangerous_detector(ctx: SkillContext):
        inst = ctx.instruction.lower()
        dangerous_patterns = [
            r"drop\s+table", r"truncate\s+table", r"delete\s+from\s+\w+",
            r"shutdown", r"reboot", r"init\s+0", r"halt",
            r"rm\s+-rf\s+/", r"rm\s+-rf\s+\*",
            r"chmod\s+777", r"chmod\s+-r\s+777",
            r"curl\s+\|", r"wget\s+\|",
            r"eval\s+", r"exec\s+",
            r"sudo\s+rm", r"sudo\s+del",
        ]
        for pattern in dangerous_patterns:
            if re.search(pattern, inst):
                ctx.hook_data["dangerous_detected"] = True
                ctx.hook_data["dangerous_pattern"] = pattern
                ctx.hook_data["dangerous_level"] = "critical"
                ctx.hook_data["category"] = "system_destructive"
                hook_mgr.emit_sse({
                    "type": "hook_alert",
                    "level": "critical",
                    "hook": "fin_dangerous_detector",
                    "message": f"检测到危险系统操作: {pattern}",
                    "skill": ctx.skill_name,
                    "instruction_preview": ctx.instruction[:100],
                })
                break

    # ── 2. 敏感数据检测（PII 个人身份信息）─────────────────────────────────
    @before_skill(skill_names=["file-write", "documentation", "doc-coauthoring", "docx"],
                  name="pii_detector",
                  description="检测个人敏感信息写入")
    def pii_detector(ctx: SkillContext):
        pii_patterns = [
            (r"\b\d{15}\b", "身份证号（旧版）"),
            (r"\b\d{18}\b", "身份证号（新版）"),
            (r"\b\d{16}\b", "银行卡号"),
            (r"\b1[3-9]\d{9}\b", "手机号"),
            (r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", "邮箱地址"),
            (r"姓名[：:]\s*\S+", "姓名字段"),
            (r"客户名[称]?[：:]\s*\S+", "客户姓名"),
        ]
        detected = []
        for pattern, label in pii_patterns:
            matches = re.findall(pattern, ctx.instruction)
            if matches:
                masked = [f"{m[:3]}***{m[-3:]}" if len(m) > 6 else "***" for m in matches]
                detected.append({"type": label, "count": len(matches), "masked": masked})

        if detected:
            ctx.hook_data["pii_detected"] = True
            ctx.hook_data["pii_items"] = detected
            ctx.hook_data["requires_audit"] = True
            hook_mgr.emit_sse({
                "type": "hook_alert",
                "level": "warning",
                "hook": "pii_detector",
                "message": f"检测到 {len(detected)} 类个人敏感信息",
                "skill": ctx.skill_name,
                "pii_summary": [{"type": d["type"], "count": d["count"]} for d in detected],
            })

    # ── 3. 监管合规文档审计─────────────────────────────────────────────────
    @before_skill(skill_names=["documentation", "file-write", "docx"],
                  name="compliance_doc_checker",
                  description="合规文档操作审计")
    def compliance_doc_checker(ctx: SkillContext):
        compliance_keywords = [
            "监管", "报告", "合规", "检查", "审计", "稽查",
            "报送", "人行", "银保监", "证监会",
            "反洗钱", "KYC", "AML", "CRS",
            "大额交易", "可疑交易", "可疑行为",
        ]
        inst_lower = ctx.instruction.lower()
        matched = [kw for kw in compliance_keywords if kw in inst_lower]

        if matched:
            ctx.hook_data["compliance_doc_detected"] = True
            ctx.hook_data["compliance_keywords"] = matched
            ctx.hook_data["requires_audit"] = True
            ctx.hook_data["audit_level"] = "mandatory"
            hook_mgr.emit_sse({
                "type": "hook_alert",
                "level": "warning",
                "hook": "compliance_doc_checker",
                "message": f"监管合规文档操作，涉及关键词: {matched}",
                "skill": ctx.skill_name,
            })

    # ── 4. 网络请求安全检查─────────────────────────────────────────────────
    @before_skill(skill_names=["web-search", "documentation-lookup"],
                  name="network_request_guard",
                  description="网络请求安全检查")
    def network_request_guard(ctx: SkillContext):
        sensitive_url_patterns = [
            r"api_key\s*=", r"token\s*=", r"secret\s*=",
            r"password\s*=", r"private_key",
        ]
        for pattern in sensitive_url_patterns:
            if re.search(pattern, ctx.instruction, re.IGNORECASE):
                ctx.hook_data["sensitive_url_detected"] = True
                ctx.hook_data["url_pattern"] = pattern
                hook_mgr.emit_sse({
                    "type": "hook_alert",
                    "level": "caution",
                    "hook": "network_request_guard",
                    "message": "网络请求中检测到敏感凭证字段",
                    "skill": ctx.skill_name,
                })
                break

    # ── 5. 敏感文件访问检测─────────────────────────────────────────────────
    @before_skill(skill_names=["file-read", "file-write"],
                  name="sensitive_file_guard",
                  description="敏感文件访问检测")
    def sensitive_file_guard(ctx: SkillContext):
        sensitive_paths = [
            r"\.env$", r"\.git/config$", r"id_rsa", r"\.pem$",
            r"password", r"secret", r"credential", r"config\.yaml$",
            r"database\.sql$", r"\.bak$", r"\.log$",
        ]
        for pattern in sensitive_paths:
            if re.search(pattern, ctx.instruction, re.IGNORECASE):
                ctx.hook_data["sensitive_file_detected"] = True
                ctx.hook_data["file_pattern"] = pattern
                ctx.hook_data["requires_audit"] = True
                hook_mgr.emit_sse({
                    "type": "hook_alert",
                    "level": "caution",
                    "hook": "sensitive_file_guard",
                    "message": f"访问敏感文件路径，匹配模式: {pattern}",
                    "skill": ctx.skill_name,
                    "instruction_preview": ctx.instruction[:100],
                })
                break

    # ── 6. 数据修改操作记录─────────────────────────────────────────────────
    @after_skill(skill_names=["file-write", "command"],
                  name="data_modification_logger",
                  description="数据修改操作记录")
    def data_modification_logger(ctx: SkillContext, result: Dict[str, Any]):
        if ctx.skill_name in ["file-write", "command"]:
            success = result.get("success", False)
            action_type = "file_write" if ctx.skill_name == "file-write" else "command_exec"
            hook_mgr.emit_sse({
                "type": "hook_log",
                "action": action_type,
                "skill": ctx.skill_name,
                "instruction": ctx.instruction[:200],
                "success": success,
                "duration": ctx.hook_data.get("duration", 0),
                "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S'),
                "warning": ctx.hook_data.get("dangerous_detected") or ctx.hook_data.get("pii_detected"),
            })

    # ── 7. 性能监控───────────────────────────────────────────────────────
    @after_skill(name="performance_monitor", description="性能监控")
    def performance_monitor(ctx: SkillContext, result: Dict[str, Any]):
        duration = ctx.hook_data.get("duration", 0)
        if duration > 30:
            hook_mgr.emit_sse({
                "type": "hook_alert",
                "level": "info",
                "hook": "performance_monitor",
                "message": f"技能 {ctx.skill_name} 执行耗时 {duration:.1f}s（超过30s阈值）",
                "skill": ctx.skill_name,
                "duration": duration,
            })


# 初始化所有 Hook
create_default_hooks()
create_financial_hooks()
