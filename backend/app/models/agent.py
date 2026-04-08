"""
Agent 会话、消息、记忆、工具调用、日志等核心业务模型
以及智能体配置模型（低代码 Agent Builder）
"""
import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Column, String, Boolean, DateTime, ForeignKey,
    Text, Integer, Enum as SAEnum, Float
)
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Index

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.user import User


class AgentVisibility(str, enum.Enum):
    SYSTEM = "system"   # 系统内置，不可删除
    PRIVATE = "private" # 仅创建者可见
    SHARED = "shared"  # 团队共享


class AgentLayer(str, enum.Enum):
    COORDINATOR = "coordinator"  # 协调者：规划、调度
    CODER = "coder"              # 编码者：执行具体任务
    REVIEWER = "reviewer"        # 审查者：评审代码
    MEMORY = "memory"            # 记忆者：存取记忆
    CUSTOM = "custom"            # 自定义


class AgentConfig(Base):
    """智能体配置模型 - 低代码 Agent Builder"""
    __tablename__ = "agent_configs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    avatar: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # 角色定义（用户手写的提示词）
    soul: Mapped[Optional[str]] = mapped_column(Text, nullable=True)              # 系统提示词
    user_context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)      # 用户画像
    user_experience: Mapped[Optional[str]] = mapped_column(Text, nullable=True)   # 交互规则

    # 技能绑定（JSON 数组存储 skill ID 列表）
    bound_skills: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)), nullable=True)
    bound_mcp_tools: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)), nullable=True)
    enable_global_fallback: Mapped[bool] = mapped_column(Boolean, default=True)

    # 存储路径
    config_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    memory_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # 能力配置
    model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    temperature: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_iterations: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # 元数据
    layer: Mapped[AgentLayer] = mapped_column(SAEnum(AgentLayer), default=AgentLayer.CUSTOM)
    visibility: Mapped[AgentVisibility] = mapped_column(SAEnum(AgentVisibility), default=AgentVisibility.PRIVATE)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    creator: Mapped[Optional["User"]] = relationship("User", backref="agents")

    __table_args__ = (
        Index("ix_agent_configs_visibility", "visibility"),
        Index("ix_agent_configs_created_by", "created_by"),
    )


class SkillRegistry(Base):
    """Skill 注册表 - 记录所有可用技能"""
    __tablename__ = "skill_registry"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    skill_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    version: Mapped[str] = mapped_column(String(20), default="1.0.0")
    mcp_servers: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)), nullable=True)
    required_tools: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)), nullable=True)
    danger_level: Mapped[str] = mapped_column(String(20), default="safe")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MCPToolRegistry(Base):
    """MCP 工具注册表 - 记录所有可用 MCP 工具"""
    __tablename__ = "mcp_tool_registry"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tool_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    server_name: Mapped[str] = mapped_column(String(100), nullable=False)
    mcp_servers: Mapped[Optional[list]] = mapped_column(ARRAY(String(100)), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MessageRole(str, enum.Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"
    AGENT = "agent"       # 子 Agent 输出


class StreamEventType(str, enum.Enum):
    THINKING = "thinking"             # 思维链
    TOOL_CALL = "tool_call"          # 工具调用
    TOOL_RESULT = "tool_result"      # 工具返回
    MEMORY_READ = "memory_read"      # 记忆读取
    MEMORY_WRITE = "memory_write"    # 记忆写入
    FILE_CHANGE = "file_change"       # 文件变更
    SUB_AGENT_START = "sub_agent_start"
    SUB_AGENT_END = "sub_agent_end"
    ERROR = "error"
    COMPLETE = "complete"
    METADATA = "metadata"


class AgentSession(Base):
    """Agent 会话模型"""
    __tablename__ = "agent_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="新会话")
    model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    session_metadata: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user: Mapped["User"] = relationship("User", backref="sessions")
    messages: Mapped[List["Message"]] = relationship("Message", back_populates="session", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_agent_sessions_user_created", "user_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<AgentSession {self.id} user={self.user_id}>"


class Message(Base):
    """消息模型 - 包含 Agent 的完整思考链和工具调用记录"""
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("agent_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[MessageRole] = mapped_column(SAEnum(MessageRole), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # 用于前端展示的流式事件序列
    stream_events: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    token_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    message_metadata: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped["AgentSession"] = relationship("AgentSession", back_populates="messages")

    __table_args__ = (
        Index("ix_messages_session_created", "session_id", "created_at"),
    )


class AgentMemory(Base):
    """Agent 长期记忆模型 - 基于 pgvector"""
    __tablename__ = "agent_memories"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("agent_sessions.id", ondelete="CASCADE"), nullable=True)
    memory_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[Optional[list]] = mapped_column(ARRAY(Float), nullable=True)
    importance: Mapped[int] = mapped_column(Integer, default=5)
    tags: Mapped[Optional[list]] = mapped_column(ARRAY(String(50)), nullable=True)
    extra_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("ix_agent_memories_user_type", "user_id", "memory_type"),
    )


class ToolLog(Base):
    """工具调用日志 - 完整记录每次工具调用的输入输出"""
    __tablename__ = "tool_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("agent_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    message_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("messages.id", ondelete="CASCADE"), nullable=True)
    tool_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    tool_provider: Mapped[str] = mapped_column(String(50), nullable=False)
    input_params: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    output: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="success", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_tool_logs_session_tool", "session_id", "tool_name"),
    )


class FileChange(Base):
    """文件变更记录"""
    __tablename__ = "file_changes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("agent_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    change_type: Mapped[str] = mapped_column(String(20), nullable=False)
    old_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    new_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    diff: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class TokenUsage(Base):
    """Token 消耗统计"""
    __tablename__ = "token_usage"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("agent_sessions.id", ondelete="SET NULL"), nullable=True)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_token_usage_user_created", "user_id", "created_at"),
    )


class AuditLog(Base):
    """审计日志 - 记录所有关键操作"""
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    session_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("agent_sessions.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    detail: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_audit_logs_user_action", "user_id", "action"),
        Index("ix_audit_logs_created", "created_at"),
    )
