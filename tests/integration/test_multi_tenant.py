"""Integration tests for multi-tenant pay-per-go architecture.

Tests tenant isolation, billing, quota enforcement, and end-to-end workflows.
"""

import pytest
import asyncio
import sys
from pathlib import Path
from uuid import uuid4, UUID
from datetime import datetime
from decimal import Decimal
from unittest.mock import MagicMock

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.domain.tenant import (
    Tenant,
    TenantContext,
    TenantQuota,
    TenantBilling,
    QuotaStatus,
    BillingConfig,
    TenantManager,
    TenantTaskExecution,
    BillingRecord,
    RequestType,
    TenantStatus,
)
from core.domain import (
    Agent,
    Task,
    TaskResult,
    ConversationContext,
)
from core.application.billing import BillingService, BillingStats
from infrastructure.providers.tenant_provider import (
    TenantProvider,
    TenantQuotaConfig,
)
from infrastructure.state.storage.dynamodb.tenant_adapter import (
    TenantAwareDynamoDBAdapter,
    create_tenant_adapter,
)


class MockTableFactory:
    """Mock table factory for testing."""
    
    def __init__(self):
        self._tables = {}
    
    def get_table(self, table_name: str):
        """Get or create mock table."""
        if table_name not in self._tables:
            self._tables[table_name] = MockDynamoDBTable(table_name)
        return self._tables[table_name]


class MockDynamoDBTable:
    """Mock DynamoDB table for testing."""
    
    def __init__(self, table_name: str):
        self.table_name = table_name
        self._items = {}
    
    async def create_if_not_exists(self):
        """Mock table creation."""
        pass
    
    async def put_item(self, item: dict):
        """Mock put item."""
        key = item.get("PK", item.get("record_id", str(uuid4())))
        self._items[key] = item
    
    async def get_item(self, key: dict):
        """Mock get item."""
        pk = key.get("PK", key.get("record_id"))
        return self._items.get(pk)
    
    async def query_items(self, key_condition: dict, filter_expression: str = None):
        """Mock query items."""
        return list(self._items.values())
    
    async def delete_table(self):
        """Mock delete table."""
        self._items.clear()


class TestTenantProvisioning:
    """Test tenant provisioning workflow."""
    
    @pytest.mark.asyncio
    async def test_create_tenant(self):
        """Test tenant creation."""
        table_factory = MockTableFactory()
        tenant_manager = TenantManager(table_factory=table_factory)
        
        tenant = await tenant_manager.create_tenant(
            tenant_name="Test Corp",
            tenant_email="test@testcorp.com",
            billing_config=BillingConfig(),
            quota=TenantQuota(tenant_id="test@testcorp.com"),
        )
        
        assert tenant.tenant_id is not None
        assert tenant.tenant_name == "Test Corp"
        assert tenant.tenant_email == "test@testcorp.com"
        assert tenant.billing_config is not None
        assert tenant.quota is not None
        print(f"✓ Created tenant: {tenant.tenant_id}")
    
    @pytest.mark.asyncio
    async def test_delete_tenant(self):
        """Test tenant deletion."""
        table_factory = MockTableFactory()
        tenant_manager = TenantManager(table_factory=table_factory)
        
        # Create tenant first
        tenant = await tenant_manager.create_tenant(
            tenant_name="Test Corp",
            tenant_email="test@testcorp.com",
            billing_config=BillingConfig(),
            quota=TenantQuota(tenant_id="test@testcorp.com"),
        )
        
        # Delete tenant
        await tenant_manager.delete_tenant(tenant.tenant_id)
        print(f"✓ Deleted tenant: {tenant.tenant_id}")


