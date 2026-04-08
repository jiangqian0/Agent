import json
import os
import asyncio
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class MCPServer:
    name: str
    command: str
    args: List[str]
    env: Dict[str, str]
    server_type: str
    description: str = ""
    enabled: bool = True


@dataclass
class MCPTool:
    name: str
    description: str
    server_name: str
    input_schema: Dict[str, Any] = field(default_factory=dict)


class MCPServerManager:
    _instance = None

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or self._get_default_config_path()
        self.servers: Dict[str, MCPServer] = {}
        self.tools: Dict[str, MCPTool] = {}
        self.active_processes: Dict[str, asyncio.subprocess.Process] = {}
        self._load_config()

    @classmethod
    def _get_default_config_path(cls) -> str:
        base_dir = Path(__file__).parent.parent
        return str(base_dir / "mcp-configs" / "mcp-servers.json")

    def _load_config(self) -> None:
        if not os.path.exists(self.config_path):
            return

        with open(self.config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)

        comments = config.pop('_comments', None)

        for name, server_config in config.get('mcpServers', {}).items():
            if name.startswith('_'):
                continue

            self.servers[name] = MCPServer(
                name=name,
                command=server_config.get('command', ''),
                args=server_config.get('args', []),
                env=server_config.get('env', {}),
                server_type='http' if server_config.get('type') == 'http' else 'stdio',
                description=server_config.get('description', ''),
                enabled=True
            )

    def get_server(self, name: str) -> Optional[MCPServer]:
        return self.servers.get(name)

    def list_servers(self) -> List[Dict[str, str]]:
        return [
            {
                "name": s.name,
                "description": s.description,
                "type": s.server_type,
                "enabled": str(s.enabled),
                "tool_count": str(len([t for t in self.tools.values() if t.server_name == s.name]))
            }
            for s in self.servers.values()
        ]

    def list_tools(self) -> List[Dict[str, str]]:
        return [
            {
                "name": t.name,
                "description": t.description,
                "server": t.server_name,
                "schema": json.dumps(t.input_schema)
            }
            for t in self.tools.values()
        ]

    def get_tool(self, name: str) -> Optional[MCPTool]:
        return self.tools.get(name)

    def register_tool(self, tool: MCPTool) -> None:
        self.tools[tool.name] = tool

    def register_tools_from_server(self, server_name: str, tools: List[Dict]) -> None:
        for tool in tools:
            self.register_tool(MCPTool(
                name=tool['name'],
                description=tool.get('description', ''),
                server_name=server_name,
                input_schema=tool.get('inputSchema', {})
            ))

    def get_tools_for_prompt(self) -> str:
        if not self.tools:
            return "无可用工具"

        lines = ["可用 MCP 工具："]
        current_server = ""

        for tool in sorted(self.tools.values(), key=lambda t: t.server_name):
            if tool.server_name != current_server:
                current_server = tool.server_name
                lines.append(f"\n## {current_server}")
            lines.append(f"- **{tool.name}**: {tool.description}")

        return "\n".join(lines)

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        tool = self.get_tool(tool_name)
        if not tool:
            return {"error": f"Tool '{tool_name}' not found"}

        server = self.get_server(tool.server_name)
        if not server:
            return {"error": f"Server '{tool.server_name}' not found"}

        if server.server_type == 'http':
            return await self._call_http_tool(server, tool_name, arguments)
        else:
            return await self._call_stdio_tool(server, tool_name, arguments)

    async def _call_http_tool(self, server: MCPServer, tool_name: str, arguments: Dict) -> Dict:
        import aiohttp

        url = server.args[0] if server.args else server.command
        headers = server.env.get('headers', {})

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url,
                    json={"method": tool_name, "params": arguments},
                    headers=headers
                ) as resp:
                    return await resp.json()
        except Exception as e:
            return {"error": str(e)}

    async def _call_stdio_tool(self, server: MCPServer, tool_name: str, arguments: Dict) -> Dict:
        process = await asyncio.create_subprocess_exec(
            server.command,
            *server.args,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env={**os.environ, **server.env}
        )

        request = json.dumps({
            "jsonrpc": "2.0",
            "id": 1,
            "method": tool_name,
            "params": arguments
        }).encode()

        stdout, stderr = await process.communicate(input=request)

        if process.returncode != 0:
            return {"error": stderr.decode()}

        try:
            return json.loads(stdout.decode())
        except:
            return {"error": "Failed to parse response"}


_mcp_manager: Optional[MCPServerManager] = None


def get_mcp_manager(config_path: Optional[str] = None) -> MCPServerManager:
    global _mcp_manager
    if _mcp_manager is None:
        _mcp_manager = MCPServerManager(config_path)
    return _mcp_manager
