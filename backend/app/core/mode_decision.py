from dataclasses import dataclass
from typing import Optional, Callable
import json

@dataclass
class ModeDecision:
    needs_confirmation: bool
    mode: str
    reason: str
    details: dict
    confirmed: bool = False

class ModeDecisionHandler:
    """处理模式选择确认的中间层"""

    def __init__(self, mode_selector):
        self.mode_selector = mode_selector
        self.pending_decisions: dict[str, ModeDecision] = {}

    def evaluate(self, user_input: str, context: dict = None) -> ModeDecision:
        """评估任务并返回决策"""
        selection = self.mode_selector.analyze_task(user_input, context)

        needs_confirmation = selection.mode.value != "single" and selection.confidence >= 0.3

        decision = ModeDecision(
            needs_confirmation=needs_confirmation,
            mode=selection.mode.value,
            reason=selection.reason,
            details={
                "confidence": selection.confidence,
                "suggested_sub_agents": selection.suggested_sub_agents,
                "team_members": selection.team_members,
                "estimated_time_saved": selection.estimated_time_saved,
                "confirmation_message": self.mode_selector.format_confirmation_message(selection)
            }
        )

        decision_id = f"mode_{int(time.time() * 1000)}"
        self.pending_decisions[decision_id] = decision

        return decision

    def confirm(self, decision_id: str, approved: bool) -> dict:
        """确认或拒绝决策"""
        if decision_id not in self.pending_decisions:
            return {"success": False, "error": "决策不存在或已过期"}

        decision = self.pending_decisions[decision_id]
        decision.confirmed = approved

        if approved:
            return {
                "success": True,
                "approved": True,
                "mode": decision.mode,
                "details": decision.details
            }
        else:
            return {
                "success": True,
                "approved": False,
                "fallback_mode": "single"
            }

    def clear_expired(self, max_age_seconds: int = 300):
        """清理过期的未确认决策"""
        import time
        current_time = time.time()
        expired = [
            did for did, d in self.pending_decisions.items()
            if not d.confirmed and hasattr(d, '_created_at') and current_time - d._created_at > max_age_seconds
        ]
        for did in expired:
            del self.pending_decisions[did]
