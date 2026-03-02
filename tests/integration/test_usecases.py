"""Integration tests for application use cases."""

import pytest
import asyncio
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from uuid import uuid4, UUID

from core.domain import (
    Agent, AgentCapability, AgentStatus, Task, TaskLifecycle, AgentIdentity,
    Message, MessageType, ExecutionState, SessionRehydration,
    ConversationContext, TaskExecution,
)
from core.application.usecases import AgentCoordinator, TaskOrchestrator, ContextManager
from core.application.ports import (
    AgentRepository, TaskRepository, StateRepository, CommunicationPort,
)


class InMemoryAgentRepository(AgentRepository):
    """In-memory agent repository for testing."""

    def __init__(self):
        self._agents = {}

    async def find_by_id(self, agent_id: str):
        return self._agents.get(agent_id)

    async def find_by_capability(self, capability_name: str):
        return [
            agent for agent in self._agents.values()
            if agent.is_capable_of(capability_name)
        ]

    async def find_by_protocol(self, protocol: str):
        from core.domain.agents import AgentCard
        cards = []
        for agent in self._agents.values():
            cards.append(AgentCard(
                identity=agent.identity,
                endpoint=f"http://{agent.identity.name}",
                transport="http",
            ))
        return cards

    async def save(self, agent: Agent):
        self._agents[str(agent.identity.agent_id)] = agent


class InMemoryTaskRepository(TaskRepository):
    """In-memory task repository for testing."""

    def __init__(self):
        self._tasks = {}

    async def find_by_id(self, task_id: str):
        return self._tasks.get(task_id)

    async def find_by_agent(self, agent_id: str):
        return [
            task for task in self._tasks.values()
            if str(task.assigned_to) == agent_id
        ]

    async def save(self, task: Task):
        self._tasks[str(task.task_id)] = task


class InMemoryStateRepository(StateRepository):
    """In-memory state repository for testing."""

    def __init__(self):
        self._contexts = {}
        self._rehydrations = {}

    async def get_context(self, conversation_id: str):
        return self._contexts.get(conversation_id)

    async def save_context(self, context: ConversationContext):
        self._contexts[str(context.conversation_id)] = context

    async def get_rehydration(self, message_id: str):
        return self._rehydrations.get(message_id)

    async def save_rehydration(
        self,
        message_id: str,
        context: ConversationContext,
        status: ExecutionState,
    ):
        rehydration = SessionRehydration(
            message_id=UUID(message_id),
            status=status,
            context=context,
        )
        self._rehydrations[message_id] = rehydration

    async def delete_rehydration(self, message_id: str):
        self._rehydrations.pop(message_id, None)

    async def save_execution(self, execution: TaskExecution):
        pass


class InMemoryCommunicationPort(CommunicationPort):
    """In-memory communication port for testing."""

    def __init__(self):
        self._messages = []
        self._callbacks = {}

    async def publish_to_agent(self, agent_id: str, payload: dict):
        """Publish message to agent."""
        system_id = uuid4()
        message = Message(
            message_id=uuid4(),
            sender_id=system_id,
            receiver_id=UUID(agent_id),
            message_type=MessageType.TOOL_INVOCATION,
            payload=payload,
            timestamp=0,
        )
        self._messages.append(message)

    async def broadcast(self, topic: str, message: Message):
        """Broadcast message to topic."""
        self._messages.append(message)

    async def subscribe(self, topic: str, callback):
        """Subscribe to topic."""
        self._callbacks[topic] = callback

    async def receive(self, timeout_ms: int = 1000):
        """Receive message from queue."""
        if self._messages:
            return self._messages.pop(0)
        return None


