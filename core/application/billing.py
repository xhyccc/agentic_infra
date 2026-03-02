"""Billing service for multi-tenant pay-per-go model.

Tracks LLM requests and calculates costs on per-request basis:
- $0.001 per LLM request (flat fee, regardless of token count)
- $0.0001 per Titan Mode inference (separate, lower cost)
- Aggregates billing per tenant per billing cycle
- Generates invoices and enforces quotas
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, List
from datetime import datetime, timedelta
from uuid import UUID, uuid4
from decimal import Decimal, getcontext
from collections import defaultdict

from core.domain.tenant import (
    Tenant,
    TenantBilling,
    BillingRecord,
    BillingStatus,
    RequestType,
    QuotaStatus,
)
from core.application.ports import StateRepository


# Decimal context for precision financial calculations
DECIMAL_CONTEXT = getcontext()
DECIMAL_CONTEXT.prec = 6  # 6 decimal places for accuracy


@dataclass
class BillingStats:
    """Real-time billing statistics for a tenant."""
    
    tenant_id: str
    current_cycle_requests: int = 0
    current_cycle_titan: int = 0
    current_cycle_cost: Decimal = Decimal("0.00")
    
    # Minute-level tracking (for rate limiting)
    requests_this_minute: int = 0
    requests_this_hour: int = 0
    requests_this_day: int = 0
    
    # Last reset times
    last_minute_reset: datetime = field(default_factory=datetime.utcnow)
    last_hour_reset: datetime = field(default_factory=datetime.utcnow)
    last_day_reset: datetime = field(default_factory=datetime.utcnow)


class BillingService:
    """Manages per-request billing for multi-tenant system.
    
    Responsibilities:
    - Track individual LLM requests and Titan inferences
    - Calculate costs using flat fee model
    - Enforce quotas (rate limits, daily limits)
    - Aggregate billing data per tenant
    - Generate invoices at end of billing cycle
    - Store billing records in tenant-specific tables
    """
    
    def __init__(
        self,
        table_factory,
        state_repository: StateRepository,
        cost_per_request: Decimal = Decimal("0.001"),
        cost_per_titan: Decimal = Decimal("0.0001"),
    ):
        """Initialize billing service.
        
        Args:
            table_factory: Factory to create tenant-specific billing tables
            state_repository: Repository for persisting billing data
            cost_per_request: Cost per LLM request (default $0.001)
            cost_per_titan: Cost per Titan inference (default $0.0001)
        """
        self._table_factory = table_factory
        self._state_repository = state_repository
        
        # Billing configuration
        self._cost_per_request = cost_per_request
        self._cost_per_titan = cost_per_titan
        
        # In-memory stats cache (avoid DB lookups in hot path)
        self._stats_cache: Dict[str, BillingStats] = {}
        
        # Billing record cache (batch writes to DB)
        self._record_cache: Dict[str, List[BillingRecord]] = defaultdict(list)
    
    async def track_request(
        self,
        tenant_id: str,
        request_type: str,
        task_id: Optional[UUID] = None,
        agent_id: Optional[UUID] = None,
    ) -> bool:
        """Track a single LLM request or Titan inference.
        
        This is the core billing function called by agents after each LLM call.
        
        Args:
            tenant_id: Tenant identifier
            request_type: Type of request (llm_request or titan_inference)
            task_id: Optional task UUID for billing reference
            agent_id: Optional agent UUID for billing reference
        
        Returns:
            True if request was tracked successfully
            False if quota exceeded (request denied)
        """
        # 1. Get or create tenant stats
        stats = await self._get_stats(tenant_id)
        
        # 2. Check quota (rate limits)
        quota_status = await self._check_rate_limit(stats)
        
        if not quota_status.allowed:
            # Request denied due to quota
            return False
        
        # 3. Calculate cost
        if request_type == RequestType.LLM_REQUEST:
            cost = self._cost_per_request
            stats.current_cycle_requests += 1
        elif request_type == RequestType.TITAN_INFERENCE:
            cost = self._cost_per_titan
            stats.current_cycle_titan += 1
        else:
            raise ValueError(f"Unknown request type: {request_type}")
        
        # Update stats with new cost
        stats.current_cycle_cost += Decimal(cost)
        
        # 4. Update minute/hour/day counters
        now = datetime.utcnow()
        self._update_counters(stats, now)
        
        # 5. Create billing record
        record = BillingRecord(
            tenant_id=tenant_id,
            task_id=task_id,
            agent_id=agent_id,
            request_type=request_type,
            timestamp=now,
            cost=Decimal(cost),
            billing_cycle=self._get_billing_cycle(now),
            aggregated=False,
        )
        
        # 6. Cache record (batch write later)
        self._record_cache[tenant_id].append(record)
        
        # 7. Flush cache if large (every 100 records)
        if len(self._record_cache[tenant_id]) >= 100:
            await self._flush_billing_cache(tenant_id)
        
        return True
    
    async def check_quota(self, tenant_id: str) -> "QuotaStatus":
        """Check if tenant has sufficient quota for a new request.
        
        Args:
            tenant_id: Tenant identifier
            
        Returns:
            QuotaStatus indicating if request is allowed
        """
        # 1. Get or create tenant stats
        stats = await self._get_stats(tenant_id)
        
        # 2. Check quota (rate limits)
        return await self._check_rate_limit(stats)

    async def _get_stats(self, tenant_id: str) -> "BillingStats":
        """Get billing stats from cache or initialize new."""
        if tenant_id not in self._stats_cache:
            # Load from DynamoDB (not implemented yet, using defaults)
            self._stats_cache[tenant_id] = BillingStats(tenant_id=tenant_id)
        return self._stats_cache[tenant_id]
    
    async def _check_rate_limit(self, stats: "BillingStats") -> "QuotaStatus":
        """Check if request is allowed based on rate limits.
        
        Uses in-memory counters for <1ms quota checks.
        """
        now = datetime.utcnow()
        
        # Reset minute counter if needed
        if now - stats.last_minute_reset > timedelta(minutes=1):
            stats.requests_this_minute = 0
            stats.last_minute_reset = now
        
        # Reset hour counter if needed
        if now - stats.last_hour_reset > timedelta(hours=1):
            stats.requests_this_hour = 0
            stats.last_hour_reset = now
        
        # Reset day counter if needed
        if now - stats.last_day_reset > timedelta(days=1):
            stats.requests_this_day = 0
            stats.last_day_reset = now
        
        # Check minute limit
        if stats.requests_this_minute >= 60:  # 60 requests/minute
            retry_after = now + timedelta(minutes=1)
            return QuotaStatus.denied_rate_limit(
                tenant_id=stats.tenant_id,
                retry_after=retry_after,
                limit_type="minute",
            )
        
        # Check hour limit
        if stats.requests_this_hour >= 1000:  # 1000 requests/hour
            retry_after = now + timedelta(hours=1)
            return QuotaStatus.denied_rate_limit(
                tenant_id=stats.tenant_id,
                retry_after=retry_after,
                limit_type="hour",
            )
        
        # Check day limit
        if stats.requests_this_day >= 10000:  # 10000 requests/day
            retry_after = now + timedelta(days=1)
            return QuotaStatus.denied_rate_limit(
                tenant_id=stats.tenant_id,
                retry_after=retry_after,
                limit_type="day",
            )
        
        # All checks passed
        return QuotaStatus.create_allowed(tenant_id=stats.tenant_id)
    
    def _update_counters(self, stats: "BillingStats", now: datetime) -> None:
        """Update minute/hour/day counters based on current time."""
        # Reset counters based on time elapsed
        if now - stats.last_minute_reset > timedelta(minutes=1):
            stats.requests_this_minute = 0
            stats.last_minute_reset = now
        
        if now - stats.last_hour_reset > timedelta(hours=1):
            stats.requests_this_hour = 0
            stats.last_hour_reset = now
        
        if now - stats.last_day_reset > timedelta(days=1):
            stats.requests_this_day = 0
            stats.last_day_reset = now
        
        # Increment current counters
        stats.requests_this_minute += 1
        stats.requests_this_hour += 1
        stats.requests_this_day += 1
    
    def _get_billing_cycle(self, now: datetime) -> str:
        """Get billing cycle identifier (YYYY-MM format)."""
        return now.strftime("%Y-%m")
    
    async def _flush_billing_cache(self, tenant_id: str) -> None:
        """Write cached billing records to DynamoDB.
        
        Batch write to minimize database calls.
        """
        records = self._record_cache.get(tenant_id, [])
        
        if not records:
            return
        
        # Get tenant-specific billing table
        table = self._table_factory.get_table(f"tenant_{tenant_id}_billing")
        
        # Batch write records
        for record in records:
            await table.put_item(record.__dict__)
        
        # Clear cache
        self._record_cache[tenant_id] = []
    
    async def aggregate_billing(
        self,
        tenant_id: str,
        billing_cycle: str,
    ) -> "TenantBilling":
        """Aggregate billing data for a tenant for a billing cycle.
        
        Aggregates:
        - Total LLM requests
        - Total Titan inferences
        - Total cost
        - Per-day breakdown
        
        This would typically be called via scheduled job (daily/weekly)
        or DynamoDB Streams for real-time aggregation.
        """
        # For now, use cached stats (in production, query DynamoDB)
        stats = self._stats_cache.get(tenant_id)
        if not stats:
            # Initialize empty stats if not in cache
            stats = BillingStats(tenant_id=tenant_id)
        
        # Calculate billing cycle dates
        cycle_start = datetime.strptime(billing_cycle, "%Y-%m").replace(day=1)
        cycle_end = cycle_start + timedelta(days=30)
        
        # Create tenant billing record
        billing = TenantBilling(
            tenant_id=tenant_id,
            billing_cycle_start=cycle_start,
            billing_cycle_end=cycle_end,
            llm_request_count=stats.current_cycle_requests,
            titan_inference_count=stats.current_cycle_titan,
            total_cost=stats.current_cycle_cost,
            billing_status=BillingStatus.ACTIVE,
            invoice_generated=False,
            invoice_url=None,
        )
        
        return billing
    
    async def get_tenant_billing(
        self,
        tenant_id: str,
        billing_cycle: Optional[str] = None,
    ) -> Optional["TenantBilling"]:
        """Get billing record for a tenant.
        
        Args:
            tenant_id: Tenant identifier
            billing_cycle: Optional billing cycle (defaults to current)
        
        Returns:
            Tenant billing record or None if not found
        """
        # In production, query DynamoDB
        # For now, return aggregated billing from cache
        if billing_cycle is None:
            billing_cycle = self._get_billing_cycle(datetime.utcnow())
        
        return await self.aggregate_billing(tenant_id, billing_cycle)
    
    async def generate_invoice(
        self,
        tenant_id: str,
        billing_cycle: str,
    ) -> str:
        """Generate invoice for a billing cycle.
        
        Returns:
            Invoice URL or file path
        """
        # In production, this would:
        # 1. Get aggregated billing data
        # 2. Generate invoice (PDF or HTML)
        # 3. Store in S3 or external system
        # 4. Send email to tenant
        # 5. Return URL
        
        # For now, return placeholder
        billing = await self.get_tenant_billing(tenant_id, billing_cycle)
        if not billing:
            raise ValueError(f"No billing data found for tenant {tenant_id}")
        
        # Mark as generated
        billing.invoice_generated = True
        billing.invoice_url = f"https://billing.example.com/invoices/{tenant_id}/{billing_cycle}"
        
        # Update in DynamoDB
        table = self._table_factory.get_table(f"tenant_{tenant_id}_billing")
        await table.put_item(billing.__dict__)
        
        return billing.invoice_url
    
    async def flush_all_caches(self) -> None:
        """Flush all cached billing records to DynamoDB.
        
        Call this before shutdown or at regular intervals.
        """
        for tenant_id in list(self._record_cache.keys()):
            await self._flush_billing_cache(tenant_id)


# ============================================================================
# Example Usage
# ============================================================================

# ```python
# # Initialize billing service
# billing_service = BillingService(
#     table_factory=table_factory,
#     state_repository=state_repository,
#     cost_per_request=Decimal("0.001"),
#     cost_per_titan=Decimal("0.0001"),
# )
# 
# # Track a request (called by agents after LLM call)
# allowed = await billing_service.track_request(
#     tenant_id="tenant-123",
#     request_type=RequestType.LLM_REQUEST,
#     task_id=task.task_id,
# )
# 
# # Check if request was allowed
# if not allowed:
#     # Handle quota exceeded (return error, schedule retry)
#     pass
# ```
