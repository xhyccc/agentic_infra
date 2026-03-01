"""Configuration management for Agentic AI Framework.

Loads environment variables from .env file and provides typed access.
"""

import os
from pathlib import Path
from typing import Optional, Literal
from dotenv import load_dotenv

# Load environment variables from .env
project_root = Path(__file__).parent.parent
load_dotenv(project_root / ".env")


class Config:
    """Application configuration."""

    # LLM Provider Configuration
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "openai")

    # OpenAI Configuration
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")

    # SiliconFlow Configuration
    SILICONFLOW_API_KEY: str = os.getenv("SILICONFLOW_API_KEY", "")
    SILICONFLOW_MODEL: str = os.getenv("SILICONFLOW_MODEL", "deepseek-ai/DeepSeek-V3")

    # Anthropic Configuration
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    ANTHROPIC_MODEL: str = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")

    # Azure OpenAI Configuration
    AZURE_OPENAI_API_KEY: str = os.getenv("AZURE_OPENAI_API_KEY", "")
    AZURE_OPENAI_ENDPOINT: str = os.getenv("AZURE_OPENAI_ENDPOINT", "")
    AZURE_OPENAI_MODEL: str = os.getenv("AZURE_OPENAI_MODEL", "gpt-4o")

    # Zhipu AI Configuration
    ZHIPU_API_KEY: str = os.getenv("ZHIPU_API_KEY", "")
    ZHIPU_MODEL: str = os.getenv("ZHIPU_MODEL", "glm-4.7")

    # LLM Generation Parameters
    LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.7"))
    LLM_INPUT_TOKENS: int = int(os.getenv("LLM_INPUT_TOKENS", "100000"))
    LLM_OUTPUT_TOKENS: int = int(os.getenv("LLM_OUTPUT_TOKENS", "50000"))
    LLM_TIMEOUT_SECONDS: int = int(os.getenv("LLM_TIMEOUT_SECONDS", "30"))

    # Redpanda Configuration
    REDPANDA_BOOTSTRAP_SERVERS: str = os.getenv(
        "REDPANDA_BOOTSTRAP_SERVERS",
        "localhost:9092"
    )
    REDPANDA_GROUP_ID: str = os.getenv(
        "REDPANDA_GROUP_ID",
        "agentic-ai-consumer"
    )

    # DynamoDB Configuration
    DYNAMODB_TABLE_AGENTS: str = os.getenv(
        "DYNAMODB_TABLE_AGENTS",
        "agentic-ai-agents"
    )
    DYNAMODB_TABLE_TASKS: str = os.getenv(
        "DYNAMODB_TABLE_TASKS",
        "agentic-ai-tasks"
    )
    DYNAMODB_TABLE_STATE: str = os.getenv(
        "DYNAMODB_TABLE_STATE",
        "agentic-ai-state"
    )
    DYNAMODB_REGION: str = os.getenv("DYNAMODB_REGION", "us-east-1")

    # MCP Configuration
    MCP_SERVER_PORT: int = int(os.getenv("MCP_SERVER_PORT", "3000"))
    MCP_SERVER_HOST: str = os.getenv("MCP_SERVER_HOST", "0.0.0.0")

    # A2A Configuration
    A2A_REGISTRY_ENDPOINT: str = os.getenv(
        "A2A_REGISTRY_ENDPOINT",
        "http://localhost:8080/registry"
    )
    A2A_ORCHESTRATOR_ENDPOINT: str = os.getenv(
        "A2A_ORCHESTRATOR_ENDPOINT",
        "http://localhost:8080/orchestrator"
    )

    # Performance Targets
    IPC_LATENCY_TARGET_MS: float = float(
        os.getenv("IPC_LATENCY_TARGET_MS", "0.001")
    )  # 1µs
    STATE_REHYDRATION_TARGET_MS: float = float(
        os.getenv("STATE_REHYDRATION_TARGET_MS", "100.0")
    )
    TITAN_INFERENCE_TARGET_MS: float = float(
        os.getenv("TITAN_INFERENCE_TARGET_MS", "10.0")
    )
    REDPANDA_LATENCY_TARGET_MS: float = float(
        os.getenv("REDPANDA_LATENCY_TARGET_MS", "10.0")
    )

    # Test Configuration
    USE_REAL_INFRASTRUCTURE: bool = (
        os.getenv("USE_REAL_INFRASTRUCTURE", "false").lower() == "true"
    )
    TEST_TIMEOUT_SECONDS: int = int(os.getenv("TEST_TIMEOUT_SECONDS", "30"))

    @classmethod
    def get_llm_api_key(cls) -> str:
        """Get API key for configured LLM provider.

        Returns:
            API key string for current provider
        """
        provider_keys = {
            "openai": cls.OPENAI_API_KEY,
            "siliconflow": cls.SILICONFLOW_API_KEY,
            "anthropic": cls.ANTHROPIC_API_KEY,
            "azure_openai": cls.AZURE_OPENAI_API_KEY,
            "zhipu": cls.ZHIPU_API_KEY,
        }

        return provider_keys.get(cls.LLM_PROVIDER, "")

    @classmethod
    def get_llm_model(cls) -> str:
        """Get model name for configured LLM provider.

        Returns:
            Model name string for current provider
        """
        provider_models = {
            "openai": cls.OPENAI_MODEL,
            "siliconflow": cls.SILICONFLOW_MODEL,
            "anthropic": cls.ANTHROPIC_MODEL,
            "azure_openai": cls.AZURE_OPENAI_MODEL,
            "zhipu": cls.ZHIPU_MODEL,
        }

        return provider_models.get(cls.LLM_PROVIDER, "")

    @classmethod
    def get_llm_endpoint(cls) -> str:
        """Get API endpoint for configured LLM provider.

        Returns:
            API endpoint URL for current provider
        """
        provider_endpoints = {
            "openai": cls.OPENAI_BASE_URL,
            "siliconflow": "https://api.siliconflow.cn/v1/chat/completions",
            "anthropic": "https://api.anthropic.com/v1/messages",
            "azure_openai": cls.AZURE_OPENAI_ENDPOINT,
            "zhipu": "https://open.bigmodel.cn/api/paas/v4/chat/completions",
        }

        return provider_endpoints.get(cls.LLM_PROVIDER, "")

    @classmethod
    def validate(cls) -> bool:
        """Validate that required configuration is present.

        Returns:
            True if all required config is present, False otherwise
        """
        # Check that at least one LLM provider has API key
        has_llm_key = any([
            cls.OPENAI_API_KEY,
            cls.SILICONFLOW_API_KEY,
            cls.ANTHROPIC_API_KEY,
            cls.AZURE_OPENAI_API_KEY,
            cls.ZHIPU_API_KEY,
        ])

        if not has_llm_key:
            print("Error: At least one LLM provider API key must be configured")
            print("Supported providers: openai, siliconflow, anthropic, azure_openai, zhipu")
            return False

        valid_providers = ["openai", "siliconflow", "anthropic", "azure_openai", "zhipu"]
        if cls.LLM_PROVIDER not in valid_providers:
            print(f"Error: Invalid LLM provider: {cls.LLM_PROVIDER}")
            print(f"Valid providers: {', '.join(valid_providers)}")
            return False

        return True

    @classmethod
    def log_config(cls):
        """Log current configuration (without sensitive data)."""
        print("=" * 70)
        print("Configuration Loaded")
        print("=" * 70)
        print(f"LLM Provider: {cls.LLM_PROVIDER}")
        print(f"LLM Model: {cls.get_llm_model()}")
        print(f"LLM Temperature: {cls.LLM_TEMPERATURE}")
        print(f"LLM Input Tokens: {cls.LLM_INPUT_TOKENS:,}")
        print(f"LLM Output Tokens: {cls.LLM_OUTPUT_TOKENS:,}")
        print(f"LLM Timeout: {cls.LLM_TIMEOUT_SECONDS}s")
        print(f"Redpanda: {cls.REDPANDA_BOOTSTRAP_SERVERS}")
        print(f"Redpanda Group: {cls.REDPANDA_GROUP_ID}")
        print(f"DynamoDB Region: {cls.DYNAMODB_REGION}")
        print(f"Use Real Infrastructure: {cls.USE_REAL_INFRASTRUCTURE}")
        print(f"Test Timeout: {cls.TEST_TIMEOUT_SECONDS}s")
        print("\nPerformance Targets:")
        print(f"  IPC Latency: <{cls.IPC_LATENCY_TARGET_MS}ms")
        print(f"  State Rehydration: <{cls.STATE_REHYDRATION_TARGET_MS}ms")
        print(f"  Titan Inference: <{cls.TITAN_INFERENCE_TARGET_MS}ms")
        print(f"  Redpanda Latency: <{cls.REDPANDA_LATENCY_TARGET_MS}ms")
        print("=" * 70)


# Validate configuration on import
Config.validate()
Config.log_config()
