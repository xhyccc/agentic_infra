"""Zero-copy shared memory communication layer.

Implements iceoryx2-based publisher/subscriber for
true zero-copy IPC between agent processes.
"""

from dataclasses import dataclass
from typing import Any, Optional, Dict
from uuid import uuid4

from core.domain.ipc import IpcMessage as Message, MessageType


class Iceoryx2Publisher:
    """Zero-copy publisher using iceoryx2 shared memory.

    Loans uninitialized samples from shared memory pool
    for write-once, read-many semantics.
    """

    def __init__(
        self,
        service_name: str,
        topic: str,
    ):
        """Initialize publisher for given service and topic.

        Args:
            service_name: Unique service identifier
            topic: Topic name for publishing
        """
        from iceoryx2_adapter import _Iceoryx2Publisher

        self.service_name = service_name
        self.topic = topic
        self._publisher = _Iceoryx2Publisher(service_name, topic)

    def publish(self, message: Message) -> None:
        """Publish message via zero-copy shared memory.

        Args:
            message: Message entity to publish

        Raises:
            RuntimeError: If shared memory allocation fails
        """
        serialized = self._serialize_message(message)
        self._publisher.publish(serialized)

    def loan_sample(self, size: int) -> Any:
        """Loan uninitialized sample from shared memory pool.

        Returns:
            Raw sample reference for writing

        Args:
            size: Size in bytes to allocate

        Raises:
            MemoryError: If pool exhausted
        """
        return self._publisher.loan_sample(size)

    def release_sample(self, sample: Any) -> None:
        """Release loaned sample back to pool.

        Args:
            sample: Sample previously obtained via loan_sample()
        """
        self._publisher.release_sample(sample)

    def _serialize_message(self, message: Message) -> bytes:
        """Serialize message for transport."""
        import json

        payload = {
            "message_id": str(message.message_id),
            "sender_id": str(message.sender_id),
            "receiver_id": str(message.receiver_id) if message.receiver_id else None,
            "message_type": message.message_type.value,
            "payload": message.payload,
            "timestamp": message.timestamp,
            "correlation_id": str(message.correlation_id) if message.correlation_id else None,
        }
        return json.dumps(payload).encode("utf-8")


class Iceoryx2Subscriber:
    """Zero-copy subscriber using iceoryx2 shared memory.

    Subscribes to topics and receives messages without
    copying data between kernel and user space.
    """

    def __init__(
        self,
        service_name: str,
        topic: str,
    ):
        """Initialize subscriber for given service and topic.

        Args:
            service_name: Service identifier
            topic: Topic name to subscribe to
        """
        from iceoryx2_adapter import _Iceoryx2Subscriber

        self.service_name = service_name
        self.topic = topic
        self._subscriber = _Iceoryx2Subscriber(service_name, topic)

    def subscribe(self) -> None:
        """Subscribe to topic for message reception."""
        self._subscriber.subscribe()

    def receive(self, timeout_ms: int = 1000) -> Optional[Message]:
        """Receive message with timeout via zero-copy.

        Args:
            timeout_ms: Timeout in milliseconds

        Returns:
            Message if available, None if timeout
        """
        data = self._subscriber.receive(timeout_ms)

        if not data:
            return None

        return self._deserialize_message(data)

    def has_data(self) -> bool:
        """Check if data is available without blocking.

        Returns:
            True if data available, False otherwise
        """
        return self._subscriber.has_data()

    def _deserialize_message(self, data: bytes) -> Message:
        """Deserialize received message."""
        import json
        from uuid import UUID

        payload = json.loads(data.decode("utf-8"))

        return Message(
            message_id=UUID(payload["message_id"]),
            sender_id=UUID(payload["sender_id"]),
            receiver_id=UUID(payload["receiver_id"]) if payload.get("receiver_id") else None,
            message_type=MessageType(payload["message_type"]),
            payload=payload["payload"],
            timestamp=payload["timestamp"],
            correlation_id=UUID(payload["correlation_id"]) if payload.get("correlation_id") else None,
        )


@dataclass
class SharedMemoryConfig:
    """Configuration for shared memory segment."""

    segment_name: str
    segment_size: int = 1024 * 1024  # 1MB default
    num_samples: int = 100
    sample_size: int = 8192  # 8KB default
