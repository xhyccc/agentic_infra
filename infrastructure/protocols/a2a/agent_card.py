"""A2A (Agent-to-Agent) protocol implementation.

Implements Google Cloud A2A specification for multi-agent collaboration.
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass, asdict, field
from enum import Enum
from uuid import UUID, uuid4
import time
from datetime import datetime

from core.domain import AgentCard, AgentIdentity, Task, TaskLifecycle, TaskExecution
from core.domain.tasks import TaskArgument


class A2ATaskStatus(Enum):
    """A2A task lifecycle states."""

    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


@dataclass
class A2AAgentCard:
    """A2A agent card for service discovery.

    Self-describing metadata following A2A spec.
    """

    agent_id: str
    name: str
    description: str
    capabilities: List[str]
    endpoint: str
    transport: str = "http"
    version: str = "1.0.0"
    supported_protocols: List[str] = field(default_factory=list)

    def __post_init__(self):
        if not self.supported_protocols:
            self.supported_protocols = ["A2A", "MCP"]

    @classmethod
    def from_domain(cls, card: AgentCard) -> "A2AAgentCard":
        """Convert domain AgentCard to A2A format."""
        
        # card.identity.capabilities is List[AgentCapability]
        capabilities_list = [cap.name for cap in card.identity.capabilities]

        return cls(
            agent_id=str(card.identity.agent_id),
            name=card.identity.name,
            description="AI agent for specific tasks",
            capabilities=capabilities_list,
            endpoint=card.endpoint,
            transport=card.transport,
            version=card.identity.version,
            supported_protocols=card.supported_protocols,
        )

    def to_domain(self) -> AgentCard:
        """Convert A2A card to domain AgentCard."""
        from core.domain.agents import AgentCapability, AgentIdentity

        capabilities = [
            AgentCapability(name=cap, description=f"Capability: {cap}")
            for cap in self.capabilities
        ]

        identity = AgentIdentity(
            name=self.name,
            version=self.version,
            agent_id=UUID(self.agent_id),
            capabilities=capabilities,
        )

        return AgentCard(
            identity=identity,
            endpoint=self.endpoint,
            transport=self.transport,
            supported_protocols=self.supported_protocols,
            security_requirements={},
        )


@dataclass
class A2ATask:
    """A2A task entity for agent collaboration."""

    description: str
    status: A2ATaskStatus
    arguments: Dict[str, Any]
    created_by: str
    created_at: float
    assigned_to: Optional[str] = None
    result: Optional[Any] = None
    error: Optional[str] = None
    completed_at: Optional[float] = None
    task_id: str = field(default_factory=lambda: str(uuid4()))

    @classmethod
    def from_domain(cls, task: Task) -> "A2ATask":
        """Convert domain Task to A2A format."""
        
        created_at_ts = time.time()
        if task.created_at:
            try:
                created_at_ts = datetime.fromisoformat(task.created_at).timestamp()
            except ValueError:
                pass

        return cls(
            task_id=str(task.task_id),
            description=task.description,
            status=cls._map_lifecycle(task.lifecycle),
            arguments={arg.name: arg.value for arg in task.arguments},
            created_by=str(task.created_by) if task.created_by else "",
            assigned_to=str(task.assigned_to) if task.assigned_to else None,
            created_at=created_at_ts,
        )

    def to_domain(self) -> Task:
        """Convert A2A task to domain Task."""
        from core.domain.tasks import Task, TaskArgument
        # TaskExecution is in context, but not needed here strictly unless for type checking
        
        arguments = [
            TaskArgument(name=k, value=v)
            for k, v in self.arguments.items()
        ]

        task = Task(
            task_id=UUID(self.task_id),
            description=self.description,
            arguments=arguments,
            created_by=UUID(self.created_by) if self.created_by else uuid4(),
        )
        # Set created_at from timestamp
        task.created_at = datetime.fromtimestamp(self.created_at).isoformat()
        return task

    @staticmethod
    def _map_lifecycle(lifecycle: TaskLifecycle) -> A2ATaskStatus:
        """Map domain lifecycle to A2A status."""
        mapping = {
            TaskLifecycle.PENDING: A2ATaskStatus.PENDING,
            TaskLifecycle.INPUT_REQUIRED: A2ATaskStatus.PENDING,
            TaskLifecycle.PROCESSING: A2ATaskStatus.IN_PROGRESS,
            TaskLifecycle.COMPLETED: A2ATaskStatus.COMPLETED,
            TaskLifecycle.FAILED: A2ATaskStatus.FAILED,
            TaskLifecycle.CANCELLED: A2ATaskStatus.CANCELLED,
        }
        return mapping.get(lifecycle, A2ATaskStatus.PENDING)


@dataclass
class A2ARequest:
    """A2A request message."""

    request_id: str
    method: str
    task: Optional[A2ATask] = None
    agent_card: Optional[A2AAgentCard] = None
    params: Optional[Dict[str, Any]] = None


@dataclass
class A2AResponse:
    """A2A response message."""

    response_id: str
    status: str
    task: Optional[A2ATask] = None
    error: Optional[str] = None
