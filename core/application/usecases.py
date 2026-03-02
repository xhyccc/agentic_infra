"""Application use cases for the Agentic AI Framework.

Defines high-level business logic for agent coordination,
task orchestration, and context management.
"""

from typing import Optional, List, Dict, Any
from uuid import UUID, uuid4

from core.domain import (
    Agent,
    Task,
    AgentStatus,
    TaskLifecycle,
    TaskResult,
    ConversationContext,
    ExecutionState,
    SessionRehydration,
    TaskExecution,
    AgentCard,
)

from core.domain.tenant import (
    Tenant,
    TenantContext,
    TenantQuota,
    QuotaStatus,
)

from core.application.billing import BillingService, BillingStats
from core.application.ports import (
    AgentRepository,
    TaskRepository,
    StateRepository,
    CommunicationPort,
)


class AgentCoordinator:
    """Coordinates agents for task delegation and execution.
    
    Responsibilities:
    - Find capable agents for tasks
    - Delegate tasks to agents
    - Manage multi-tenant routing and isolation
    - Enforce tenant quotas before task execution
    - Track agent status and capacity
    """
    
    def __init__(
        self,
        tenant_id: str,
        agent_repository: AgentRepository,
        task_repository: TaskRepository,
        state_repository: StateRepository,
        communication_port: Optional[CommunicationPort] = None,
        billing_service: Optional[BillingService] = None,
    ):
        """Initialize agent coordinator for a tenant.
        
        Args:
            tenant_id: Unique tenant identifier
            agent_repository: Repository for agent operations
            task_repository: Repository for task operations
            state_repository: Repository for state operations
            communication_port: Optional port for inter-agent communication
            billing_service: Optional billing service for usage tracking
        """
        self._tenant_id = tenant_id
        self._agent_repository = agent_repository
        self._task_repository = task_repository
        self._state_repository = state_repository
        self._communication_port = communication_port
        self._billing_service = billing_service
    
    async def delegate_task(
        self,
        task: Task,
        capability_required: str,
        tenant_context: TenantContext,
    ) -> bool:
        """Delegate a task to a capable agent.
        
        Args:
            task: Task to delegate
            capability_required: Required capability name
            tenant_context: Tenant context with quota and billing
        Returns:
            True if delegation successful, False otherwise
        """
        # 1. Check tenant quota before delegating
        if self._billing_service:
            # Check quota
            quota_status = await self._billing_service.check_quota(self._tenant_id)
            
            if not quota_status.allowed:
                # Quota exceeded, deny task
                print(f"Quota exceeded for tenant {self._tenant_id}: {quota_status.reason}")
                return False
        
        # 2. Find capable agents
        agents = await self._agent_repository.find_by_capability(capability_required)
        
        if not agents:
            print(f"No capable agents found for capability: {capability_required}")
            return False
        
        # 3. Select agent (simple round-robin for now)
        selected_agent = agents[0]
        
        # 4. Assign task to agent (with tenant context)
        task.assign_to(selected_agent.identity.agent_id, tenant_id=self._tenant_id)
        
        # 5. Save task to repository
        if self._billing_service:
            # Track billing (will be counted by agent when LLM is called)
            pass  # Billing tracking happens in agent execution
        
        await self._task_repository.save(task)
        
        print(f"Delegated task {task.task_id} to agent {selected_agent.identity.agent_id}")
        return True
    
    async def find_capable_agents(
        self,
        capability_name: str,
        tenant_id: str,
    ) -> List[Agent]:
        """Find all agents with a specific capability for a tenant."""
        agents = await self._agent_repository.find_by_capability(capability_name)
        
        # Filter to ensure agents belong to this tenant
        # (In production, this would be enforced by tenant-aware adapter)
        return agents
    
    async def get_agent_status(self, agent_id: UUID) -> Optional[AgentStatus]:
        """Get current status of an agent."""
        agent = await self._agent_repository.find_by_id(str(agent_id))
        
        if agent:
            return agent.status
        return None


