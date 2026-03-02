"""Tenant provider service for multi-tenant access.

Provides tenant configuration, quota, and billing data
from DynamoDB tenant-aware tables.
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, List
from uuid import UUID, uuid4
from datetime import datetime, timedelta
from decimal import Decimal

from core.domain.tenant import (
    Tenant,
    TenantContext,
    TenantQuota,
    TenantBilling,
    QuotaStatus,
    BillingStatus,
    BillingConfig,
    TenantManager,
    RequestType,
    TenantStatus,
)

from infrastructure.state.storage.dynamodb.tenant_adapter import (
    TenantAwareDynamoDBAdapter,
    create_tenant_adapter,
)


@dataclass
class TenantQuotaConfig:
    """Quota configuration for a tenant."""
    
    tenant_id: str
    max_requests_per_minute: int = 60
    max_requests_per_hour: int = 1000
    max_requests_per_day: int = 10000
    max_concurrent_tasks: int = 10
    max_titan_concurrent: int = 5


@dataclass
class TenantQuotaWithStats:
    """Quota configuration with current usage statistics."""
    
    tenant_id: str
    config: TenantQuotaConfig
    quota: TenantQuota
    
    # Real-time counters (for in-memory rate limiting)
    requests_this_minute: int = 0
    requests_this_hour: int = 0
    requests_this_day: int = 0
    last_minute_reset: datetime = field(default_factory=datetime.utcnow)
    last_hour_reset: datetime = field(default_factory=datetime.utcnow)
    last_day_reset: datetime = field(default_factory=datetime.utcnow)
    
    # Active tasks tracking
    active_tasks: List[UUID] = field(default_factory=list)
    
    def can_make_request(self) -> bool:
        """Check if tenant can make a request based on real-time counters."""
        now = datetime.utcnow()
        
        # Reset counters if needed
        if now - self.last_minute_reset > timedelta(minutes=1):
            self.requests_this_minute = 0
            self.last_minute_reset = now
        if now - self.last_hour_reset > timedelta(hours=1):
            self.requests_this_hour = 0
            self.last_hour_reset = now
        if now - self.last_day_reset > timedelta(days=1):
            self.requests_this_day = 0
            self.last_day_reset = now
        
        # Check limits
        if self.requests_this_minute >= self.config.max_requests_per_minute:
            return False
        if self.requests_this_hour >= self.config.max_requests_per_hour:
            return False
        if self.requests_this_day >= self.config.max_requests_per_day:
            return False
        
        return True
    
    def record_request(self) -> None:
        """Record a request (called after successful operation)."""
        self.requests_this_minute += 1
        self.requests_this_hour += 1
        self.requests_this_day += 1
    
    def get_status(self) -> QuotaStatus:
        """Get current quota status with reason if limited."""
        if self.requests_this_minute >= self.config.max_requests_per_minute:
            retry_after = datetime.utcnow() + timedelta(minutes=1)
            return QuotaStatus.denied_rate_limit(
                tenant_id=self.tenant_id,
                retry_after=retry_after,
                limit_type="minute",
            )
        
        if self.requests_this_hour >= self.config.max_requests_per_hour:
            retry_after = datetime.utcnow() + timedelta(hours=1)
            return QuotaStatus.denied_rate_limit(
                tenant_id=self.tenant_id,
                retry_after=retry_after,
                limit_type="hour",
            )
        
        if self.requests_this_day >= self.config.max_requests_per_day:
            retry_after = datetime.utcnow() + timedelta(days=1)
            return QuotaStatus.denied_rate_limit(
                tenant_id=self.tenant_id,
                retry_after=retry_after,
                limit_type="day",
            )
        
        return QuotaStatus.create_allowed(
            tenant_id=self.tenant_id,
        )
    
    def get_remaining_quota(self, quota_type: str) -> int:
        """Get remaining quota for a specific quota type."""
        if quota_type == "minute":
            return self.config.max_requests_per_minute - self.requests_this_minute
        elif quota_type == "hour":
            return self.config.max_requests_per_hour - self.requests_this_hour
        elif quota_type == "day":
            return self.config.max_requests_per_day - self.requests_this_day
        elif quota_type == "concurrent_tasks":
            return self.config.max_concurrent_tasks - len(self.active_tasks)
        elif quota_type == "titan_concurrent":
            return self.config.max_titan_concurrent - len(self.active_tasks)
        else:
            return -1
    
    def reset_counters(self, quota_type: str) -> None:
        """Reset specific counter after time period."""
        now = datetime.utcnow()
        
        if quota_type == "minute":
            self.requests_this_minute = 0
            self.last_minute_reset = now
        elif quota_type == "hour":
            self.requests_this_hour = 0
            self.last_hour_reset = now
        elif quota_type == "day":
            self.requests_this_day = 0
            self.last_day_reset = now


class TenantProvider:
    """Provides tenant configuration and data access.
    
    This is single source of truth for tenant information.
    """
    
    def __init__(
        self,
        tenant_adapter: TenantAwareDynamoDBAdapter,
        table_factory,
        billing_service=None,
    ):
        """Initialize tenant provider.
        
        Args:
            tenant_adapter: DynamoDB tenant-aware adapter for data access
            table_factory: Factory to create DynamoDB tables
            billing_service: Optional billing service for cost tracking
        """
        self._tenant_adapter = tenant_adapter
        self._table_factory = table_factory
        self._billing_service = billing_service
        
        # Initialize tenant manager for table provisioning
        self._tenant_manager = TenantManager(table_factory=table_factory)
        
        # In-memory quota cache for fast checks
        self._quota_cache: Dict[str, TenantQuotaWithStats] = {}
    
    async def create_tenant(
        self,
        tenant_name: str,
        tenant_email: str,
        quota_config: TenantQuotaConfig,
        billing_config: BillingConfig,
    ) -> Tenant:
        """Create a new tenant with all resources."""
        # Use tenant manager to create tenant and provision tables
        tenant = await self._tenant_manager.create_tenant(
            tenant_name=tenant_name,
            tenant_email=tenant_email,
            billing_config=billing_config,
            quota=TenantQuota(
                tenant_id=tenant_email,  # Will be overwritten by manager
                max_requests_per_minute=quota_config.max_requests_per_minute,
                max_requests_per_hour=quota_config.max_requests_per_hour,
                max_requests_per_day=quota_config.max_requests_per_day,
                max_concurrent_tasks=quota_config.max_concurrent_tasks,
                max_titan_concurrent=quota_config.max_titan_concurrent,
            ),
        )
        
        # Create tenant adapter for this tenant
        adapter = create_tenant_adapter(
            tenant_id=tenant.tenant_id,
            boto3_client=self._tenant_adapter._boto3_client,
        )
        
        print(f"✓ Tenant created: {tenant_name} ({tenant.tenant_id})")
        return tenant
    
    async def get_tenant_by_id(self, tenant_id: str) -> Optional[Tenant]:
        """Get tenant by ID."""
        # For now, use tenant manager (which queries tenant registry)
        return await self._tenant_manager.get_tenant(tenant_id)
    
    async def get_tenant_by_email(self, tenant_email: str) -> Optional[Tenant]:
        """Get tenant by email."""
        # In production, this would query tenant registry by email
        # For now, return None (would need email index)
        raise NotImplementedError("get_tenant_by_email not implemented yet")
    
    async def get_tenant_quota_with_stats(self, tenant_id: str) -> Optional["TenantQuotaWithStats"]:
        """Get tenant quota with real-time statistics."""
        # Check cache first
        if tenant_id in self._quota_cache:
            return self._quota_cache[tenant_id]
        
        # Get tenant entity
        tenant = await self._tenant_manager.get_tenant(tenant_id)
        if not tenant or not tenant.quota:
            return None
        
        # Create quota with stats from cache or billing service
        quota_with_stats = TenantQuotaWithStats(
            tenant_id=tenant_id,
            config=TenantQuotaConfig(
                tenant_id=tenant_id,
                max_requests_per_minute=tenant.quota.max_requests_per_minute,
                max_requests_per_hour=tenant.quota.max_requests_per_hour,
                max_requests_per_day=tenant.quota.max_requests_per_day,
                max_concurrent_tasks=tenant.quota.max_concurrent_tasks,
                max_titan_concurrent=tenant.quota.max_titan_concurrent,
            ),
            quota=tenant.quota,
            requests_this_minute=0,  # Would get from billing service
            requests_this_hour=0,
            requests_this_day=0,
        )
        
        # Cache for future lookups
        self._quota_cache[tenant_id] = quota_with_stats
        
        return quota_with_stats
    
    async def create_tenant_quota(
        self,
        tenant_id: str,
        max_requests_per_minute: Optional[int] = None,
        max_requests_per_hour: Optional[int] = None,
        max_requests_per_day: Optional[int] = None,
        max_concurrent_tasks: Optional[int] = None,
        max_titan_concurrent: Optional[int] = None,
        billing_enabled: bool = True,
    ) -> Tenant:
        """Create or update tenant quota configuration."""
        tenant = await self._tenant_manager.get_tenant(tenant_id)
        if not tenant:
            raise ValueError(f"Tenant {tenant_id} not found")
        
        if not tenant.quota:
            # Create new quota if none exists
            tenant.quota = TenantQuota(tenant_id=tenant.tenant_id)
        
        # Update quota configuration
        tenant.quota = TenantQuota(
            tenant_id=tenant.tenant_id,
            max_requests_per_minute=max_requests_per_minute or tenant.quota.max_requests_per_minute,
            max_requests_per_hour=max_requests_per_hour or tenant.quota.max_requests_per_hour,
            max_requests_per_day=max_requests_per_day or tenant.quota.max_requests_per_day,
            max_concurrent_tasks=max_concurrent_tasks or tenant.quota.max_concurrent_tasks,
            max_titan_concurrent=max_titan_concurrent or tenant.quota.max_titan_concurrent,
        )
        
        # Note: Billing enabled flag would be tracked separately
        # For now, we assume billing is always enabled for multi-tenant SaaS
        
        # Save to database (would update tenant registry)
        # For now, just return updated tenant
        print(f"✓ Updated quota for tenant {tenant_id}")
        return tenant
    
    async def check_tenant_status(self, tenant_id: str) -> bool:
        """Check if tenant is active and not suspended."""
        tenant = await self._tenant_manager.get_tenant(tenant_id)
        if not tenant:
            return False
        return tenant.tenant_status == TenantStatus.ACTIVE
    
    async def suspend_tenant(self, tenant_id: str, reason: str) -> Tenant:
        """Suspend a tenant."""
        tenant = await self._tenant_manager.get_tenant(tenant_id)
        if not tenant:
            raise ValueError(f"Tenant {tenant_id} not found")
        
        # Mark tenant as suspended
        tenant.tenant_status = "suspended"
        
        # Save to database
        # For now, just return updated tenant
        print(f"✓ Suspended tenant {tenant_id}: {reason}")
        return tenant
    
    async def update_billing_config(
        self,
        tenant_id: str,
        cost_per_request: Optional[Decimal] = None,
        cost_per_titan: Optional[Decimal] = None,
        billing_enabled: bool = True,
    ) -> Tenant:
        """Update billing configuration for a tenant."""
        tenant = await self._tenant_manager.get_tenant(tenant_id)
        if not tenant:
            raise ValueError(f"Tenant {tenant_id} not found")
        
        if not tenant.billing_config:
            # Create new billing config if none exists
            tenant.billing_config = BillingConfig()
        
        # Update billing config
        if cost_per_request:
            tenant.billing_config.cost_per_request = cost_per_request
        if cost_per_titan:
            tenant.billing_config.cost_per_titan_inference = cost_per_titan
        
        # Note: billing_enabled flag tracking would be separate
        # For now, we assume billing is always enabled
        
        # Save to database
        # For now, just return updated tenant
        print(f"✓ Updated billing config for tenant {tenant_id}")
        return tenant
    
    async def check_quota(self, tenant_id: str) -> QuotaStatus:
        """Check if tenant can make a request based on quota."""
        quota_with_stats = await self.get_tenant_quota_with_stats(tenant_id)
        
        if not quota_with_stats:
            # Tenant not found, deny request
            return QuotaStatus(
                tenant_id=tenant_id,
                allowed=False,
                reason="Tenant not found",
            )
        
        return quota_with_stats.get_status()
    
    async def record_usage(
        self,
        tenant_id: str,
        request_type: RequestType,
        task_id: Optional[UUID] = None,
    ) -> bool:
        """Record usage for billing and quota tracking.
        
        This is called after successful operation to update counters.
        """
        # Update quota stats
        quota_with_stats = await self.get_tenant_quota_with_stats(tenant_id)
        if quota_with_stats:
            quota_with_stats.record_request()
        
        # Track billing if service available
        if self._billing_service:
            return await self._billing_service.track_request(
                tenant_id=tenant_id,
                request_type=request_type,
                task_id=task_id,
            )
        
        return True


# ============================================================================
# Example Usage
# ============================================================================

# Create tenant provider
# tenant_provider = TenantProvider(
#     tenant_adapter=tenant_adapter,
#     table_factory=table_factory,
#     billing_service=billing_service,
# )

# Create tenant
# tenant = await tenant_provider.create_tenant(
#     tenant_name="Acme Corp",
#     tenant_email="tenant@acme.com",
#     quota_config=TenantQuotaConfig(
#         tenant_id="tenant@acme.com",
#         max_requests_per_minute=60,
#         max_requests_per_hour=1000,
#         max_requests_per_day=10000,
#     ),
#     billing_config=BillingConfig(
#         cost_per_request=Decimal("0.001"),
#         cost_per_titan_inference=Decimal("0.0001"),
#         billing_cycle_days=30,
#         billing_enabled=True,
#     ),
# )

# Get tenant with quota stats
# quota_with_stats = await tenant_provider.get_tenant_quota_with_stats("tenant@acme.com")
# if quota_with_stats:
#     print(f"Tenant: {quota_with_stats.tenant_id}")
#     print(f"  Minute: {quota_with_stats.requests_this_minute}/{quota_with_stats.config.max_requests_per_minute}")
#     print(f"   Hour:  {quota_with_stats.requests_this_hour}/{quota_with_stats.config.max_requests_per_hour}")
#     print(f"    Day:  {quota_with_stats.requests_this_day}/{quota_with_stats.config.max_requests_per_day}")

# Check quota status
# quota_status = await tenant_provider.check_quota("tenant@acme.com")
# if quota_status.allowed:
#     print(f"Quota allowed")
# else:
#     print(f"Quota denied: {quota_status.reason}")
#     print(f"Retry after: {quota_status.retry_after}")
