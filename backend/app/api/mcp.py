from fastapi import APIRouter, HTTPException
from typing import Optional
import json

router = APIRouter(prefix="/mcp", tags=["MCP"])


@router.get("/servers")
async def list_servers():
    from app.mcp import get_mcp_manager
    manager = get_mcp_manager()
    return {
        "success": True,
        "servers": manager.list_servers(),
        "total": len(manager.servers)
    }


@router.get("/tools")
async def list_tools():
    from app.mcp import get_mcp_manager
    manager = get_mcp_manager()
    return {
        "success": True,
        "tools": manager.list_tools(),
        "total": len(manager.tools)
    }


@router.post("/call")
async def call_tool(tool_name: str, arguments: Optional[dict] = None):
    from app.mcp import get_mcp_manager
    manager = get_mcp_manager()

    if arguments is None:
        arguments = {}

    result = await manager.call_tool(tool_name, arguments)

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return {
        "success": True,
        "result": result
    }


@router.get("/config")
async def get_config():
    from app.mcp import get_mcp_manager
    manager = get_mcp_manager()

    servers = []
    for name, server in manager.servers.items():
        servers.append({
            "name": server.name,
            "type": server.server_type,
            "command": server.command,
            "args": server.args,
            "description": server.description,
            "enabled": server.enabled
        })

    return {
        "success": True,
        "config_path": manager.config_path,
        "servers": servers,
        "total": len(servers)
    }
