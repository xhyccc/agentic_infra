"""Domain entities for conversation context and execution.

Defines Message, MessageType, ExecutionState, SessionRehydration,
ConversationContext, TaskExecution.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from uuid import UUID, uuid4
from enum import Enum
from datetime import datetime


class MessageType(Enum):
    """Type of message in conversation."""
    
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ExecutionState(Enum):
    """State of execution for rehydration."""
    
    INPUT_REQUIRED = "input_required"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


@dataclass
class Message:
    """Message in a conversation."""
    
    role: str  # "user", "assistant", "system"
    content: str
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class SessionRehydration:
    """Session rehydration data for serverless functions.
    
    Stores the context and state needed to resume a task
    after a serverless function timeout or retry.
    """
    
    message_id: UUID
    status: ExecutionState
    context: Optional["ConversationContext"] = None
    result: Optional[str] = None  # JSON string of result
    error: Optional[str] = None  # Error message
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())


@dataclass
class ConversationContext:
    """Conversation context for maintaining state across turns.
    
    Tracks:
    - Message history
    - Variables/context data
    - Associated agent and user
    - Tenant context (for multi-tenant isolation)
    """
    
    agent_id: UUID
    user_id: Optional[UUID] = None  # For multi-tenant user tracking
    tenant_id: Optional[str] = None  # For multi-tenant isolation
    
    conversation_id: UUID = field(default_factory=uuid4)
    messages: List[Message] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: Optional[str] = None
    
    def add_message(self, message: "Message") -> None:
        """Add a message to the conversation."""
        self.messages.append(message)
        self.updated_at = datetime.utcnow().isoformat()
    
    def get_messages_by_role(self, role: str) -> List[Message]:
        """Get all messages of a specific role."""
        return [msg for msg in self.messages if msg.role == role]
    
    def set_variable(self, key: str, value: Any) -> None:
        """Set a variable in the context."""
        self.variables[key] = value
        self.updated_at = datetime.utcnow().isoformat()
    
    def get_variable(self, key: str, default: Any = None) -> Any:
        """Get a variable from the context."""
        return self.variables.get(key, default)
    
    def merge(self, other: "ConversationContext") -> None:
        """Merge another context into this one.
        
        Used to combine context from multiple sources or to update
        context during task execution.
        """
        # Add messages from other context
        for msg in other.messages:
            if msg not in self.messages:
                self.messages.append(msg)
        
        # Merge variables (this context's values take precedence)
        self.variables.update(other.variables)
        
        # Update tenant_id if this context has one
        if other.tenant_id and not self.tenant_id:
            self.tenant_id = other.tenant_id
        
        self.updated_at = datetime.utcnow().isoformat()
    
    def to_dict(self) -> dict:
        """Convert context to dictionary for serialization."""
        return {
            "conversation_id": str(self.conversation_id),
            "agent_id": str(self.agent_id),
            "user_id": str(self.user_id) if self.user_id else None,
            "tenant_id": self.tenant_id,
            "messages": [
                {
                    "role": msg.role,
                    "content": msg.content,
                    "timestamp": msg.timestamp,
                    "metadata": msg.metadata,
                }
                for msg in self.messages
            ],
            "variables": self.variables,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class TaskExecution:
    """Task execution record tracking.
    
    Links a task to its executions with agent and result.
    """
    
    task_id: UUID
    agent_id: UUID
    tenant_id: Optional[str] = None  # For multi-tenant isolation
    
    execution_id: UUID = field(default_factory=uuid4)
    started_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    completed_at: Optional[str] = None
    
    # Execution result
    result: Optional[str] = None  # JSON string of result
    success: bool = False
    error: Optional[str] = None
    
    # Retry tracking
    retry_count: int = 0
    max_retries: int = 3


# ============================================================================
# Factory Functions
# ============================================================================


def create_conversation(
    agent_id: UUID,
    user_id: Optional[UUID] = None,
    tenant_id: Optional[str] = None,
    conversation_id: Optional[UUID] = None,
) -> ConversationContext:
    """Factory function to create a ConversationContext.
    
    Args:
        agent_id: ID of the agent managing the conversation
        user_id: Optional ID of the user
        tenant_id: Optional tenant ID (for multi-tenant)
        conversation_id: Optional conversation ID (auto-generated if not provided)
    
    Returns:
        Initialized ConversationContext
    """
    if conversation_id:
        return ConversationContext(
            agent_id=agent_id,
            user_id=user_id,
            tenant_id=tenant_id,
            conversation_id=conversation_id,
        )
        
    return ConversationContext(
        agent_id=agent_id,
        user_id=user_id,
        tenant_id=tenant_id,
    )


def create_task_execution(
    task_id: UUID,
    agent_id: UUID,
    tenant_id: Optional[str] = None,
) -> TaskExecution:
    """Factory function to create a TaskExecution.
    
    Args:
        task_id: ID of the task
        agent_id: ID of the executing agent
        tenant_id: Optional tenant ID (for multi-tenant)
    
    Returns:
        Initialized TaskExecution
    """
    return TaskExecution(
        task_id=task_id,
        agent_id=agent_id,
        tenant_id=tenant_id,
    )


def create_session_rehydration(
    message_id: UUID,
    status: ExecutionState,
    context: Optional["ConversationContext"] = None,
    result: Optional[str] = None,
    error: Optional[str] = None,
) -> SessionRehydration:
    """Factory function to create a SessionRehydration.
    
    Args:
        message_id: ID of the message triggering rehydration
        status: Current execution state
        context: Conversation context to save
        result: Optional result string
        error: Optional error message
    
    Returns:
        Initialized SessionRehydration
    """
    return SessionRehydration(
        message_id=message_id,
        status=status,
        context=context,
        result=result,
        error=error,
    )
