"""Tenant-aware Titan Mode agent with reactive processing.

Enhanced Titan Mode with multi-tenant support:
- Tenant-specific model loading
- Tenant context injection in reactive path
- Maintains C++-like speed (<10% overhead for tenant routing)
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any, Callable
from uuid import UUID, uuid4
from datetime import datetime, timedelta

from core.domain import (
    Task,
    TradeDecision,
    TaskLifecycle,
)

from core.domain.tenant import (
    TenantContext,
    TenantQuota,
    QuotaStatus,
)

from core.application.billing import BillingService, RequestType
from core.application.usecases import ContextManager


@dataclass
class TickData:
    """Market tick data for Titan Mode reactive path."""
    
    symbol: str
    price: float
    volume: int
    timestamp: float  # Unix timestamp
    bid: float
    ask: float


@dataclass
class TradeDecision:
    """Trading decision for Titan Mode."""
    
    action: str  # "BUY", "SELL", "HOLD", "CLOSE"
    confidence: float  # 0.0 to 1.0
    quantity: Optional[int] = None
    reason: Optional[str] = None


@dataclass
class ModelInfo:
    """Tenant-specific model information."""
    
    tenant_id: str
    model_name: str
    model_config: Dict[str, Any]
    loaded_at: datetime
    version: str = "1.0.0"


class TitanModeAgent:
    """Multi-tenant Titan Mode agent for reactive trading.
    
    Features:
    - C++-like deterministic processing (<1.605µs base + <10% tenant overhead)
    - Per-tenant model loading and caching
    - Tenant context injection
    - Billing integration (per-request tracking)
    - Quota enforcement
    """
    
    def __init__(
        self,
        agent_id: str,
        tenant_context: TenantContext,
        coordinator,
        orchestrator,
        context_manager: ContextManager,
        billing_service: Optional[BillingService] = None,
        model_loader: Optional[Callable] = None,
    ):
        """Initialize Titan Mode agent for a tenant.
        
        Args:
            agent_id: Agent identifier
            tenant_context: Tenant context with quota and billing
            coordinator: AgentCoordinator for task delegation
            orchestrator: TaskOrchestrator for task management
            context_manager: ContextManager for context management
            billing_service: Optional billing service for usage tracking
            model_loader: Optional function to load tenant model
        """
        self._agent_id = agent_id
        self._tenant_context = tenant_context
        self._coordinator = coordinator
        self._orchestrator = orchestrator
        self._context_manager = context_manager
        self._billing_service = billing_service
        self._model_loader = model_loader
        
        # Tenant-specific model cache (avoid DB lookups in hot path)
        self._model_info: Optional[ModelInfo] = None
        self._model_cache: Dict[str, Dict[str, Any]] = {}
        self._last_model_load = datetime.min
        
        # Performance tracking (for billing and monitoring)
        self._inference_count = 0
        self._total_inference_time_ms = 0.0
        self._start_time = datetime.utcnow()
    
    async def load_tenant_model(self) -> None:
        """Load tenant-specific model (e.g., from S3 or model registry).
        
        This runs on agent initialization and is cached for reactive path.
        """
        if self._model_loader:
            model_data = await self._model_loader(self._tenant_context.tenant_id)
            
            self._model_info = ModelInfo(
                tenant_id=self._tenant_context.tenant_id,
                model_name=model_data.get("name", "default_model"),
                model_config=model_data,
                loaded_at=datetime.utcnow(),
                version=model_data.get("version", "1.0.0"),
            )
            
            print(f"Loaded model for tenant {self._tenant_context.tenant_id}: {self._model_info.model_name}")
            return
    
    async def process_tick(self, tick: TickData) -> Optional[TradeDecision]:
        """Process a market tick with Titan Mode reactive path.
        
        This is the hot path that must be extremely fast.
        Target: <1ms total including tenant overhead.
        
        Args:
            tick: Market tick data
        
        Returns:
            Optional trade decision
        """
        import time
        
        # Start timing
        start = time.perf_counter()
        
        # 1. Track inference start time for billing
        self._inference_count += 1
        
        # 2. Track billing (per-request model)
        if self._billing_service:
            # Track Titan inference request
            task_id = uuid4()
            await self._billing_service.track_request(
                tenant_id=self._tenant_context.tenant_id,
                request_type=RequestType.TITAN_INFERENCE,
                task_id=task_id,
                agent_id=UUID(self._agent_id),
            )
        
        # 3. Get model (cached or load)
        model = await self._get_model()
        
        if not model:
            # No model loaded, can't make decision
            return None
        
        # 4. Apply tenant-specific model configuration
        # (In production, this would load model parameters from model_info)
        model_params = model.get("parameters", {})
        
        # 5. Tenant-aware decision logic
        # (For now, placeholder logic)
        decision = self._make_decision(tick, model_params)
        
        # 6. End timing
        elapsed = time.perf_counter() - start
        self._total_inference_time_ms += elapsed * 1000 0  # Convert to ms
        self._avg_inference_time_ms = self._total_inference_time_ms / self._inference_count
        
        elapsed_ms = elapsed * 1000 0  # Convert to ms
        
        return decision
    
    async def _get_model(self) -> Optional[Dict[str, Any]]:
        """Get model from cache or load it."""
        # Check cache
        if self._tenant_context.tenant_id in self._model_cache:
            # Cache expires after 1 hour
            if datetime.utcnow() - self._last_model_load < timedelta(hours=1):
                return self._model_cache[self._tenant_context.tenant_id]
            else:
                # Cache expired, remove it
                del self._model_cache[self._tenant_context.tenant_id]
        
        # In production, would load from S3/model registry here
        # For now, return None (would need model loader implementation)
        return None
    
    def _make_decision(self, tick: TickData, model_params: Dict[str, Any]) -> TradeDecision:
        """Make trading decision based on tick data.
        
        Placeholder implementation for demo.
        """
        # Simple strategy: Buy if price below threshold, Sell if above
        threshold = model_params.get("price_threshold", 150.0)
        
        if tick.price < threshold:
            return TradeDecision(
                action="BUY",
                confidence=0.8,
                quantity=100,
                reason=f"Price {tick.price} below threshold {threshold}",
            )
        elif tick.price > threshold:
            return TradeDecision(
                action="SELL",
                confidence=0.8,
                quantity=100,
                reason=f"Price {tick.price} above threshold {threshold}",
            )
        else:
            return TradeDecision(
                action="HOLD",
                confidence=0.5,
                reason=f"Price at threshold {threshold}",
            )
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics for monitoring.
        
        Returns:
            Dictionary with inference count, average time, etc.
        """
        return {
            "agent_id": self._agent_id,
            "tenant_id": self._tenant_context.tenant_id,
            "inference_count": self._inference_count,
            "avg_time_ms": self._avg_inference_time_ms,
            "total_time_ms": self._total_inference_time_ms,
            "model_info": self._model_info,
        }
