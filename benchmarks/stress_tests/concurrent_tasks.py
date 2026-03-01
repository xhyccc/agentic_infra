"""Stress test: Concurrent task submissions.

Tests system behavior under heavy load.
"""

import asyncio
from pathlib import Path
import sys
from typing import List

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.application.usecases import (
    AgentCoordinator, TaskOrchestrator, ContextManager
)
from infrastructure.dataplane.mock_redpanda import (
    InMemoryAgentRepository, InMemoryTaskRepository, InMemoryCommunicationPort
)
from infrastructure.state.in_memory_state_repository import InMemoryStateRepository
from core.domain import Agent, AgentCapability, Task, TaskLifecycle


async def benchmark_concurrent_submissions(
    num_agents: int = 10,
    num_tasks: int = 100,
) -> dict:
    """
    Benchmark concurrent task submission system.

    Args:
        num_agents: Number of Titan Mode agents
        num_tasks: Number of tasks to submit concurrently

    Returns:
        Benchmark results
    """
    # Initialize system
    agent_repo = InMemoryAgentRepository()
    task_repo = InMemoryTaskRepository()
    comm_port = InMemoryCommunicationPort()
    state_repo = InMemoryStateRepository()
    context_manager = ContextManager(state_repository=state_repo)

    coordinator = AgentCoordinator(
        agent_repository=agent_repo,
        task_repository=task_repo,
        communication_port=comm_port,
    )

    orchestrator = TaskOrchestrator(
        task_repository=task_repo,
        state_repository=state_repo,
    )

    context_manager = ContextManager(state_repository=state_repo)

    # Create Titan Mode agents
    agents = []
    for i in range(num_agents):
        from adapters.trading.titan_mode import TitanModeAgent
        from uuid import uuid4
        agent = TitanModeAgent(
            agent_id=f"stress-agent-{uuid4()}",
            coordinator=coordinator,
            orchestrator=orchestrator,
        )
        agents.append(agent)

        # Register agents
        await agent_repo.save(agent)

    # Submit tasks concurrently
    import time
    start_time = time.perf_counter()

    task_futures = []
    for i in range(num_tasks):
        from uuid import uuid4
        task = Task(
            task_id=uuid4(),
            description=f"Stress test task {i}",
            created_by=agents[0].identity.agent_id,
        )
        future = asyncio.create_task(coordinator.delegate_task(
            capability="analyze_tick",
            description=f"Stress test task {i}",
        ))
        task_futures.append(future)

    results = await asyncio.gather(*task_futures, return_exceptions=True)

    # Count successes and failures
    successful = sum(1 for r in results if not isinstance(r, Exception))
    failed = len(results) - successful

    elapsed = time.perf_counter() - start_time
    avg_time_ms = (elapsed / num_tasks) * 1000

    return {
        "test": "Concurrent Task Submissions",
        "num_agents": num_agents,
        "num_tasks": num_tasks,
        "successful": successful,
        "failed": failed,
        "avg_time_ms": avg_time_ms,
        "total_time_ms": elapsed * 1000,
        "throughput_tasks_per_second": num_tasks / elapsed,
    }


async def main():
    """Run stress test and report results."""
    print("=" * 70)
    print("Stress Test: Concurrent Task Submissions")
    print("=" * 70)

    result = await benchmark_concurrent_submissions()

    print(f"Agents: {result['num_agents']}")
    print(f"Tasks: {result['num_tasks']}")
    print(f"Successful: {result['successful']}")
    print(f"Failed: {result['failed']}")
    print(f"Average Latency: {result['avg_time_ms']:.2f}ms")
    print(f"Total Time: {result['total_time_ms']:.2f}ms")
    print(f"Throughput: {result['throughput_tasks_per_second']:.1f} tasks/sec")

    print("\n" + "=" * 70)
    if result["failed"] > 0:
        print("⚠️  Errors detected in concurrent execution")
    else:
        print("✓ All tasks completed successfully")


if __name__ == "__main__":
    asyncio.run(main())
