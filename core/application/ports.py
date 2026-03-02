"""Port interfaces for application layer.

Defines abstract interfaces for infrastructure adapters to implement.
This follows the Hexagonal Architecture pattern (Ports & Adapters).
"""

from abc import ABC, abstractmethod
from typing import List, Optional
from uuid import UUID

from core.domain import (
    Agent,
    Task,
    ConversationContext,
    SessionRehydration,
    TaskExecution,
)


class AgentRepository(ABC):
    """Repository interface for agent operations."""
    
    @abstractmethod
    async def find_by_id(self, agent_id: str) -> Optional[Agent]:
        """Find agent by ID."""
        pass
    
    @abstractmethod
    async def find_by_capability(self, capability_name: str) -> List[Agent]:
        """Find agents by capability."""
        pass
    
    @abstractmethod
    async def find_by_protocol(self, protocol: str) -> List:
        """Find agents by protocol (for A2A)."""
        pass
    
    @abstractmethod
    async def save(self, agent: Agent) -> None:
        """Save or update agent."""
        pass


class TaskRepository(ABC):
    """Repository interface for task operations."""
    
    @abstractmethod
    async def find_by_id(self, task_id: str) -> Optional[Task]:
        """Find task by ID."""
        pass
    
    @abstractmethod
    async def find_by_agent(self, agent_id: str) -> List[Task]:
        """Find tasks assigned to agent."""
        pass
    
    @abstractmethod
    async def save(self, task: Task) -> None:
        """Save or update task."""
        pass


class StateRepository(ABC):
    """Repository interface for state management."""
    
    @abstractmethod
    async def get_context(
        self, conversation_id: str
    ) -> Optional[ConversationContext]:
        """Get conversation context."""
        pass
    
    @abstractmethod
    async def save_context(self, context: ConversationContext) -> None:
        """Save conversation context."""
        pass
    
    @abstractmethod
    async def get_rehydration(
        self, message_id: str
    ) -> Optional[SessionRehydration]:
        """Get rehydration state."""
        pass
    
    @abstractmethod
    async def save_rehydration(
        self,
        message_id: str,
        context: ConversationContext,
        status,
    ) -> None:
        """Save rehydration state."""
        pass
    
    @abstractmethod
    async def delete_rehydration(self, message_id: str) -> None:
        """Delete rehydration state."""
        pass
    
    @abstractmethod
    async def save_execution(self, execution: TaskExecution) -> None:
        """Save task execution record."""
        pass


class CommunicationPort(ABC):
    """Port for inter-agent communication."""
    
    @abstractmethod
    async def publish_to_agent(self, agent_id: str, payload: dict) -> None:
        """Publish message to specific agent."""
        pass
    
    @abstractmethod
    async def broadcast(self, topic: str, message) -> None:
        """Broadcast message to topic."""
        pass
    
    @abstractmethod
    async def subscribe(self, topic: str, callback) -> None:
        """Subscribe to topic."""
        pass
    
    @abstractmethod
    async def receive(self, timeout_ms: int = 1000) -> Optional[dict]:
        """Receive message from queue."""
        pass
