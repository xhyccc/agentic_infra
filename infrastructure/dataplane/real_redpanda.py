"""Real Redpanda client implementation.

Using confluent-kafka for real Kafka connection instead of mocks.
"""

import asyncio
from typing import Any, Dict, List, Optional
from dataclasses import dataclass
import json

from confluent_kafka import Producer, Consumer, KafkaException
from confluent_kafka.admin import AdminClient


class RealRedpandaProducer:
    """Real Redpanda producer for agentic data plane."""

    def __init__(
        self,
        bootstrap_servers: str,
        topic: str,
        client_id: str = "agentic-framework",
    ):
        """Initialize real Redpanda producer.

        Args:
            bootstrap_servers: Comma-separated Kafka broker addresses
            topic: Topic name
            client_id: Unique client identifier
        """
        self.bootstrap_servers = bootstrap_servers
        self.topic = topic
        self.client_id = client_id
        self.producer = None

    async def initialize(self) -> None:
        """Initialize producer connection."""
        config = {
            "bootstrap.servers": self.bootstrap_servers,
            "client.id": self.client_id,
            "acks": "all",
            "enable.idempotence": False,
            "message.max.bytes": 1048576,
            "linger.ms": 0,
            "request.timeout.ms": 30000,
        }

        try:
            self.producer = Producer(config)
            # Verify connection by fetching metadata
            self.producer.list_topics(timeout=10)

        except Exception as e:
            raise ConnectionError(f"Failed to connect to Redpanda: {e}")

    async def publish(
        self,
        event: Dict[str, Any],
        key: Optional[str] = None,
    ) -> None:
        """Publish event to Redpanda topic.

        Args:
            event: Event data
            key: Optional partitioning key
        """
        if not self.producer:
            await self.initialize()

        message = json.dumps(event).encode("utf-8")

        if key:
            key = key.encode("utf-8")

        self.producer.poll(0)

        try:
            # Create a future to await the delivery report
            loop = asyncio.get_running_loop()
            future = loop.create_future()

            def delivery_report(err, msg):
                if err is not None:
                    loop.call_soon_threadsafe(future.set_exception, PublishingError(f"Delivery failed: {err}"))
                else:
                    loop.call_soon_threadsafe(future.set_result, None)

            self.producer.produce(
                topic=self.topic,
                key=key,
                value=message,
                headers={
                    "agent_id": self.client_id.encode("utf-8"),
                    "timestamp": str(event.get("timestamp", 0)).encode("utf-8"),
                },
                callback=delivery_report,
            )

            # Wait for delivery
            await future

        except Exception as e:
            raise PublishingError(f"Failed to publish to Redpanda: {e}")

    async def publish_batch(
        self,
        events: List[Dict[str, Any]],
    ) -> None:
        """Publish multiple events efficiently.

        Args:
            events: List of events to publish
        """
        if not self.producer:
            await self.initialize()

        for event in events:
            await self.publish(event)

    async def flush(self) -> None:
        """Flush all pending messages."""
        if self.producer:
            self.producer.flush()

    async def close(self) -> None:
        """Close producer connection."""
        if self.producer:
            self.producer.flush()
            self.producer.close()


