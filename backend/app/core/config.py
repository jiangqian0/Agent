"""
应用配置管理 - 所有配置项从环境变量读取
"""
import secrets
import os
from pathlib import Path
from typing import Literal, Optional
from pydantic_settings import BaseSettings
from pydantic import Field


def _generate_secret_key() -> str:
    """生成一个安全的随机密钥，用于开发环境。生产环境必须通过环境变量覆盖。"""
    return secrets.token_urlsafe(32)


class LLMConfig:
    """LLM provider configuration — used by llm/client.py."""
    def __init__(self, provider: str, api_key: str, base_url: str, model: str):
        self.provider = provider
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.temperature = 0.7
        self.max_tokens = 4096


class ServerConfig:
    """Server configuration — used by main.py."""
    cors_origins: list[str] = ["*"]
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False


class Settings(BaseSettings):
    APP_NAME: str = "AI Agent System"
    VERSION: str = "0.1.0"
    DEBUG: bool = Field(default=False, validation_alias="DEBUG")
    ENVIRONMENT: Literal["development", "production", "test"] = "development"
    API_V1_PREFIX: str = "/api/v1"
    SECRET_KEY: str = Field(
        default_factory=_generate_secret_key,
        validation_alias="SECRET_KEY"
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Server
    SERVER_HOST: str = Field(default="0.0.0.0", validation_alias="SERVER_HOST")
    SERVER_PORT: int = Field(default=8000, validation_alias="SERVER_PORT")
    SERVER_DEBUG: bool = Field(default=False, validation_alias="SERVER_DEBUG")
    CORS_ORIGINS: str = Field(default="*", validation_alias="CORS_ORIGINS")

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/aiagent",
        validation_alias="DATABASE_URL"
    )

    # Vector Store (pgvector)
    VECTOR_DIMENSION: int = 1536  # OpenAI text-embedding-3-small
    VECTOR_SEARCH_TOP_K: int = 5

    # LLM Provider
    LLM_PROVIDER: Literal["openai", "anthropic", "azure", "ollama", "deepseek", "custom"] = "deepseek"
    OPENAI_API_KEY: str = Field(default="", validation_alias="OPENAI_API_KEY")
    OPENAI_MODEL: str = Field(default="gpt-4o", validation_alias="OPENAI_MODEL")
    OPENAI_BASE_URL: str = Field(default="https://api.openai.com/v1", validation_alias="OPENAI_BASE_URL")
    ANTHROPIC_API_KEY: str = Field(default="", validation_alias="ANTHROPIC_API_KEY")
    ANTHROPIC_MODEL: str = "claude-3-5-sonnet-20241022"
    AZURE_OPENAI_KEY: str = ""
    AZURE_OPENAI_ENDPOINT: str = ""
    AZURE_OPENAI_DEPLOYMENT: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    DEEPSEEK_API_KEY: str = Field(default="", validation_alias="DEEPSEEK_API_KEY")
    DEEPSEEK_MODEL: str = Field(default="deepseek-chat", validation_alias="DEEPSEEK_MODEL")
    DEEPSEEK_BASE_URL: str = Field(default="https://api.deepseek.com/v1", validation_alias="DEEPSEEK_BASE_URL")
    DEEPSEEK_EMBEDDING_MODEL: str = Field(default="deepseek-embed", validation_alias="DEEPSEEK_EMBEDDING_MODEL")

    # Generic LLM Config (for custom providers like Qwen, etc.)
    LLM_API_KEY: str = Field(default="", validation_alias="LLM_API_KEY")
    LLM_BASE_URL: str = Field(default="", validation_alias="LLM_BASE_URL")
    LLM_MODEL: str = Field(default="", validation_alias="LLM_MODEL")

    # Streaming
    SSE_HEARTBEAT_INTERVAL: int = 30  # seconds

    # File Storage
    WORKSPACE_ROOT: Path = Field(default=Path("./workspace"))
    MAX_FILE_SIZE_MB: int = 10

    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = 60

    # Skills Directory
    SKILLS_DIR: Path = Field(default=Path("./skills"))

    # MCP Config
    MCP_SERVER_URL: str = ""

    # Memory Files Directory
    MEMORY_FILES_DIR: Path = Field(default=Path("./memory_files"))

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"

    @property
    def sync_database_url(self) -> str:
        return self.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")

    @property
    def app_name(self) -> str:
        return self.APP_NAME

    @property
    def version(self) -> str:
        return self.VERSION

    @property
    def server(self) -> "ServerConfig":
        c = ServerConfig()
        c.cors_origins = self._parse_cors_origins(self.CORS_ORIGINS)
        c.host = self.SERVER_HOST
        c.port = self.SERVER_PORT
        c.debug = self.SERVER_DEBUG
        return c

    def _parse_cors_origins(self, value: str) -> list[str]:
        if value == "*":
            return ["*"]
        return [o.strip() for o in value.split(",") if o.strip()]

    def get_llm_config(self) -> LLMConfig:
        """Return the active LLM config based on current provider."""
        if self.LLM_PROVIDER == "deepseek":
            return LLMConfig(
                provider="deepseek",
                api_key=self.DEEPSEEK_API_KEY,
                base_url=self.DEEPSEEK_BASE_URL,
                model=self.DEEPSEEK_MODEL,
            )
        elif self.LLM_PROVIDER == "openai":
            return LLMConfig(
                provider="openai",
                api_key=self.OPENAI_API_KEY,
                base_url=self.OPENAI_BASE_URL,
                model=self.OPENAI_MODEL,
            )
        elif self.LLM_PROVIDER == "anthropic":
            return LLMConfig(
                provider="anthropic",
                api_key=self.ANTHROPIC_API_KEY,
                base_url="",
                model=self.ANTHROPIC_MODEL,
            )
        elif self.LLM_PROVIDER == "azure":
            return LLMConfig(
                provider="azure",
                api_key=self.AZURE_OPENAI_KEY,
                base_url=self.AZURE_OPENAI_ENDPOINT,
                model=self.AZURE_OPENAI_DEPLOYMENT,
            )
        elif self.LLM_PROVIDER == "ollama":
            return LLMConfig(
                provider="ollama",
                api_key="ollama",
                base_url=self.OLLAMA_BASE_URL,
                model="llama3",
            )
        elif self.LLM_PROVIDER == "custom":
            return LLMConfig(
                provider="custom",
                api_key=self.LLM_API_KEY,
                base_url=self.LLM_BASE_URL or "https://api.deepseek.com/v1",
                model=self.LLM_MODEL or "deepseek-chat",
            )
        # Fallback to deepseek
        return LLMConfig(
            provider="deepseek",
            api_key=self.DEEPSEEK_API_KEY,
            base_url=self.DEEPSEEK_BASE_URL,
            model=self.DEEPSEEK_MODEL,
        )

    @property
    def llm(self) -> LLMConfig:
        """Alias for get_llm_config() — used by llm/client.py."""
        return self.get_llm_config()


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


settings = get_settings()
