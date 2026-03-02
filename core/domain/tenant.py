"""Multi-tenant domain entities for Agentic AI Framework.

This module defines tenant-related entities for pay-per-go SaaS model
with database isolation and per-request billing.
"""

from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime, timedelta
from uuid import UUID, uuid4
from decimal import Decimal

from core.domain import (
    Agent,
    Task,
)


# ============================================================================
# Tenant Domain Entities
# ============================================================================


@dataclass
class Tenant:
    """Represents a tenant in multi-tenant SaaS system.
    
    Physical isolation achieved via DynamoDB table prefix:
    - tenant_{tenant_id}_agents
    - tenant_{tenant_id}_tasks
    - tenant_{tenant_id}_state
    - tenant_{tenant_id}_billing
    """
    
    tenant_name: str
    tenant_email: str
    
    tenant_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_status: str = "active"
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    
    # Billing configuration (optional to avoid circular dependency)
    billing_config: Optional["BillingConfig"] = None
    quota: Optional["TenantQuota"] = None
    
    # Optional subscription details
    subscription_id: Optional[str] = None
    subscription_tier: Optional[str] = None  # e.g., "basic", "pro", "enterprise"


@dataclass
class TenantStatus:
    """Tenant lifecycle status."""
    
    ACTIVE = "active"
    SUSPENDED = "suspended"  # For billing issues
    TERMINATED = "terminated"  # Account closed
    PROVISIONING = "provisioning"  # Setting up tenant tables


@dataclass
class TenantContext:
    """Runtime context for tenant operations.
    
    Injected into all agent operations to ensure isolation.
    """
    
    tenant_id: str
    tenant_name: str
    billing: "TenantBilling"
    quota: "TenantQuota"
    
    # Cached for performance (avoid database lookups in hot path)
    _cached_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class BillingConfig:
    """Per-request billing configuration.
    
    Simple, predictable SaaS pricing model:
    - Flat fee per LLM request (no per-token accounting)
    - Separate pricing for Titan Mode reactive path
    - Free tier with monthly request limit
    """
    
    # Pricing
    cost_per_request: Decimal = Decimal("0.001")  # $0.001 per LLM request
    cost_per_titan_inference: Decimal = Decimal("0.0001")  # $0.0001 per Titan inference
    currency: str = "USD"
    
    # Free tier
    free_tier_requests: int = 1000  # 1000 free requests per month
    free_tier_valid_days: int = 30  # Free trial period
    
    # Billing cycle
    billing_cycle_days: int = 30
    billing_cycle_start_day: int = 1  # Day of month


@dataclass
class TenantBilling:
    """Billing tracking for a tenant.
    
    Tracks LLM requests and calculates costs per billing cycle.
    """
    
    tenant_id: str
    billing_cycle_start: datetime
    billing_cycle_end: datetime
    
    # Usage counters
    llm_request_count: int = 0
    titan_inference_count: int = 0
    
    # Total cost (aggregated from both types)
    total_cost: Decimal = Decimal("0.00")
    
    # Status
    billing_status: str = "active"
    invoice_generated: bool = False
    invoice_url: Optional[str] = None
    
    # Last updated
    last_calculated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class BillingStatus:
    """Billing record status."""
    
    ACTIVE = "active"
    PAUSED = "paused"  # For billing issues
    OVERDUE = "overdue"
    CANCELLED = "cancelled"


@dataclass
class TenantQuota:
    """Resource quota limits for tenant.
    
    Enforces rate limiting and resource allocation to prevent abuse
    and ensure fair resource sharing.
    """
    
    tenant_id: str
    
    # Rate limits (prevent spam/abuse)
    max_requests_per_minute: int = 60  # 60 requests/minute
    max_requests_per_hour: int = 1000  # 1000 requests/hour
    max_requests_per_day: int = 10000  # 10000 requests/day
    
    # Concurrent task limits (resource allocation)
    max_concurrent_tasks: int = 10  # Max 10 tasks running simultaneously
    max_titan_concurrent: int = 5  # Max 5 Titan inferences simultaneously
    
    # Storage limits (future: agent/task counts, state size)
    max_agents: Optional[int] = None
    max_active_tasks: Optional[int] = None
    max_state_size_mb: Optional[int] = None


@dataclass
class QuotaStatus:
    """Result of quota check.
    
    Used by agents to determine if request is allowed.
    """
    
    tenant_id: str
    allowed: bool
    reason: Optional[str] = None
    retry_after: Optional[datetime] = None
    quota_remaining: Optional[int] = None
    quota_limit: Optional[int] = None
    
    @classmethod
    def create_allowed(cls, tenant_id: str) -> "QuotaStatus":
        """Create allowed status."""
        return cls(
            tenant_id=tenant_id,
            allowed=True,
            reason=None,
        )
    
    @classmethod
    def denied_rate_limit(
        cls,
        tenant_id: str,
        retry_after: datetime,
        limit_type: str,
    ) -> "QuotaStatus":
        """Create denied status for rate limit."""
        return cls(
            tenant_id=tenant_id,
            allowed=False,
            reason=f"Rate limit exceeded: {limit_type}",
            retry_after=retry_after,
            quota_remaining=0,
        )
    
    @classmethod
    def denied_quota_exceeded(
        cls,
        tenant_id: str,
        retry_after: datetime,
        quota_type: str,
        remaining: int,
        limit: int,
    ) -> "QuotaStatus":
        """Create denied status for quota exceeded."""
        return cls(
            tenant_id=tenant_id,
            allowed=False,
            reason=f"Quota exceeded: {quota_type} ({remaining}/{limit})",
            retry_after=retry_after,
            quota_remaining=remaining,
            quota_limit=limit,
        )


