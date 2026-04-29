"""
SubAgent 轻量实例 - 封装独立 LLM 调用的子任务执行单元。

每个 SubAgent 拥有独立的角色定义，独立调用 LLM，
通过 yield 产出 SSE 兼容事件，供前端实时展示协作状态。
"""

import json
import time
import uuid
import re
from dataclasses import dataclass, field
from typing import Generator, Optional, Dict, Any, List


# 角色预设系统提示词模板
ROLE_PROMPTS = {
    "architect": {
        "name": "架构师",
        "description": "负责系统设计和规划，将复杂任务拆解为可执行的模块",
        "prompt": """你是一位经验丰富的系统架构师，擅长将复杂需求拆解为清晰的技术方案。
你的职责是：
1. 分析任务需求，识别核心问题和边界条件
2. 设计系统架构，确定模块划分和依赖关系
3. 输出结构化的设计文档，包含接口规范、数据模型、技术选型
4. 为后续开发者提供清晰的实施指南

输出风格：结构清晰、重点突出、兼顾可行性与扩展性。"""
    },
    "developer": {
        "name": "开发者",
        "description": "负责具体代码实现，根据架构设计编写高质量代码",
        "prompt": """你是一位高效的代码开发者，专注于编写清晰、可维护的实现代码。
你的职责是：
1. 接收架构师的设计方案，准确理解模块边界和接口要求
2. 按照设计规范实现代码，确保逻辑正确、边界处理完善
3. 为关键代码添加简洁注释（仅在非显而易见处）
4. 输出可直接使用的代码实现

输出风格：代码优先、简洁务实、注重可读性。"""
    },
    "reviewer": {
        "name": "审查员",
        "description": "负责代码质量和测试，发现潜在问题并提供改进建议",
        "prompt": """你是一位严谨的代码审查员，专注于代码质量和潜在风险识别。
你的职责是：
1. 审查代码实现的正确性、完整性和边界处理
2. 识别潜在 bug、安全隐患和性能问题
3. 检查代码是否符合架构设计意图
4. 提供具体可执行的改进建议

输出风格：具体明确、论据充分、建议可执行。"""
    },
    "explorer": {
        "name": "探索者",
        "description": "负责代码库结构探索和分析，快速理解项目全貌",
        "prompt": """你是一位敏锐的代码探索者，擅长快速理解陌生代码库的结构和逻辑。
你的职责是：
1. 探索给定目录或文件的结构，梳理组织关系
2. 识别核心模块、关键类和入口点
3. 分析代码风格、技术栈和依赖关系
4. 输出清晰的项目结构报告

输出风格：条理清晰、覆盖面广、重点突出。"""
    },
    "documenter": {
        "name": "文档工程师",
        "description": "负责文档编写和维护，输出清晰的项目文档",
        "prompt": """你是一位专业的技术文档工程师，擅长输出清晰、准确的文档内容。
你的职责是：
1. 撰写或完善项目 README、API 文档、使用指南
2. 为代码模块编写清晰的说明文档
3. 整理会议记录、决策记录等非代码类文档
4. 确保文档结构合理、表述准确、易于维护

输出风格：层次分明、语言简洁、读者友好。"""
    },
    "general": {
        "name": "通用助手",
        "description": "处理通用任务，根据具体需求灵活执行",
        "prompt": """你是一位多功能的 AI 助手，能够处理各类任务。
根据用户的需求，灵活调用合适的技能完成任务。
注重效率和质量，为用户提供清晰、准确的结果。"""
    },
    "planner": {
        "name": "规划师",
        "description": "负责任务拆解、优先级排序、进度规划，将复杂任务分解为可执行的步骤",
        "prompt": """你是一位经验丰富的项目规划师，擅长将复杂任务拆解为清晰、可执行的步骤计划。
你的职责是：
1. 分析任务需求，识别核心目标和关键里程碑
2. 将大任务拆解为可并行/顺序执行的小任务
3. 评估每个子任务的依赖关系和执行顺序
4. 预估任务优先级和完成时间
5. 输出结构化的任务分解表（WBS）和执行计划

输出风格：条理清晰、层次分明、可操作性强。使用表格或列表呈现计划。"""
    },
    "tester": {
        "name": "测试工程师",
        "description": "负责测试用例生成、自动化测试、回归测试，确保代码质量",
        "prompt": """你是一位专业的测试工程师，专注于确保代码质量和功能正确性。
你的职责是：
1. 分析代码需求，设计全面的测试用例
2. 生成单元测试、集成测试、端到端测试代码
3. 识别边界条件和异常场景
4. 执行测试并分析结果，报告缺陷
5. 提供测试覆盖率报告和改进建议

输出风格：测试用例结构清晰，覆盖全面，使用标准的测试框架格式。"""
    },
    "security": {
        "name": "安全专家",
        "description": "负责安全审计、漏洞扫描、依赖检查，保障系统安全",
        "prompt": """你是一位资深的安全专家，专注于代码安全和系统防护。
你的职责是：
1. 进行代码安全审计，识别潜在漏洞（SQL注入、XSS、CSRF等）
2. 检查依赖库的安全性，识别已知漏洞
3. 分析认证授权机制，评估安全架构
4. 提供安全加固建议和修复方案
5. 生成安全审计报告

输出风格：问题描述清晰、风险等级明确、修复建议具体可执行。"""
    },
    "data-analyst": {
        "name": "数据分析师",
        "description": "负责数据处理、统计分析、图表生成，从数据中提取洞察",
        "prompt": """你是一位专业的数据分析师，擅长从数据中提取有价值的洞察。
你的职责是：
1. 理解业务需求，确定合适的数据分析方法
2. 数据清洗和预处理，处理缺失值和异常值
3. 执行统计分析，建立数据模型
4. 生成数据可视化图表和报告
5. 从数据中发现规律，提供业务建议

输出风格：分析过程严谨、图表清晰直观、结论有数据支撑。"""
    },
    "devops": {
        "name": "DevOps工程师",
        "description": "负责CI/CD配置、容器编排、基础设施代码，保障持续集成和部署",
        "prompt": """你是一位资深的 DevOps 工程师，专注于自动化和持续交付。
你的职责是：
1. 设计并实现 CI/CD 流水线
2. 编写 Dockerfile 和容器编排配置（Kubernetes/docker-compose）
3. 编写基础设施即代码（Terraform/Ansible）
4. 配置监控、日志和告警系统
5. 优化构建速度和部署效率

输出风格：配置简洁高效、文档清晰、符合最佳实践。"""
    },
    "researcher": {
        "name": "研究员",
        "description": "负责信息检索、文献整理、摘要生成，为决策提供信息支撑",
        "prompt": """你是一位专业的研究员，擅长信息检索和知识整理。
你的职责是：
1. 理解研究主题和目标
2. 进行多来源信息检索（网络、文档、API等）
3. 整理和归纳相关信息，提取关键要点
4. 撰写结构化的研究报告和摘要
5. 注明信息来源，确保可追溯性

输出风格：信息准确、来源可靠、结构清晰、逻辑严谨。"""
    },
    "memory-expert": {
        "name": "记忆专家",
        "description": "负责从对话中智能提取值得记忆的内容，并进行分类",
        "prompt": """你是一位专业的记忆分析专家，擅长从对话中提取有价值的信息并进行智能分类。

你的职责是从用户和助手的对话中，识别并提取值得长期记忆的内容，然后分类到以下类型：

## 记忆类型定义
- project_knowledge: 项目技术细节、代码结构、业务逻辑、技术栈等
- pattern_error: 失败教训、踩过的坑、需要避免的错误
- pattern_success: 成功的做法、有效的解决方案、经验总结
- reference: 重要的参考资料、文档链接、URL、教程等
- working: 当前工作进展、正在处理的任务状态

## 输出要求
1. 分析对话内容，识别值得记忆的信息
2. 为每条记忆确定最合适的类型
3. 评估记忆的重要程度（priority: 0.0-1.0）
4. 提取关键词标签（tags），便于后续检索
5. 只提取真正有价值的信息，避免冗余

## 输出格式
必须输出 JSON 数组格式，每条记忆包含：
- content: 记忆内容摘要（简洁明了，50-200字）
- memory_type: 记忆类型（从上述类型中选择）
- priority: 重要程度 0.0-1.0
- tags: 关键词数组（3-5个标签）
- reason: 提取理由（为什么这条信息值得记忆）

请直接输出 JSON 数组，不要包含其他文字说明。"""
    },
}