class RealRedpandaConsumer:
    """Real Redpanda consumer for agentic data plane."""

    def __init__(
        self,
        bootstrap_servers: str,
        topic: str,
        group_id: str = "agentic-consumers",
        auto_offset_reset: str = "earliest",
    ):
        """Initialize Redpanda consumer.

        Args:
            bootstrap_servers: Comma-separated Kafka broker addresses
            topic: Topic name
            group_id: Consumer group ID
            auto_offset_reset: Offset reset strategy
        """
        self.bootstrap_servers = bootstrap_servers
        self.topic = topic
        self.group_id = group_id
        self.auto_offset_reset = auto_offset_reset
        self.consumer = None
        self._running = False

    async def initialize(self) -> None:
        """Initialize consumer connection."""
        config = {
            "bootstrap.servers": self.bootstrap_servers,
            "group.id": self.group_id,
            "auto.offset.reset": self.auto_offset_reset,
            "enable.auto.commit": False,
            "session.timeout.ms": 30000,
        "auto.offset.reset": self.auto_offset_reset,
        }

        try:
            self.consumer = Consumer(config)
            self.consumer.poll(0).get_metadata()

        except Exception as e:
            raise ConnectionError(f"Failed to connect to Redpanda: {e}")

    async def subscribe(self, callback):
        """Subscribe to topic with callback."""
        if not self.consumer:
            await self.initialize()

        await self.consumer.subscribe()

    async def start(self) -> None:
        """Start consuming messages."""
        if not self.consumer:
            await self.initialize()

        self._running = True

        try:
            while self._running:
                msg = await asyncio.get_event_loop().run_in_executor(
                    None,
                    self.consumer.poll(0).on_message,
                    timeout_ms=100,
                )
                if msg:
                    if msg.error():
                        print(f"Consumer error: {msg.error()}")
                    else:
                        await callback(msg)
                        await asyncio.sleep(0.001)

        except Exception as e:
            print(f"Consumer error: {e}")
            self._running = False

    async def stop(self) -> None:
        """Stop consuming messages."""
        if self._running:
            self._running = False

            try:
                if self.consumer:
                    self.consumer.close()
            except Exception as e:
                print(f"Error stopping consumer: {e}")

    async def _consume_loop(self):
        """Internal consumption loop."""
        config = {
            "bootstrap.servers": self.bootstrap_servers,
            "group.id": self.group_id,
            "auto.offset.reset": self.auto_offset_reset,
            "enable.auto.commit": False,
            "session.timeout.ms": 30000,
        "auto.offset.reset": self.auto_offset_reset,
        }

        consumer = Consumer(config)

        try:
            consumer.subscribe(self.topic)

            while self._running:
                msg = consumer.poll(0)
                if msg.error():
                    print(f"Consumer error: {msg.error()}")
                else:
                    await callback(msg)

        except KeyboardInterrupt:
            print("Consumer stopped")
            raise
        finally:
            consumer.close()


class RealTranscriptLogger:
    """Real transcript logger for Redpanda."""

    def __init__(
        self,
        bootstrap_servers: str,
        topic: str = "agent-transcripts",
    ):
        """Initialize transcript logger."""
        self.producer = RealRedpandaProducer(
            bootstrap_servers=bootstrap_servers,
            topic=topic,
            client_id="transcript-logger",
        )

    async def log_event(
        self,
        agent_id: str,
        event_type: str,
        payload: Dict[str, Any],
        correlation_id: Optional[str] = None,
    ) -> None:
        """Log execution event to transcript."""
        event = {
            "agent_id": agent_id,
            "event_type": event_type,
            "timestamp": self._timestamp(),
            "payload": payload,
            "correlation_id": correlation_id,
        }

        await self.producer.publish(event)

    async def log_task_submission(
        self,
        agent_id: str,
        task_description: str,
    ) -> None:
        """Log task submission event."""
        await self.log_event(
            agent_id=agent_id,
            event_type="task_submission",
            payload={
                "task_description": task_description,
            },
        )

    async def log_task_completion(
        self,
        agent_id: str,
        task_id: str,
        success: bool,
        result: Any,
    ) -> None:
        """Log task completion event."""
        await self.log_event(
            agent_id=agent_id,
            event_type="task_completion",
            payload={
                "task_id": task_id,
                "success": success,
                "result": result,
            },
        )

    async def log_state_update(
        self,
        agent_id: str,
        state: str,
        context: Dict[str, Any],
    ) -> None:
        """Log state update event."""
        await self.log_event(
            agent_id=agent_id,
            event_type="state_update",
            payload={
                "state": state,
                "context": context,
            },
        )

    def _timestamp(self) -> float:
        """Get current timestamp."""
        import time
        return time.time()


class ConnectionError(Exception):
    """Raised when Redpanda connection fails."""

class PublishingError(Exception):
    """Raised when publishing to Redpanda fails."""
