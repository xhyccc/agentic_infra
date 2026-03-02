"""Domain entities for IPC messaging.

Defines IpcMessage and related types.
"""

from dataclasses import dataclass, field
from typing import Optional, Any
from uuid import UUID, uuid4
from enum import Enum
from datetime import datetime


class MessageType(Enum):
    """Type of IPC message."""
    
    COMMAND = "command"
    EVENT = "event"
    QUERY = "query"
    RESPONSE = "response"


@dataclass
class IpcMessage:
    """IPC message entity."""
    
    message_id: UUID = field(default_factory=uuid4)
    sender_id: UUID = field(default_factory=uuid4)
    message_type: MessageType = MessageType.EVENT
    payload: Any = field(default_factory=dict)
    
    receiver_id: Optional[UUID] = None
    correlation_id: Optional[UUID] = None
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