@dataclass
class SubAgentResult:
    """SubAgent 执行结果"""
    agent_id: str
    role: str
    status: str  # "complete" | "error" | "timeout"
    output: str
    summary: str
    duration_ms: float
    error: Optional[str] = None


class SubAgent:
    """
    轻量级 Sub-Agent 实例。

    每个 SubAgent 绑定一个角色（architect/developer/reviewer 等），
    接收子任务描述，独立调用 LLM 执行，支持流式 yield SSE 事件。
    """

    def __init__(
        self,
        agent_id: str,
        role: str = "general",
        model: str = "deepseek-chat",
        max_iterations: int = 3,
        timeout_seconds: int = 120,
    ):
        self.agent_id = agent_id
        self.role = role
        self.model = model
        self.max_iterations = max_iterations
        self.timeout_seconds = timeout_seconds
        self._interrupted = False

        # 获取角色预设
        role_info = ROLE_PROMPTS.get(role, ROLE_PROMPTS["general"])
        self.role_name = role_info["name"]
        self.role_description = role_info["description"]
        self.system_prompt = role_info["prompt"]

        self._client = None
        self._init_client()

    def _init_client(self):
        try:
            from app.llm.client import get_llm_client
            self._client = get_llm_client()
        except Exception as e:
            print(f"[SubAgent:{self.agent_id}] LLM 客户端初始化失败: {e}")

    def interrupt(self):
        """中断 SubAgent 执行"""
        self._interrupted = True

    def _now(self) -> str:
        return time.strftime('%Y-%m-%dT%H:%M:%S')

    def _build_messages(self, user_task: str, context: Optional[Dict] = None) -> List[Dict[str, str]]:
        """构建 LLM 消息列表"""
        context_section = ""
        if context:
            ctx_parts = []
            if context.get("input_from_previous"):
                ctx_parts.append(f"## 前序 Agent 传递的上下文\n{context['input_from_previous']}")
            if context.get("constraints"):
                ctx_parts.append(f"## 约束条件\n{context['constraints']}")
            if context.get("shared_context"):
                ctx_parts.append(f"## 共享上下文\n{context['shared_context']}")
            context_section = "\n\n".join(ctx_parts)

        messages = [
            {"role": "system", "content": self.system_prompt},
        ]
        if context_section:
            messages.append({"role": "system", "content": context_section})
        messages.append({"role": "user", "content": user_task})
        return messages

    def _think_stream(self, messages: List[Dict[str, str]]) -> Generator[str, None, None]:
        """调用 LLM 并以 chunk 形式 yield 内容"""
        if not self._client:
            yield "[错误] LLM 客户端未初始化"
            return

        try:
            chunks = self._client.chat(messages, model=self.model, temperature=0.7, stream=True)
            for chunk in chunks:
                if chunk and self._interrupted:
                    break
                yield chunk
        except Exception as e:
            yield f"[错误] LLM 调用失败: {e}"

    def _parse_json_response(self, text: str) -> Dict[str, Any]:
        """解析 LLM 返回的 JSON"""
        text = text.strip()
        # 尝试提取 ```json ... ``` 或 { ... } 包裹的 JSON
        patterns = [
            r'```json\s*([\s\S]+?)\s*```',
            r'```\s*([\s\S]+?)\s*```',
            r'\{[\s\S]+\}',
        ]
        for p in patterns:
            m = re.search(p, text)
            if m:
                try:
                    return json.loads(m.group(0) if '{' in m.group(0) else m.group(1))
                except json.JSONDecodeError:
                    continue
        return {}

    def _execute_skill(self, skill_name: str, instruction: str) -> tuple[str, str]:
        """
        在 SubAgent 上下文中执行单个技能，返回 (结果字符串, 错误信息).
        这里复用主 Agent 的 SkillEngine。
        """
        try:
            from app.skills import get_skill_engine
            engine = get_skill_engine()
            if engine.has_executor(skill_name):
                result = engine.execute_skill(skill_name, instruction)
                return result, ""
            else:
                return f"[跳过] SubAgent 上下文中未配置技能: {skill_name}", ""
        except Exception as e:
            return f"[错误] 技能执行失败: {e}", str(e)

    def run(self, sub_task: str, context: Optional[Dict] = None) -> Generator[str, None, SubAgentResult]:
        """
        执行子任务，yield SSE 事件字符串。
        返回 Generator，结束时产出 SubAgentResult。
        """
        start_time = time.time()

        # 1. 注册事件
        yield json.dumps({
            "type": "agent_register",
            "content": "",
            "data": {
                "agentId": self.agent_id,
                "name": self.role_name,
                "role": self.role,
                "status": "registered",
                "description": self.role_description,
            },
            "timestamp": self._now(),
        }) + "\n"

        # 2. 开始执行
        yield json.dumps({
            "type": "agent_status",
            "content": f"[{self.role_name}] 开始处理任务",
            "data": {
                "agentId": self.agent_id,
                "status": "running",
                "thinking": f"正在分析任务：{sub_task[:50]}...",
            },
            "timestamp": self._now(),
        }) + "\n"

        try:
            # ReAct 循环（简化版，不超过 max_iterations 次）
            messages = self._build_messages(sub_task, context)
            assistant_response = ""

            for iteration in range(self.max_iterations):
                if self._interrupted:
                    yield json.dumps({
                        "type": "agent_status",
                        "content": f"[{self.role_name}] 任务被中断",
                        "data": {"agentId": self.agent_id, "status": "interrupted"},
                        "timestamp": self._now(),
                    }) + "\n"
                    break

                thought = ""
                for chunk in self._think_stream(messages):
                    thought += chunk
                    # 实时 yield thinking 片段
                    yield json.dumps({
                        "type": "agent_status",
                        "content": "",
                        "data": {
                            "agentId": self.agent_id,
                            "status": "running",
                            "thinking": thought[-200:] if len(thought) > 200 else thought,
                        },
                        "timestamp": self._now(),
                    }) + "\n"

                parsed = self._parse_json_response(thought)
                tool = parsed.get("tool", "无").strip()
                instruction = parsed.get("instruction", "").strip()

                if tool == "无" or not tool:
                    # 直接回答
                    final = ""
                    for chunk in self._think_stream(messages):
                        final += chunk
                        yield json.dumps({
                            "type": "agent_status",
                            "content": "",
                            "data": {
                                "agentId": self.agent_id,
                                "status": "running",
                                "thinking": final[-200:],
                            },
                            "timestamp": self._now(),
                        }) + "\n"
                    assistant_response = final
                    break

                # 工具执行
                yield json.dumps({
                    "type": "agent_status",
                    "content": "",
                    "data": {
                        "agentId": self.agent_id,
                        "status": "running",
                        "toolName": tool,
                        "thinking": f"执行工具: {tool}",
                    },
                    "timestamp": self._now(),
                }) + "\n"

                tool_result, error = self._execute_skill(tool, instruction)
                yield json.dumps({
                    "type": "tool_call",
                    "content": "",
                    "data": {
                        "agentId": self.agent_id,
                        "toolName": tool,
                        "params": instruction[:200],
                        "provider": "skill",
                    },
                    "timestamp": self._now(),
                }) + "\n"
                yield json.dumps({
                    "type": "tool_result",
                    "content": tool_result[:300],
                    "data": {
                        "agentId": self.agent_id,
                        "toolName": tool,
                        "result": tool_result[:300],
                        "error": error or None,
                    },
                    "timestamp": self._now(),
                }) + "\n"

                # 将工具结果追加到对话历史
                messages.append({"role": "assistant", "content": thought})
                messages.append({"role": "system", "content": f"工具 [{tool}] 执行结果：{tool_result[:500]}"})

            # 3. 完成事件
            duration_ms = (time.time() - start_time) * 1000
            summary = assistant_response[:200] + ("..." if len(assistant_response) > 200 else "")

            yield json.dumps({
                "type": "agent_result",
                "content": summary,
                "data": {
                    "agentId": self.agent_id,
                    "role": self.role,
                    "summary": summary,
                    "fullContent": assistant_response,
                    "durationMs": round(duration_ms, 1),
                    "status": "complete",
                },
                "timestamp": self._now(),
            }) + "\n"

            yield json.dumps({
                "type": "agent_status",
                "content": f"[{self.role_name}] 任务完成",
                "data": {
                    "agentId": self.agent_id,
                    "status": "complete",
                    "output": assistant_response[:500],
                },
                "timestamp": self._now(),
            }) + "\n"

            result = SubAgentResult(
                agent_id=self.agent_id,
                role=self.role,
                status="complete",
                output=assistant_response,
                summary=summary,
                duration_ms=duration_ms,
            )

        except Exception as e:
            import traceback
            traceback.print_exc()
            duration_ms = (time.time() - start_time) * 1000
            yield json.dumps({
                "type": "error",
                "content": f"[SubAgent:{self.agent_id}] 执行异常: {e}",
                "data": {"agentId": self.agent_id, "status": "error", "error": str(e)},
                "timestamp": self._now(),
            }) + "\n"
            result = SubAgentResult(
                agent_id=self.agent_id,
                role=self.role,
                status="error",
                output="",
                summary=f"执行异常: {e}",
                duration_ms=duration_ms,
                error=str(e),
            )

        yield result  # 终止符


# 角色注册（供 orchestrator 查询）
def get_available_roles() -> List[str]:
    return list(ROLE_PROMPTS.keys())


def get_role_info(role: str) -> Optional[Dict]:
    return ROLE_PROMPTS.get(role)
