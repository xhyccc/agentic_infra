"""DynamoDB adapter for state repository.

Implements state repository with AWS DynamoDB.
"""

import os
import boto3
from typing import Optional, List
from decimal import Decimal
from datetime import datetime

from core.application.ports import StateRepository
from core.domain import ConversationContext, SessionRehydration, TaskExecution
from .idempotency import IdempotencyKey


class DynamoDBStateRepository(StateRepository):
    """DynamoDB implementation of StateRepository.

    Stores conversation context and rehydration state.
    """

    def __init__(
        self,
        table_name: Optional[str] = None,
        region_name: Optional[str] = None,
    ):
        """Initialize DynamoDB repository.

        Args:
            table_name: DynamoDB table name
            region_name: AWS region
        """
        self.table_name = table_name or os.getenv(
            "STATE_TABLE_NAME",
            "agentic-state",
        )
        self.region_name = region_name or os.getenv("AWS_REGION", "us-east-1")

        self.dynamodb = boto3.resource(
            "dynamodb",
            region_name=self.region_name,
        )
        self.table = self.dynamodb.Table(self.table_name)

    async def get_context(
        self,
        conversation_id: str,
    ) -> Optional[ConversationContext]:
        """Get conversation context from DynamoDB.

        Args:
            conversation_id: Conversation identifier

        Returns:
            Conversation context or None
        """
        response = self.table.get_item(
            Key={
                "PK": f"CONVERSATION#{conversation_id}",
                "SK": "CONTEXT",
            }
        )

        item = response.get("Item")

        if not item:
            return None

        return self._deserialize_context(item)

    async def save_context(
        self,
        context: ConversationContext,
    ) -> None:
        """Save conversation context to DynamoDB.

        Args:
            context: Conversation context to save
        """
        item = self._serialize_context(context)

        self.table.put_item(Item=item)

    async def get_rehydration(
        self,
        message_id: str,
    ) -> Optional[SessionRehydration]:
        """Get rehydration state from DynamoDB.

        Args:
            message_id: Message identifier

        Returns:
            Rehydration state or None
        """
        response = self.table.get_item(
            Key={
                "PK": f"MESSAGE#{message_id}",
                "SK": "STATE",
            }
        )

        item = response.get("Item")

        if not item:
            return None

        return self._deserialize_rehydration(item)

    async def save_rehydration(
        self,
        message_id: str,
        context: ConversationContext,
        status,
    ) -> None:
        """Save rehydration state to DynamoDB.

        Args:
            message_id: Message identifier
            context: Conversation context
            status: Execution state
        """
        import time

        item = {
            "PK": f"MESSAGE#{message_id}",
            "SK": "STATE",
            "status": status.value,
            "context": self._serialize_context(context),
            "updated_at": int(time.time()),
        }

        self.table.put_item(Item=item)

    async def delete_rehydration(
        self,
        message_id: str,
    ) -> None:
        """Delete rehydration state from DynamoDB.

        Args:
            message_id: Message identifier
        """
        self.table.delete_item(
            Key={
                "PK": f"MESSAGE#{message_id}",
                "SK": "STATE",
            }
        )

    async def save_execution(
        self,
        execution: TaskExecution,
    ) -> None:
        """Save task execution to DynamoDB.

        Args:
            execution: Task execution record
        """
        item = {
            "PK": f"EXECUTION#{execution.execution_id}",
            "SK": "RECORD",
            "task_id": str(execution.task_id),
            "agent_id": str(execution.agent_id),
            "started_at": Decimal(str(execution.started_at)),
            "completed_at": Decimal(str(execution.completed_at)) if execution.completed_at else None,
            "result": self._serialize_result(execution.result) if execution.result else None,
        }

        self.table.put_item(Item=item)

    def _serialize_context(
        self,
        context: ConversationContext,
    ) -> dict:
        """Serialize conversation context for DynamoDB."""
        import json
        from datetime import datetime

        return {
            "PK": f"CONVERSATION#{context.conversation_id}",
            "SK": "CONTEXT",
            "agent_id": str(context.agent_id),
            "user_id": str(context.user_id) if context.user_id else None,
            "messages": json.dumps([msg for msg in context.messages]),
            "variables": json.dumps(context.variables),
            "created_at": int(context.created_at.timestamp()),
            "updated_at": int(context.updated_at.timestamp()),
        }

    def _deserialize_context(
        self,
        item: dict,
    ) -> ConversationContext:
        """Deserialize conversation context from DynamoDB."""
        import json
        from datetime import datetime

        return ConversationContext(
            conversation_id=UUID(item["PK"].replace("CONVERSATION#", "")),
            agent_id=UUID(item["agent_id"]),
            user_id=UUID(item["user_id"]) if item.get("user_id") else None,
            messages=json.loads(item["messages"]),
            variables=json.loads(item["variables"]),
            created_at=datetime.fromtimestamp(item["created_at"]),
            updated_at=datetime.fromtimestamp(item["updated_at"]),
        )

    def _deserialize_rehydration(
        self,
        item: dict,
    ) -> SessionRehydration:
        """Deserialize rehydration state from DynamoDB."""
        from core.domain import ExecutionState

        return SessionRehydration(
            message_id=UUID(item["PK"].replace("MESSAGE#", "")),
            status=ExecutionState(item["status"]),
            context=self._deserialize_context(item["context"]),
            ttl_seconds=item.get("ttl", 300),
        )

    def _serialize_result(self, result) -> dict:
        """Serialize task result."""
        import json

        return {
            "success": result.success,
            "output": result.output,
            "error": result.error,
            "metrics": result.metrics,
        }