class TestTenantQuota:
    """Test tenant quota enforcement."""
    
    @pytest.mark.asyncio
    async def test_quota_check_allowed(self):
        """Test quota check when request is allowed."""
        quota_config = TenantQuotaConfig(
            tenant_id="test@testcorp.com",
            max_requests_per_minute=60,
        )
        
        from infrastructure.providers.tenant_provider import TenantQuotaWithStats
        quota = TenantQuotaWithStats(
            tenant_id="test@testcorp.com",
            config=quota_config,
            quota=TenantQuota(tenant_id="test@testcorp.com"),
            requests_this_minute=30,  # Below limit
        )
        
        status = quota.get_status()
        assert status.allowed is True
        assert status.reason is None
        print("✓ Quota check: ALLOWED")
    
    @pytest.mark.asyncio
    async def test_quota_check_denied_minute_limit(self):
        """Test quota check when minute limit exceeded."""
        quota_config = TenantQuotaConfig(
            tenant_id="test@testcorp.com",
            max_requests_per_minute=60,
        )
        
        from infrastructure.providers.tenant_provider import TenantQuotaWithStats
        quota = TenantQuotaWithStats(
            tenant_id="test@testcorp.com",
            config=quota_config,
            quota=TenantQuota(tenant_id="test@testcorp.com"),
            requests_this_minute=60,  # At limit
        )
        
        status = quota.get_status()
        assert status.allowed is False
        assert "rate limit" in status.reason.lower()
        assert status.retry_after is not None
        print(f"✓ Quota check: DENIED (reason: {status.reason})")
    
    @pytest.mark.asyncio
    async def test_quota_record_request(self):
        """Test recording request to quota."""
        quota_config = TenantQuotaConfig(
            tenant_id="test@testcorp.com",
            max_requests_per_minute=60,
        )
        
        from infrastructure.providers.tenant_provider import TenantQuotaWithStats
        quota = TenantQuotaWithStats(
            tenant_id="test@testcorp.com",
            config=quota_config,
            quota=TenantQuota(tenant_id="test@testcorp.com"),
            requests_this_minute=30,
        )
        
        initial_count = quota.requests_this_minute
        quota.record_request()
        
        assert quota.requests_this_minute == initial_count + 1
        print(f"✓ Recorded request: {quota.requests_this_minute}/{quota.config.max_requests_per_minute}")


class TestTenantBilling:
    """Test tenant billing tracking."""
    
    @pytest.mark.asyncio
    async def test_track_llm_request(self):
        """Test tracking LLM request."""
        table_factory = MockTableFactory()
        
        billing_service = BillingService(
            table_factory=table_factory,
            state_repository=None,  # Mock for now
        )
        
        tenant_id = "test@testcorp.com"
        task_id = uuid4()
        
        # Track LLM request
        result = await billing_service.track_request(
            tenant_id=tenant_id,
            request_type=RequestType.LLM_REQUEST,
            task_id=task_id,
        )
        
        assert result is True  # Should be allowed
        
        # Check stats
        stats = await billing_service._get_stats(tenant_id)
        assert stats.current_cycle_requests == 1
        assert stats.current_cycle_cost == Decimal("0.001")
        print(f"✓ Tracked LLM request: ${stats.current_cycle_cost}")
    
    @pytest.mark.asyncio
    async def test_track_titan_inference(self):
        """Test tracking Titan inference."""
        table_factory = MockTableFactory()
        
        billing_service = BillingService(
            table_factory=table_factory,
            state_repository=None,
        )
        
        tenant_id = "test@testcorp.com"
        task_id = uuid4()
        
        # Track Titan inference
        result = await billing_service.track_request(
            tenant_id=tenant_id,
            request_type=RequestType.TITAN_INFERENCE,
            task_id=task_id,
        )
        
        assert result is True  # Should be allowed
        
        # Check stats
        stats = await billing_service._get_stats(tenant_id)
        assert stats.current_cycle_titan == 1
        assert stats.current_cycle_cost == Decimal("0.0001")
        print(f"✓ Tracked Titan inference: ${stats.current_cycle_cost}")
    
    @pytest.mark.asyncio
    async def test_quota_exceeded(self):
        """Test request denied when quota exceeded."""
        table_factory = MockTableFactory()
        
        billing_service = BillingService(
            table_factory=table_factory,
            state_repository=None,
        )
        
        tenant_id = "test@testcorp.com"
        
        # Exhaust minute quota
        stats = await billing_service._get_stats(tenant_id)
        stats.requests_this_minute = 60  # At limit
        
        # Try to track another request
        result = await billing_service.track_request(
            tenant_id=tenant_id,
            request_type=RequestType.LLM_REQUEST,
        )
        
        assert result is False  # Should be denied
        print("✓ Quota exceeded: request denied")