@dataclass
class TenantTaskExecution:
    """Task execution with tenant context.
    
    Extends core TaskExecution with tenant isolation.
    """
    
    tenant_id: str
    description: str
    tenant_context: Optional["TenantContext"] = None
    
    task_id: UUID = field(default_factory=uuid4)
    assigned_to: Optional[UUID] = None
    lifecycle: str = "pending"
    
    # Execution metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Result
    result: Optional[str] = None
    error: Optional[str] = None
    
    # Billing tracking
    is_titan_inference: bool = False  # Mark if Titan Mode was used
    billed: bool = False  # Mark if this task was billed
    billing_cost: Decimal = Decimal("0.00")  # Cost for this specific execution


@dataclass
class BillingRecord:
    """Individual billing record for LLM request.
    
    Written to tenant_{tenant_id}_billing table for aggregation.
    """
    
    tenant_id: str
    request_type: str  # "llm_request" or "titan_inference"
    cost: Decimal  # $0.001 for LLM, $0.0001 for Titan
    billing_cycle: str  # e.g., "2026-03"
    
    record_id: UUID = field(default_factory=uuid4)
    task_id: Optional[UUID] = None
    agent_id: Optional[UUID] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    aggregated: bool = False  # Whether included in invoice yet


@dataclass
class RequestType:
    """Type of request for billing."""
    
    LLM_REQUEST = "llm_request"
    TITAN_INFERENCE = "titan_inference"


# ============================================================================
# Tenant Creation and Management
# ============================================================================


class TenantManager:
    """Manages tenant lifecycle (creation, provisioning, deletion).
    
    Responsible for:
    - Creating tenant record
    - Provisioning DynamoDB tables (with tenant_id prefix)
    - Setting up initial quota and billing
    - Deleting tenant and cleaning up tables
    """
    
    def __init__(self, table_factory):
        """Initialize tenant manager with DynamoDB table factory."""
        self._table_factory = table_factory
        self._tenants = {}

    async def create_tenant(
        self,
        tenant_name: str,
        tenant_email: str,
        billing_config: Optional["BillingConfig"] = None,
        quota: Optional["TenantQuota"] = None,
    ) -> "Tenant":
        """Create new tenant with isolated database tables.
        
        Steps:
        1. Generate tenant_id
        2. Create Tenant record
        3. Provision DynamoDB tables (tenant_{tenant_id}_*)
        4. Set up initial billing and quota
        5. Return Tenant entity
        """
        # Note: Table provisioning would be done by infrastructure layer
        # This is simplified for now - actual implementation would
        # use TenantAwareDynamoDBAdapter from tenant_adapter.py
        
        # 1. Generate tenant_id
        tenant_id = str(uuid4())
        
        # 2. Default billing config if not provided
        if billing_config is None:
            billing_config = BillingConfig()
        
        # 3. Default quota if not provided
        if quota is None:
            quota = TenantQuota(tenant_id=tenant_id)
        
        # 4. Create Tenant entity
        tenant = Tenant(
            tenant_id=tenant_id,
            tenant_name=tenant_name,
            tenant_email=tenant_email,
            billing_config=billing_config,
            quota=quota,
        )
        
        # 5. Table provisioning would happen here in production
        # via TenantAwareDynamoDBAdapter.create_if_not_exists()
        # For now, just log what tables would be created
        table_names = [
            f"tenant_{tenant_id}_agents",
            f"tenant_{tenant_id}_tasks",
            f"tenant_{tenant_id}_state",
            f"tenant_{tenant_id}_billing",
        ]
        print(f"Would provision tables: {', '.join(table_names)}")
        
        # 6. Create initial billing record
        billing = TenantBilling(
            tenant_id=tenant_id,
            billing_cycle_start=datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0),
            billing_cycle_end=datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0) + timedelta(days=30),
        )
        
        # Note: Billing storage would happen via TenantAwareDynamoDBAdapter
        print(f"Created initial billing record for tenant {tenant_id}")
        
        # Store in registry
        self._tenants[tenant_id] = tenant
        
        return tenant
    
    async def delete_tenant(self, tenant_id: str) -> None:
        """Delete tenant and all associated data.
        
        Steps:
        1. Mark tenant as TERMINATED
        2. Delete tenant tables
        3. Clean up billing records
        """
        if tenant_id in self._tenants:
            del self._tenants[tenant_id]
        
        # Note: Table deletion would be done by infrastructure layer
        # This is simplified for now
        
        # 1. Mark as terminated (soft delete first)
        # (Implementation: update tenant status in tenant registry table)
        
        # 2. Delete tenant tables
        table_names = [
            f"tenant_{tenant_id}_agents",
            f"tenant_{tenant_id}_tasks",
            f"tenant_{tenant_id}_state",
            f"tenant_{tenant_id}_billing",
        ]
        print(f"Would delete tables: {', '.join(table_names)}")
        
        # 3. Clean up billing records from billing registry
        # (Implementation: delete from billing registry table)
    
    async def get_tenant(self, tenant_id: str) -> Optional["Tenant"]:
        """Retrieve tenant by ID."""
        return self._tenants.get(tenant_id)

