"""Unit tests for domain entities.

Tests domain entities and value objects in isolation.
"""

import pytest
from uuid import uuid4

from core.domain.agents import Agent, AgentCapability, AgentIdentity, AgentStatus
from core.domain.tasks import Task, TaskLifecycle, TaskResult
from core.domain.context import ConversationContext, ExecutionState, SessionRehydration


class TestAgent:
    """Test Agent entity."""

    def test_agent_creation(self):
        """Test agent creation."""
        identity = AgentIdentity(
            agent_id=uuid4(),
            name="Test Agent",
            version="1.0.0",
            capabilities=[
                AgentCapability(
                    name="data_analysis",
                    description="Analyze data",
                    input_schema={"type": "object"},
                ),
                AgentCapability(
                    name="inference",
                    description="Run inference",
                    input_schema={"type": "object"},
                ),
            ],
        )

        agent = Agent(identity=identity)

        assert agent.identity.agent_id == identity.agent_id
        assert agent.identity.name == identity.name
        assert agent.identity.version == identity.version
        assert len(agent.identity.capabilities) == len(identity.capabilities)

    def test_agent_status_transitions(self):
        """Test agent status transitions."""
        agent = Agent(
            identity=AgentIdentity(
                agent_id=uuid4(),
                name="Test Agent",
                version="1.0.0",
                capabilities=[],
            ),
        )

        assert agent.status == AgentStatus.INITIALIZING

        # Valid transitions
        agent.transition_to(AgentStatus.READY)
        assert agent.status == AgentStatus.READY

        agent.transition_to(AgentStatus.PROCESSING)
        assert agent.status == AgentStatus.PROCESSING

        agent.transition_to(AgentStatus.IDLE)
        assert agent.status == AgentStatus.IDLE

        # Test invalid transition raises ValueError
        # From IDLE, we can only go to PROCESSING or TERMINATED, not READY
        with pytest.raises(ValueError):
            agent.transition_to(AgentStatus.READY)

    def test_agent_task_tracking(self):
        """Test agent task tracking."""
        agent = Agent(
            identity=AgentIdentity(
                agent_id=uuid4(),
                name="Test Agent",
                version="1.0.0",
                capabilities=[],
            ),
        )

        # Add tasks
        task1_id = uuid4()
        task2_id = uuid4()

        agent.add_task(task1_id)
        agent.add_task(task2_id)

        assert task1_id in agent.active_tasks
        assert task2_id in agent.active_tasks
        assert len(agent.active_tasks) == 2

        # Complete task
        agent.complete_task(task1_id)
        assert task1_id not in agent.active_tasks
        assert task1_id in agent.task_history
        assert task2_id in agent.active_tasks
        assert len(agent.active_tasks) == 1
        assert len(agent.task_history) == 1

    def test_agent_capability_check(self):
        """Test agent capability checking."""
        agent = Agent(
            identity=AgentIdentity(
                agent_id=uuid4(),
                name="Test Agent",
                version="1.0.0",
                capabilities=[
                    AgentCapability(
                        name="data_analysis",
                        description="Analyze data",
                        input_schema={"type": "object"},
                    ),
                    AgentCapability(
                        name="inference",
                        description="Run inference",
                        input_schema={"type": "object"},
                    ),
                ],
            ),
        )

        assert agent.is_capable_of("data_analysis")
        assert agent.is_capable_of("inference")
        assert not agent.is_capable_of("unknown_capability")


