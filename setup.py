#!/usr/bin/env python3
"""Development setup script for agentic framework."""

import os
import subprocess
import sys
from pathlib import Path


def run_command(cmd: str, description: str) -> None:
    """Run shell command with error handling."""
    print(f"\n{'='*60}")
    print(f" {description}")
    print(f"{'='*60}")
    print(f"Running: {cmd}\n")

    result = subprocess.run(
        cmd,
        shell=True,
        cwd=Path(__file__).parent,
    )

    if result.returncode != 0:
        print(f"\n❌ Failed: {description}")
        sys.exit(1)

    print(f"\n✅ Completed: {description}\n")


def main():
    """Run complete development setup."""

    print("\n🚀 Setting up Agentic AI Framework\n")

    # Install Python dependencies
    run_command(
        "pip install -r requirements.txt",
        "Installing Python dependencies",
    )

    # Install Rust toolchain if needed
    run_command(
        "rustc --version || curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh",
        "Checking Rust toolchain",
    )

    # Build Rust iceoryx2 adapter
    run_command(
        "maturin develop -p infrastructure/ipc/iceoryx2_adapter",
        "Building iceoryx2 Python extension",
    )

    # Run linting
    run_command(
        "ruff check .",
        "Running linter",
    )

    # Run type checking
    run_command(
        "mypy core/ infrastructure/ adapters/",
        "Running type checker",
    )

    # Create development environment file
    env_file = Path(".env.example")

    if not env_file.exists():
        env_content = """
# AWS Configuration
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=

# State Storage
STATE_TABLE_NAME=agentic-state
REDIS_URL=

# Data Plane
REDPANDA_BROKERS=localhost:9092
REDPANDA_TOPIC=agent-events

# LLM Configuration
OPENAI_API_KEY=
ANTHROPIC_API_KEY=

# Titan Mode
TICK_DATA_WS_URL=
"""
        env_file.write_text(env_content.strip())
        print(f"\n✅ Created {env_file}")

    print("\n✅ Setup complete!")
    print("\nNext steps:")
    print("  1. Copy .env.example to .env and configure")
    print("  2. Run tests: pytest")
    print("  3. Start agents: python -m core.cli")


if __name__ == "__main__":
    main()
