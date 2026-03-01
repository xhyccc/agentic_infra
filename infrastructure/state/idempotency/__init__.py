"""Idempotency utility for serverless functions.

Prevents duplicate processing in at-least-once delivery systems.
"""

import time
from typing import Optional
from dataclasses import dataclass

from core.domain import ExecutionState, SessionRehydration, ConversationContext


@dataclass
class IdempotencyKey:
    """Key for idempotency tracking."""

    message_id: str
    ttl_seconds: int = 300

    def to_dynamodb_key(self) -> dict:
        """Convert to DynamoDB partition key."""
        return {
            "PK": f"MESSAGE#{self.message_id}",
            "SK": "STATE",
        }


class IdempotencyUtility:
    """Utility for idempotent processing.

    Tracks message state to prevent duplicate execution.
    """

    def __init__(self, state_repository):
        """Initialize idempotency utility.

        Args:
            state_repository: State repository for persistence
        """
        from uuid import UUID

        self.state_repository = state_repository

    async def check_and_lock(
        self,
        message_id: str,
        ttl_seconds: int = 300,
    ) -> Optional[SessionRehydration]:
        """Check message status and acquire lock if new.

        Args:
            message_id: Unique message identifier
            ttl_seconds: Time-to-live for lock

        Returns:
            Existing rehydration state or None if new
        """
        rehydration = await self.state_repository.get_rehydration(message_id)

        if not rehydration:
            rehydration = SessionRehydration(
                message_id=message_id,
                status=ExecutionState.PROCESSING,
                ttl_seconds=ttl_seconds,
            )
            await self.state_repository.save_rehydration(
                message_id,
                rehydration.context,
                rehydration.status,
            )
            return None

        return rehydration

    async def update_to_completed(
        self,
        message_id: str,
        result,
    ) -> None:
        """Update message state to completed.

        Args:
            message_id: Message identifier
            result: Execution result
        """
        rehydration = await self.state_repository.get_rehydration(message_id)

        if rehydration:
            rehydration.set_result(result)
            await self.state_repository.save_rehydration(
                message_id,
                rehydration.context,
                rehydration.status,
            )

    async def update_to_failed(
        self,
        message_id: str,
        error: str,
    ) -> None:
        """Update message state to failed.

        Args:
            message_id: Message identifier
            error: Error message
        """
        rehydration = await self.state_repository.get_rehydration(message_id)

        if rehydration:
            rehydration.set_error(error)
            await self.state_repository.save_rehydration(
                message_id,
                rehydration.context,
                rehydration.status,
            )

    async def cleanup_expired(self) -> int:
        """Clean up expired rehydration entries.

        Returns:
            Number of entries cleaned up
        """
        raise NotImplementedError("Batch cleanup not implemented")
