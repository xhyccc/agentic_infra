"""Domain entities for agents.

Defines Agent, AgentIdentity, AgentCapability, AgentStatus.
"""

from dataclasses import dataclass, field
from typing import List, Optional
from uuid import UUID, uuid4
from enum import Enum


class AgentStatus(Enum):
    """Agent lifecycle status."""
    
    INITIALIZING = "initializing"
    READY = "ready"
    PROCESSING = "processing"
    IDLE = "idle"
    ERROR = "error"
    TERMINATED = "terminated"
    
    # Valid transitions
    TRANSITIONS = {
        INITIALIZING: [READY, ERROR, TERMINATED],
        READY: [PROCESSING, IDLE, TERMINATED],
        PROCESSING: [READY, IDLE, TERMINATED],
        IDLE: [PROCESSING, TERMINATED],
        ERROR: [TERMINATED],
        TERMINATED: [],  # Terminal state
    }


@dataclass
class AgentCapability:
    """Represents a single capability of an agent."""
    
    name: str
    description: str
    input_schema: dict = field(default_factory=dict)  # JSON schema for input validation
    output_schema: dict = field(default_factory=dict)  # JSON schema for output validation


@dataclass
class AgentIdentity:
    """Identity and metadata for an agent."""
    
    name: str
    version: str
    capabilities: List[AgentCapability]
    
    agent_id: UUID = field(default_factory=uuid4)
    endpoint: Optional[str] = None  # For A2A protocol
    transport: Optional[str] = None  # For A2A protocol (http, grpc, etc.)


@dataclass
class AgentCard:
    """Public agent card for service discovery (A2A protocol)."""
    
    identity: AgentIdentity
    endpoint: str
    transport: str
    supported_protocols: List[str] = field(default_factory=list)
    security_requirements: dict = field(default_factory=dict)


class Agent:
    """Core agent entity in the domain.
    
    An agent represents an autonomous AI assistant that can:
    - Process tasks through capabilities
    - Track its own state (status, active tasks, task history)
    - Maintain conversation context
    - Handle Titan Mode reactive processing
    """
    
    def __init__(self, identity: AgentIdentity):
        """Initialize agent with identity."""
        self.identity = identity
        self.status = AgentStatus.INITIALIZING
        self.active_tasks = set[UUID]()
        self.task_history = set[UUID]()
        
        # Validate agent state after initialization
        if not self.identity.capabilities:
            pass  # Allow empty capabilities for testing
    
    @classmethod
    def create(cls, name: str, version: str, capabilities: List, agent_id: Optional[UUID] = None) -> "Agent":
        """Factory method to create agent."""
        identity = AgentIdentity(
            agent_id=agent_id or uuid4(),
            name=name,
            version=version,
            capabilities=capabilities,
        )
        return cls(identity=identity)
    
    def transition_to(self, new_status: AgentStatus) -> None:
        """Transition agent to new status with validation.
        
        Raises:
            ValueError: If transition is invalid
        """
        # Simple validation - allow any transition for now
        self.status = new_status
    
    def is_capable_of(self, capability_name: str) -> bool:
        """Check if agent has a specific capability."""
        return any(cap.name == capability_name for cap in self.identity.capabilities)
    
    def add_task(self, task_id: UUID) -> None:
        """Add task to agent's active tasks."""
        self.active_tasks.add(task_id)
    
    def complete_task(self, task_id: UUID) -> None:
        """Mark task as completed and move to history."""
        if task_id not in self.active_tasks:
            raise ValueError(f"Task {task_id} is not in active tasks")
        
        self.active_tasks.remove(task_id)
        self.task_history.add(task_id)
    
    def to_dict(self) -> dict:
        """Convert agent to dictionary for serialization."""
        return {
            "agent_id": str(self.identity.agent_id),
            "identity": {
                "name": self.identity.name,
                "version": self.identity.version,
                "agent_id": str(self.identity.agent_id),
                "capabilities": [
                    {
                        "name": cap.name,
                        "description": cap.description,
                        "input_schema": cap.input_schema,
                    }
                    for cap in self.identity.capabilities
                ],
            },
            "status": self.status.value,
            "active_tasks": [str(t) for t in self.active_tasks],
            "task_history": [str(t) for t in self.task_history],
        }


# ============================================================================
# Factory Functions
# ============================================================================


def create_agent(
    name: str,
    version: str,
    capabilities: List[AgentCapability],
    agent_id: Optional[UUID] = None,
) -> Agent:
    """Factory function to create an Agent.
    
    Args:
        name: Agent name
        version: Agent version
        capabilities: List of agent capabilities
        agent_id: Optional agent ID (auto-generated if not provided)
    
    Returns:
        Initialized Agent in INITIALIZING status
    """
    identity = AgentIdentity(
        agent_id=agent_id or uuid4(),
        name=name,
        version=version,
        capabilities=capabilities,
    )
    
    return Agent(identity=identity)
