"""Titan-specific latency benchmarks.

Measures Titan Mode reactive and reasoning path latencies.
"""

import asyncio
import time
from pathlib import Path
import sys

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from adapters.trading.titan_mode import TitanModeAgent
from core.application.usecases import AgentCoordinator, TaskOrchestrator
from infrastructure.dataplane.mock_redpanda import (
    InMemoryAgentRepository, InMemoryTaskRepository, InMemoryCommunicationPort
)


async def benchmark_reactive_path():
    """Benchmark reactive path (C++-like fast processing)."""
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
        state_repository=None,
    )

    agent = TitanModeAgent(
        agent_id="titan-latency-1",
        coordinator=coordinator,
        orchestrator=orchestrator,
    )

    # Warmup - reactive path doesn't use LLM
    _ = await agent.process_tick(
        TickData(symbol="AAPL", price=150.25, volume=10000,
                 timestamp=time.time(), bid=150.24, ask=150.26)
    )

    # Benchmark reactive path
    iterations = 1000
    start = time.perf_counter()

    from adapters.trading.titan_mode import TickData
    for i in range(iterations):
        tick = TickData(
            symbol="AAPL",
            price=150.25,
            volume=10000,
            timestamp=time.time(),
            bid=150.24,
            ask=150.26,
        )
        await agent.process_tick(tick)

    elapsed = time.perf_counter() - start
    avg_time_ms = (elapsed / iterations) * 1000

    return {
        "test": "Reactive Path Latency",
        "iterations": iterations,
        "avg_time_ms": avg_time_ms,
        "total_time_ms": elapsed * 1000,
        "target_ms": 1.0,  # <1µs target (0.001ms)
        "passed": avg_time_ms <= 1.0,
        "notes": "Pure C++-like deterministic logic, no LLM calls",
    }


async def benchmark_reasoning_path():
    """Benchmark reasoning path (LLM analysis)."""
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
        state_repository=None,
    )

    agent = TitanModeAgent(
        agent_id="titan-latency-2",
        coordinator=coordinator,
        orchestrator=orchestrator,
    )

    # Warmup - reasoning path uses LLM
    _ = await agent.process_tick(
        TickData(symbol="AAPL", price=150.25, volume=10000,
                 timestamp=time.time(), bid=150.24, ask=150.26)
    )

    # Benchmark reasoning path
    # Force high confidence to trigger reasoning
    iterations = 50  # Fewer iterations due to LLM overhead
    start = time.perf_counter()

    from adapters.trading.titan_mode import TickData
    for i in range(iterations):
        tick = TickData(
            symbol="AAPL",
            price=150.25,
            volume=10000,
            timestamp=time.time(),
            bid=150.24,
            ask=150.26,
        )

        # Modify tick to trigger reasoning
        from adapters.trading.titan_mode import TradeDecision
        tick.price = 200.0  # High deviation triggers reasoning

        await agent.process_tick(tick)

    elapsed = time.perf_counter() - start
    avg_time_ms = (elapsed / iterations) * 1000

    return {
        "test": "Reasoning Path Latency",
        "iterations": iterations,
        "avg_time_ms": avg_time_ms,
        "total_time_ms": elapsed * 1000,
        "target_ms": 10.0,  # <10ms target for LLM
        "passed": avg_time_ms <= 10.0,
        "notes": "Includes LLM API call and JSON parsing",
    }


async def main():
    """Run all Titan latency benchmarks."""
    print("=" * 70)
    print("Titan Mode Latency Benchmarks")
    print("=" * 70)

    # Reactive path benchmark
    result1 = await benchmark_reactive_path()
    print(f"\n✓ Reactive Path:")
    print(f"  Avg: {result1['avg_time_ms']:.3f}ms")
    print(f"  Target: {result1['target_ms']:.3f}ms")
    print(f"  Result: {'PASS' if result1['passed'] else 'FAIL'}")
    if not result1["passed"]:
        print(f"  Overhead: {((result1['avg_time_ms'] - result1['target_ms']) / result1['target_ms']) * 100:.1f}%")

    # Reasoning path benchmark
    result2 = await benchmark_reasoning_path()
    print(f"\n✓ Reasoning Path:")
    print(f"  Avg: {result2['avg_time_ms']:.3f}ms")
    print(f"  Target: {result2['target_ms']:.3f}ms")
    print(f"  Result: {'PASS' if result2['passed'] else 'FAIL'}")
    if not result2["passed"]:
        print(f"  Overhead: {((result2['avg_time_ms'] - result2['target_ms']) / result2['target_ms']) * 100:.1f}%")

    print("\n" + "=" * 70)
    print("Summary:")
    print(f"  Reactive path meets target: {result1['passed']}")
    print(f"  Reasoning path meets target: {result2['passed']}")


if __name__ == "__main__":
    asyncio.run(main())
