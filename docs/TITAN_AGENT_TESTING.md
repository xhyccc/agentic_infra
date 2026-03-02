# Titan Mode Agent Testing & Benchmarks

## Overview

The `TitanModeAgent` is a high-frequency trading component designed for ultra-low latency execution. This document outlines the testing strategy and performance benchmarks required for this agent.

## Performance Requirements

- **Reactive Path Latency:** Must be **< 1ms**.
  - This measures the time from receiving a `MarketData` signal to returning a `TradeSignal`.
  - This path must be zero-copy and avoid any blocking I/O (database, heavy logging).

## Benchmarks

### `test_titan_simple.py`

This script is the primary benchmark for the `TitanModeAgent`. It measures the raw execution time of the `process_tick` method.

**Usage:**

```bash
python test_titan_simple.py
```

**Expected Output:**

The output should confirm that the average processing time is well below 1 millisecond (typically in the microsecond range).

```text
Titan Mode Agent Performance:
Processing time: 0.000015s (0.015 ms)
Status: PASS (<1ms)
```

## Integration Verification

To verify that the agent integrates correctly with the `TaskOrchestrator` and other system components, ensure that:

1.  The agent can be instantiated with `AgentIdentity` and `Capability` list.
2.  The `execute_trade` method accepts `Task` and `TenantContext` objects (matching the `TaskOrchestrator` protocol).
3.  The agent transitions correctly between `IDLE` and `TRADING` states.

## Troubleshooting

If the benchmark fails (> 1ms):
1.  Check for accidental I/O in the `process_tick` hot path.
2.  Ensure no heavy serialization/deserialization is occurring.
3.  Verify that `execute_trade` is not being called synchronously within the `process_tick` measurement loop unless intended.
