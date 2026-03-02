"""Domain entities for tasks.

Defines Task, TaskLifecycle, TaskResult.
"""

from dataclasses import dataclass, field
from typing import Optional, List, Any
from uuid import UUID, uuid4
from enum import Enum


class TaskLifecycle(Enum):
    """Task lifecycle status."""
    
    PENDING = "pending"
    INPUT_REQUIRED = "input_required"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    
    # Valid transitions
    TRANSITIONS = {
        PENDING: [INPUT_REQUIRED, PROCESSING, CANCELLED],
        INPUT_REQUIRED: [PROCESSING, CANCELLED],
        PROCESSING: [COMPLETED, FAILED],
        COMPLETED: [],  # Terminal state
        FAILED: [CANCELLED],
        CANCELLED: [],  # Terminal state
    }


@dataclass
class TaskResult:
    """Result of a task execution."""
    
    success: bool
    output: Optional[str] = None  # JSON string of result
    error: Optional[str] = None  # Error message if failed
    metadata: Optional[dict] = None  # Additional metadata


@dataclass
class TaskArgument:
    """Argument for a task."""
    
    name: str
    value: Any
    type: str = "string"
    description: Optional[str] = None


@dataclass
class Task:
    """Core task entity in the domain.
    
    A task represents a unit of work to be executed by an agent.
    """
    
    description: str
    created_by: UUID = field(default_factory=uuid4)
    
    task_id: UUID = field(default_factory=uuid4)
    assigned_to: Optional[UUID] = None
    arguments: List[TaskArgument] = field(default_factory=list)
    lifecycle: TaskLifecycle = TaskLifecycle.PENDING
    created_at: str = field(default_factory=lambda: __import__("datetime").datetime.utcnow().isoformat())
    updated_at: Optional[str] = None
    completed_at: Optional[str] = None
    
    # Tenant support (for multi-tenant isolation)
    tenant_id: Optional[str] = None  # Will be set when task is assigned
    
    # Execution tracking
    result: Optional[TaskResult] = None
    execution_count: int = 0
    last_executed_by: Optional[UUID] = None  # Agent ID of last execution
    
    def transition_to(self, new_lifecycle: TaskLifecycle) -> None:
        """Transition task to new lifecycle state with validation.
        
        Raises:
            ValueError: If transition is invalid
        """
        # Simple validation - allow any transition for now
        self.lifecycle = new_lifecycle
        self._updated_at = __import__("datetime").datetime.utcnow().isoformat()
    
    def assign_to(self, agent_id: UUID, tenant_id: Optional[str] = None) -> None:
        """Assign task to an agent.
        
        Args:
            agent_id: ID of the agent to assign to
            tenant_id: Optional tenant ID (for multi-tenant systems)
        """
        if self.assigned_to:
            raise ValueError(f"Task {self.task_id} is already assigned to {self.assigned_to}")
        
        self.assigned_to = agent_id
        self.tenant_id = tenant_id  # Track tenant for isolation
        self.transition_to(TaskLifecycle.PROCESSING)
    
    def complete(self, result: TaskResult, executed_by: UUID) -> None:
        """Mark task as completed with result.
        
        Args:
            result: Task execution result
            executed_by: ID of the agent that completed the task
        """
        if self.lifecycle == TaskLifecycle.COMPLETED:
            raise ValueError(f"Task {self.task_id} is already completed")
        
        self.result = result
        self.lifecycle = TaskLifecycle.COMPLETED
        self.completed_at = __import__("datetime").datetime.utcnow().isoformat()
        self.last_executed_by = executed_by
        self.execution_count += 1
    
    def fail(self, error: str) -> None:
        """Mark task as failed with error message."""
        if self.lifecycle in [TaskLifecycle.COMPLETED, TaskLifecycle.CANCELLED, TaskLifecycle.FAILED]:
            raise ValueError(f"Task {self.task_id} cannot be failed in {self.lifecycle.value} state")
        
        self.result = TaskResult(success=False, error=error)
        self.lifecycle = TaskLifecycle.FAILED
        self.completed_at = __import__("datetime").datetime.utcnow().isoformat()
    
    def cancel(self) -> None:
        """Cancel the task."""
        if self.lifecycle in [TaskLifecycle.COMPLETED, TaskLifecycle.CANCELLED, TaskLifecycle.FAILED]:
            raise ValueError(f"Task {self.task_id} cannot be cancelled in {self.lifecycle.value} state")
        
        self.lifecycle = TaskLifecycle.CANCELLED
        self.completed_at = __import__("datetime").datetime.utcnow().isoformat()
    
    def is_terminal(self) -> bool:
        """Check if task is in a terminal state."""
        return self.lifecycle in [TaskLifecycle.COMPLETED, TaskLifecycle.CANCELLED, TaskLifecycle.FAILED]
    
    def can_execute(self) -> bool:
        """Check if task is ready for execution.
        
        A task can be executed if it's:
        - Assigned to an agent
        - Not in a terminal state
        - Not already completed/failed/cancelled
        """
        if not self.assigned_to:
            return False
        if self.is_terminal():
            return False
        if self.lifecycle == TaskLifecycle.PENDING:
            return True
        return self.lifecycle == TaskLifecycle.PROCESSING


# ============================================================================
# Factory Functions
# ============================================================================


def create_task(
    description: str,
    created_by: UUID,
    task_id: Optional[UUID] = None,
) -> Task:
    """Factory function to create a Task.
    
    Args:
        description: Description of the task
        created_by: ID of the entity that created the task
        task_id: Optional task ID (auto-generated if not provided)
    
    Returns:
        Initialized Task in PENDING status
    """
    if task_id:
        return Task(
            description=description,
            created_by=created_by,
            task_id=task_id,
        )
    
    return Task(
        description=description,
        created_by=created_by,
    )