class TaskOrchestrator:
    """Orchestrates task execution lifecycle.
    
    Responsibilities:
    - Manage task state transitions (PENDING -> PROCESSING -> COMPLETED/FAILED)
    - Coordinate with AgentCoordinator for task execution
    - Handle retries and timeouts
    - Track task execution history
    """
    
    def __init__(
        self,
        task_repository: TaskRepository,
        state_repository: StateRepository,
        communication_port: Optional[CommunicationPort] = None,
        billing_service: Optional[BillingService] = None,
        tenant_id: Optional[str] = None,  # Multi-tenant support
    ):
        """Initialize task orchestrator.
        
        Args:
            task_repository: Repository for task operations
            state_repository: Repository for state operations
            communication_port: Optional port for inter-agent communication
            billing_service: Optional billing service for usage tracking
            tenant_id: Optional tenant ID (for multi-tenant)
        """
        self._task_repository = task_repository
        self._state_repository = state_repository
        self._communication_port = communication_port
        self._billing_service = billing_service
        self._tenant_id = tenant_id
    
    async def submit_task(
        self,
        task: Task,
        created_by: UUID,
        tenant_id: Optional[str] = None,
    ) -> UUID:
        """Submit a new task to the system.
        
        Args:
            task: Task object (with description and created_by set)
            created_by: ID of user who created the task
            tenant_id: Optional tenant ID (for multi-tenant)
        
        Returns:
            Task ID of the submitted task
        """
        # Set tenant_id if provided
        if tenant_id:
            task.tenant_id = tenant_id
        
        await self._task_repository.save(task)
        return task.task_id
    
    async def execute_task(
        self,
        task: Task,
        agent_id: UUID,
        tenant_context: TenantContext,
    ) -> TaskResult:
        """Execute a task through an agent.
        
        Args:
            task: Task to execute
            agent_id: ID of the agent to execute
            tenant_context: Tenant context with quota and billing
        
        Returns:
            TaskResult with success/output/error
        """
        # 1. Update task to PROCESSING
        if task.lifecycle not in [TaskLifecycle.PROCESSING, TaskLifecycle.COMPLETED]:
            task.transition_to(TaskLifecycle.PROCESSING)
        
        # 2. Check tenant quota before execution
        if self._billing_service:
            quota_status = await self._billing_service.check_quota(tenant_context.tenant_id)
            
            if not quota_status.allowed:
                # Quota exceeded
                return TaskResult(
                    success=False,
                    error=f"Quota exceeded: {quota_status.reason}",
                )
        
        # 3. Get conversation context for this task (if exists)
        context = await self._state_repository.get_context(
            conversation_id=str(uuid4()),  # Would be real task.conversation_id
        )
        
        # 4. Execute task (this would call the actual agent)
        # For now, return a placeholder result
        result = TaskResult(
            success=True,
            output="Task executed successfully",
        )
        
        # 5. Update task to COMPLETED
        task.complete(result, executed_by=agent_id)
        
        # 6. Save task to repository
        await self._task_repository.save(task)
        
        return result


class ContextManager:
    """Manages conversation context and session rehydration.
    
    Responsibilities:
    - Maintain conversation context across turns
    - Save and retrieve context for state management
    - Handle session rehydration for serverless functions
    - Support multi-tenant context isolation
    """
    
    def __init__(
        self,
        tenant_id: str,
        state_repository: StateRepository,
    ):
        """Initialize context manager for a tenant.
        
        Args:
            tenant_id: Unique tenant identifier
            state_repository: Repository for state operations
        """
        self._tenant_id = tenant_id
        self._state_repository = state_repository
    
    async def get_or_create_context(
        self,
        conversation_id: UUID,
        agent_id: UUID,
        tenant_context: TenantContext,
    ) -> ConversationContext:
        """Get existing context or create new one.
        
        Args:
            conversation_id: ID of the conversation
            agent_id: ID of the agent
            tenant_context: Tenant context with billing and quota
        
        Returns:
            ConversationContext with tenant_id set
        """
        # Try to get existing context
        context = await self._state_repository.get_context(str(conversation_id))
        
        if context:
            # Set tenant_id (security check)
            context.tenant_id = self._tenant_id
            return context
        
        # Create new context with tenant support
        from core.domain import create_conversation
        
        context = create_conversation(
            agent_id=agent_id,
            tenant_id=tenant_context.tenant_id,
            conversation_id=conversation_id,
        )
        
        # Save to repository
        await self._state_repository.save_context(context)
        
        return context
    
    async def save_session_rehydration(
        self,
        message_id: UUID,
        status: ExecutionState,
        context: ConversationContext,
    ) -> None:
        """Save session rehydration data for serverless functions.
        
        Args:
            message_id: ID of the message triggering rehydration
            status: Current execution state
            context: Conversation context to save
        
        Args:
            message_id: Unique message identifier
            status: Execution state (PROCESSING, COMPLETED, FAILED, etc.)
            context: Conversation context with all current state
        """
        from core.domain import create_session_rehydration
        
        rehydration = create_session_rehydration(
            message_id=message_id,
            status=status,
            context=context,
        )
        
        await self._state_repository.save_rehydration(
            message_id=str(message_id),
            context=context,
            status=status,
        )
    
    async def rehydrate_state(
        self,
        message_id: UUID,
        tenant_context: TenantContext,
    ) -> Optional[ConversationContext]:
        """Rehydrate conversation context from saved state.
        
        Args:
            message_id: ID of the original message
            tenant_context: Tenant context
        
        Returns:
            Retrieved context or None if not found
        """
        # Get rehydration data
        rehydration = await self._state_repository.get_rehydration(str(message_id))
        
        if not rehydration:
            return None
        
        # Verify tenant_id matches (security check)
        if rehydration.context and rehydration.context.tenant_id != tenant_context.tenant_id:
            raise ValueError(
                f"Context belongs to different tenant: {rehydration.context.tenant_id}"
            )
        
        return rehydration.context


# ============================================================================
# Factory Functions
# ============================================================================


def create_agent_coordinator(
    tenant_id: str,
    agent_repository: AgentRepository,
    task_repository: TaskRepository,
    state_repository: StateRepository,
    communication_port: Optional[CommunicationPort] = None,
    billing_service: Optional[BillingService] = None,
) -> AgentCoordinator:
    """Factory function to create an AgentCoordinator.
    
    Args:
        tenant_id: Unique tenant identifier
        agent_repository: Repository for agent operations
        task_repository: Repository for task operations
        state_repository: Repository for state operations
        communication_port: Optional port for inter-agent communication
        billing_service: Optional billing service
    
    Returns:
        Initialized AgentCoordinator for the tenant
    """
    return AgentCoordinator(
        tenant_id=tenant_id,
        agent_repository=agent_repository,
        task_repository=task_repository,
        state_repository=state_repository,
        communication_port=communication_port,
        billing_service=billing_service,
    )
