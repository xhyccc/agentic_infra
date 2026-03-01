"""Ablation studies for Agentic AI Framework.

Tests the impact of individual components by removing/adding them.
"""

import asyncio
import time
from pathlib import Path
import sys

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))


async def benchmark_without_state_rehydration():
    """Test Titan Mode without state rehydration."""
    from adapters.trading.titan_mode import TitanModeAgent
    from core.application.usecases import AgentCoordinator, TaskOrchestrator
    from infrastructure.dataplane.mock_redpanda import (
        InMemoryAgentRepository, InMemoryTaskRepository, InMemoryCommunicationPort
    )

    agent_repo = InMemoryAgentRepository()
    task_repo = InMemoryTaskRepository()
    comm_port = InMemoryCommunicationPort()

    coordinator = AgentCoordinator(
        agent_repository=agent_repo,
        task_repository=task_repo,
        communication_port=comm_port,
    )

    orchestrator = TaskOrchestrator(
        task_repository=task_repo,
        state_repository=None,  # No state management
    )

    agent = TitanModeAgent(
        agent_id="test-agent-1",
        coordinator=coordinator,
        orchestrator=orchestrator,
    )

    # Simulate tick processing
    start = time.perf_counter()
    iterations = 100

    for i in range(iterations):
        from adapters.trading.titan_mode import TickData, TradeDecision
        tick = TickData(
            symbol="AAPL",
            price=150.25 + (i % 10) * 0.1,
            volume=1000 + i * 10,
            timestamp=time.time(),
            bid=150.24 + (i % 10) * 0.1,
            ask=150.26 + (i % 10) * 0.1,
        )

        await agent.process_tick(tick)

    elapsed = time.perf_counter() - start
    avg_time_ms = (elapsed / iterations) * 1000

    return {
        "test": "Without State Rehydration",
        "iterations": iterations,
        "avg_time_ms": avg_time_ms,
        "total_time_ms": elapsed * 1000,
    }


async def benchmark_with_state_rehydration():
    """Test Titan Mode with state rehydration."""
    from adapters.trading.titan_mode import TitanModeAgent
    from core.application.usecases import AgentCoordinator, TaskOrchestrator, ContextManager
    from infrastructure.dataplane.mock_redpanda import (
        InMemoryAgentRepository, InMemoryTaskRepository, InMemoryCommunicationPort
    )
    from infrastructure.state.in_memory_state_repository import InMemoryStateRepository

    agent_repo = InMemoryAgentRepository()
    task_repo = InMemoryTaskRepository()
    comm_port = InMemoryCommunicationPort()
    state_repo = InMemoryStateRepository()

    coordinator = AgentCoordinator(
        agent_repository=agent_repo,
        task_repository=task_repo,
        communication_port=comm_port,
    )

    orchestrator = TaskOrchestrator(
        task_repository=task_repo,
        state_repository=state_repo,  # With state management
    )

    context_manager = ContextManager(state_repository=state_repo)

    agent = TitanModeAgent(
        agent_id="test-agent-2",
        coordinator=coordinator,
        orchestrator=orchestrator,
    )

    # Simulate tick processing
    start = time.perf_counter()
    iterations = 100

    for i in range(iterations):
        from adapters.trading.titan_mode import TickData, TradeDecision
        tick = TickData(
            symbol="AAPL",
            price=150.25 + (i % 10) * 0.1,
            volume=1000 + i * 10,
            timestamp=time.time(),
            bid=150.24 + (i % 10) * 0.1,
            ask=150.26 + (i % 10) * 0.1,
        )

        await agent.process_tick(tick)

        # Trigger state rehydration
        if i % 10 == 0:
            context = await context_manager.get_or_create_context(
                conversation_id=f"conv-{i}",
                agent_id=agent.identity.agent_id,
            )

    elapsed = time.perf_counter() - start
    avg_time_ms = (elapsed / iterations) * 1000

    return {
        "test": "With State Rehydration",
        "iterations": iterations,
        "avg_time_ms": avg_time_ms,
        "total_time_ms": elapsed * 1000,
    }


async def benchmark_without_redpanda():
    """Test Titan Mode without Redpanda transcript logging."""
    from adapters.trading.titan_mode import TitanModeAgent
    from core.application.usecases import AgentCoordinator, TaskOrchestrator
    from infrastructure.dataplane.mock_redpanda import (
        InMemoryAgentRepository, InMemoryTaskRepository
    )

    agent_repo = InMemoryAgentRepository()
    task_repo = InMemoryTaskRepository()

    coordinator = AgentCoordinator(
        agent_repository=agent_repo,
        task_repository=task_repo,
        communication_port=None,  # No Redpanda
    )

    orchestrator = TaskOrchestrator(
        task_repository=task_repo,
        state_repository=None,
    )

    agent = TitanModeAgent(
        agent_id="test-agent-3",
        coordinator=coordinator,
        orchestrator=orchestrator,
    )

    # Simulate tick processing
    start = time.perf_counter()
    iterations = 100

    for i in range(iterations):
        from adapters.trading.titan_mode import TickData, TradeDecision
        tick = TickData(
            symbol="AAPL",
            price=150.25 + (i % 10) * 0.1,
            volume=1000 + i * 10,
            timestamp=time.time(),
            bid=150.24 + (i % 10) * 0.1,
            ask=150.26 + (i % 10) * 0.1,
        )

        await agent.process_tick(tick)

    elapsed = time.perf_counter() - start
    avg_time_ms = (elapsed / iterations) * 1000

    return {
        "test": "Without Redpanda",
        "iterations": iterations,
        "avg_time_ms": avg_time_ms,
        "total_time_ms": elapsed * 1000,
    }


async def main():
    """Run all ablation studies."""
    print("=" * 70)
    print("Ablation Studies - Titan Mode")
    print("=" * 70)

    results = []

    # Benchmark 1: Without state rehydration
    result1 = await benchmark_without_state_rehydration()
    results.append(result1)
    print(f"✓ {result1['test']}: {result1['avg_time_ms']:.2f}ms avg")

    # Benchmark 2: With state rehydration
    result2 = await benchmark_with_state_rehydration()
    results.append(result2)
    print(f"✓ {result2['test']}: {result2['avg_time_ms']:.2f}ms avg")

    # Benchmark 3: Without Redpanda
    result3 = await benchmark_without_redpanda()
    results.append(result3)
    print(f"✓ {result3['test']}: {result3['avg_time_ms']:.2f}ms avg")

    # Compare results
    print("\nComparison:")
    print(f"  Without State Rehydration: {results[0]['avg_time_ms']:.2f}ms")
    print(f"  With State Rehydration:    {results[1]['avg_time_ms']:.2f}ms")
    print(f"  Overhead:              {(results[1]['avg_time_ms'] / results[0]['avg_time_ms'] - 1) * 100:.2f}%")

    print(f"  Without Redpanda:         {results[2]['avg_time_ms']:.2f}ms")
    print(f"  With Redpanda:           {results[2]['avg_time_ms']:.2f}ms")
    overhead = (results[2]['avg_time_ms'] / results[2]['avg_time_ms'] - 1) * 100
    print(f"  Overhead:               {overhead:.2f}%")

    print("\n" + "=" * 70)
    print("Ablation studies complete!")


if __name__ == "__main__":
    asyncio.run(main())
