import os
import json
from typing import Dict, Any, Optional, List
from enum import Enum
from dataclasses import dataclass


class DangerLevel(Enum):
    SAFE = "safe"
    WARNING = "warning"
    DANGER = "danger"


@dataclass
class SkillResult:
    success: bool
    content: str
    danger_level: DangerLevel
    error: Optional[str] = None


class BaseSkill:
    def __init__(self, name: str, description: str = "", danger_level: DangerLevel = DangerLevel.SAFE):
        self.name = name
        self.description = description
        self.danger_level = danger_level

    def execute(self, instruction: str, context: Dict[str, Any] = None) -> SkillResult:
        raise NotImplementedError

    def get_info(self) -> Dict[str, str]:
        return {
            "name": self.name,
            "description": self.description,
            "danger_level": self.danger_level.value
        }


class SkillRegistry:
    _instance = None

    def __init__(self):
        self._skills: Dict[str, BaseSkill] = {}
        self._load_skills_from_files()

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _load_skills_from_files(self):
        skills_dir = os.path.dirname(__file__)
        for item in os.listdir(skills_dir):
            skill_dir = os.path.join(skills_dir, item)
            if os.path.isdir(skill_dir) and item not in ['__pycache__', '.git']:
                skill_file = os.path.join(skill_dir, 'SKILL.md')
                if os.path.exists(skill_file):
                    self._skills[item] = self._create_file_skill(item, skill_file)

    def _create_file_skill(self, name: str, path: str) -> BaseSkill:
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        description = content.split('\n')[0] if content else name
        return FileSkill(name, description)

    def register(self, skill: BaseSkill) -> None:
        self._skills[skill.name] = skill

    def get(self, name: str) -> Optional[BaseSkill]:
        return self._skills.get(name)

    def list_skills(self) -> List[Dict[str, str]]:
        return [skill.get_info() for skill in self._skills.values()]

    def execute(self, skill_name: str, instruction: str, context: Dict[str, Any] = None) -> SkillResult:
        skill = self.get(skill_name)
        if not skill:
            return SkillResult(False, f"未知技能：{skill_name}", DangerLevel.SAFE, f"技能 {skill_name} 不存在")
        try:
            return skill.execute(instruction, context or {})
        except Exception as e:
            return SkillResult(False, "", DangerLevel.SAFE, str(e))


class FileSkill(BaseSkill):
    def __init__(self, name: str, description: str = ""):
        super().__init__(name, description, DangerLevel.WARNING)

    def execute(self, instruction: str, context: Dict[str, Any] = None) -> SkillResult:
        if not instruction:
            return SkillResult(False, "", self.danger_level, "指令为空")

        file_path = instruction.strip()
        if context and context.get('content'):
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(context['content'])
                return SkillResult(True, f"文件已写入: {file_path}", self.danger_level)
            except Exception as e:
                return SkillResult(False, "", self.danger_level, str(e))

        return SkillResult(False, "", self.danger_level, "缺少文件内容")


def get_skill_registry() -> SkillRegistry:
    return SkillRegistry.get_instance()


from .engine import SkillEngine, SkillMetadata, Skill, get_skill_engine

__all__ = [
    "SkillRegistry", "BaseSkill", "SkillResult", "FileSkill", "DangerLevel",
    "get_skill_registry", "SkillEngine", "SkillMetadata", "Skill", "get_skill_engine"
]
