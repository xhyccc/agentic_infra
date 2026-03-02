"""Mock Redpanda client and in-memory repositories for testing."""

from typing import List, Optional, Any, Dict
from uuid import UUID
from dataclasses import dataclass

from core.application.ports import (
    AgentRepository,
    TaskRepository,
    StateRepository,
    CommunicationPort,
)
from core.domain import (
    Agent,
    AgentCard,
    Task,
    TaskExecution,
    ConversationContext,
    SessionRehydration,
    Message,
    ExecutionState,
)


class InMemoryAgentRepository(AgentRepository):
    """In-memory agent repository for testing."""

    def __init__(self):
        self.agents: dict[str, Agent] = {}

    async def find_by_id(self, agent_id: str) -> Optional[Agent]:
        return self.agents.get(agent_id)

    async def find_by_capability(self, capability_name: str) -> List[Agent]:
        return [
            agent
            for agent in self.agents.values()
            if any(cap.name == capability_name for cap in agent.identity.capabilities)
        ]

    async def find_by_protocol(self, protocol: str) -> List[AgentCard]:
        return [
            AgentCard(
                identity=agent.identity,
                endpoint="localhost:8080",
                transport="http",
            )
            for agent in self.agents.values()
        ]

    async def save(self, agent: Agent) -> None:
        self.agents[str(agent.identity.agent_id)] = agent


class InMemoryTaskRepository(TaskRepository):
    """In-memory task repository for testing."""

    def __init__(self):
        self.tasks: dict[str, Task] = {}

    async def find_by_id(self, task_id: str) -> Optional[Task]:
        return self.tasks.get(task_id)

    async def find_by_agent(self, agent_id: str) -> List[Task]:
        return [
            task
            for task in self.tasks.values()
            if task.assigned_to == UUID(agent_id)
        ]

    async def save(self, task: Task) -> None:
        self.tasks[str(task.task_id)] = task


class InMemoryStateRepository(StateRepository):
    """In-memory state repository for testing."""

    def __init__(self):
        self.contexts: dict[str, ConversationContext] = {}
        self.rehydrations: dict[str, SessionRehydration] = {}
        self.executions: list[TaskExecution] = []

    async def get_context(
        self, conversation_id: str
    ) -> Optional[ConversationContext]:
        return self.contexts.get(conversation_id)

    async def save_context(self, context: ConversationContext) -> None:
        self.contexts[str(context.conversation_id)] = context

    async def get_rehydration(
        self, message_id: str
    ) -> Optional[SessionRehydration]:
        return self.rehydrations.get(message_id)

    async def save_rehydration(
        self,
        message_id: str,
        context: ConversationContext,
        status: ExecutionState,
    ) -> None:
        self.rehydrations[message_id] = SessionRehydration(
            message_id=UUID(message_id),
            status=status,
            context=context,
        )

    async def delete_rehydration(self, message_id: str) -> None:
        if message_id in self.rehydrations:
            del self.rehydrations[message_id]

    async def save_execution(self, execution: TaskExecution) -> None:
        self.executions.append(execution)


class InMemoryCommunicationPort(CommunicationPort):
    """In-memory communication port for testing."""

    async def publish_to_agent(
        self, agent_id: str, payload: dict
    ) -> None:
        """Mock publish to agent."""
        pass

    async def broadcast(self, topic: str, message: Message) -> None:
        """Mock broadcast."""
        pass

    async def subscribe(
        self, topic: str, callback
    ) -> None:
        """Mock subscribe."""
        pass

    async def receive(self, timeout_ms: int = 1000) -> Optional[Message]:
        """Mock receive."""
        return None
