"""MCP client for agent tool consumption.

Implements JSON-RPC 2.0 client with stdio/HTTP transport.
"""

import asyncio
import json
from typing import Any, Dict, List, Optional

from .server import MCPRequest, MCPResponse


class MCPClient:
    """MCP client for connecting to MCP servers.

    Supports stdio and HTTP transports per MCP spec.
    """

    def __init__(
        self,
        transport: str = "stdio",
        endpoint: Optional[str] = None,
    ):
        """Initialize MCP client.

        Args:
            transport: Transport type ("stdio" or "http")
            endpoint: Optional HTTP endpoint for http transport
        """
        self.transport = transport
        self.endpoint = endpoint
        self.request_id = 0
        self.capabilities: Optional[Dict[str, Any]] = None

    async def connect(self) -> Dict[str, Any]:
        """Establish connection and initialize.

        Returns:
            Server capabilities
        """
        request = MCPRequest(
            method="initialize",
            params={
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "roots": {"listChanged": True},
                },
                "clientInfo": {
                    "name": "agentic-framework",
                    "version": "0.1.0",
                },
            },
        )

        response = await self._send_request(request)
        self.capabilities = response.result.get("capabilities", {}) if isinstance(response.result, dict) else {}

        return response.result or {}

    async def list_tools(self) -> List[Dict[str, Any]]:
        """List available tools from server.

        Returns:
            List of tool definitions
        """
        request = MCPRequest(method="tools/list")
        response = await self._send_request(request)

        if response.result and isinstance(response.result, dict):
            return response.result.get("tools", [])
        return []

    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Call tool on server.

        Args:
            tool_name: Name of tool to call
            arguments: Tool arguments per schema

        Returns:
            Tool result
        """
        request = MCPRequest(
            method="tools/call",
            params={
                "name": tool_name,
                "arguments": arguments,
            },
        )

        response = await self._send_request(request)
        return response.result if isinstance(response.result, dict) else {}

    async def _send_request(self, request: MCPRequest) -> MCPResponse:
        """Send JSON-RPC request via configured transport.

        Args:
            request: MCP request

        Returns:
            MCP response
        """
        request.id = self.request_id
        self.request_id += 1

        if self.transport == "stdio":
            return await self._send_stdio(request)
        elif self.transport == "http":
            return await self._send_http(request)
        else:
            raise ValueError(f"Unknown transport: {self.transport}")

    async def _send_stdio(self, request: MCPRequest) -> MCPResponse:
        """Send request via stdio transport.

        Args:
            request: MCP request

        Returns:
            MCP response
        """
        import sys

        request_json = json.dumps(request.__dict__)
        print(request_json, flush=True)

        response_json = await asyncio.get_event_loop().run_in_executor(
            None, lambda: sys.stdin.readline().strip()
        )

        response_data = json.loads(response_json)
        return MCPResponse(**response_data)

    async def _send_http(self, request: MCPRequest) -> MCPResponse:
        """Send request via HTTP transport.

        Args:
            request: MCP request

        Returns:
            MCP response
        """
        import aiohttp

        if not self.endpoint:
            raise ValueError("HTTP endpoint required for http transport")

        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.endpoint,
                json=request.__dict__,
                headers={"Content-Type": "application/json"},
            ) as response:
                response_data = await response.json()
                return MCPResponse(**response_data)
