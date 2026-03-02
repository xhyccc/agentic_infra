# Test Strategy and Structure

## Overview

This document clarifies the testing strategy for the Agentic AI Framework, distinguishing between unit tests and integration tests.

## Test Types

### Unit Tests
**Location:** `tests/unit/`

**Purpose:** Test individual components in isolation
- Domain entities and value objects
- Business logic within single classes
- Algorithm implementations

**Strategy:**
- Use mocks for external dependencies (repositories, ports, protocols)
- Test fast, no I/O operations
- 100% coverage of domain logic

**Examples:**
```python
# Unit test with mock repository
class TestAgent:
    def test_agent_status_transitions(self):
        agent = Agent(identity=..., capabilities=[...])
        agent.transition_to(AgentStatus.PROCESSING)
        assert agent.status == AgentStatus.PROCESSING
```

### Integration Tests
**Location:** `tests/integration/`

**Purpose:** Test how multiple components work together
- Application use cases with repositories
- Integration between application and infrastructure layers
- End-to-end workflows

**Strategy:**
- Initialize actual infrastructure components (or test doubles)
- Test integration points between layers
- Use in-memory repositories for speed when infrastructure unavailable
- Can use local/test instances (Docker Compose for Redpanda, DynamoDB Local)

**Examples:**
```python
# Integration test with initialized system
class TestAgentCoordinator:
    async def test_delegate_task_success(self):
        # Initialize real components
        agent_repo = InMemoryAgentRepository()
        task_repo = InMemoryTaskRepository()
        comm_port = InMemoryCommunicationPort()
        
        # Initialize use case
        coordinator = AgentCoordinator(
            agent_repository=agent_repo,
            task_repository=task_repo,
            communication_port=comm_port,
        )
        
        # Test integration
        agent = Agent(...)
        await agent_repo.save(agent)
        task = await coordinator.delegate_task(
            capability="metadata_extraction",
            description="Extract metadata",
        )
        
        assert task.assigned_to == agent.identity.agent_id
```

## Test Infrastructure Setup

### Option 1: In-Memory Repositories (Current)
For rapid development and CI/CD:
```python
# tests/fixtures.py
@pytest.fixture
async def agent_repository():
    return InMemoryAgentRepository()

@pytest.fixture
async def task_repository():
    return InMemoryTaskRepository()

@pytest.fixture
async def communication_port():
    return InMemoryCommunicationPort()
```

### Option 2: Real Infrastructure with Test Instances
For production-like testing:
```bash
# Start test infrastructure
docker-compose up -d redpanda dynamodb-local

# Run tests with real infrastructure
pytest tests/integration/ --use-real-infrastructure
```

```python
# tests/integration/fixtures.py
@pytest.fixture(scope="session")
async def real_redpanda():
    """Start Redpanda container for tests."""
    container = await start_redpanda_container()
    yield RedpandaProducer(config={"bootstrap.servers": "localhost:9092"})
    await container.stop()

@pytest.fixture(scope="session")
async def real_dynamodb():
    """Start DynamoDB Local for tests."""
    container = await start_dynamodb_local_container()
    yield DynamoDBStateRepository(table_name="test-agents", region="us-east-1")
    await container.stop()
```

## Current Test Structure

```
tests/
├── unit/
│   └── test_domain.py          # Domain entities, value objects, business logic
├── integration/
│   ├── test_usecases.py         # Application use cases with repositories
│   ├── test_redpanda.py       # Redpanda infrastructure (in-memory)
│   └── test_resqconnect.py    # ResQConnect agent workflows (in-memory repos)
└── benchmarks/
    └── performance.py          # Performance benchmarks
```

## Test Coverage Targets

| Layer | Unit Tests | Integration Tests | Coverage Target |
|-------|-----------|-------------------|-----------------|
| Domain | 100% | N/A | Domain logic is critical |
| Application | Use cases | Ports/Adapters | Use case logic |
| Infrastructure | N/A | Protocols, Adapters | Integration points |
| End-to-End | N/A | Workflows | Critical paths |

## Running Tests

### All Tests
```bash
pytest tests/ -v
```

### Unit Tests Only
```bash
pytest tests/unit/ -v
```

### Integration Tests Only
```bash
pytest tests/integration/ -v
```

### Integration Tests with Real Infrastructure
```bash
# Start infrastructure
docker-compose up -d

# Run tests
pytest tests/integration/ --use-real-infrastructure -v

# Cleanup
docker-compose down
```

### Performance Benchmarks
```bash
python benchmarks/performance.py
```

For Titan Mode specific benchmarks, see [Titan Agent Testing](TITAN_AGENT_TESTING.md).


## Testing Best Practices

1. **Unit Tests:**
   - Fast (target: <100ms per test file)
   - No external dependencies
   - Test one thing at a time
   - Use descriptive test names

2. **Integration Tests:**
   - Initialize required components
   - Test realistic scenarios
   - Clean up after tests
   - Use fixtures for common setup

3. **Async Tests:**
   - Use `@pytest.mark.asyncio` decorator
   - Use `@pytest_asyncio.fixture` for async fixtures
   - Await all async operations

4. **Test Organization:**
   - Group related tests in classes
   - Use fixtures to reduce duplication
   - Keep test data separate from production

## Current Status

- ✅ Unit tests: 100% passing (9/9)
- ✅ Integration tests: 100% passing (25/25)
- ✅ Total: 100% passing (34/34)
- ⏳ Benchmarks: Created, needs real infrastructure for accurate results
- ⏳ E2E tests: Not yet implemented

## Next Steps

1. Set up Docker Compose for Redpanda and DynamoDB Local
2. Add environment variable for `USE_REAL_INFRASTRUCTURE`
3. Create integration tests that use real infrastructure when available
4. Add end-to-end tests for critical workflows (Titan Mode, ResQConnect)
5. Add load tests for performance validation
