"""MCP Server implementation following Model Context Protocol specification.

Provides tool registration, invocation, and sampling capabilities
for agent-to-tool integration.
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass
from enum import Enum
import json

from core.domain import AgentCapability, AgentIdentity
from core.application.ports import CommunicationPort


class MCPMessageType(Enum):
    """MCP message types per JSON-RPC 2.0 spec."""

    INITIALIZE = "initialize"
    TOOLS_LIST = "tools/list"
    TOOLS_CALL = "tools/call"
    SAMPLING_CREATE = "sampling/create"
    NOTIFICATION = "notification"


@dataclass
class MCPTool:
    """MCP tool definition with schema validation."""

    name: str
    description: str
    input_schema: Dict[str, Any]
    output_schema: Optional[Dict[str, Any]] = None


class MCPServer:
    """MCP server for agent tool integration.

    Implements JSON-RPC 2.0 with stdio/HTTP transport.
    """

    def __init__(
        self,
        server_name: str,
        version: str,
        tools: List[MCPTool],
        communication_port: Optional[CommunicationPort] = None,
    ):
        """Initialize MCP server.

        Args:
            server_name: Server identifier
            version: Server version
            tools: Available tools
            communication_port: Optional communication port
        """
        self.server_name = server_name
        self.version = version
        self.tools = {tool.name: tool for tool in tools}
        self.communication_port = communication_port
        self.capabilities = {
            "tools": {},
            "sampling": {},
            "notifications": {},
        }

    async def initialize(self, client_params: Dict[str, Any]) -> Dict[str, Any]:
        """Initialize MCP connection with client.

        Args:
            client_params: Client initialization parameters

        Returns:
            Server capabilities and metadata
        """
        return {
            "protocolVersion": "2024-11-05",
            "serverInfo": {
                "name": self.server_name,
                "version": self.version,
            },
            "capabilities": self.capabilities,
        }

    async def list_tools(self) -> Dict[str, Any]:
        """List available tools.

        Returns:
            List of tools with schemas
        """
        return {
            "tools": [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "inputSchema": tool.input_schema,
                }
                for tool in self.tools.values()
            ],
        }

    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Call tool with arguments.

        Args:
            tool_name: Name of tool to call
            arguments: Validated arguments per tool schema

        Returns:
            Tool result or error
        """
        tool = self.tools.get(tool_name)

        if not tool:
            return {
                "error": {
                    "code": -32601,
                    "message": f"Tool not found: {tool_name}",
                }
            }

        try:
            result = await self._execute_tool(tool, arguments)
            return {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(result),
                    }
                ],
            }
        except Exception as error:
            return {
                "error": {
                    "code": -32603,
                    "message": str(error),
                }
            }

    async def _execute_tool(
        self,
        tool: MCPTool,
        arguments: Dict[str, Any],
    ) -> Any:
        """Execute tool implementation.

        Override in subclasses for specific tool logic.
        """
        raise NotImplementedError("Tool execution not implemented")

    async def sampling_request(
        self,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Handle sampling request from server.

        Allows MCP server to request LLM inference from host.

        Args:
            messages: Conversation messages
            model: Optional model identifier
            max_tokens: Optional max tokens

        Returns:
            LLM response
        """
        raise NotImplementedError("Sampling not implemented")

    def to_agent_capability(self) -> List[AgentCapability]:
        """Convert MCP tools to agent capabilities.

        Returns:
            List of AgentCapability entities
        """
        return [
            AgentCapability(
                name=tool.name,
                description=tool.description,
                input_schema=tool.input_schema,
                output_schema=tool.output_schema,
            )
            for tool in self.tools.values()
        ]

    def to_agent_identity(self, agent_id: str) -> AgentIdentity:
        """Convert to agent identity.

        Args:
            agent_id: Agent identifier

        Returns:
            AgentIdentity entity
        """
        from uuid import UUID

        return AgentIdentity(
            name=self.server_name,
            version=self.version,
            capabilities=self.to_agent_capability(),
            agent_id=UUID(agent_id),
        )


@dataclass
class MCPRequest:
    """MCP request following JSON-RPC 2.0."""

    jsonrpc: str = "2.0"
    id: Optional[int] = None
    method: Optional[str] = None
    params: Optional[Dict[str, Any]] = None


@dataclass
class MCPResponse:
    """MCP response following JSON-RPC 2.0."""

    jsonrpc: str = "2.0"
    id: Optional[int] = None
    result: Optional[Any] = None
    error: Optional[Dict[str, Any]] = None
