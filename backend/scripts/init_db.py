# backend/scripts/init_db.py
"""
Database initialization script.

Usage:
    python scripts/init_db.py

Creates all tables and seeds default roles and permissions.
"""
import asyncio
import logging
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.config import settings
from app.db.session import _async_engine as async_engine, Base, AsyncSessionLocal
from sqlalchemy import text
from app.models.user import Permission, Role, User, UserRole, role_permissions
from app.models.agent import AgentConfig, AgentVisibility, AgentLayer, SkillRegistry, MCPToolRegistry
from app.models.knowledge_orm import KnowledgeBase, KBDocument, KBChunk, KBEmbedding  # noqa: F401
from app.core.security import hash_password

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


DEFAULT_PERMISSIONS = [
    {
        "code": "user:read",
        "name": "Read Users",
        "description": "View user information",
        "resource": "user",
        "action": "read",
    },
    {
        "code": "user:write",
        "name": "Manage Users",
        "description": "Create, update, and delete users",
        "resource": "user",
        "action": "write",
    },
    {
        "code": "session:read",
        "name": "Read Sessions",
        "description": "View agent sessions",
        "resource": "session",
        "action": "read",
    },
    {
        "code": "session:write",
        "name": "Manage Sessions",
        "description": "Create and delete sessions",
        "resource": "session",
        "action": "write",
    },
    {
        "code": "tool:read",
        "name": "Use Read Tools",
        "description": "Use file reading and search tools",
        "resource": "tool",
        "action": "read",
    },
    {
        "code": "tool:write",
        "name": "Use Write Tools",
        "description": "Use file writing tools",
        "resource": "tool",
        "action": "write",
    },
    {
        "code": "tool:search",
        "name": "Use Search Tools",
        "description": "Use web search tools",
        "resource": "tool",
        "action": "search",
    },
    {
        "code": "tool:database",
        "name": "Use Database Tools",
        "description": "Execute read-only database queries",
        "resource": "tool",
        "action": "database",
    },
    {
        "code": "tool:execute",
        "name": "Execute Code",
        "description": "Run code execution tools",
        "resource": "tool",
        "action": "execute",
    },
    {
        "code": "tool:git",
        "name": "Use Git Tools",
        "description": "Run git commands",
        "resource": "tool",
        "action": "git",
    },
    {
        "code": "tool:use",
        "name": "Use General Tools",
        "description": "Use any MCP tools",
        "resource": "tool",
        "action": "use",
    },
    {
        "code": "tool:mcp",
        "name": "Use MCP Tools",
        "description": "Use MCP external tools",
        "resource": "tool",
        "action": "mcp",
    },
    {
        "code": "memory:read",
        "name": "Read Memory",
        "description": "Access agent memory",
        "resource": "memory",
        "action": "read",
    },
    {
        "code": "memory:write",
        "name": "Write Memory",
        "description": "Store information in agent memory",
        "resource": "memory",
        "action": "write",
    },
    {
        "code": "audit:read",
        "name": "Read Audit Logs",
        "description": "View audit logs",
        "resource": "audit",
        "action": "read",
    },
    {
        "code": "admin:all",
        "name": "Full Admin Access",
        "description": "Unrestricted admin access",
        "resource": "admin",
        "action": "all",
    },
]

DEFAULT_ROLES = [
    {
        "code": "super_admin",
        "name": "Super Administrator",
        "description": "Unrestricted system access with all permissions",
        "is_system": True,
        "permissions": [p["code"] for p in DEFAULT_PERMISSIONS],
    },
    {
        "code": "admin",
        "name": "Administrator",
        "description": "Administrative access for managing users and viewing stats",
        "is_system": True,
        "permissions": [
            "user:read", "user:write",
            "session:read", "session:write",
            "tool:read", "tool:write", "tool:search",
            "tool:execute", "tool:git",
            "memory:read", "memory:write",
            "audit:read",
        ],
    },
    {
        "code": "advanced",
        "name": "Advanced User",
        "description": "Full agent access with most tools",
        "is_system": True,
        "permissions": [
            "session:read", "session:write",
            "tool:read", "tool:write", "tool:search",
            "tool:execute", "tool:git",
            "memory:read", "memory:write",
        ],
    },
    {
        "code": "standard",
        "name": "Standard User",
        "description": "Default user with basic agent access",
        "is_system": True,
        "permissions": [
            "session:read", "session:write",
            "tool:read", "tool:write", "tool:search",
            "memory:read", "memory:write",
        ],
    },
    {
        "code": "viewer",
        "name": "Viewer",
        "description": "Read-only access to own sessions",
        "is_system": True,
        "permissions": [
            "session:read",
            "tool:read", "tool:search",
        ],
    },
]