class TestAgentCoordinator:
    """Test AgentCoordinator use case."""

    @pytest.mark.asyncio
    async def test_delegate_task_no_capable_agents(self):
        """Test task delegation with no capable agents."""
        agent_repo = InMemoryAgentRepository()
        task_repo = InMemoryTaskRepository()
        comm_port = InMemoryCommunicationPort()

        coordinator = AgentCoordinator(tenant_id="test_tenant", 
            agent_repository=agent_repo,
            task_repository=task_repo,
            communication_port=comm_port,
        )

        task = Task(description="Test task")
        result = await coordinator.delegate_task(task, "nonexistent_capability")
        assert result is None

    @pytest.mark.asyncio
    async def test_delegate_task_success(self):
        """Test successful task delegation."""
        capability = AgentCapability(
            name="test_capability",
            description="Test capability",
            input_schema={"type": "string"},
        )

        agent = Agent(
            identity=AgentIdentity(
                name="test_agent",
                version="1.0.0",
                capabilities=[capability],
            ),
            status=AgentStatus.READY,
        )

        agent_repo = InMemoryAgentRepository()
        task_repo = InMemoryTaskRepository()
        comm_port = InMemoryCommunicationPort()

        await agent_repo.save(agent)

        coordinator = AgentCoordinator(tenant_id="test_tenant", 
            agent_repository=agent_repo,
            task_repository=task_repo,
            communication_port=comm_port,
        )

        task = Task(description="Test task")
        result = await coordinator.delegate_task(task, "test_capability")

        assert result is not None
        assert result.identity.name == "test_agent"


class TestTaskOrchestrator:
    """Test TaskOrchestrator use case."""

    @pytest.mark.asyncio
    async def test_submit_task(self):
        """Test task submission."""
        task_repo = InMemoryTaskRepository()
        state_repo = InMemoryStateRepository()

        orchestrator = TaskOrchestrator(
            task_repository=task_repo,
            state_repository=state_repo,
        )

        task = await orchestrator.submit_task(
            description="Test task",
            created_by=uuid4(),
        )

        assert task.description == "Test task"
        assert task.lifecycle == TaskLifecycle.INPUT_REQUIRED

    @pytest.mark.asyncio
    async def test_execute_task_not_implemented(self):
        """Test task execution (not implemented yet)."""
        task_repo = InMemoryTaskRepository()
        state_repo = InMemoryStateRepository()

        orchestrator = TaskOrchestrator(
            task_repository=task_repo,
            state_repository=state_repo,
        )

        task = Task(description="Test task")
        created_by = uuid4()
        agent_id = uuid4()

        submitted_task = await orchestrator.submit_task(
            description="Test task",
            created_by=created_by,
        )

        # Execute task and verify result
        result = await orchestrator.execute_task(
            task=submitted_task,
            agent_id=agent_id,
        )

        # Verify result structure
        assert result.success is True
        assert result.output is not None
        assert "description" in result.output
        assert "agent_id" in result.metrics


class TestContextManager:
    """Test ContextManager use case."""

    @pytest.mark.asyncio
    async def test_get_or_create_context_new(self):
        """Test creating new context."""
        state_repo = InMemoryStateRepository()

        context_manager = ContextManager(state_repository=state_repo)

        conversation_id = uuid4()
        agent_id = uuid4()

        context = await context_manager.get_or_create_context(
            conversation_id=conversation_id,
            agent_id=agent_id,
        )

        assert context.conversation_id == conversation_id
        assert context.agent_id == agent_id

    @pytest.mark.asyncio
    async def test_get_or_create_context_new(self):
        """Test creating new context."""
        state_repo = InMemoryStateRepository()
        
        context_manager = ContextManager(
            tenant_id="test_tenant",
            state_repository=state_repo,
        )
        
        conversation_id = uuid4()
        agent_id = uuid4()
        
        context = await context_manager.get_or_create_context(
            conversation_id=conversation_id,
            agent_id=agent_id,
            tenant_context=None,  # Simplified
        )
        
        assert context.conversation_id == conversation_id
        assert context.agent_id == agent_id
    
    @pytest.mark.asyncio
    async def test_rehydrate_state_not_found(self):
        """Test rehydration with non-existent message."""
        state_repo = InMemoryStateRepository()
        
        context_manager = ContextManager(
            tenant_id="test_tenant",
            state_repository=state_repo,
        )
        
        message_id = uuid4()
        
        context = await context_manager.rehydrate_state(message_id, tenant_context=None)
        
        assert context is None
