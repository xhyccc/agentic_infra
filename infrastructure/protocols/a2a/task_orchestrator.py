"""Task orchestrator for A2A protocol.

Manages task lifecycle across distributed agents.
"""

import asyncio
import json
from typing import Any, Callable, Dict, List, Optional
from dataclasses import dataclass, asdict, field
from enum import Enum

from core.domain import Task, TaskLifecycle
from core.application.ports import CommunicationPort
from .agent_card import A2ATask, A2ARequest, A2AResponse


class OrchestratorState(Enum):
    """Orchestrator lifecycle state."""

    IDLE = "idle"
    ORCHESTRATING = "orchestrating"
    ERROR = "error"


@dataclass
class TaskOrchestrator:
    """A2A task orchestrator for multi-agent collaboration.

    Coordinates task delegation and monitoring across agents.
    """

    orchestrator_id: str
    communication_port: CommunicationPort
    active_tasks: Dict[str, A2ATask] = field(default_factory=dict)
    task_callbacks: Dict[str, Callable] = field(default_factory=dict)
    state: OrchestratorState = OrchestratorState.IDLE

    def __post_init__(self):
        if self.active_tasks is None:
            self.active_tasks = {}
        if self.task_callbacks is None:
            self.task_callbacks = {}

    async def orchestrate_task(
        self,
        task: A2ATask,
        timeout_seconds: int = 300,
    ) -> A2ATask:
        """Orchestrate task execution across agents.

        Args:
            task: Task to orchestrate
            timeout_seconds: Maximum execution time

        Returns:
            Completed task result
        """
        self.active_tasks[task.task_id] = task
        self.state = OrchestratorState.ORCHESTRATING

        try:
            await asyncio.wait_for(
                self._execute_task(task),
                timeout=timeout_seconds,
            )
            task.status = A2ATaskStatus.COMPLETED
        except asyncio.TimeoutError:
            task.status = A2ATaskStatus.FAILED
            task.error = "Task execution timeout"
        except Exception as error:
            task.status = A2ATaskStatus.FAILED
            task.error = str(error)
        finally:
            import time

            task.completed_at = time.time()
            self.state = OrchestratorState.IDLE
            self.active_tasks.pop(task.task_id, None)

        return task

    async def _execute_task(self, task: A2ATask) -> None:
        """Execute task by delegating to assigned agent.

        Args:
            task: Task to execute
        """
        if not task.assigned_to:
            raise ValueError("Task must be assigned to agent")

        request = A2ARequest(
            request_id=f"{task.task_id}_{id(self)}",
            method="execute_task",
            task=task,
        )

        payload_data = asdict(request)
        await self.communication_port.publish_to_agent(
            task.assigned_to,
            payload_data,
        )

        response = await self._wait_for_response(task.task_id)

        if response.error:
            raise RuntimeError(response.error)

        task.result = response.task.result if response.task else None

    async def _wait_for_response(
        self,
        task_id: str,
    ) -> A2AResponse:
        """Wait for task response from agent.

        Args:
            task_id: Task identifier

        Returns:
            Task response
        """
        future = asyncio.Future()

        async def callback(response: A2AResponse) -> None:
            future.set_result(response)

        self.task_callbacks[task_id] = callback

        return await future

    async def handle_response(self, response: A2AResponse) -> None:
        """Handle incoming task response.

        Args:
            response: Response from agent
        """
        callback = self.task_callbacks.get(response.response_id)

        if callback:
            await callback(response)
            self.task_callbacks.pop(response.response_id, None)

    def get_task_status(self, task_id: str) -> Optional[A2ATask]:
        """Get current task status.

        Args:
            task_id: Task identifier

        Returns:
            Task if found, None otherwise
        """
        return self.active_tasks.get(task_id)

    def get_all_active_tasks(self) -> List[A2ATask]:
        """Get all currently active tasks.

        Returns:
            List of active tasks
        """
        return list(self.active_tasks.values())

    async def cancel_task(self, task_id: str) -> None:
        """Cancel task execution.

        Args:
            task_id: Task identifier
        """
        task = self.active_tasks.get(task_id)

        if not task:
            raise ValueError(f"Task not found: {task_id}")

        task.status = A2ATaskStatus.CANCELLED

        if task.assigned_to:
            await self.communication_port.publish_to_agent(
                task.assigned_to,
                {"action": "cancel", "task_id": task_id},
            )

        self.active_tasks.pop(task_id, None)
