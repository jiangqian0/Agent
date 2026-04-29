"""
Agent Config API - 低代码 Agent Builder CRUD
"""
import uuid
import os
import json
from typing import Optional
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Body
from pydantic import BaseModel
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.api.deps import get_current_user
from app.models.agent import AgentConfig, AgentVisibility, AgentLayer
from app.models.user import User

router = APIRouter(prefix="/agent-configs", tags=["agent-configs"])


# ── Schemas ──────────────────────────────────────────────────────────────────

class AgentConfigCreate(BaseModel):
    name: str
    slug: str
    description: Optional[str] = None
    soul: Optional[str] = None
    user_context: Optional[str] = None
    user_experience: Optional[str] = None
    bound_skills: Optional[list[str]] = None
    bound_mcp_tools: Optional[list[str]] = None
    enable_global_fallback: bool = True
    config_path: Optional[str] = None
    memory_path: Optional[str] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    max_iterations: Optional[int] = None
    layer: AgentLayer = AgentLayer.CUSTOM
    visibility: AgentVisibility = AgentVisibility.PRIVATE


class AgentConfigUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    soul: Optional[str] = None
    user_context: Optional[str] = None
    user_experience: Optional[str] = None
    bound_skills: Optional[list[str]] = None
    bound_mcp_tools: Optional[list[str]] = None
    enable_global_fallback: Optional[bool] = None
    config_path: Optional[str] = None
    memory_path: Optional[str] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    max_iterations: Optional[int] = None
    layer: Optional[AgentLayer] = None


class AgentConfigResponse(BaseModel):
    id: str
    name: str
    slug: str
    description: Optional[str]
    soul: Optional[str]
    user_context: Optional[str]
    user_experience: Optional[str]
    bound_skills: Optional[list[str]]
    bound_mcp_tools: Optional[list[str]]
    enable_global_fallback: bool
    config_path: Optional[str]
    memory_path: Optional[str]
    model: Optional[str]
    temperature: Optional[float]
    max_iterations: Optional[int]
    layer: str
    visibility: str
    created_by: Optional[str]
    created_at: str
    updated_at: str


# ── File helpers ──────────────────────────────────────────────────────────────

def _get_agents_dir() -> str:
    """获取 Agent 配置目录（相对于 backend/app 目录）"""
    return os.path.join(os.path.dirname(__file__), "..", "core", "agents")