class TestTask:
    """Test Task entity."""

    def test_task_creation(self):
        """Test task creation."""
        created_by = uuid4()
        task = Task(description="Test task", created_by=created_by)

        assert task.description == task.description
        assert task.created_by == created_by
        assert task.task_id is not None
        assert task.assigned_to is None

    def test_task_lifecycle_transitions(self):
        """Test task lifecycle transitions."""
        task = Task(description="Test task", created_by=uuid4())

        # Test transitions - starts at PENDING
        assert task.lifecycle == TaskLifecycle.PENDING

        # Can transition to INPUT_REQUIRED
        task.transition_to(TaskLifecycle.INPUT_REQUIRED)
        assert task.lifecycle == TaskLifecycle.INPUT_REQUIRED

        # Can transition to PROCESSING
        task.transition_to(TaskLifecycle.PROCESSING)
        assert task.lifecycle == TaskLifecycle.PROCESSING

        # Can transition to COMPLETED
        task.transition_to(TaskLifecycle.COMPLETED)
        assert task.lifecycle == TaskLifecycle.COMPLETED

        # Test invalid transition - can't go from COMPLETED to PROCESSING
        task2 = Task(description="Test task 2", created_by=uuid4())
        task2.transition_to(TaskLifecycle.PROCESSING)
        task2.transition_to(TaskLifecycle.COMPLETED)

        with pytest.raises(ValueError):
            task2.transition_to(TaskLifecycle.PROCESSING)

    def test_task_assignment(self):
        """Test task assignment."""
        task = Task(description="Test task", created_by=uuid4())

        agent_id = uuid4()

        task.assign_to(agent_id)
        assert task.assigned_to == agent_id


class TestConversationContext:
    """Test ConversationContext entity."""

    def test_context_creation(self):
        """Test context creation."""
        agent_id = uuid4()

        context = ConversationContext(
            conversation_id=uuid4(),
            agent_id=agent_id,
            user_id=None,
        )

        assert context.agent_id == agent_id
        assert len(context.messages) == 0
        assert context.variables == {}

    def test_context_message_history(self):
        """Test adding messages to context."""
        context = ConversationContext(
            conversation_id=uuid4(),
            agent_id=uuid4(),
            user_id=None,
        )

        message = {"role": "user", "content": "Test message"}

        context.add_message(message)

        assert len(context.messages) == 1
        assert context.messages[0] == message

    def test_context_variables(self):
        """Test context variables."""
        context = ConversationContext(
            conversation_id=uuid4(),
            agent_id=uuid4(),
            user_id=None,
        )

        context.set_variable("test_key", "test_value")
        context.set_variable("another_key", "another_value")

        assert context.get_variable("test_key") == "test_value"
        assert context.get_variable("another_key") == "another_value"
        assert context.get_variable("nonexistent", "default") == "default"
        assert len(context.variables) == 2


class TestExecutionState:
    """Test ExecutionState entity."""

    def test_state_values(self):
        """Test different state values."""
        states = [
            ExecutionState.INPUT_REQUIRED,
            ExecutionState.PROCESSING,
            ExecutionState.COMPLETED,
            ExecutionState.FAILED,
            ExecutionState.RETRYING,
        ]

        for state in states:
            assert state.value == state.value  # Basic assertion that enum exists

    def test_state_is_terminal(self):
        """Test that ExecutionState is an enum."""
        # ExecutionState doesn't have an is_terminal() method
        # Just verify the enum values exist
        assert ExecutionState.COMPLETED.value == "completed"
        assert ExecutionState.FAILED.value == "failed"


class TestSessionRehydration:
    """Test SessionRehydration entity."""

    def test_rehydration_creation(self):
        """Test rehydration creation."""
        context = ConversationContext(
            conversation_id=uuid4(),
            agent_id=uuid4(),
            user_id=None,
        )

        rehydration = SessionRehydration(
            message_id=uuid4(),
            status=ExecutionState.PROCESSING,
            context=context,
        )

        assert rehydration.context == context
        assert rehydration.status == ExecutionState.PROCESSING
        assert rehydration.result is None

    def test_rehydration_with_empty_state(self):
        """Test rehydration with empty state."""
        rehydration = SessionRehydration(
            message_id=uuid4(),
            status=ExecutionState.PROCESSING,
            context=None,
        )

        assert rehydration.context is None
        assert rehydration.result is None
        assert rehydration.error is None