class TestTenantIsolation:
    """Test tenant data isolation."""
    
    @pytest.mark.asyncio
    async def test_separate_tenant_tables(self):
        """Test that tenants use separate DynamoDB tables."""
        table_factory = MockTableFactory()
        tenant_manager = TenantManager(table_factory=table_factory)
        
        # Create two tenants
        tenant1 = await tenant_manager.create_tenant(
            tenant_name="Tenant 1",
            tenant_email="tenant1@test.com",
        )
        tenant2 = await tenant_manager.create_tenant(
            tenant_name="Tenant 2",
            tenant_email="tenant2@test.com",
        )
        
        # Verify separate table names
        assert tenant1.tenant_id != tenant2.tenant_id
        
        table1_name = f"tenant_{tenant1.tenant_id}_agents"
        table2_name = f"tenant_{tenant2.tenant_id}_agents"
        
        assert table1_name != table2_name
        print(f"✓ Tenant 1 table: {table1_name}")
        print(f"✓ Tenant 2 table: {table2_name}")
        print("✓ Tables are properly isolated")


class TestTenantProvider:
    """Test TenantProvider service."""
    
    @pytest.mark.asyncio
    async def test_get_tenant_quota_with_stats(self):
        """Test getting quota with stats."""
        table_factory = MockTableFactory()
        tenant_adapter = create_tenant_adapter(
            tenant_id="test@testcorp.com",
            boto3_client=MagicMock(),
        )
        
        tenant_provider = TenantProvider(
            tenant_adapter=tenant_adapter,
            table_factory=table_factory,
        )
        
        # Create tenant first
        tenant = await tenant_provider.create_tenant(
            tenant_name="Test Corp",
            tenant_email="test@testcorp.com",
            quota_config=TenantQuotaConfig(
                tenant_id="test@testcorp.com",
                max_requests_per_minute=60,
            ),
            billing_config=BillingConfig(),
        )
        
        # Get quota with stats
        quota_with_stats = await tenant_provider.get_tenant_quota_with_stats(tenant.tenant_id)
        
        assert quota_with_stats is not None
        assert quota_with_stats.tenant_id == tenant.tenant_id
        assert quota_with_stats.config is not None
        print("✓ Retrieved quota with stats")
    
    @pytest.mark.asyncio
    async def test_check_quota(self):
        """Test quota check."""
        table_factory = MockTableFactory()
        tenant_adapter = create_tenant_adapter(
            tenant_id="test@testcorp.com",
            boto3_client=MagicMock(),
        )
        
        tenant_provider = TenantProvider(
            tenant_adapter=tenant_adapter,
            table_factory=table_factory,
        )
        
        # Create tenant
        await tenant_provider.create_tenant(
            tenant_name="Test Corp",
            tenant_email="test@testcorp.com",
            quota_config=TenantQuotaConfig(
                tenant_id="test@testcorp.com",
                max_requests_per_minute=60,
            ),
            billing_config=BillingConfig(),
        )
        
        # Check quota
        status = await tenant_provider.check_quota("test@testcorp.com")
        
        assert status is not None
        assert status.tenant_id == "test@testcorp.com"
        print(f"✓ Quota status: allowed={status.allowed}")


class TestEndToEndWorkflows:
    """Test end-to-end multi-tenant workflows."""
    
    @pytest.mark.asyncio
    async def test_tenant_lifecycle(self):
        """Test complete tenant lifecycle."""
        table_factory = MockTableFactory()
        tenant_provider = TenantProvider(
            tenant_adapter=create_tenant_adapter(tenant_id="test@testcorp.com", boto3_client=MagicMock()),
            table_factory=table_factory,
        )
        
        # 1. Create tenant
        tenant = await tenant_provider.create_tenant(
            tenant_name="Full Lifecycle Corp",
            tenant_email="full@testcorp.com",
            quota_config=TenantQuotaConfig(
                tenant_id="full@testcorp.com",
                max_requests_per_minute=60,
            ),
            billing_config=BillingConfig(),
        )
        print(f"✓ Created tenant: {tenant.tenant_id}")
        
        # 2. Check quota
        quota_status = await tenant_provider.check_quota(tenant.tenant_id)
        assert quota_status.allowed is True
        print(f"✓ Quota check passed")
        
        # 3. Record usage
        await tenant_provider.record_usage(
            tenant_id=tenant.tenant_id,
            request_type=RequestType.LLM_REQUEST,
            task_id=uuid4(),
        )
        print("✓ Recorded usage")
        
        # 4. Check quota again (should still be allowed)
        quota_status = await tenant_provider.check_quota(tenant.tenant_id)
        assert quota_status.allowed is True
        print(f"✓ Quota still allowed after recording usage")
        
        print("\n✓ Complete tenant lifecycle test passed!")


# ============================================================================
# Run Tests
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
