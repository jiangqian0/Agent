from enum import Enum
from dataclasses import dataclass
from typing import Optional, List
import re

class AgentMode(Enum):
    SINGLE = "single"           # 单 Agent 直接执行
    SUB_AGENT = "sub_agent"     # Sub-Agent 并行执行
    BACKGROUND = "background"   # 后台异步执行
    TEAM = "team"              # Team 协作模式

@dataclass
class ModeSelection:
    mode: AgentMode
    confidence: float          # 0.0 - 1.0
    reason: str
    suggested_sub_agents: Optional[List[str]] = None
    team_members: Optional[List[dict]] = None
    estimated_time_saved: Optional[str] = None

class ModeSelector:
    """Agent 模式选择器 - 分析任务特征并推荐合适的执行模式"""

    def __init__(self):
        self.max_concurrent_sub_agents = 4
        self.parallel_keywords = [
            "分析", "探索", "研究", "检查", "审查",
            "多个", "并行", "同时", "分别",
            "代码库", "项目", "模块", "目录"
        ]
        self.team_keywords = [
            "设计", "规划", "实现", "开发",
            "审查", "测试", "部署",
            "架构", "重构", "优化"
        ]
        self.background_keywords = [
            "监控", "持续", "后台", "定时",
            "周期", "等待", "监听"
        ]

    def analyze_task(self, user_input: str, context: dict = None) -> ModeSelection:
        """分析用户输入，判断最佳执行模式"""

        user_input_lower = user_input.lower()
        context = context or {}

        scores = {
            AgentMode.SINGLE: 0.0,
            AgentMode.SUB_AGENT: 0.0,
            AgentMode.BACKGROUND: 0.0,
            AgentMode.TEAM: 0.0
        }

        # 检查关键词并计分
        parallel_count = sum(1 for kw in self.parallel_keywords if kw in user_input)
        team_count = sum(1 for kw in self.team_keywords if kw in user_input)
        background_count = sum(1 for kw in self.background_keywords if kw in user_input)

        # Sub-Agent 评分（并行任务）
        if parallel_count >= 2:
            scores[AgentMode.SUB_AGENT] += 0.8
        elif parallel_count == 1:
            scores[AgentMode.SUB_AGENT] += 0.4

        if self._contains_multiple_targets(user_input):
            scores[AgentMode.SUB_AGENT] += 0.3

        # Team 评分（复杂多角色任务）
        if team_count >= 2:
            scores[AgentMode.TEAM] += 0.7
        elif team_count == 1:
            scores[AgentMode.TEAM] += 0.3

        if self._requires_multi_role(user_input):
            scores[AgentMode.TEAM] += 0.4

        # Background 评分（长时任务）
        if background_count >= 1:
            scores[AgentMode.BACKGROUND] += 0.8

        if context.get("long_running"):
            scores[AgentMode.BACKGROUND] += 0.5

        # 高复杂度任务倾向于 Team
        if context.get("complexity", "low") == "high":
            scores[AgentMode.TEAM] += 0.3
            scores[AgentMode.SUB_AGENT] += 0.2

        # 找到最高分
        best_mode = max(scores, key=scores.get)
        best_score = scores[best_mode]

        # 如果最高分低于阈值，选择 Single 模式
        if best_score < 0.3:
            return ModeSelection(
                mode=AgentMode.SINGLE,
                confidence=0.9,
                reason="任务简单，适合直接执行"
            )

        # 构建详细的选择理由
        reason = self._build_reason(best_mode, scores, user_input)

        # 生成子任务建议
        sub_agents = None
        team_members = None
        time_saved = None

        if best_mode == AgentMode.SUB_AGENT:
            sub_agents, time_saved = self._suggest_sub_agents(user_input)

        elif best_mode == AgentMode.TEAM:
            team_members = self._suggest_team_members(user_input)

        elif best_mode == AgentMode.BACKGROUND:
            reason = f"{reason}（任务将在后台持续运行）"

        return ModeSelection(
            mode=best_mode,
            confidence=best_score,
            reason=reason,
            suggested_sub_agents=sub_agents,
            team_members=team_members,
            estimated_time_saved=time_saved
        )

    def _contains_multiple_targets(self, user_input: str) -> bool:
        """检查是否涉及多个目标"""
        patterns = [
            r'\b\d+\s*个\b.*[模块文件目录组件]',
            r'[各自分别]\\s+\\w+',
            r'模块\\s+\\d+',
            r'\\(.*?,.*?\\)',
        ]
        return any(re.search(p, user_input) for p in patterns)

    def _requires_multi_role(self, user_input: str) -> bool:
        """检查是否需要多种角色配合"""
        roles = {
            "规划": ["规划", "设计", "架构"],
            "开发": ["实现", "开发", "编写", "写"],
            "审查": ["审查", "检查", "测试", "验证"],
            "研究": ["研究", "分析", "探索"]
        }

        found_roles = set()
        for role, keywords in roles.items():
            if any(kw in user_input for kw in keywords):
                found_roles.add(role)

        return len(found_roles) >= 2

    def _suggest_sub_agents(self, user_input: str) -> tuple[List[str], str]:
        """建议 Sub-Agent 任务分解"""
        suggestions = []

        # 根据输入内容分析可能的子任务
        if "分析" in user_input or "探索" in user_input:
            suggestions.append("explorer - 代码结构探索")
        if "代码" in user_input or "实现" in user_input:
            suggestions.append("developer - 代码开发")
        if "审查" in user_input or "检查" in user_input:
            suggestions.append("reviewer - 代码审查")
        if "文档" in user_input or "说明" in user_input:
            suggestions.append("documenter - 文档编写")

        if not suggestions:
            suggestions.append("general - 通用任务处理")

        # 估计时间节省
        time_saved = f"预计节省 {len(suggestions) * 30}% 时间（并行执行）"

        return suggestions[:self.max_concurrent_sub_agents], time_saved

    def _suggest_team_members(self, user_input: str) -> List[dict]:
        """建议 Team 成员配置"""
        members = []

        if any(kw in user_input for kw in ["设计", "规划", "架构"]):
            members.append({
                "name": "architect",
                "role": "架构师",
                "description": "负责系统设计和规划",
                "agent_type": "planner"
            })

        if any(kw in user_input for kw in ["实现", "开发", "编写"]):
            members.append({
                "name": "developer",
                "role": "开发者",
                "description": "负责具体代码实现",
                "agent_type": "developer"
            })

        if any(kw in user_input for kw in ["审查", "测试", "检查"]):
            members.append({
                "name": "reviewer",
                "role": "审查员",
                "description": "负责代码质量和测试",
                "agent_type": "reviewer"
            })

        if not members:
            members.append({
                "name": "coordinator",
                "role": "协调者",
                "description": "负责任务协调和分配",
                "agent_type": "general-purpose"
            })

        return members

    def _build_reason(self, mode: AgentMode, scores: dict, user_input: str) -> str:
        """构建选择理由"""

        reasons = {
            AgentMode.SINGLE: "任务简单明确，直接执行效率最高",
            AgentMode.SUB_AGENT: f"检测到可并行处理的内容，适合启动 {self.max_concurrent_sub_agents} 个子任务并行执行",
            AgentMode.BACKGROUND: "任务需要持续运行，适合后台异步执行",
            AgentMode.TEAM: "任务复杂，需要多角色协作（规划者+执行者+审查者）"
        }

        return reasons.get(mode, "根据任务特征选择最合适的执行模式")

    def format_confirmation_message(self, selection: ModeSelection) -> str:
        """格式化确认消息供前端显示"""

        icon_map = {
            AgentMode.SINGLE: "🎯",
            AgentMode.SUB_AGENT: "🔄",
            AgentMode.BACKGROUND: "⏳",
            AgentMode.TEAM: "👥"
        }

        mode_names = {
            AgentMode.SINGLE: "单 Agent 执行",
            AgentMode.SUB_AGENT: "Sub-Agent 并行",
            AgentMode.BACKGROUND: "后台异步执行",
            AgentMode.TEAM: "Team 协作"
        }

        msg = f"{icon_map[selection.mode]} **模式建议**: {mode_names[selection.mode]}\n\n"
        msg += f"**原因**: {selection.reason}\n\n"

        if selection.confidence < 0.5:
            msg += f"⚠️ 置信度: {selection.confidence:.0%}（较低，可能不适合此模式）\n\n"

        if selection.suggested_sub_agents:
            msg += "**建议的子任务**:\n"
            for i, agent in enumerate(selection.suggested_sub_agents, 1):
                msg += f"  {i}. {agent}\n"
            msg += "\n"

        if selection.team_members:
            msg += "**建议的团队成员**:\n"
            for member in selection.team_members:
                msg += f"  - {member['name']} ({member['role']}): {member['description']}\n"
            msg += "\n"

        if selection.estimated_time_saved:
            msg += f"⏱️ {selection.estimated_time_saved}\n\n"

        msg += "请确认是否按此模式执行？"

        return msg
