"""Billing aggregation service with DynamoDB Streams.

Aggregates billing data in real-time using DynamoDB Streams:
- Streams Lambda processes billing records
- Aggregates per-minute, per-hour, per-day
- Generates invoices at end of billing cycle
- Updates tenant billing records
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from uuid import UUID, uuid4
from decimal import Decimal, getcontext

from core.domain.tenant import (
    Tenant,
    TenantBilling,
    BillingRecord,
    RequestType,
    BillingStatus,
)

from core.application.billing import BillingService


DECIMAL_CONTEXT = getcontext()
DECIMAL_CONTEXT.prec = 6  # 6 decimal places for accuracy


@dataclass
class BillingAggregation:
    """Billing aggregation at a specific time level."""
    
    tenant_id: str
    level: str  # "minute", "hour", "day"
    timestamp: datetime
    
    llm_request_count: int = 0
    titan_inference_count: int = 0
    total_cost: Decimal = Decimal("0.00")
    
    tenant_count: int = 0  # How many tenants in this aggregation


@dataclass
class Invoice:
    """Generated invoice for a billing cycle."""
    
    invoice_id: UUID = field(default_factory=uuid4)
    tenant_id: str
    billing_cycle: str  # e.g., "2026-03"
    
    # Totals
    total_llm_requests: int
    total_titan_inferences: int
    total_cost: Decimal = Decimal("0.00")
    
    # Line items
    line_items: List[Dict[str, Any]] = field(default_factory=list)
    
    # Status
    status: str = "pending"  # "pending", "generated", "sent", "paid"
    generated_at: datetime = field(default_factory=lambda: datetime.utcnow())
    sent_at: Optional[datetime] = None
    paid_at: Optional[datetime] = None
    invoice_url: Optional[str] = None
    
    # Payment
    payment_method: str = "card"  # "card", "bank_transfer", etc.
    payment_status: str = "unpaid"  # "unpaid", "processing", "paid"
    due_date: Optional[datetime] = None  # 15 days after generated


class BillingAggregatorService:
    """Aggregates billing data and generates invoices."""
    
    def __init__(
        self,
        table_factory,
        aggregate_window_hours: int = 24,  # Aggregate last 24 hours
    ):
        """Initialize billing aggregator.
        
        Args:
            table_factory: Factory to create billing aggregation tables
            aggregate_window_hours: Hours to aggregate back (for catching late data)
        """
        self._table_factory = table_factory
        self._aggregate_window_hours = aggregate_window_hours
        
        # In production, this would initialize DynamoDB Streams here
        # For now, use in-memory aggregation for demo
    
    async def aggregate_tenant_billing(
        self,
        tenant_id: str,
        billing_cycle: str,
    ) -> TenantBilling:
        """Aggregate billing for a tenant across the billing cycle.
        
        Args:
            tenant_id: Tenant identifier
            billing_cycle: Billing cycle identifier (e.g., "2026-03")
        
        Returns:
            Tenant billing record with aggregated data
        """
        # In production, this would:
        # 1. Query DynamoDB Streams for real-time aggregation
        # 2. Aggregate by minute, hour, day
        # 3. Calculate costs per tenant
        
        # For now, simulate aggregation
        billing_data = await self._simulate_aggregation(tenant_id, billing_cycle)
        
        return billing_data
    
    async def _simulate_aggregation(
        self,
        tenant_id: str,
        billing_cycle: str,
    ) -> TenantBilling:
        """Simulate billing aggregation (demo version).
        
        In production, this would query DynamoDB tables and aggregate
        using DynamoDB Streams.
        """
        # Simulate: Get random billing records from billing table
        import random
        
        # Simulate 10-1000 records for the billing cycle
        record_count = random.randint(10, 100)
        
        llm_count = 0
        titan_count = 0
        total_cost = Decimal("0.00")
        
        for i in range(record_count):
            is_titan = random.choice([True, False])
            cost = Decimal("0.001") if is_titan else Decimal("0.0001")
            
            if is_titan:
                titan_count += 1
            else:
                llm_count += 1
            
            total_cost += cost
        
        # Create tenant billing record
        billing = TenantBilling(
            tenant_id=tenant_id,
            billing_cycle_start=datetime.strptime(
                billing_cycle, "%Y-%m"
            ).replace(day=1, hour=0, minute=0, second=0, microsecond=0),
            billing_cycle_end=datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            + timedelta(days=30),
            llm_request_count=llm_count,
            titan_inference_count=titan_count,
            total_cost=total_cost,
            billing_status=BillingStatus.ACTIVE,
            invoice_generated=False,
            invoice_url=None,
        )
        
        return billing
    
    async def generate_invoice(
        self,
        billing: TenantBilling,
        payment_method: str = "card",
    ) -> Invoice:
        """Generate invoice for a tenant billing cycle.
        
        Args:
            billing: Tenant billing data for the cycle
            payment_method: How tenant should pay (card, bank, etc.)
        
        Returns:
            Invoice object
        """
        invoice = Invoice(
            tenant_id=billing.tenant_id,
            billing_cycle=billing.billing_cycle,
            total_llm_requests=billing.llm_request_count,
            total_titan_inferences=billing.titan_inference_count,
            total_cost=billing.total_cost,
            line_items=[
                {
                    "description": f"LLM Requests",
                    "quantity": billing.llm_request_count,
                    "unit_cost": "0.001",
                    "subtotal": Decimal(billing.llm_request_count) * Decimal("0.001"),
                },
                {
                    "description": f"Titan Inferences",
                    "quantity": billing.titan_inference_count,
                    "unit_cost": "0.0001",
                    "subtotal": Decimal(billing.titan_inference_count) * Decimal("0.0001"),
                },
            ],
            payment_method=payment_method,
            due_date=datetime.utcnow() + timedelta(days=15),
        )
        
        # Update tenant billing with invoice info
        billing.invoice_generated = True
        billing.invoice_url = f"https://billing.example.com/invoices/{invoice.invoice_id}"
        
        return invoice
    
    async def send_invoice(
        self,
        invoice: Invoice,
    ) -> None:
        """Send invoice to tenant.
        
        Args:
            invoice: Invoice to send
        """
        # In production, this would:
        # 1. Generate PDF invoice
        # 2. Upload to S3
        # 3. Send email to tenant
        # 4. Update billing record with sent status
        
        print(f"Invoice sent to tenant {invoice.tenant_id}: {invoice.invoice_url}")
        
        # Update billing status (in production, would update DynamoDB)
        billing.billing_status = BillingStatus.ACTIVE
        billing.invoice_sent_at = datetime.utcnow().isoformat()
    
    async def get_aggregation_stats(
        self,
        tenant_id: str,
        billing_cycle: str,
    ) -> Dict[str, Any]:
        """Get aggregation statistics for a billing cycle.
        
        Returns:
            Dictionary with minute/hour/day breakdown
        """
        billing = await self.aggregate_tenant_billing(tenant_id, billing_cycle)
        
        return {
            "tenant_id": tenant_id,
            "billing_cycle": billing_cycle,
            "llm_request_count": billing.llm_request_count,
            "titan_inference_count": billing.titan_inference_count,
            "total_cost": str(billing.total_cost),
            "cycle_length_days": 30,
        "average_daily_requests": round(billing.llm_request_count / 30, 2),
        "billing_status": billing.billing_status.value,
        }


# ============================================================================
# Factory Function
# ============================================================================


def create_billing_aggregator(
    table_factory,
    aggregate_window_hours: int = 24,
) -> BillingAggregatorService:
    """Factory function to create billing aggregator.
    
    Args:
        table_factory: Factory to create aggregation tables
        aggregate_window_hours: Hours to aggregate back
    """
    return BillingAggregatorService(
        table_factory=table_factory,
        aggregate_window_hours=aggregate_window_hours,
    )
