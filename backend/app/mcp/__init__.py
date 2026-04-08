"""
MCP (Model Context Protocol) 模块

提供插件化的 MCP 服务器管理和工具调用功能。
支持从 mcp-servers.json 动态加载配置，以及声明式 Skill 引用。
"""

from .manager import MCPServerManager, get_mcp_manager
from .client import MCPClient

__all__ = ["MCPServerManager", "MCPClient", "get_mcp_manager"]
