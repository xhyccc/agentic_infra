"""In-memory repository implementations for testing."""

from typing import List, Optional, Dict, Any
from uuid import UUID

from core.application.ports import (
    AgentRepository,
    TaskRepository,
    StateRepository,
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
        self._agents: Dict[str, Agent] = {}

    async def find_by_id(self, agent_id: str) -> Optional[Agent]:
        return self._agents.get(agent_id)

    async def find_by_capability(
        self,
        capability_name: str,
    ) -> List[Agent]:
        return [
            agent
            for agent in self._agents.values()
            if agent.is_capable_of(capability_name)
        ]

    async def find_by_protocol(
        self,
        protocol: str,
    ) -> List[AgentCard]:
        cards = []
        for agent in self._agents.values():
            if protocol in agent.identity.agent_id:
                cards.append(AgentCard(
                    identity=agent.identity,
                    endpoint=f"http://{agent.identity.name}",
                    transport="http",
                ))
        return cards

    async def save(self, agent: Agent) -> None:
        self._agents[str(agent.identity.agent_id)] = agent


class InMemoryTaskRepository(TaskRepository):
    """In-memory task repository for testing."""

    def __init__(self):
        self._tasks: Dict[str, Task] = {}

    async def find_by_id(self, task_id: str) -> Optional[Task]:
        return self._tasks.get(task_id)

    async def find_by_agent(
        self,
        agent_id: str,
    ) -> List[Task]:
        return [
            task
            for task in self._tasks.values()
            if str(task.assigned_to) == agent_id
        ]

    async def save(self, task: Task) -> None:
        self._tasks[str(task.task_id)] = task


class InMemoryStateRepository(StateRepository):
    """In-memory state repository for testing."""

    def __init__(self):
        self._contexts: Dict[str, ConversationContext] = {}
        self._rehydrations: Dict[str, SessionRehydration] = {}

    async def get_context(
        self,
        conversation_id: str,
    ) -> Optional[ConversationContext]:
        return self._contexts.get(conversation_id)

    async def save_context(
        self,
        context: ConversationContext,
    ) -> None:
        self._contexts[str(context.conversation_id)] = context

    async def get_rehydration(
        self,
        message_id: str,
    ) -> Optional[SessionRehydration]:
        return self._rehydrations.get(message_id)

    async def save_rehydration(
        self,
        message_id: str,
        context: ConversationContext,
        status: ExecutionState,
    ) -> None:
        rehydration = SessionRehydration(
            message_id=UUID(message_id),
            status=status,
            context=context,
        )
        self._rehydrations[message_id] = rehydration

    async def delete_rehydration(
        self,
        message_id: str,
    ) -> None:
        self._rehydrations.pop(message_id, None)

    async def save_execution(
        self,
        execution: TaskExecution,
    ) -> None:
        # In-memory, we don't persist executions
        pass


class InMemoryCommunicationPort:
    """In-memory communication port for testing."""

    def __init__(self):
        self._messages: List[Message] = []
        self._callbacks: Dict[str, Any] = {}

    async def publish_to_agent(
        self,
        agent_id: str,
        payload: dict,
    ) -> None:
        """Publish message to agent."""
        from uuid import uuid4

        message = Message(
            message_id=uuid4(),
            sender_id=UUID("system"),
            receiver_id=UUID(agent_id),
            message_type=Message.MessageType.TOOL_INVOCATION,
            payload=payload,
            timestamp=0,
        )
        self._messages.append(message)

    async def broadcast(
        self,
        topic: str,
        message: Message,
    ) -> None:
        """Broadcast message to topic."""
        self._messages.append(message)

    async def subscribe(
        self,
        topic: str,
        callback,
    ) -> None:
        """Subscribe to topic."""
        self._callbacks[topic] = callback

    async def receive(
        self,
        timeout_ms: int = 1000,
    ) -> Optional[Message]:
        """Receive message from queue."""
        if self._messages:
            return self._messages.pop(0)
        return None
