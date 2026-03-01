"""Component benchmark: Titan Mode without state rehydration.

Tests Titan Mode performance with and without state management to measure overhead.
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


async def benchmark_without_state():
    """Benchmark Titan Mode without state rehydration."""
    from adapters.trading.titan_mode import TickData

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

    # Warmup
    _ = await agent.process_tick(
        TickData(
            symbol="AAPL",
            price=150.25,
            volume=10000,
            timestamp=time.time(),
            bid=150.24,
            ask=150.26,
        )
    )

    # Benchmark
    iterations = 100
    start = time.perf_counter()

    for i in range(iterations):
        tick = TickData(
            symbol="AAPL",
            price=150.25 + (i % 10) * 0.1,
            volume=10000 + i * 10,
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
        "target_ms": 10.0,  # Titan Mode target
        "passed": avg_time_ms <= 10.0,
    }


async def main():
    """Run benchmark and print results."""
    result = await benchmark_without_state()

    print("=" * 70)
    print("Titan Mode Benchmark - Without State Rehydration")
    print("=" * 70)
    print(f"Iterations: {result['iterations']}")
    print(f"Average Latency: {result['avg_time_ms']:.2f}ms")
    print(f"Total Time: {result['total_time_ms']:.2f}ms")
    print(f"Target: {result['target_ms']:.1f}ms")
    print(f"Result: {'PASS' if result['passed'] else 'FAIL'}")
    print(f"\nPercentage of Target: {(result['avg_time_ms'] / result['target_ms']) * 100:.1f}%")

    if not result["passed"]:
        print(f"\n⚠️  Overhead: {((result['avg_time_ms'] - result['target_ms']) / result['target_ms']) * 100:.1f}% over target")


if __name__ == "__main__":
    asyncio.run(main())
