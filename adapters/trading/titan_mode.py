"""Titan Mode - High-frequency trading assistant.

Implements reactive + reasoning paths with distilled fast inference.
"""

import asyncio
from typing import Any, Dict, List, Optional
from dataclasses import dataclass
from enum import Enum
import httpx

from core.domain import Agent, AgentCapability, AgentStatus, Task, TaskResult
from core.application.usecases import AgentCoordinator, TaskOrchestrator
from infrastructure.protocols.mcp.server import MCPServer, MCPTool

# Import configuration
from config import Config


class TradingSignal(Enum):
    """Trading signals for market analysis."""

    ARBITRAGE = "arbitrage"
    MOMENTUM = "momentum"
    MEAN_REVERSION = "mean_reversion"
    BREAKOUT = "breakout"


@dataclass
class TickData:
    """Market tick data from WebSocket."""

    symbol: str
    price: float
    volume: int
    timestamp: float
    bid: float
    ask: float


@dataclass
class TradeDecision:
    """Trading decision with confidence."""

    signal: TradingSignal
    confidence: float
    action: str  # "buy", "sell", "hold"
    position_size: float
    risk_score: float
    reasoning: str


class TitanModeAgent(Agent):
    """Titan Mode agent for high-frequency trading.

    Combines reactive path (C++-like speed) with
    reasoning path (LLM-based analysis).
    """

    def __init__(
        self,
        agent_id: str,
        coordinator: AgentCoordinator,
        orchestrator: TaskOrchestrator,
    ):
        """Initialize Titan Mode agent.

        Args:
            agent_id: Agent identifier
            coordinator: Agent coordination use case
            orchestrator: Task orchestration use case
        """
        from uuid import UUID
        from core.domain.agents import AgentIdentity

        capabilities = [
            AgentCapability(
                name="analyze_tick",
                description="Analyze market tick data for signals",
                input_schema={
                    "type": "object",
                    "properties": {
                        "symbol": {"type": "string"},
                        "price": {"type": "number"},
                        "volume": {"type": "integer"},
                    },
                },
            ),
            AgentCapability(
                name="execute_trade",
                description="Execute trade with risk checks",
                input_schema={
                    "type": "object",
                    "properties": {
                        "symbol": {"type": "string"},
                        "action": {"type": "string"},
                        "size": {"type": "number"},
                    },
                },
            ),
        ]

        identity = AgentIdentity(
            name="titan-trading-agent",
            version="1.0.0",
            agent_id=UUID(agent_id),
            capabilities=capabilities,
        )

        super().__init__(
            identity=identity,
        )
        self.status = AgentStatus.READY

        self.coordinator = coordinator
        self.orchestrator = orchestrator
        self.is_titan_mode = True

    async def _call_llm_api(
        self,
        prompt: str,
        temperature: Optional[float] = None,
    ) -> Optional[str]:
        """Call configured LLM API for reasoning.

        Supports OpenAI, SiliconFlow, Anthropic, Azure OpenAI, Zhipu.

        Args:
            prompt: LLM prompt
            temperature: Generation temperature (uses config default if None)

        Returns:
            LLM response or None if error
        """
        api_key = Config.get_llm_api_key()
        if not api_key:
            print(f"{Config.LLM_PROVIDER} API key not configured")
            return None

        url = Config.get_llm_endpoint()
        model = Config.get_llm_model()

        # Use config temperature if not specified
        if temperature is None:
            temperature = Config.LLM_TEMPERATURE

        # Provider-specific headers and payload formats
        headers = {
            "Content-Type": "application/json",
        }

        # Use configured token limits
        max_output_tokens = Config.LLM_OUTPUT_TOKENS

        if Config.LLM_PROVIDER == "openai":
            headers["Authorization"] = f"Bearer {api_key}"
            payload = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
                "max_tokens": max_output_tokens,
            }
        elif Config.LLM_PROVIDER == "siliconflow":
            headers["Authorization"] = f"Bearer {api_key}"
            payload = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
                "max_tokens": max_output_tokens,
            }
        elif Config.LLM_PROVIDER == "anthropic":
            headers["x-api-key"] = api_key
            headers["anthropic-version"] = "2023-06-01"
            payload = {
                "model": model,
                "max_tokens": max_output_tokens,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
            }
        elif Config.LLM_PROVIDER == "azure_openai":
            headers["api-key"] = api_key
            payload = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
                "max_tokens": max_output_tokens,
            }
        elif Config.LLM_PROVIDER == "zhipu":
            headers["Authorization"] = f"Bearer {api_key}"
            payload = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
                "max_tokens": max_output_tokens,
            }
        else:
            print(f"Unsupported LLM provider: {Config.LLM_PROVIDER}")
            return None

        try:
            async with httpx.AsyncClient(timeout=Config.LLM_TIMEOUT_SECONDS) as client:
                response = await client.post(url, json=payload, headers=headers)
                response.raise_for_status()

                data = response.json()

                # Provider-specific response parsing
                if Config.LLM_PROVIDER == "anthropic":
                    # Anthropic returns content in content[0].text
                    if data.get("content"):
                        return data["content"][0]["text"]
                elif Config.LLM_PROVIDER in ["openai", "siliconflow", "zhipu", "azure_openai"]:
                    # Most providers follow OpenAI format
                    if data.get("choices"):
                        return data["choices"][0]["message"]["content"]

                return None

        except httpx.HTTPStatusError as e:
            print(f"{Config.LLM_PROVIDER} API HTTP error: {e.response.status_code}")
            return None
        except httpx.TimeoutException:
            print(f"{Config.LLM_PROVIDER} API timeout after {Config.LLM_TIMEOUT_SECONDS}s")
            return None
        except Exception as e:
            print(f"{Config.LLM_PROVIDER} API error: {e}")
            return None

    async def process_tick(self, tick: TickData) -> Optional[TradeDecision]:
        """Process market tick with reactive path.

        Args:
            tick: Market tick data

        Returns:
            Trading decision or None
        """
        if not self.is_capable_of("analyze_tick"):
            raise RuntimeError("Agent not capable of analyze_tick")

        # Reactive path: Fast C++-like processing
        decision = self._reactive_path(tick)

        if decision.confidence < 0.8:
            # Delegate to reasoning path for complex analysis
            decision = await self._reasoning_path(tick, decision)

        return decision

    def _reactive_path(self, tick: TickData) -> TradeDecision:
        """Reactive path for fast decision making.

        Pre-computed rules engine for sub-millisecond latency.
        """
        spread = tick.ask - tick.bid
        spread_pct = (spread / tick.price) * 100

        if spread_pct < 0.01:
            signal = TradingSignal.ARBITRAGE
            confidence = 0.95
            action = "hold"
            reasoning = "Tight spread detected, monitoring for arbitrage"
        elif tick.price > self._get_moving_avg(tick.symbol, 20):
            signal = TradingSignal.MOMENTUM
            confidence = 0.85
            action = "buy"
            reasoning = "Price above 20-period moving average, momentum signal"
        else:
            signal = TradingSignal.MEAN_REVERSION
            confidence = 0.70
            action = "hold"
            reasoning = "Price in range, mean reversion expected"

        return TradeDecision(
            signal=signal,
            confidence=confidence,
            action=action,
            position_size=self._calculate_position_size(confidence),
            risk_score=self._calculate_risk_score(tick),
            reasoning=reasoning,
        )

    async def _reasoning_path(
        self,
        tick: TickData,
        initial_decision: TradeDecision,
    ) -> TradeDecision:
        """Reasoning path with LLM analysis.

        Uses Zhipu AI for complex pattern recognition.
        """
        # Build prompt with market data
        prompt = f"""Analyze the following trading situation:

Symbol: {tick.symbol}
Price: ${tick.price}
Bid: ${tick.bid}
Ask: ${tick.ask}
Volume: {tick.volume}
Spread: {tick.ask - tick.bid} ({(tick.ask - tick.bid) / tick.price * 100:.3f}%)

Initial reactive decision:
- Signal: {initial_decision.signal.value}
- Action: {initial_decision.action}
- Confidence: {initial_decision.confidence:.2f}
- Risk Score: {initial_decision.risk_score:.2f}

Provide:
1. Your assessment of the market situation
2. Recommended action (buy/sell/hold)
3. Confidence level (0-1)
4. Risk score (0-1, higher = riskier)
5. Brief reasoning

Format your response as JSON:
{{
    "action": "buy/sell/hold",
    "confidence": 0.85,
    "risk_score": 0.3,
    "reasoning": "Brief explanation"
}}
"""

        response = await self._call_llm_api(prompt)

        if response:
            # Parse JSON response
            import json
            try:
                llm_decision = json.loads(response)

                # Create enhanced decision
                return TradeDecision(
                    signal=initial_decision.signal,
                    confidence=llm_decision.get("confidence", initial_decision.confidence),
                    action=llm_decision.get("action", initial_decision.action),
                    position_size=self._calculate_position_size(
                        llm_decision.get("confidence", initial_decision.confidence)
                    ),
                    risk_score=llm_decision.get("risk_score", initial_decision.risk_score),
                    reasoning=f"LLM Analysis: {llm_decision.get('reasoning', 'No reasoning')}",
                )
            except json.JSONDecodeError:
                print(f"Failed to parse LLM response: {response}")

        # Fall back to initial decision
        return initial_decision

    def _get_moving_avg(self, symbol: str, period: int) -> float:
        """Get moving average for symbol.

        Args:
            symbol: Trading symbol
            period: Moving average period

        Returns:
            Moving average value
        """
        # In production, this would query historical data
        return 100.0

    def _calculate_position_size(self, confidence: float) -> float:
        """Calculate position size based on confidence.

        Args:
            confidence: Decision confidence (0-1)

        Returns:
            Position size
        """
        base_size = 1.0
        return base_size * confidence

    def _calculate_risk_score(self, tick: TickData) -> float:
        """Calculate risk score for tick.

        Args:
            tick: Market tick data

        Returns:
            Risk score (0-1, higher = riskier)
        """
        spread = tick.ask - tick.bid
        spread_pct = (spread / tick.price) * 100

        if spread_pct > 0.05:
            return 0.9  # High risk
        elif spread_pct > 0.02:
            return 0.7  # Medium risk
        else:
            return 0.3  # Low risk

    async def execute_trade(self, decision: TradeDecision) -> bool:
        """Execute trade with risk engine veto power.

        Args:
            decision: Trading decision

        Returns:
            True if executed, False if vetoed
        """
        # Deterministic risk engine
        if decision.risk_score > 0.8:
            print(f"Risk engine vetoed trade: {decision.reasoning}")
            return False

        # Imports
        from datetime import datetime
        from core.domain import Task
        from core.domain.tenant import TenantContext, TenantBilling, TenantQuota

        # Create Task object
        task = Task(
            description=f"Execute {decision.action} trade for decision",
            created_by=self.identity.agent_id,
        )

        # Get tenant ID from coordinator (which should have it)
        # Using getattr as fallback if internal structure differs
        tenant_id = getattr(self.coordinator, "_tenant_id", "default-tenant")
        
        # Submit task
        await self.orchestrator.submit_task(
            task=task,
            created_by=self.identity.agent_id,
            tenant_id=tenant_id
        )

        # Create minimal tenant context for execution
        # In a real system, this would be retrieved from context manager
        tenant_context = TenantContext(
            tenant_id=tenant_id,
            tenant_name="Titan Tenant",
            billing=TenantBilling(
                tenant_id=tenant_id,
                billing_cycle_start=datetime.utcnow(),
                billing_cycle_end=datetime.utcnow(),
            ),
            quota=TenantQuota(tenant_id=tenant_id)
        )

        result = await self.orchestrator.execute_task(
            task=task,
            agent_id=self.identity.agent_id,
            tenant_context=tenant_context
        )

        return result.success


