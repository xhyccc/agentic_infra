# Multi-Tenant "Pay-Per-Go" Architecture

**Status**: Accepted (2026-03-01)

**Context**: Agentic AI Framework needs to support multiple tenants with per-request billing, while maintaining current performance targets (IPC latency <0.001ms, Titan inference <10ms).

---

## Decision

Implement full multi-tenant architecture with:
1. **Per-request billing model** - Flat fee per LLM request regardless of token count
2. **Database isolation** - Separate DynamoDB tables per tenant using tenant_id prefix
3. **Tenant routing** - Agent-level tenant identification and context injection
4. **Billing tracking** - Per-tenant request counting and cost aggregation
5. **Quota enforcement** - Tenant-specific resource limits and throttling

---

## Drivers

- **Business Requirement**: Platform needs multi-tenant SaaS model with "pay-per-go" monetization
- **Isolation**: Prevent cross-tenant data leakage (agents, tasks, state, billing)
- **Performance**: Must maintain C++-like speed (Titan Mode 1.605µs latency target)
- **Scalability**: Support thousands of tenants without performance degradation
- **Billing Accuracy**: Per-request billing simpler than per-token for SaaS pricing

---

## Alternatives Considered

### Option 1: Per-Tenant Microservices
**Pros:**
- Complete isolation at service level
- Independent scaling per tenant
- No shared database

**Cons:**
- High infrastructure cost (separate deployment per tenant)
- Complex operational overhead
- Violates performance targets (network latency >1ms)

**Rejected**: Too expensive, doesn't meet performance requirements.

### Option 2: Schema Isolation (Single DB with tenant_id column)
**Pros:**
- Shared DynamoDB tables (cost-efficient)
- Simple implementation
- Fast queries (GSI on tenant_id + primary key)

**Cons:**
- Risk of cross-tenant queries (bugs can leak data)
- Need tenant_id filters on ALL queries
- Billing aggregation complex (SCAN expensive)

**Rejected**: Security risk doesn't outweigh benefits.

### Option 3: Database Isolation with Namespace Routing
**Pros:**
- Complete data isolation (separate tables per tenant)
- Namespace-based application routing
- Clean separation of concerns
- Maintains performance (same table structure per tenant)

**Cons:**
- DynamoDB table management overhead (but minimal with auto-scaling)
- Tenant provisioning requires table creation

**Accepted**: Balances security, performance, and operational cost.

---

## Architecture Decisions

### 1. Tenant Identification

**Decision**: Tenant ID at application layer, injected into context.

**Rationale:**
- Keep Titan Mode reactive path fast (<0.001ms)
- Avoid tenant lookup in hot path
- Tenant context passed through async chain

**Implementation:**
```python
@dataclass
class TenantContext:
    tenant_id: str
    tenant_name: str
    quota: TenantQuota
    billing: TenantBilling

@dataclass
class TaskExecution:
    task_id: UUID
    tenant_id: str
    # ... other fields
```

### 2. Database Isolation Strategy

**Decision**: Prefix-based table naming per tenant.

**Rationale:**
- Physical data isolation (no shared tables)
- Simple to query (no tenant_id filtering needed)
- DynamoDB auto-provisioning handles table creation

**Table Naming Convention:**
```
tenant_{tenant_id}_agents  # e.g., tenant_abc123_agents
tenant_{tenant_id}_tasks   # e.g., tenant_abc123_tasks
tenant_{tenant_id}_state  # e.g., tenant_abc123_state
tenant_{tenant_id}_billing # e.g., tenant_abc123_billing
```

**Adapter Pattern:**
```python
class TenantAwareDynamoDBAdapter:
    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id
        self.agents_table = f"tenant_{tenant_id}_agents"
        self.tasks_table = f"tenant_{tenant_id}_tasks"
        # ... other tables

    async def save_agent(self, agent: Agent):
        table = self._get_table("agents")
        await table.put_item(agent.to_dict())
```

### 3. Per-Request Billing Model

**Decision**: Track LLM requests per tenant with flat cost model.

**Rationale:**
- Simpler pricing model (predictable SaaS billing)
- Avoid per-token accounting overhead
- Aligns with industry SaaS patterns (e.g., OpenRouter, Perplexity)

**Billing Model:**
```python
@dataclass
class BillingConfig:
    cost_per_request: Decimal = Decimal("0.001")  # $0.001 per request
    cost_per_titan_inference: Decimal = Decimal("0.0001")  # $0.0001 per Titan inference
    free_tier_requests: int = 1000  # 1000 free requests per month

@dataclass
class TenantBilling:
    tenant_id: str
    request_count: int = 0
    titan_inference_count: int = 0
    total_cost: Decimal = Decimal("0.00")
    billing_cycle_start: datetime
```

**Billing Flow:**
1. Track each LLM request in `tenant_{tenant_id}_billing` table
2. Aggregate counts hourly/daily via DynamoDB Streams
3. Generate invoice at billing cycle end
4. Enforce quota (block requests if limit exceeded)

### 4. Tenant Routing in AgentCoordinator

**Decision**: Inject tenant context at coordinator level, propagate to all agents.

