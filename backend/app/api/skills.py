from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any


router = APIRouter(prefix="/skills", tags=["skills"])


_TOOL_DANGER_LEVELS: dict[str, int] = {
    "safe": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}

_ROLE_MAX_DANGER: dict[str, int] = {
    "super_admin": 4,
    "admin": 3,
    "advanced": 2,
    "standard": 1,
    "viewer": 0,
}

_ROLE_ALLOW_LIST: dict[str, list[str]] = {
    "super_admin": [],
    "admin": [],
    "advanced": [],
    "standard": [],
    "viewer": [],
}


class SkillInfo(BaseModel):
    name: str
    description: str
    version: str
    mcp_servers: List[str]
    danger_level: str


class SkillDetail(SkillInfo):
    documentation: str
    trigger_keywords: List[str]
    trigger_patterns: List[str]
    examples: List[str]


class SkillListResponse(BaseModel):
    success: bool
    skills: List[Dict[str, Any]]
    total: int


@router.get("/list", response_model=SkillListResponse)
async def list_skills():
    from app.skills import get_skill_engine

    try:
        engine = get_skill_engine()
        skills = engine.list_skills()
        return {
            "success": True,
            "skills": skills,
            "total": len(skills)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# NOTE: /whitelist MUST come before /{skill_name} so FastAPI matches it first.
@router.get("/whitelist")
async def get_tool_whitelist(role: str = "standard"):
    """
    Return skills + MCP tools available for the given role.
    role: super_admin | admin | advanced | standard | viewer
    """
    from app.skills import get_skill_engine
    from app.mcp import get_mcp_manager

    role_lower = role.lower()
    max_danger = _ROLE_MAX_DANGER.get(role_lower, 1)
    allowed_skills = _ROLE_ALLOW_LIST.get(role_lower, [])

    skill_engine = get_skill_engine()
    all_skills = skill_engine.list_skills()

    # Filter skills by danger level; if allow-list non-empty, further restrict
    skills_result = []
    for s in all_skills:
        danger = _TOOL_DANGER_LEVELS.get(str(s.get("danger_level", "low")).lower(), 1)
        if danger > max_danger:
            continue
        if allowed_skills and s["name"] not in allowed_skills:
            continue
        skills_result.append({**s, "source": "skill"})

    # MCP tools visible to roles with max_danger >= 2 (advanced+)
    mcp_result = []
    try:
        mcp_manager = get_mcp_manager()
        mcp_tools = mcp_manager.list_tools() if mcp_manager else []
        for t in mcp_tools:
            if max_danger >= 2:
                mcp_result.append({
                    "name": t.get("name", ""),
                    "description": t.get("description", ""),
                    "source": "mcp",
                })
    except Exception:
        pass

    return {
        "role": role_lower,
        "skills": skills_result,
        "mcp_tools": mcp_result,
        "total": len(skills_result) + len(mcp_result),
    }


@router.get("/{skill_name}", response_model=Dict[str, Any])
async def get_skill(skill_name: str):
    from app.skills import get_skill_engine

    engine = get_skill_engine()
    skill = engine.get_skill(skill_name)

    if not skill:
        raise HTTPException(status_code=404, detail=f"Skill '{skill_name}' not found")

    return {
        "success": True,
        "skill": {
            "name": skill.metadata.name,
            "description": skill.metadata.description,
            "version": skill.metadata.version,
            "documentation": skill.documentation,
            "trigger_keywords": skill.metadata.trigger_keywords,
            "trigger_patterns": skill.metadata.trigger_patterns,
            "mcp_servers": skill.metadata.mcp_servers,
            "required_tools": skill.metadata.required_tools,
            "danger_level": skill.metadata.danger_level,
            "examples": skill.metadata.examples
        }
    }


@router.get("/{skill_name}/check-mcp")
async def check_skill_mcp(skill_name: str):
    from app.skills import get_skill_engine
    from app.mcp import get_mcp_manager

    engine = get_skill_engine()
    mcp_manager = get_mcp_manager()

    available_mcp = list(mcp_manager.servers.keys()) if mcp_manager else []
    skill, missing_mcp = engine.get_skill_with_mcp_check(skill_name, available_mcp)

    if not skill:
        raise HTTPException(status_code=404, detail=f"Skill '{skill_name}' not found")

    return {
        "success": True,
        "skill_name": skill_name,
        "available_mcp": available_mcp,
        "required_mcp": skill.metadata.mcp_servers,
        "missing_mcp": missing_mcp,
        "ready": len(missing_mcp) == 0
    }


@router.get("/{skill_name}/executor")
async def get_skill_executor(skill_name: str):
    from app.skills import get_skill_engine

    engine = get_skill_engine()
    executor_info = engine.get_executor_info(skill_name)

    if not executor_info:
        raise HTTPException(status_code=404, detail=f"Skill '{skill_name}' not found")

    return {
        "success": True,
        "executor": executor_info
    }


class SkillExecuteRequest(BaseModel):
    instruction: str
    context: Optional[Dict[str, Any]] = None


@router.post("/{skill_name}/execute")
async def execute_skill(skill_name: str, request: SkillExecuteRequest):
    from app.skills import get_skill_engine

    engine = get_skill_engine()
    result = engine.execute_skill(skill_name, request.instruction, request.context)

    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Execution failed"))

    return {
        "success": True,
        "result": result
    }
