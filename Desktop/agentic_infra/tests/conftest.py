"""Test configuration for pytest."""

import pytest
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


@pytest.fixture
def event_loop():
    """Create event loop for async tests."""
    import asyncio

    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_uuid():
    """Fixture for generating deterministic UUIDs."""
    from uuid import UUID

    def _generate(suffix: int = 0) -> UUID:
        return UUID(f"00000000-0000-0000-0000-00000000{suffix:04d}")

    return _generate