class TitanModeMCPServer(MCPServer):
    """MCP server exposing Titan Mode tools."""

    def __init__(self):
        """Initialize Titan Mode MCP server."""
        tools = [
            MCPTool(
                name="analyze_tick",
                description="Analyze market tick for trading signals",
                input_schema={
                    "type": "object",
                    "properties": {
                        "symbol": {"type": "string"},
                        "price": {"type": "number"},
                        "volume": {"type": "integer"},
                    },
                },
            ),
            MCPTool(
                name="get_volatility",
                description="Get historical volatility pattern",
                input_schema={
                    "type": "object",
                    "properties": {
                        "symbol": {"type": "string"},
                        "period": {"type": "integer"},
                    },
                },
            ),
        ]

        super().__init__(
            server_name="titan-mode-mcp",
            version="1.0.0",
            tools=tools,
        )

    async def _execute_tool(
        self,
        tool: MCPTool,
        arguments: Dict[str, Any],
    ) -> Any:
        """Execute tool implementation."""
        if tool.name == "analyze_tick":
            return self._analyze_tick_impl(arguments)
        elif tool.name == "get_volatility":
            return self._get_volatility_impl(arguments)

        raise ValueError(f"Unknown tool: {tool.name}")

    def _analyze_tick_impl(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze tick implementation."""
        symbol = args.get("symbol", "")
        price = args.get("price", 0.0)
        volume = args.get("volume", 0)

        return {
            "symbol": symbol,
            "signal": "ANALYSIS_COMPLETE",
            "price": price,
            "volume": volume,
        }

    def _get_volatility_impl(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Get volatility implementation."""
        symbol = args.get("symbol", "")
        period = args.get("period", 20)

        return {
            "symbol": symbol,
            "period": period,
            "volatility": 0.25,  # Example value
        }


async def main():
    """Run Titan Mode trading assistant."""
    print("Starting Titan Mode Trading Assistant...")

    # In production:
    # 1. Initialize coordinator and orchestrator with repositories
    # 2. Connect to WebSocket for tick data
    # 3. Start MCP server
    # 4. Process ticks in real-time loop

    print("Titan Mode initialized")


if __name__ == "__main__":
    asyncio.run(main())
