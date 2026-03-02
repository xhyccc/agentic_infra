from typing import Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, EmailStr, Field
from decimal import Decimal

from core.domain.tenant import Tenant, BillingConfig
from infrastructure.providers.tenant_provider import TenantProvider, TenantQuotaConfig, TenantQuotaWithStats

router = APIRouter(
    prefix="/tenants",
    tags=["tenants"],
)

# Pydantic models for request bodies
class CreateTenantRequest(BaseModel):
    name: str
    email: EmailStr
    plan: str = "pay-per-go"
    
    # Quota settings
    requests_per_minute: int = 60
    requests_per_hour: int = 1000
    requests_per_day: int = 10000
    max_concurrent_tasks: int = 10
    max_titan_concurrent: int = 5
    
    # Billing settings
    cost_per_request: Decimal = Decimal("0.001")
    cost_per_titan: Decimal = Decimal("0.0001")

class UpdateQuotaRequest(BaseModel):
    requests_per_minute: Optional[int] = None
    requests_per_hour: Optional[int] = None
    requests_per_day: Optional[int] = None
    max_concurrent_tasks: Optional[int] = None
    max_titan_concurrent: Optional[int] = None

class UpdateBillingRequest(BaseModel):
    cost_per_request: Optional[Decimal] = None
    cost_per_titan: Optional[Decimal] = None

class SuspendTenantRequest(BaseModel):
    reason: str

# Dependency to get TenantProvider (placeholder for now, will be implemented in dependencies.py)
# For now we will rely on app.state or a global dependency injection pattern
# Since we are building this incrementally, I'll define a placeholder dependency.

async def get_tenant_provider():
    # This should be overridden by the main app
    raise NotImplementedError("TenantProvider dependency not configured")

@router.post("/", response_model=Tenant)
async def create_tenant(
    request: CreateTenantRequest,
    provider: TenantProvider = Depends(get_tenant_provider)
):
    """Create a new tenant with initial quota and billing configuration."""
    quota_config = TenantQuotaConfig(
        tenant_id=request.email,
        max_requests_per_minute=request.requests_per_minute,
        max_requests_per_hour=request.requests_per_hour,
        max_requests_per_day=request.requests_per_day,
        max_concurrent_tasks=request.max_concurrent_tasks,
        max_titan_concurrent=request.max_titan_concurrent,
    )
    
    billing_config = BillingConfig(
        cost_per_request=request.cost_per_request,
        cost_per_titan_inference=request.cost_per_titan,
        billing_cycle_days=30,
        billing_enabled=True,
    )
    
    try:
        tenant = await provider.create_tenant(
            tenant_name=request.name,
            tenant_email=request.email,
            quota_config=quota_config,
            billing_config=billing_config,
        )
        return tenant
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/{tenant_id}", response_model=Tenant)
async def get_tenant(
    tenant_id: str,
    provider: TenantProvider = Depends(get_tenant_provider)
):
    """Get tenant details by ID."""
    tenant = await provider.get_tenant_by_id(tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return tenant

@router.get("/{tenant_id}/quota", response_model=TenantQuotaWithStats)
async def get_tenant_quota(
    tenant_id: str,
    provider: TenantProvider = Depends(get_tenant_provider)
):
    """Get real-time quota usage statistics."""
    quota = await provider.get_tenant_quota_with_stats(tenant_id)
    if not quota:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return quota

@router.put("/{tenant_id}/quota", response_model=Tenant)
async def update_tenant_quota(
    tenant_id: str,
    request: UpdateQuotaRequest,
    provider: TenantProvider = Depends(get_tenant_provider)
):
    """Update tenant quota limits."""
    try:
        tenant = await provider.create_tenant_quota(
            tenant_id=tenant_id,
            max_requests_per_minute=request.requests_per_minute,
            max_requests_per_hour=request.requests_per_hour,
            max_requests_per_day=request.requests_per_day,
            max_concurrent_tasks=request.max_concurrent_tasks,
            max_titan_concurrent=request.max_titan_concurrent,
        )
        return tenant
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.put("/{tenant_id}/billing", response_model=Tenant)
async def update_tenant_billing(
    tenant_id: str,
    request: UpdateBillingRequest,
    provider: TenantProvider = Depends(get_tenant_provider)
):
    """Update tenant billing rates."""
    try:
        tenant = await provider.update_billing_config(
            tenant_id=tenant_id,
            cost_per_request=request.cost_per_request,
            cost_per_titan=request.cost_per_titan,
        )
        return tenant
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{tenant_id}/suspend", response_model=Tenant)
async def suspend_tenant(
    tenant_id: str,
    request: SuspendTenantRequest,
    provider: TenantProvider = Depends(get_tenant_provider)
):
    """Suspend a tenant."""
    try:
        tenant = await provider.suspend_tenant(
            tenant_id=tenant_id,
            reason=request.reason
        )
        return tenant
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
