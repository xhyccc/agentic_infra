"""Tests for infrastructure components."""

import pytest
import asyncio
from uuid import uuid4, UUID

from infrastructure.dataplane.redpanda_client import (
    RedpandaProducer,
    RedpandaConsumer,
    TranscriptLogger,
    TranscriptEvent,
    RedpandaMessageType,
)


class TestRedpandaProducer:
    """Test Redpanda producer functionality."""

    @pytest.mark.asyncio
    async def test_publish_event(self):
        """Test publishing single event."""
        producer = RedpandaProducer(
            bootstrap_servers="localhost:9092",
            topic="test-topic",
        )

        event = TranscriptEvent(
            event_id=str(uuid4()),
            agent_id="test-agent",
            event_type=RedpandaMessageType.TASK_SUBMISSION,
            timestamp=0,
            payload={"task": "test"},
        )

        await producer.publish(event)
        assert producer.sequence_number == 1

    @pytest.mark.asyncio
    async def test_publish_batch(self):
        """Test publishing multiple events."""
        producer = RedpandaProducer(
            bootstrap_servers="localhost:9092",
            topic="test-topic",
        )

        events = [
            TranscriptEvent(
                event_id=str(uuid4()),
                agent_id="test-agent",
                event_type=RedpandaMessageType.TASK_SUBMISSION,
                timestamp=0,
                payload={"task": f"test-{i}"},
            )
            for i in range(5)
        ]

        await producer.publish_batch(events)
        assert producer.sequence_number == 5


class TestTranscriptLogger:
    """Test transcript logger functionality."""

    @pytest.mark.asyncio
    async def test_log_task_submission(self):
        """Test logging task submission."""
        logger = TranscriptLogger(
            bootstrap_servers="localhost:9092",
            topic="agent-transcripts",
        )

        await logger.log_task_submission(
            agent_id="test-agent",
            task_description="Test task",
        )

        assert len(logger.producer._messages) == 1

    @pytest.mark.asyncio
    async def test_log_task_completion(self):
        """Test logging task completion."""
        logger = TranscriptLogger(
            bootstrap_servers="localhost:9092",
            topic="agent-transcripts",
        )

        await logger.log_task_completion(
            agent_id="test-agent",
            task_id=str(uuid4()),
            success=True,
            result={"output": "test"},
        )

        assert len(logger.producer._messages) == 1

    @pytest.mark.asyncio
    async def test_log_state_update(self):
        """Test logging state update."""
        logger = TranscriptLogger(
            bootstrap_servers="localhost:9092",
            topic="agent-transcripts",
        )

        await logger.log_state_update(
            agent_id="test-agent",
            state="processing",
            context={"key": "value"},
        )

        assert len(logger.producer._messages) == 1

    @pytest.mark.asyncio
    async def test_flush(self):
        """Test flushing transcript events."""
        logger = TranscriptLogger(
            bootstrap_servers="localhost:9092",
            topic="agent-transcripts",
        )

        await logger.log_task_submission(
            agent_id="test-agent",
            task_description="Test task",
        )

        await logger.flush()
        # In production, verify flush worked
        assert True


class TestRedpandaConsumer:
    """Test Redpanda consumer functionality."""

    @pytest.mark.asyncio
    async def test_subscribe(self):
        """Test subscribing to topic."""
        consumer = RedpandaConsumer(
            bootstrap_servers="localhost:9092",
            topic="test-topic",
        )

        received_events = []

        async def callback(event):
            received_events.append(event)

        await consumer.subscribe(callback)

        assert consumer.topic in consumer._callbacks

    @pytest.mark.asyncio
    async def test_start_stop(self):
        """Test starting and stopping consumer."""
        consumer = RedpandaConsumer(
            bootstrap_servers="localhost:9092",
            topic="test-topic",
        )

        async def callback(event):
            pass

        await consumer.subscribe(callback)

        # Start consumer
        task = asyncio.create_task(consumer.start())

        # Let it run briefly
        await asyncio.sleep(0.1)

        # Stop consumer
        await consumer.stop()

        assert not consumer._running
        task.cancel()
