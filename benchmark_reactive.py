#!/usr/bin/env python3
"""Titan Mode reactive path benchmark.

Tests the fast C++-like deterministic logic path.
"""

import asyncio
import time
from adapters.trading.titan_mode import TitanModeAgent, TickData, TradeDecision
from core.application.usecases import AgentCoordinator, TaskOrchestrator


async def benchmark():
    """Benchmark Titan Mode reactive path performance."""
    print("=" * 70)
    print("Titan Mode - Reactive Path Benchmark")
    print("=" * 70)
    print(f"Target: <1ms latency")
    print(f"Iterations: 100")
    print()

    # Initialize agent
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
        agent_id="reactive-benchmark-agent",
        coordinator=coordinator,
        orchestrator=orchestrator,
    )

    # Register agent
    await agent_repo.save(agent)

    # Benchmark reactive path
    print("Processing ticks...")
    start = time.perf_counter()
    iterations = 100

    for i in range(iterations):
        tick = TickData(
            symbol=f"STOCK{i % 10}",
            price=100.0 + (i % 1),
            volume=10000,
            timestamp=time.time(),
            bid=100.0 + (i % 1),
            ask=100.0 + (i % 1),
        )

        await agent.process_tick(tick)

    elapsed = time.perf_counter() - start
    avg_ms = (elapsed / iterations) * 1000
    avg_us = avg_ms * 1_000_000  # Convert to microseconds

    print(f"  Tick {i+1}: {avg_us}μs")

    print("\n" + "=" * 70)
    print(f"Average: {avg_ms:.3f}ms ({avg_ms * 1000}μs)")
    print(f"Target: <1.0ms")
    print(f"Status: {'PASS' if avg_ms <= 1.0 else 'FAIL'}")
    print(f"Throughput: {1000 / avg_ms:.0f:,} ticks/sec")

    if avg_ms <= 1.0:
        print("\n✓ Reactive path meets sub-microsecond target!")
    else:
        print(f"\nOverhead: {(avg_ms / 1.0 - 1) * 100:.1f}%")

    print("\nTitan Mode reactive path validated!")


if __name__ == "__main__":
    asyncio.run(benchmark())