**Rationale:**
- Single point of tenant identification
- Automatic propagation to all downstream calls
- Avoids tenant lookup in hot path

**Implementation:**
```python
class AgentCoordinator:
    def __init__(self, tenant_id: str, ...):
        self.tenant_id = tenant_id
        self.tenant_context = TenantContext(
            tenant_id=tenant_id,
            # ... load quota and billing
        )

    async def delegate_task(self, task: Task):
        # Inject tenant context into task
        task.tenant_id = self.tenant_id
        # Delegate to agents
        await self._find_capable_agents(task, self.tenant_context)
```

### 5. Performance Considerations

**Decision**: Maintain existing performance targets with tenant-aware optimizations.

**Rationale:**
- Titan Mode latency is critical value proposition
- Tenant overhead must be <10% of total latency budget

**Optimizations:**
1. **Cache table names**: Store DynamoDB table client references per tenant
2. **Lazy loading**: Load tenant quota/billing only when needed
3. **Async table creation**: Don't block on table provisioning
4. **Local context pass**: Avoid database lookups in reactive path

**Performance Budget Allocation:**
```
Total latency budget: <1.000ms (1000µs)
- Titan reactive path: 1.605µs (current) ✓
- Tenant routing overhead: <50µs
- Billing tracking: <100µs (async, non-blocking)
- Slack: remaining 844µs for database/network
```

### 6. Quota Enforcement

**Decision**: Enforce quotas at coordinator level with graceful degradation.

**Rationale:**
- Prevent abuse and cost overruns
- Provide clear feedback to tenants
- Allow burst with cooldown periods

**Quota Model:**
```python
@dataclass
class TenantQuota:
    tenant_id: str
    max_requests_per_minute: int
    max_concurrent_tasks: int
    max_daily_requests: int

@dataclass
class QuotaStatus:
    allowed: bool
    reason: str
    retry_after: datetime
```

**Enforcement Flow:**
1. Check quota before task execution
2. If quota exceeded: return error with retry_after timestamp
3. Use Redis for rate limiting (in-memory for <1ms checks)
4. Aggregate to DynamoDB for persistent tracking

---

## Migration Strategy

### Phase 1: Core Domain Updates (Week 1)
1. Add `Tenant` entity to domain model
2. Add `TenantContext` to `TaskExecution`
3. Create `TenantQuota` and `TenantBilling` entities
4. Update `Agent` entity with optional `tenant_id` field

### Phase 2: Database Adapter (Week 2)
1. Create `TenantAwareDynamoDBAdapter` class
2. Implement table name resolution with tenant prefix
3. Update `AgentRepository` and `TaskRepository` interfaces
4. Add tenant provisioning (table creation on tenant signup)

### Phase 3: Billing System (Week 3)
1. Implement `BillingService` with per-request tracking
2. Create `BillingAggregator` for DynamoDB Streams processing
3. Add invoice generation
4. Implement quota enforcement

### Phase 4: Integration & Testing (Week 4)
1. Update `AgentCoordinator` with tenant routing
2. Update `TitanModeAgent` with tenant context
3. Write multi-tenant integration tests
4. Update existing 40 tests for tenant isolation
5. Performance testing (ensure <10% overhead)

---

## Consequences

### Positive
- ✅ Complete data isolation between tenants
- ✅ SaaS-ready with per-request billing
- ✅ Predictable pricing model
- ✅ Maintains Titan Mode performance (<10% overhead)
- ✅ Tenant quota enforcement prevents abuse
- ✅ Scalable architecture (thousands of tenants supported)

### Negative
- ⚠️ DynamoDB table count = 4 × number_of_tenants
- ⚠️ Tenant provisioning requires async table creation (~1s delay)
- ⚠️ Billing aggregation adds complexity (DynamoDB Streams)
- ⚠️ Migration effort: 4 weeks for full implementation

### Mitigations
- DynamoDB auto-provisioning handles table lifecycle
- Lazy tenant loading reduces provisioning impact
- Asynchronous billing avoids blocking hot path
- Graceful quota enforcement provides good UX

---

## Testing Strategy

### Unit Tests
- Tenant entity creation and validation
- Billing calculation accuracy
- Quota enforcement logic
- Table name generation (no collisions)

### Integration Tests
- Tenant isolation in `AgentCoordinator`
- Billing aggregation from DynamoDB Streams
- Multi-tenant task execution end-to-end
- Quota blocking and recovery

### Performance Tests
- Titan Mode latency with tenant context (<10% overhead)
- Billing aggregation throughput (>1000 requests/second)
- Tenant provisioning latency (<1s)

### Security Tests
- Verify no cross-tenant data leakage
- Verify billing isolation
- Verify quota enforcement (cannot bypass)

---

## References

- DynamoDB Best Practices: https://docs.aws.amazon.com/dynamodb/
- Multi-Tenant SaaS Patterns: https://martinfowler.com/bliki/Multitenancy
- SaaS Billing Models: https://www.chargebee.com/blog/saas-pricing-models

---

**Approved by**: Development Team
**Review Date**: 2026-03-01
**Next Review**: After Phase 2 completion (2026-03-15)
