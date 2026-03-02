"""Tenant-aware DynamoDB adapter for multi-tenant isolation.

Provides DynamoDB table access with tenant-specific table naming:
- tenant_{tenant_id}_agents
- tenant_{tenant_id}_tasks
- tenant_{tenant_id}_state
- tenant_{tenant_id}_billing

This ensures complete physical data isolation between tenants.
"""

from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime

from core.domain import (
    Agent,
    Task,
    ConversationContext,
    SessionRehydration,
    ExecutionState,
)

from core.domain.tenant import (
    Tenant,
    TenantContext,
)


class DynamoDBTable:
    """Wrapper for DynamoDB table with tenant-specific naming."""
    
    def __init__(self, table_name: str, boto3_table: Any):
        self.table_name = table_name
        self._boto3_table = boto3_table
    
    async def create_if_not_exists(self) -> None:
        """Create table if it doesn't exist."""
        try:
            await self._boto3_table.create()
        except Exception:
            # Table might already exist, that's okay
            pass
    
    async def put_item(self, item: Dict[str, Any]) -> None:
        """Put item into table."""
        await self._boto3_table.put_item(Item=item)
    
    async def get_item(self, key: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Get item from table."""
        response = await self._boto3_table.get_item(Key=key)
        return response.get("Item")
    
    async def query_items(
        self,
        key_condition: Dict[str, Any],
        filter_expression: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Query items from table."""
        params = {
            "KeyConditionExpression": key_condition,
        }
        
        if filter_expression:
            params["FilterExpression"] = filter_expression
        
        response = await self._boto3_table.query(**params)
        return response.get("Items", [])
    
    async def update_item(self, key: Dict[str, Any], updates: Dict[str, Any]) -> None:
        """Update item in table."""
        update_expression = {
            k: f"SET {k} = :{v}"
            for k, v in updates.items()
        }
        update_expression_str = " ".join(update_expression.values())
        
        await self._boto3_table.update_item(
            Key=key,
            UpdateExpression=update_expression_str,
        )
    
    async def delete_item(self, key: Dict[str, Any]) -> None:
        """Delete item from table."""
        await self._boto3_table.delete_item(Key=key)
    
    async def delete_table(self) -> None:
        """Delete table."""
        await self._boto3_table.delete()


class TenantAwareDynamoDBAdapter:
    """DynamoDB adapter that supports multi-tenant isolation.
    
    Uses prefix-based table naming for physical data separation:
    - tenant_{tenant_id}_agents
    - tenant_{tenant_id}_tasks
    - tenant_{tenant_id}_state
    - tenant_{tenant_id}_billing
    """
    
    def __init__(self, tenant_id: str, boto3_client: Any, table_prefix: str = "tenant_"):
        """Initialize tenant-aware adapter.
        
        Args:
            tenant_id: Unique tenant identifier
            boto3_client: Boto3 client for DynamoDB access
            table_prefix: Prefix for table names (default: "tenant_")
        """
        self._tenant_id = tenant_id
        self._boto3_client = boto3_client
        self._table_prefix = table_prefix
        
        # Table caches (lazy initialization)
        self._agents_table: Optional[DynamoDBTable] = None
        self._tasks_table: Optional[DynamoDBTable] = None
        self._state_table: Optional[DynamoDBTable] = None
        self._billing_table: Optional[DynamoDBTable] = None
    
    def _get_table_name(self, suffix: str) -> str:
        """Generate tenant-specific table name.
        
        Args:
            suffix: Table type suffix (e.g., "agents", "tasks")
        
        Returns:
            Table name with tenant prefix
        """
        return f"{self._table_prefix}{self._tenant_id}_{suffix}"
    
    def _get_agents_table(self) -> DynamoDBTable:
        """Get or create agents table."""
        if self._agents_table is None:
            # Create boto3 table resource
            from aioboto3 import resource
            table_name = self._get_table_name("agents")
            
            # Define table schema
            table_schema = resource.Table(
                table_name,
                schema=[
                    resource.Attribute("agent_id", "S"),
                    resource.Attribute("identity", "M"),
                    resource.Attribute("status", "S"),
                    resource.Attribute("active_tasks", "SS"),
                    resource.Attribute("task_history", "SS"),
                    resource.Attribute("capabilities", "SS"),
                ],
                billing_mode="PAY_PER_REQUEST",
                throughput={"read": 5, "write": 5},
                provisioned_throughput={"read": 10, "write": 10},
            )
            
            # Create table
            table = DynamoDBTable(table_name, self._boto3_client.meta, table_schema)
            
            # Create in DynamoDB if not exists
            import asyncio
            asyncio.create_task(table.create())
            
            self._agents_table = table
        
        return self._agents_table
    
    def _get_tasks_table(self) -> DynamoDBTable:
        """Get or create tasks table."""
        if self._tasks_table is None:
            from aioboto3 import resource
            table_name = self._get_table_name("tasks")
            
            table_schema = resource.Table(
                table_name,
                schema=[
                    resource.Attribute("task_id", "S"),
                    resource.Attribute("description", "S"),
                    resource.Attribute("assigned_to", "S"),
                    resource.Attribute("lifecycle", "S"),
                    resource.Attribute("created_by", "S"),
                    resource.Attribute("created_at", "S"),
                    resource.Attribute("tenant_id", "S"),  # Critical for isolation
                ],
                billing_mode="PAY_PER_REQUEST",
                throughput={"read": 10, "write": 5},
            )
            
            table = DynamoDBTable(table_name, self._boto3_client.meta, table_schema)
            import asyncio
            asyncio.create_task(table.create())
            
            self._tasks_table = table
        
        return self._tasks_table
    
    def _get_state_table(self) -> DynamoDBTable:
        """Get or create state table."""
        if self._state_table is None:
            from aioboto3 import resource
            table_name = self._get_table_name("state")
            
            table_schema = resource.Table(
                table_name,
                schema=[
                    resource.Attribute("conversation_id", "S"),
                    resource.Attribute("agent_id", "S"),
                    resource.Attribute("tenant_id", "S"),
                    resource.Attribute("messages", "L"),
                    resource.Attribute("variables", "M"),
                    resource.Attribute("updated_at", "S"),
                ],
                billing_mode="PAY_PER_REQUEST",
                throughput={"read": 5, "write": 5},
            )
            
            table = DynamoDBTable(table_name, self._boto3_client.meta, table_schema)
            import asyncio
            asyncio.create_task(table.create())
            
            self._state_table = table
        
        return self._state_table
    
    def _get_billing_table(self) -> DynamoDBTable:
        """Get or create billing table."""
        if self._billing_table is None:
            from aioboto3 import resource
            table_name = self._get_table_name("billing")
            
            table_schema = resource.Table(
                table_name,
                schema=[
                    resource.Attribute("billing_cycle", "S"),
                    resource.Attribute("llm_request_count", "N"),
                    resource.Attribute("titan_inference_count", "N"),
                    resource.Attribute("total_cost", "N"),
                    resource.Attribute("billing_status", "S"),
                    resource.Attribute("invoice_generated", "BOOL"),
                ],
                billing_mode="PAY_PER_REQUEST",
                throughput={"read": 10, "write": 5},
            )
            
            table = DynamoDBTable(table_name, self._boto3_client.meta, table_schema)
            import asyncio
            asyncio.create_task(table.create())
            
            self._billing_table = table
        
        return self._billing_table
    
    # ========================================================================
    # Agent Operations
    # ========================================================================
    
    async def save_agent(self, agent: Agent) -> None:
        """Save agent to tenant-specific table."""
        table = await self._get_agents_table()
        item = {
            "agent_id": str(agent.identity.agent_id),
            "identity": {
                "name": agent.identity.name,
                "version": agent.identity.version,
                "agent_id": str(agent.identity.agent_id),
                "capabilities": [
                    {
                        "name": cap.name,
                        "description": cap.description,
                        "input_schema": cap.input_schema,
                    }
                    for cap in agent.identity.capabilities
                ],
            },
            "status": agent.status.value,
            "active_tasks": [str(t) for t in agent.active_tasks],
            "task_history": [str(t) for t in agent.task_history],
        }
        await table.put_item(Item=item)
    
    async def find_agent_by_id(self, agent_id: UUID) -> Optional[Agent]:
        """Find agent by ID in tenant-specific table."""
        table = await self._get_agents_table()
        
        key = {"agent_id": str(agent_id)}
        response = await table.get_item(Key=key)
        
        if not response.get("Item"):
            return None
        
        item = response["Item"]
        
        # Reconstruct Agent object
        from core.domain import AgentIdentity, AgentCapability, AgentStatus
        from uuid import UUID
        
        identity_data = item["identity"]
        capabilities = [
            AgentCapability(
                name=cap["name"],
                description=cap["description"],
                input_schema=cap["input_schema"],
            )
            for cap in identity_data["capabilities"]
        ]
        
        identity = AgentIdentity(
            agent_id=UUID(identity_data["agent_id"]),
            name=identity_data["name"],
            version=identity_data["version"],
            capabilities=capabilities,
        )
        
        agent = Agent(identity=identity)
        agent.status = AgentStatus(item["status"])
        agent.active_tasks = {UUID(t) for t in item.get("active_tasks", [])}
        agent.task_history = {UUID(t) for t in item.get("task_history", [])}
        
        return agent
    
    async def find_agents_by_capability(self, capability_name: str) -> List[Agent]:
        """Find agents with capability in tenant-specific table."""
        table = await self._get_agents_table()
        
        # Use filter expression for efficient query
        from aioboto3.dynamodb.conditions import Attr
        filter_expr = Attr("capabilities").contains({"name": capability_name})
        
        response = await table.query(
            key_condition=Attr("agent_id").eq("dummy"),  # Always true, filter does the work
            filter_expression=str(filter_expr),
        )
        
        agents = []
        for item in response.get("Items", []):
            # Parse and reconstruct Agent
            identity_data = item["identity"]
            capabilities = [
                AgentCapability(
                    name=cap["name"],
                    description=cap["description"],
                    input_schema=cap["input_schema"],
                )
                for cap in identity_data["capabilities"]
            ]
            
            identity = AgentIdentity(
                agent_id=UUID(identity_data["agent_id"]),
                name=identity_data["name"],
                version=identity_data["version"],
                capabilities=capabilities,
            )
            
            agent = Agent(identity=identity)
            agent.status = AgentStatus(item["status"])
            agent.active_tasks = {UUID(t) for t in item.get("active_tasks", [])}
            agent.task_history = {UUID(t) for t in item.get("task_history", [])}
            
            agents.append(agent)
        
        return agents
    
    # ========================================================================
    # Task Operations
    # ========================================================================
    
    async def save_task(self, task: "Task", tenant_id: str) -> None:
        """Save task to tenant-specific table with tenant_id."""
        table = await self._get_tasks_table()
        item = {
            "task_id": str(task.task_id),
            "description": task.description,
            "assigned_to": str(task.assigned_to) if task.assigned_to else None,
            "lifecycle": task.lifecycle.value,
            "created_by": str(task.created_by),
            "created_at": datetime.utcnow().isoformat(),
            "tenant_id": tenant_id,  # Critical for isolation
        }
        await table.put_item(Item=item)
    
    async def find_task_by_id(self, task_id: UUID, tenant_id: str) -> Optional["Task"]:
        """Find task by ID in tenant-specific table."""
        table = await self._get_tasks_table()
        
        key = {"task_id": str(task_id)}
        response = await table.get_item(Key=key)
        
        if not response.get("Item"):
            return None
        
        item = response["Item"]
        
        # Reconstruct Task object
        from core.domain import TaskLifecycle
        from uuid import UUID
        
        task = Task(
            description=item["description"],
            created_by=UUID(item["created_by"]),
        )
        task.task_id = UUID(item["task_id"])
        task.assigned_to = UUID(item["assigned_to"]) if item.get("assigned_to") else None
        task.lifecycle = TaskLifecycle(item["lifecycle"])
        
        # Verify tenant_id matches (security check)
        if item.get("tenant_id") != tenant_id:
            raise ValueError(f"Task belongs to different tenant: {item.get('tenant_id')}")
        
        return task
    
    async def find_tasks_by_agent(self, agent_id: UUID) -> List["Task"]:
        """Find all tasks for an agent in tenant-specific table."""
        table = await self._get_tasks_table()
        
        # Use GSI on assigned_to for fast lookup
        from aioboto3.dynamodb.conditions import Attr
        filter_expr = Attr("assigned_to").eq(str(agent_id))
        
        response = await table.query(
            key_condition=Attr("task_id").eq("dummy"),  # Scan all items
            filter_expression=str(filter_expr),
        )
        
        tasks = []
        for item in response.get("Items", []):
            task = Task(
                description=item["description"],
                created_by=UUID(item["created_by"]),
            )
            task.task_id = UUID(item["task_id"])
            task.assigned_to = UUID(item["assigned_to"]) if item.get("assigned_to") else None
            task.lifecycle = TaskLifecycle(item["lifecycle"])
            
            tasks.append(task)
        
        return tasks
    
    # ========================================================================
    # State Operations
    # ========================================================================
    
    async def save_context(self, context: "ConversationContext", tenant_id: str) -> None:
        """Save context to tenant-specific table."""
        table = await self._get_state_table()
        item = {
            "conversation_id": str(context.conversation_id),
            "agent_id": str(context.agent_id),
            "tenant_id": tenant_id,  # Critical for isolation
            "messages": context.messages,
            "variables": context.variables,
            "updated_at": datetime.utcnow().isoformat(),
        }
        await table.put_item(Item=item)
    
    async def get_context(self, conversation_id: UUID, tenant_id: str) -> Optional["ConversationContext"]:
        """Get context by ID in tenant-specific table."""
        table = await self._get_state_table()
        
        key = {"conversation_id": str(conversation_id)}
        response = await table.get_item(Key=key)
        
        if not response.get("Item"):
            return None
        
        item = response["Item"]
        
        # Verify tenant_id matches (security check)
        if item.get("tenant_id") != tenant_id:
            raise ValueError(f"Context belongs to different tenant: {item.get('tenant_id')}")
        
        # Reconstruct ConversationContext
        context = ConversationContext(
            conversation_id=UUID(item["conversation_id"]),
            agent_id=UUID(item["agent_id"]),
            user_id=item.get("user_id"),
        )
        context.messages = item.get("messages", [])
        context.variables = item.get("variables", {})
        
        return context
    
    # ========================================================================
    # Billing Operations
    # ========================================================================
    
    async def save_billing_record(self, billing_data: Dict[str, Any], tenant_id: str) -> None:
        """Save billing record to tenant-specific table.
        
        Args:
            billing_data: Billing record data from BillingService
            tenant_id: Tenant identifier
        """
        table = await self._get_billing_table()
        
        # Determine which counter to update
        request_type = billing_data.get("request_type")
        
        if request_type == "llm_request":
            update_expr = "ADD llm_request_count :one"
        elif request_type == "titan_inference":
            update_expr = "ADD titan_inference_count :one"
        else:
            raise ValueError(f"Unknown request type: {request_type}")
        
        # Update cost
        update_cost = f"ADD total_cost :decimal({billing_data.get('cost', 0)})"
        
        key = {"billing_cycle": billing_data.get("billing_cycle")}
        
        await table.update_item(
            Key=key,
            UpdateExpression=f"{update_expr} {update_cost}",
        )
    
    async def get_billing(self, billing_cycle: str, tenant_id: str) -> Dict[str, Any]:
        """Get billing record by cycle in tenant-specific table."""
        table = await self._get_billing_table()
        
        key = {"billing_cycle": billing_cycle}
        response = await table.get_item(Key=key)
        
        if not response.get("Item"):
            # Return empty billing record
            return {
                "billing_cycle": billing_cycle,
                "llm_request_count": 0,
                "titan_inference_count": 0,
                "total_cost": 0.0,
                "billing_status": "active",
                "invoice_generated": False,
                "invoice_url": None,
            }
        
        item = response["Item"]
        return item
    
    # ========================================================================
    # Table Lifecycle
    # ========================================================================
    
    async def delete_all_tables(self) -> None:
        """Delete all tenant-specific tables for this tenant.
        
        Call this when deleting a tenant to clean up resources.
        """
        tables = [
            self._get_agents_table(),
            self._get_tasks_table(),
            self._get_state_table(),
            self._get_billing_table(),
        ]
        
        for table in tables:
            await table.delete_table()
        
        # Reset caches
        self._agents_table = None
        self._tasks_table = None
        self._state_table = None
        self._billing_table = None


# ============================================================================
# Factory Function
# ============================================================================


def create_tenant_adapter(tenant_id: str, boto3_client: Any) -> TenantAwareDynamoDBAdapter:
    """Factory function to create tenant-aware DynamoDB adapter.
    
    Args:
        tenant_id: Unique tenant identifier
        boto3_client: Boto3 client for DynamoDB access
    
    Returns:
        TenantAwareDynamoDBAdapter configured for the tenant
    """
    return TenantAwareDynamoDBAdapter(tenant_id, boto3_client)
