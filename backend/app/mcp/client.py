import json
import asyncio
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass


@dataclass
class MCPError:
    code: int
    message: str
    data: Optional[Any] = None


class MCPProtocol:
    JSONRPC_VERSION = "2.0"

    @staticmethod
    def create_request(method: str, params: Optional[Dict] = None, req_id: int = 1) -> Dict:
        return {
            "jsonrpc": MCPProtocol.JSONRPC_VERSION,
            "id": req_id,
            "method": method,
            "params": params or {}
        }

    @staticmethod
    def create_notification(method: str, params: Optional[Dict] = None) -> Dict:
        return {
            "jsonrpc": MCPProtocol.JSONRPC_VERSION,
            "method": method,
            "params": params or {}
        }


class MCPClient:
    def __init__(self, command: str, args: List[str], env: Dict[str, str] = None):
        self.command = command
        self.args = args
        self.env = env or {}
        self.process: Optional[asyncio.subprocess.Process] = None
        self.request_id = 0
        self._pending_requests: Dict[int, asyncio.Future] = {}

    async def start(self) -> bool:
        try:
            self.process = await asyncio.create_subprocess_exec(
                self.command,
                *self.args,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env={**__import__('os').environ, **self.env}
            )
            return True
        except Exception as e:
            print(f"[MCPClient] Failed to start process: {e}")
            return False

    async def stop(self) -> None:
        if self.process:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=3.0)
            except asyncio.TimeoutError:
                self.process.kill()
            self.process = None

    async def send_request(self, method: str, params: Optional[Dict] = None) -> Any:
        if not self.process:
            raise RuntimeError("Client not started")

        self.request_id += 1
        request = MCPProtocol.create_request(method, params, self.request_id)
        future = asyncio.Future()
        self._pending_requests[self.request_id] = future

        try:
            self.process.stdin.write(json.dumps(request).encode() + b'\n')
            await self.process.stdin.drain()

            response = await asyncio.wait_for(future, timeout=30.0)
            return response.get("result", response.get("error"))
        finally:
            self._pending_requests.pop(self.request_id, None)

    async def send_notification(self, method: str, params: Optional[Dict] = None) -> None:
        if not self.process:
            raise RuntimeError("Client not started")

        notification = MCPProtocol.create_notification(method, params)
        self.process.stdin.write(json.dumps(notification).encode() + b'\n')
        await self.process.stdin.drain()

    async def initialize(self, client_info: Dict = None) -> Dict:
        return await self.send_request("initialize", {
            "clientInfo": client_info or {
                "name": "ai-agent",
                "version": "1.0.0"
            },
            "protocolVersion": "2024-11-05"
        })

    async def list_tools(self) -> List[Dict]:
        response = await self.send_request("tools/list")
        return response.get("tools", [])

    async def call_tool(self, name: str, arguments: Dict = None) -> Dict:
        response = await self.send_request("tools/call", {
            "name": name,
            "arguments": arguments or {}
        })
        return response

    async def listen_messages(self, callback: Callable[[Dict], None]) -> None:
        if not self.process or not self.process.stdout:
            return

        while True:
            try:
                line = await asyncio.wait_for(
                    self.process.stdout.readline(),
                    timeout=30.0
                )
                if not line:
                    break

                message = json.loads(line.decode().strip())

                if "id" in message:
                    future = self._pending_requests.pop(message["id"], None)
                    if future and not future.done():
                        future.set_result(message)
                else:
                    callback(message)

            except asyncio.TimeoutError:
                continue
            except Exception as e:
                print(f"[MCPClient] Error listening: {e}")
                break


class HTTPStreamTransport:
    def __init__(self, url: str, headers: Dict = None):
        self.url = url
        self.headers = headers or {}

    async def request(self, method: str, params: Dict = None) -> Any:
        import aiohttp

        payload = MCPProtocol.create_request(method, params)

        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.url,
                json=payload,
                headers=self.headers
            ) as resp:
                data = await resp.json()
                if "error" in data:
                    raise Exception(data["error"]["message"])
                return data.get("result")


async def create_mcp_client(server_config: Dict) -> Optional[MCPClient]:
    server_type = server_config.get('type', 'stdio')

    if server_type == 'http':
        return HTTPStreamTransport(
            url=server_config['url'],
            headers=server_config.get('headers', {})
        )

    command = server_config.get('command')
    args = server_config.get('args', [])
    env = server_config.get('env', {})

    client = MCPClient(command, args, env)

    if await client.start():
        return client

    return None