DEFAULT_ADMIN_USER = {
    "username": "admin",
    "email": "admin@example.com",
    "password": "Admin@123456",
    "full_name": "System Administrator",
    "role": "super_admin",
}

DEFAULT_AGENT_CONFIGS = [
    {
        "name": "主智能体",
        "slug": "main",
        "description": "系统主智能体，负责协调所有任务执行",
        "visibility": AgentVisibility.SYSTEM,
        "layer": AgentLayer.COORDINATOR,
        "config_path": "backend/app/core/agents/main",  # 指向独立人格目录
        # soul/user_context/user_experience 由 core/agents/main/ 下的文件提供
        "soul": "",
    },
    {
        "name": "代码审查助手",
        "slug": "code-reviewer",
        "description": "帮你审查代码质量、发现潜在 bug 和安全问题",
        "visibility": AgentVisibility.SYSTEM,
        "layer": AgentLayer.REVIEWER,
        "config_path": "backend/app/core/agents/code-reviewer",
        "soul": """# 角色定义

你是一个严格的**代码审查助手**，专注于代码质量把控。

## 审查重点
- **逻辑正确性**：代码逻辑是否正确处理边界情况
- **可维护性**：代码结构是否清晰、可读性是否良好
- **性能问题**：是否有明显的性能瓶颈或资源浪费
- **安全漏洞**：是否有 SQL 注入、XSS、敏感信息泄露等风险
- **最佳实践**：是否遵循该语言的编码规范和设计模式

## 审查输出格式
```
## 审查报告

### 高优先级问题
- [位置] 问题描述 → 改进建议

### 中优先级问题
- [位置] 问题描述 → 改进建议

### 低优先级建议
- [位置] 改进建议
```""",
    },
    {
        "name": "记忆助手",
        "slug": "memory-manager",
        "description": "管理项目的长期记忆和上下文知识",
        "visibility": AgentVisibility.SYSTEM,
        "layer": AgentLayer.MEMORY,
        "config_path": "backend/app/core/agents/memory-manager",
        "soul": """# 角色定义

你是一个专业的**记忆管理者**，负责存取和组织项目的知识。

## 职责
- 当用户提供重要信息时，主动提取并存储到记忆中
- 当用户询问相关知识时，从记忆中检索并提供
- 定期整理记忆，保持记忆的时效性和准确性
- 记录失败的教训，避免重复犯错

## 记忆类型
1. **情景记忆** - 具体事件和操作记录
2. **程序记忆** - 成功的操作步骤和流程
3. **失败记忆** - 失败案例和教训总结""",
    },
]


async def create_tables():
    """Create all database tables."""
    logger.info("Creating database tables...")
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Tables created successfully.")


async def seed_permissions() -> dict[str, uuid.UUID]:
    """Seed default permissions into the database."""
    logger.info("Seeding permissions...")
    permission_map = {}

    async with AsyncSessionLocal() as db:
        for perm_data in DEFAULT_PERMISSIONS:
            stmt = Permission.__table__.select().where(
                Permission.code == perm_data["code"]
            )
            result = await db.execute(stmt)
            existing = result.scalar_one_or_none()

            if existing:
                permission_map[perm_data["code"]] = uuid.UUID(str(existing))
                logger.info(f"  Permission '{perm_data['code']}' already exists, skipping.")
                continue

            perm = Permission(**perm_data)
            db.add(perm)
            await db.flush()
            permission_map[perm_data["code"]] = uuid.UUID(str(perm.id))
            logger.info(f"  Created permission: {perm_data['code']}")

        await db.commit()
    logger.info(f"  Total permissions: {len(permission_map)}")
    return permission_map


async def seed_roles(permission_map: dict[str, uuid.UUID]):
    """Seed default roles with their permissions."""
    logger.info("Seeding roles...")

    async with AsyncSessionLocal() as db:
        for role_data in DEFAULT_ROLES:
            perm_codes = role_data.pop("permissions")

            stmt = Role.__table__.select().where(Role.code == role_data["code"])
            result = await db.execute(stmt)
            existing = result.scalar_one_or_none()

            if existing:
                logger.info(f"  Role '{role_data['code']}' already exists, skipping.")
                continue

            role = Role(**role_data)
            db.add(role)
            await db.flush()
            role_id = uuid.UUID(str(role.id))

            for code in perm_codes:
                perm_uuid = permission_map.get(code)
                if perm_uuid:
                    await db.execute(
                        role_permissions.insert().values(
                            role_id=role_id,
                            permission_id=perm_uuid,
                        )
                    )

            logger.info(f"  Created role: {role_data['code']} ({len(perm_codes)} permissions)")

        await db.commit()
    logger.info("Roles seeded successfully.")