def _load_agents_from_filesystem() -> list[AgentConfigResponse]:
    """从 core/agents/ 目录加载所有 Agent 配置（不依赖数据库）"""
    agents_dir = _get_agents_dir()
    if not os.path.isdir(agents_dir):
        return []

    results = []
    for slug in os.listdir(agents_dir):
        agent_dir = os.path.join(agents_dir, slug)
        if not os.path.isdir(agent_dir):
            continue

        meta_path = os.path.join(agent_dir, "agent.json")
        if os.path.exists(meta_path):
            try:
                with open(meta_path, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                results.append(AgentConfigResponse(
                    id=meta.get("id", ""),
                    name=meta.get("name", slug),
                    slug=slug,
                    description=meta.get("description"),
                    soul=None,
                    user_context=None,
                    user_experience=None,
                    bound_skills=meta.get("bound_skills", []),
                    bound_mcp_tools=meta.get("bound_mcp_tools", []),
                    enable_global_fallback=meta.get("enable_global_fallback", True),
                    config_path=agent_dir,
                    memory_path=None,
                    model=None,
                    temperature=None,
                    max_iterations=None,
                    layer="custom",
                    visibility="shared",
                    created_by=None,
                    created_at="",
                    updated_at="",
                ))
            except Exception:
                pass
        else:
            # 无 agent.json 时，仅根据目录名创建基本信息
            results.append(AgentConfigResponse(
                id=slug,
                name=slug.replace("-", " ").replace("_", " ").title(),
                slug=slug,
                description=None,
                soul=None,
                user_context=None,
                user_experience=None,
                bound_skills=[],
                bound_mcp_tools=[],
                enable_global_fallback=True,
                config_path=agent_dir,
                memory_path=None,
                model=None,
                temperature=None,
                max_iterations=None,
                layer="custom",
                visibility="shared",
                created_by=None,
                created_at="",
                updated_at="",
            ))
    return results


def _save_agent_files(agent_dir: str, config: AgentConfigCreate, config_id: str):
    """Save soul.md, user-context.md, user-experience.md to agent directory."""
    os.makedirs(agent_dir, exist_ok=True)

    if config.soul:
        with open(os.path.join(agent_dir, "soul.md"), "w", encoding="utf-8") as f:
            f.write(config.soul)

    if config.user_context:
        with open(os.path.join(agent_dir, "user-context.md"), "w", encoding="utf-8") as f:
            f.write(config.user_context)

    if config.user_experience:
        with open(os.path.join(agent_dir, "user-experience.md"), "w", encoding="utf-8") as f:
            f.write(config.user_experience)

    # Save agent.json metadata
    meta = {
        "id": config_id,
        "name": config.name,
        "slug": config.slug,
        "bound_skills": config.bound_skills or [],
        "bound_mcp_tools": config.bound_mcp_tools or [],
        "enable_global_fallback": config.enable_global_fallback,
    }
    with open(os.path.join(agent_dir, "agent.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("", response_model=list[AgentConfigResponse])
async def list_agent_configs(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List all agent configs visible to the current user.
    - DB available: query from database
    - DB unavailable: fallback to filesystem (core/agents/)
    """
    # 文件系统兜底（数据库未配置时）
    from app.db.session import is_db_available
    if not is_db_available():
        print("[AgentConfig] 数据库未配置，从文件系统加载 Agent 列表")
        return _load_agents_from_filesystem()

    try:
        async with db:
            stmt = select(AgentConfig)
            result = await db.execute(stmt)
            all_agents = result.scalars().all()

            visible = []
            for agent in all_agents:
                if agent.visibility == AgentVisibility.SYSTEM:
                    visible.append(agent)
                elif agent.visibility == AgentVisibility.SHARED:
                    visible.append(agent)
                elif agent.created_by and str(agent.created_by) == current_user["id"]:
                    visible.append(agent)

            return [_agent_to_response(a) for a in visible]
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"数据库查询失败: {str(e)}")


@router.post("", response_model=AgentConfigResponse)
async def create_agent_config(
    config: AgentConfigCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new agent config (low-code builder)."""
    # Check slug uniqueness
    stmt = select(AgentConfig).where(AgentConfig.slug == config.slug)
    result = await db.execute(stmt)
    if result.scalar_one_or_none():
        raise HTTPException(status_code=409, detail=f"Slug '{config.slug}' already exists")

    user_id = uuid.UUID(current_user["id"]) if current_user.get("id") else None

    agent = AgentConfig(
        name=config.name,
        slug=config.slug,
        description=config.description,
        soul=config.soul,
        user_context=config.user_context,
        user_experience=config.user_experience,
        bound_skills=config.bound_skills,
        bound_mcp_tools=config.bound_mcp_tools,
        enable_global_fallback=config.enable_global_fallback,
        config_path=config.config_path,
        memory_path=config.memory_path,
        model=config.model,
        temperature=config.temperature,
        max_iterations=config.max_iterations,
        layer=config.layer,
        visibility=config.visibility,
        created_by=user_id,
    )
    db.add(agent)
    await db.flush()
    await db.commit()
    await db.refresh(agent)

    # Save files to disk if config_path is specified
    if config.config_path:
        _save_agent_files(config.config_path, config, str(agent.id))

    return _agent_to_response(agent)


@router.get("/{slug}", response_model=AgentConfigResponse)
async def get_agent_config(
    slug: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get agent config by slug."""
    stmt = select(AgentConfig).where(AgentConfig.slug == slug)
    result = await db.execute(stmt)
    agent = result.scalar_one_or_none()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    # Load soul from file if path exists and soul field is empty
    if not agent.soul and agent.config_path:
        soul_path = os.path.join(agent.config_path, "soul.md")
        if os.path.exists(soul_path):
            with open(soul_path, "r", encoding="utf-8") as f:
                agent.soul = f.read()

    return _agent_to_response(agent)


@router.put("/{slug}", response_model=AgentConfigResponse)
async def update_agent_config(
    slug: str,
    config: AgentConfigUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update an agent config. System agents can only update non-critical fields."""
    stmt = select(AgentConfig).where(AgentConfig.slug == slug)
    result = await db.execute(stmt)
    agent = result.scalar_one_or_none()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    if agent.visibility == AgentVisibility.SYSTEM:
        if any([config.visibility is not None, config.layer is not None]):
            raise HTTPException(status_code=403, detail="Cannot modify system agent metadata")

    for field, value in config.model_dump(exclude_unset=True).items():
        setattr(agent, field, value)

    await db.commit()
    await db.refresh(agent)
    return _agent_to_response(agent)


@router.delete("/{slug}")
async def delete_agent_config(
    slug: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete an agent config. System agents cannot be deleted."""
    stmt = select(AgentConfig).where(AgentConfig.slug == slug)
    result = await db.execute(stmt)
    agent = result.scalar_one_or_none()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    if agent.visibility == AgentVisibility.SYSTEM:
        raise HTTPException(status_code=403, detail="Cannot delete system agent")

    user_id = uuid.UUID(current_user["id"]) if current_user.get("id") else None
    if agent.created_by and agent.created_by != user_id:
        raise HTTPException(status_code=403, detail="Cannot delete another user's agent")

    await db.execute(delete(AgentConfig).where(AgentConfig.id == agent.id))
    await db.commit()
    return {"message": f"Agent '{slug}' deleted"}


@router.get("/{slug}/skills")
async def get_agent_skills(
    slug: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the skills bound to a specific agent (Layer 1 retrieval preview)."""
    stmt = select(AgentConfig).where(AgentConfig.slug == slug)
    result = await db.execute(stmt)
    agent = result.scalar_one_or_none()

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    from app.skills.engine import get_skill_engine
    engine = get_skill_engine()

    bound_ids = agent.bound_skills or []
    skills = []
    for skill_name in bound_ids:
        skill = engine.get_skill(skill_name)
        if skill:
            skills.append({
                "name": skill_name,
                "description": skill.metadata.description,
                "version": skill.metadata.version,
                "danger_level": skill.metadata.danger_level,
            })

    return {
        "agent_slug": slug,
        "bound_skills": bound_ids,
        "skill_details": skills,
        "global_fallback": agent.enable_global_fallback,
    }


# ── Helpers ──────────────────────────────────────────────────────────────────

def _agent_to_response(agent: AgentConfig) -> AgentConfigResponse:
    return AgentConfigResponse(
        id=str(agent.id),
        name=agent.name,
        slug=agent.slug,
        description=agent.description,
        soul=agent.soul,
        user_context=agent.user_context,
        user_experience=agent.user_experience,
        bound_skills=agent.bound_skills or [],
        bound_mcp_tools=agent.bound_mcp_tools or [],
        enable_global_fallback=agent.enable_global_fallback,
        config_path=agent.config_path,
        memory_path=agent.memory_path,
        model=agent.model,
        temperature=agent.temperature,
        max_iterations=agent.max_iterations,
        layer=agent.layer.value,
        visibility=agent.visibility.value,
        created_by=str(agent.created_by) if agent.created_by else None,
        created_at=agent.created_at.isoformat() if agent.created_at else "",
        updated_at=agent.updated_at.isoformat() if agent.updated_at else "",
    )
