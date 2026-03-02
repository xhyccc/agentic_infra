"""Tests for ResQConnect disaster response."""

import pytest
import pytest_asyncio
import asyncio
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from uuid import uuid4, UUID

from adapters.disaster.resqconnect import (
    DisasterEvent,
    DisasterSeverity,
    DisasterType,
    MetadataExtractionAgent,
    QueryRefinementAgent,
    PlanGenerationAgent,
    ResourceRequest,
    ResQConnectMCPServer,
)
from core.application.usecases import AgentCoordinator, TaskOrchestrator, ContextManager
from core.application.ports import (
    AgentRepository, TaskRepository, StateRepository, CommunicationPort,
)
from core.domain import (
    Agent, AgentCapability, AgentStatus,
    Task, TaskResult, TaskExecution, TaskLifecycle,
    ConversationContext, ExecutionState, SessionRehydration,
    Message, MessageType,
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
        message = Message(
            role="system",
            content=str(payload),
            metadata={
                "message_id": str(uuid4()),
                "sender_id": "system",
                "receiver_id": agent_id,
                "type": "tool_invocation",
                "payload": payload,
            }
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


class TestDisasterEvent:
    """Test DisasterEvent dataclass."""

    def test_disaster_event_creation(self):
        """Test disaster event initialization."""
        event = DisasterEvent(
            event_id="test-event-id",
            disaster_type=DisasterType.EARTHQUAKE,
            severity=DisasterSeverity.CRITICAL,
            location={"lat": 37.7749, "lon": -122.4194},
            timestamp=1234567890,
            description="Test earthquake",
            affected_population=1000,
            reported_by="citizen",
        )

        assert event.event_id == "test-event-id"
        assert event.disaster_type == DisasterType.EARTHQUAKE
        assert event.severity == DisasterSeverity.CRITICAL


@pytest_asyncio.fixture
async def metadata_agent():
    """Create metadata extraction agent with repos."""
    agent_repo = InMemoryAgentRepository()
    task_repo = InMemoryTaskRepository()
    comm_port = InMemoryCommunicationPort()
    coord = AgentCoordinator(
        tenant_id="test_tenant",
        agent_repository=agent_repo,
        task_repository=task_repo,
        state_repository=InMemoryStateRepository(),
        communication_port=comm_port,
    )
    orchestrator = TaskOrchestrator(
        task_repository=task_repo,
        state_repository=InMemoryStateRepository(),
    )

    return MetadataExtractionAgent(
        coordinator=coord,
        orchestrator=orchestrator,
    )


@pytest_asyncio.fixture
async def query_agent():
    """Create query refinement agent with repos."""
    agent_repo = InMemoryAgentRepository()
    task_repo = InMemoryTaskRepository()
    comm_port = InMemoryCommunicationPort()
    coord = AgentCoordinator(
        tenant_id="test_tenant",
        agent_repository=agent_repo,
        task_repository=task_repo,
        state_repository=InMemoryStateRepository(),
        communication_port=comm_port,
    )
    orchestrator = TaskOrchestrator(
        task_repository=task_repo,
        state_repository=InMemoryStateRepository(),
    )

    return QueryRefinementAgent(
        coordinator=coord,
        orchestrator=orchestrator,
    )


@pytest_asyncio.fixture
async def plan_agent():
    """Create plan generation agent with repos."""
    agent_repo = InMemoryAgentRepository()
    task_repo = InMemoryTaskRepository()
    comm_port = InMemoryCommunicationPort()
    coord = AgentCoordinator(
        tenant_id="test_tenant",
        agent_repository=agent_repo,
        task_repository=task_repo,
        state_repository=InMemoryStateRepository(),
        communication_port=comm_port,
    )
    orchestrator = TaskOrchestrator(
        task_repository=task_repo,
        state_repository=InMemoryStateRepository(),
    )
    context_manager = ContextManager(
        tenant_id="test_tenant",
        state_repository=InMemoryStateRepository(),
    )

    return PlanGenerationAgent(
        coordinator=coord,
        orchestrator=orchestrator,
        context_manager=context_manager,
    )


class TestMetadataExtractionAgent:
    """Test metadata extraction agent."""

    @pytest.mark.asyncio
    async def test_extract_from_report(self, metadata_agent):
        """Test extracting metadata from report."""
        report_text = "Severe earthquake in San Francisco with multiple injuries reported."

        event = await metadata_agent.extract_from_report(report_text)

        assert event.disaster_type == DisasterType.EARTHQUAKE
        assert event.severity in [DisasterSeverity.CRITICAL, DisasterSeverity.HIGH]
        assert event.description == report_text

    @pytest.mark.asyncio
    async def test_classify_disaster_type(self, metadata_agent):
        """Test disaster type classification."""
        test_cases = [
            ("major earthquake detected", DisasterType.EARTHQUAKE),
            ("flash flooding in area", DisasterType.FLOOD),
            ("wildfire spreading", DisasterType.FIRE),
            ("chemical leak reported", DisasterType.CHEMICAL),
            ("biological hazard", DisasterType.BIOLOGICAL),
        ]

        for text, expected_type in test_cases:
            result = metadata_agent._classify_disaster_type(text)
            assert result == expected_type

    @pytest.mark.asyncio
    async def test_classify_severity(self, metadata_agent):
        """Test severity classification."""
        test_cases = [
            ("fatal incident with deaths", DisasterSeverity.CRITICAL),
            ("severe injuries reported", DisasterSeverity.HIGH),
            ("moderate damage", DisasterSeverity.MODERATE),
            ("minor incident", DisasterSeverity.LOW),
        ]

        for text, expected_severity in test_cases:
            result = metadata_agent._classify_severity(text)
            assert result == expected_severity


class TestQueryRefinementAgent:
    """Test query refinement agent."""

    @pytest.mark.asyncio
    async def test_refine_query(self, query_agent):
        """Test query refinement."""
        query = "Send help for earthquake"
        context = {"location": "San Francisco"}

        result = await query_agent.refine(query, context)

        assert "refined_query" in result
        assert "resource_estimate" in result
        assert isinstance(result["resource_estimate"], list)


class TestPlanGenerationAgent:
    """Test plan generation agent."""

    @pytest.mark.asyncio
    async def test_generate_plan(self, plan_agent):
        """Test disaster plan generation."""
        event = DisasterEvent(
            event_id="test-event",
            disaster_type=DisasterType.EARTHQUAKE,
            severity=DisasterSeverity.CRITICAL,
            location={"lat": 37.7749, "lon": -122.4194},
            timestamp=0,
            description="Test event",
            affected_population=1000,
            reported_by="citizen",
        )

        resource_requests = [
            ResourceRequest(
                resource_type="emergency_personnel",
                quantity=50,
                priority=1,
                requested_by="system",
            ),
        ]

        plan = await plan_agent.generate_plan(
            disaster_event=event,
            resource_requests=resource_requests,
            conversation_id=str(uuid4()),
        )

        assert "plan_id" in plan
        assert "phases" in plan
        assert len(plan["phases"]) >= 3

    @pytest.mark.asyncio
    async def test_evaluate_plan_quality(self, plan_agent):
        """Test plan quality evaluation."""
        # High-quality plan
        plan = {
            "phases": [
                {"phase_id": 1, "name": "Phase 1"},
                {"phase_id": 2, "name": "Phase 2"},
                {"phase_id": 3, "name": "Phase 3"},
            ],
            "resource_allocation": {
                "personnel": {"allocated": 40, "requested": 50},
            },
            "severity": "critical",
            "timeline": {"start_time": 0},
            "estimated_completion": 3600,
        }

        quality = plan_agent._evaluate_plan_quality(plan)

        assert quality >= 0.8

        # Low-quality plan
        plan_low = {
            "phases": [
                {"phase_id": 1, "name": "Phase 1"},
            ],
            "resource_allocation": {},
            "severity": "low",
        }

        quality_low = plan_agent._evaluate_plan_quality(plan_low)

        assert quality_low < quality


class TestResQConnectMCPServer:
    """Test ResQConnect MCP server."""

    def test_server_initialization(self):
        """Test MCP server initialization."""
        server = ResQConnectMCPServer()

        assert server.server_name == "resqconnect-mcp"
        assert server.version == "1.0.0"
        assert len(server.tools) == 3

    @pytest.mark.asyncio
    async def test_submit_disaster_report_tool(self):
        """Test disaster report submission tool."""
        server = ResQConnectMCPServer()

        result = await server._submit_disaster_report_impl({
            "report_text": "Test report",
            "reporter_id": "user123",
            "location": "San Francisco",
        })

        assert "status" in result
        assert result["status"] == "submitted"

    @pytest.mark.asyncio
    async def test_query_response_plan_tool(self):
        """Test response plan query tool."""
        server = ResQConnectMCPServer()

        result = await server._query_response_plan_impl({
            "conversation_id": "test-conv-123",
        })

        assert "plan_status" in result

    @pytest.mark.asyncio
    async def test_request_resources_tool(self):
        """Test resource request tool."""
        server = ResQConnectMCPServer()

        result = await server._request_resources_impl({
            "resource_type": "medical_supplies",
            "quantity": 100,
            "priority": 1,
        })

        assert "request_id" in result
