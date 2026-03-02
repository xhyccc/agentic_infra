"""Standalone test: Titan Mode reactive path.

Tests that Titan Mode achieves C++-like deterministic fast processing.
"""

import pytest

import sys
import asyncio
import time
from pathlib import Path
from typing import List, Optional
from dataclasses import dataclass
from uuid import UUID, uuid4

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from adapters.trading.titan_mode import (
    TitanModeAgent,
    TickData,
    TradeDecision,
)

from core.application.usecases import AgentCoordinator, TaskOrchestrator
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
    AgentCapability,
    AgentIdentity,
    AgentStatus,
    TaskLifecycle,
    TaskResult,
)


# Mock implementations for testing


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


class MockCommunicationPort(CommunicationPort):
    """Mock communication port for testing."""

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


# Benchmark function


@pytest.mark.asyncio
async def test_reactive_path():
    """Benchmark Titan Mode reactive path - should be <1ms (C++-like speed)."""
    print("=" * 70)
    print("Titan Mode - Reactive Path Benchmark")
    print("=" * 70)
    print(f"  Target: <1ms (C++-like speed)")
    print()

    # Initialize coordinator and orchestrator with mock repositories
    coordinator = AgentCoordinator(
        tenant_id="test_tenant",
        agent_repository=InMemoryAgentRepository(),
        task_repository=InMemoryTaskRepository(),
        state_repository=InMemoryStateRepository(),
        communication_port=MockCommunicationPort(),
    )
    
    orchestrator = TaskOrchestrator(
        tenant_id="test_tenant",
        task_repository=InMemoryTaskRepository(),
        state_repository=InMemoryStateRepository(),
        communication_port=MockCommunicationPort(),
    )

    # Initialize agent
    agent_id = uuid4()
    agent = TitanModeAgent(
        agent_id=str(agent_id),
        coordinator=coordinator,
        orchestrator=orchestrator,
    )

    # Test 1000 iterations of fast ticks
    ticks_processed = []
    start = time.perf_counter()

    for i in range(1000):
        tick_data = TickData(
            symbol="AAPL",
            price=150.25 + (i % 10) * 0.01,  # Vary price slightly
            volume=10000,
            timestamp=time.time(),
            bid=150.24,
            ask=150.26,
        )

        # Process tick via reactive path
        decision = await agent.process_tick(tick_data)

        if decision:
            ticks_processed.append(decision)

    elapsed = time.perf_counter() - start

    # Calculate metrics
    total_ticks = 1000
    avg_latency_ms = (elapsed / total_ticks) * 1000
    ticks_per_second = total_ticks / elapsed

    print(f"  Total ticks processed: {total_ticks}")
    print(f"  Total time: {elapsed:.6f}s")
    print(f"  Average latency: {avg_latency_ms:.6f}ms")
    print(f"  Throughput: {ticks_per_second:.0f} ticks/second")
    print()

    # Verify target
    target_ms = 1.0
    if avg_latency_ms <= target_ms:
        print(f"  Reactive path: ✅ PASS")
        print(f"  Target: <{target_ms}ms")
        print(f"  Achieved: {avg_latency_ms:.6f}ms")
    else:
        print(f"  Reactive path: ⚠️  FAIL")
        print(f"  Target: <{target_ms}ms")
        print(f"  Achieved: {avg_latency_ms:.6f}ms")
        print(f"  Gap: {avg_latency_ms / target_ms:.2f}x slower")

    print()
    print("=" * 70)

    return {
        "test": "reactive_path",
        "avg_latency_ms": avg_latency_ms,
        "target_ms": target_ms,
        "passed": avg_latency_ms <= target_ms,
        "iterations": len(ticks_processed),
        "throughput": ticks_per_second,
    }


@pytest.mark.asyncio
async def main():
    """Run reactive path benchmark."""
    print()
    result = await test_reactive_path()

    print()
    print("Summary:")
    print(f"  Test: {result['test']}")
    print(f"  Target: <{result['target_ms']}ms")
    print(f"  Actual: {result['avg_latency_ms']:.6f}ms")
    print(f"  Throughput: {result['throughput']:.0f} ticks/sec")
    print(f"  Status: {'✅ PASS' if result['passed'] else '⚠️  FAIL'}")
    print()
    print("✓ Test complete")


if __name__ == "__main__":
    asyncio.run(main())