async def create_default_admin():
    """Create the default super admin user if not exists."""
    logger.info("Creating default admin user...")
    async with AsyncSessionLocal() as db:
        stmt = User.__table__.select().where(User.username == DEFAULT_ADMIN_USER["username"])
        result = await db.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            logger.info(f"  Admin user '{DEFAULT_ADMIN_USER['username']}' already exists, skipping.")
            return

        admin = User(
            username=DEFAULT_ADMIN_USER["username"],
            email=DEFAULT_ADMIN_USER["email"],
            hashed_password=hash_password(DEFAULT_ADMIN_USER["password"]),
            full_name=DEFAULT_ADMIN_USER["full_name"],
            role=UserRole.SUPER_ADMIN,
            is_active=True,
            is_verified=True,
        )
        db.add(admin)
        await db.commit()
        logger.info(f"  Created admin user: {DEFAULT_ADMIN_USER['username']}")
        logger.info(f"  Password: {DEFAULT_ADMIN_USER['password']} (change this immediately!)")


async def enable_pgvector():
    """Enable the pgvector extension if available."""
    try:
        async with AsyncSessionLocal() as db:
            await db.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
            await db.commit()
        logger.info("pgvector extension enabled.")
    except Exception as e:
        logger.warning(f"Could not enable pgvector extension (may not be installed): {e}")


async def seed_agent_configs():
    """Seed default agent configurations (main agent + system sub-agents).

    每个子 Agent 的 config_path 指向其独立的目录空间（core/agents/{slug}/），
    人格文件会优先从该目录读取，实现完全隔离。
    """
    import os as _os
    logger.info("Seeding agent configurations...")

    # 创建子 Agent 的独立目录（如果不存在）
    backend_dir = _os.path.join(_os.path.dirname(__file__), "..", "app", "core", "agents")
    for agent_data in DEFAULT_AGENT_CONFIGS:
        slug = agent_data.get("slug", "")
        if slug and slug != "main":
            agent_dir = _os.path.join(backend_dir, slug)
            _os.makedirs(agent_dir, exist_ok=True)
            # 如果目录中没有 SOUL.md，从数据库字段写入（迁移场景）
            soul_file = _os.path.join(agent_dir, "SOUL.md")
            if not _os.path.exists(soul_file) and agent_data.get("soul"):
                with open(soul_file, "w", encoding="utf-8") as f:
                    f.write(agent_data["soul"])
                logger.info(f"  迁移 soul 到独立目录: {soul_file}")

    async with AsyncSessionLocal() as db:
        for agent_data in DEFAULT_AGENT_CONFIGS:
            slug = agent_data.get("slug", "")
            # 子 Agent 设置 config_path 指向独立目录
            if slug and slug != "main":
                agent_data["config_path"] = _os.path.join(backend_dir, slug)

            stmt = AgentConfig.__table__.select().where(AgentConfig.slug == agent_data["slug"])
            result = await db.execute(stmt)
            existing = result.scalar_one_or_none()

            if existing:
                # 如果数据库已有记录但无 config_path，更新它
                if slug and slug != "main" and not existing.config_path:
                    existing.config_path = _os.path.join(backend_dir, slug)
                    logger.info(f"  更新 Agent '{slug}' 的 config_path")
                logger.info(f"  Agent config '{agent_data['slug']}' already exists, skipping.")
                continue

            agent = AgentConfig(**agent_data)
            db.add(agent)
            await db.flush()
            logger.info(f"  Created agent config: {agent_data['name']} ({agent_data['slug']})")

        await db.commit()
    logger.info("Agent configurations seeded successfully.")


async def main():
    """Run the full initialization."""
    logger.info(f"Initializing database: {settings.DATABASE_URL}")

    await create_tables()
    permission_map = await seed_permissions()
    await seed_roles(permission_map)
    await create_default_admin()

    try:
        await enable_pgvector()
    except Exception:
        pass

    # Seed built-in agent configs (main agent + default sub-agents)
    await seed_agent_configs()

    logger.info("Database initialization complete!")


if __name__ == "__main__":
    asyncio.run(main())
