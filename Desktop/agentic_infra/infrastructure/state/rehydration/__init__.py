"""State rehydration for serverless functions.

Loads and saves conversation context across function invocations.
"""

from typing import Optional, Dict, Any
from uuid import UUID

from core.domain import ConversationContext
from .idempotency import IdempotencyUtility


class StateRehydrator:
    """State rehydration manager for serverless functions.

    Enables stateless Lambda functions to maintain conversation context.
    """

    def __init__(
        self,
        state_repository,
        idempotency_util: Optional[IdempotencyUtility] = None,
    ):
        """Initialize state rehydrator.

        Args:
            state_repository: State repository for persistence
            idempotency_util: Optional idempotency utility
        """
        self.state_repository = state_repository
        self.idempotency_util = idempotency_util or IdempotencyUtility(
            state_repository
        )

    async def rehydrate(
        self,
        message_id: str,
        conversation_id: UUID,
        agent_id: UUID,
    ) -> tuple[Optional[ConversationContext], bool]:
        """Rehydrate state for message processing.

        Args:
            message_id: Unique message identifier
            conversation_id: Conversation identifier
            agent_id: Agent identifier

        Returns:
            Tuple of (context, was_created)
        """
        rehydration = await self.idempotency_util.check_and_lock(
            message_id
        )

        if rehydration:
            if rehydration.is_expired():
                await self.state_repository.delete_rehydration(message_id)
                context = await self._create_fresh_context(
                    conversation_id,
                    agent_id,
                )
                return context, True
            else:
                return rehydration.context, False

        context = await self._create_fresh_context(
            conversation_id,
            agent_id,
        )
        return context, True

    async def _create_fresh_context(
        self,
        conversation_id: UUID,
        agent_id: UUID,
    ) -> ConversationContext:
        """Create fresh conversation context.

        Args:
            conversation_id: Conversation identifier
            agent_id: Agent identifier

        Returns:
            New conversation context
        """
        context = await self.state_repository.get_context(
            str(conversation_id)
        )

        if not context:
            context = ConversationContext(
                conversation_id=conversation_id,
                agent_id=agent_id,
            )
            await self.state_repository.save_context(context)

        return context

    async def persist(
        self,
        message_id: str,
        context: ConversationContext,
        result,
    ) -> None:
        """Persist final state after processing.

        Args:
            message_id: Message identifier
            context: Updated conversation context
            result: Processing result
        """
        await self.state_repository.save_context(context)
        await self.idempotency_util.update_to_completed(
            message_id,
            result,
        )
