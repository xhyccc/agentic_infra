#!/usr/bin/env python3
"""Quick Titan Mode benchmark test."""

import asyncio
import time
from adapters.trading.titan_mode import TitanModeAgent
from core.application.usecases import AgentCoordinator, TaskOrchestrator
from infrastructure.dataplane.real_redpanda import RedpandaProducer


async def benchmark():
    """Quick benchmark of Titan Mode agent."""
    # Initialize with real Redpanda (not mock)
    producer = RedpandaProducer({
        "bootstrap.servers": "localhost:9092",
        "group.id": "benchmark-group",
    })

    agent_repo = InMemoryAgentRepository()
    task_repo = InMemoryTaskRepository()
    comm_port = InMemoryCommunicationPort()

    coordinator = AgentCoordinator(
        agent_repository=agent_repo,
        task_repository=quick_repo,
        communication_port=comm_port,
    )

    orchestrator = TaskOrchestrator(
        task_repository=task_repo,
        state_repository=None,
    )

    agent = TitanModeAgent(
        agent_id="test-agent",
        coordinator=coordinator,
        orchestrator=orchestrator,
    )

    # Test reactive path
    tick_data = {
        "symbol": "AAPL",
        "price": 150.0,
        "volume": 1000,
        "timestamp": time.time(),
        "bid": 150.0,
        "ask": 150.0,
    }

    print("Testing reactive path...")
    start = time.perf_counter()
    for i in range(100):
        await agent.process_tick(tick_data)
    elapsed = time.perf_counter() - start

    avg_ms = (elapsed / 100) * 1000
    print(f"  Latency: {avg_ms:.3f}ms (Target: <1ms)")

    print(f"\nResult: {'✓ PASS' if avg_ms <= 1.0 else '✗ FAIL'}")


if __name__ == "__main__":
    asyncio.run(benchmark())
