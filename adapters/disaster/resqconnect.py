"""ResQConnect - Disaster response AI system.

Implements agentic RAG workflow for emergency response with
specialized agents: metadata extraction, query refinement, plan generation.
"""

import asyncio
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List
from uuid import uuid4

from core.application.usecases import AgentCoordinator, ContextManager, TaskOrchestrator
from core.domain import Agent, AgentCapability, ExecutionState, Task
from core.domain.agents import AgentIdentity
from core.domain.tasks import TaskArgument
from core.domain.tenant import TenantBilling, TenantContext, TenantQuota
from infrastructure.protocols.mcp.server import MCPServer, MCPTool


class DisasterSeverity(Enum):
    """Severity levels for disaster events."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class DisasterType(Enum):
    """Types of disasters."""

    EARTHQUAKE = "earthquake"
    FLOOD = "flood"
    FIRE = "fire"
    HURRICANE = "hurricane"
    TORNADO = "tornado"
    CHEMICAL = "chemical"
    BIOLOGICAL = "biological"


@dataclass
class DisasterEvent:
    """Disaster event data structure."""

    event_id: str
    disaster_type: DisasterType
    severity: DisasterSeverity
    location: Dict[str, Any]  # lat, lon, address, etc.
    timestamp: float
    description: str
    affected_population: int
    reported_by: str


@dataclass
class ResourceRequest:
    """Resource request from RAG system."""

    resource_type: str
    quantity: int
    priority: int
    requested_by: str
    fulfillment_status: str = "pending"


class MetadataExtractionAgent(Agent):
    """Extracts metadata from disaster reports.

    Specializes in parsing unstructured text reports.
    """

    def __init__(
        self,
        coordinator: AgentCoordinator,
        orchestrator: TaskOrchestrator,
    ):
        """Initialize metadata extraction agent.

        Args:
            coordinator: Agent coordination
            orchestrator: Task orchestration
        """
        capabilities = [
            AgentCapability(
                name="extract_metadata",
                description="Extract structured metadata from text",
                input_schema={
                    "type": "object",
                    "properties": {
                        "text": {"type": "string"},
                    },
                },
            ),
            AgentCapability(
                name="classify_severity",
                description="Classify disaster severity level",
                input_schema={
                    "type": "object",
                    "properties": {
                        "description": {"type": "string"},
                    },
                },
            ),
        ]

        identity = AgentIdentity(
            name="resqconnect-metadata-extraction",
            version="1.0.0",
            agent_id=uuid4(),
            capabilities=capabilities,
        )

        super().__init__(identity=identity)
        self.coordinator = coordinator
        self.orchestrator = orchestrator

    async def extract_from_report(
        self,
        report_text: str,
    ) -> DisasterEvent:
        """Extract disaster event from unstructured report.

        Args:
            report_text: Raw disaster report text

        Returns:
            Structured disaster event
        """
        # Create Task object
        task = Task(
            description=f"Extract metadata from report: {report_text[:100]}...",
            created_by=self.identity.agent_id,
            arguments=[
                TaskArgument(name="report_text", value=report_text)
            ]
        )

        await self.orchestrator.submit_task(
            task=task,
            created_by=self.identity.agent_id,
        )

        # Simulate metadata extraction
        disaster_type = self._classify_disaster_type(report_text)
        severity = self._classify_severity(report_text)
        location = self._extract_location(report_text)

        event = DisasterEvent(
            event_id=str(uuid4()),
            disaster_type=disaster_type,
            severity=severity,
            location=location,
            timestamp=0,  # Would be extracted from report
            description=report_text,
            affected_population=0,  # Would be extracted from report
            reported_by="citizen",
        )

        tenant_context = self._get_tenant_context()

        await self.orchestrator.execute_task(
            task=task,
            agent_id=self.identity.agent_id,
            tenant_context=tenant_context,
        )

        return event

    def _get_tenant_context(self) -> TenantContext:
        """Create dummy tenant context for execution."""
        tenant_id = "default-tenant"
        now = datetime.utcnow()

        return TenantContext(
            tenant_id=tenant_id,
            tenant_name="Default Tenant",
            quota=TenantQuota(tenant_id=tenant_id),
            billing=TenantBilling(
                tenant_id=tenant_id,
                billing_cycle_start=now,
                billing_cycle_end=now + timedelta(days=30)
            )
        )

    def _classify_disaster_type(self, text: str) -> DisasterType:
        """Classify disaster type from text.

        Simple heuristic classification.
        """
        text_lower = text.lower()

        if "earthquake" in text_lower or "quake" in text_lower:
            return DisasterType.EARTHQUAKE
        elif "flood" in text_lower or "water" in text_lower:
            return DisasterType.FLOOD
        elif "fire" in text_lower or "burn" in text_lower:
            return DisasterType.FIRE
        elif "hurricane" in text_lower or "storm" in text_lower:
            return DisasterType.HURRICANE
        elif "tornado" in text_lower or "wind" in text_lower:
            return DisasterType.TORNADO
        elif "chemical" in text_lower or "toxic" in text_lower:
            return DisasterType.CHEMICAL
        else:
            return DisasterType.BIOLOGICAL

    def _classify_severity(self, text: str) -> DisasterSeverity:
        """Classify severity from text.

        Heuristic severity classification.
        """
        text_lower = text.lower()

        critical_keywords = ["death", "fatal", "critical", "emergency", "life-threatening"]
        high_keywords = ["injury", "wounded", "severe", "major", "significant"]
        moderate_keywords = ["moderate", "limited", "localized"]
        low_keywords = ["minor", "small", "low"]

        if any(keyword in text_lower for keyword in critical_keywords):
            return DisasterSeverity.CRITICAL
        elif any(keyword in text_lower for keyword in high_keywords):
            return DisasterSeverity.HIGH
        elif any(keyword in text_lower for keyword in moderate_keywords):
            return DisasterSeverity.MODERATE
        elif any(keyword in text_lower for keyword in low_keywords):
            return DisasterSeverity.LOW
        else:
            return DisasterSeverity.LOW

    def _extract_location(self, text: str) -> Dict[str, Any]:
        """Extract location from text.

        Simple regex-based extraction.
        """
        # Extract addresses
        address_pattern = r'\d+\s+[\w\s]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr)[\s\d]*'
        addresses = re.findall(address_pattern, text)

        # Extract coordinates if present
        coord_pattern = r'lat:\s*([-\d.]+),?\s*lon:\s*([-\d.]+)'
        coords = re.findall(coord_pattern, text)

        location = {}

        if addresses:
            location["address"] = addresses[0]

        if coords:
            location["lat"] = float(coords[0][0])
            location["lon"] = float(coords[0][1])

        return location


class QueryRefinementAgent(Agent):
    """Refines user queries for disaster response.

    Specializes in understanding intent and context.
    """

    def __init__(
        self,
        coordinator: AgentCoordinator,
        orchestrator: TaskOrchestrator,
    ):
        """Initialize query refinement agent.

        Args:
            coordinator: Agent coordination
            orchestrator: Task orchestration
        """
        capabilities = [
            AgentCapability(
                name="refine_query",
                description="Refine and expand disaster queries",
                input_schema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                    },
                },
            ),
            AgentCapability(
                name="estimate_resources",
                description="Estimate required resources for response",
                input_schema={
                    "type": "object",
                    "properties": {
                        "disaster_type": {"type": "string"},
                        "severity": {"type": "string"},
                        "population": {"type": "integer"},
                    },
                },
            ),
        ]

        identity = AgentIdentity(
            name="resqconnect-query-refinement",
            version="1.0.0",
            agent_id=uuid4(),
            capabilities=capabilities,
        )

        super().__init__(identity=identity)
        self.coordinator = coordinator
        self.orchestrator = orchestrator

    def _get_tenant_context(self) -> TenantContext:
        """Create dummy tenant context for execution."""
        tenant_id = "default-tenant"
        now = datetime.utcnow()

        return TenantContext(
            tenant_id=tenant_id,
            tenant_name="Default Tenant",
            quota=TenantQuota(tenant_id=tenant_id),
            billing=TenantBilling(
                tenant_id=tenant_id,
                billing_cycle_start=now,
                billing_cycle_end=now + timedelta(days=30)
            )
        )

    async def refine(
        self,
        user_query: str,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Refine user query with context.

        Args:
            user_query: Original user query
            context: Conversation context

        Returns:
            Refined query with metadata
        """
        # Create Task object
        task = Task(
            description=f"Refine query: {user_query}",
            created_by=self.identity.agent_id,
            arguments=[
                TaskArgument(name="user_query", value=user_query)
            ]
        )

        await self.orchestrator.submit_task(
            task=task,
            created_by=self.identity.agent_id,
        )

        # Simulate query refinement
        refined_query = self._expand_query(user_query, context)
        resource_estimate = self._estimate_resources_from_context(context)

        # Get tenant context
        tenant_context = self._get_tenant_context()

        await self.orchestrator.execute_task(
            task=task,
            agent_id=self.identity.agent_id,
            tenant_context=tenant_context,
        )

        return {
            "refined_query": refined_query,
            "resource_estimate": resource_estimate,
        }

    def _expand_query(
        self,
        query: str,
        context: Dict[str, Any],
    ) -> str:
        """Expand query based on context.

        Add missing information and clarify ambiguities.
        """
        # In production, use LLM to expand query
        return query

    def _estimate_resources_from_context(
        self,
        context: Dict[str, Any],
    ) -> List[ResourceRequest]:
        """Estimate resources needed from context.

        Args:
            context: Disaster context

        Returns:
            List of resource requests
        """
        # Simplified estimation logic
        return [
            ResourceRequest(
                resource_type="emergency_personnel",
                quantity=50,
                priority=1,
                requested_by="system",
            ),
            ResourceRequest(
                resource_type="medical_supplies",
                quantity=100,
                priority=2,
                requested_by="system",
            ),
        ]


class PlanGenerationAgent(Agent):
    """Generates response plans for disasters.

    Specializes in multi-agent coordination and resource allocation.
    """

    def __init__(
        self,
        coordinator: AgentCoordinator,
        orchestrator: TaskOrchestrator,
        context_manager: ContextManager,
    ):
        """Initialize plan generation agent.

        Args:
            coordinator: Agent coordination
            orchestrator: Task orchestration
            context_manager: Context management
        """
        capabilities = [
            AgentCapability(
                name="generate_response_plan",
                description="Generate disaster response plan",
                input_schema={
                    "type": "object",
                    "properties": {
                        "disaster_event": {"type": "object"},
                        "resource_requests": {"type": "array"},
                    },
                },
            ),
            AgentCapability(
                name="optimize_allocation",
                description="Optimize resource allocation",
                input_schema={
                    "type": "object",
                    "properties": {
                        "resources": {"type": "array"},
                        "constraints": {"type": "object"},
                    },
                },
            ),
        ]

        identity = AgentIdentity(
            name="resqconnect-plan-generation",
            version="1.0.0",
            agent_id=uuid4(),
            capabilities=capabilities,
        )

        super().__init__(identity=identity)
        self.coordinator = coordinator
        self.orchestrator = orchestrator
        self.context_manager = context_manager

    def _get_tenant_context(self) -> TenantContext:
        """Create dummy tenant context for execution."""
        tenant_id = "default-tenant"
        now = datetime.utcnow()

        return TenantContext(
            tenant_id=tenant_id,
            tenant_name="Default Tenant",
            quota=TenantQuota(tenant_id=tenant_id),
            billing=TenantBilling(
                tenant_id=tenant_id,
                billing_cycle_start=now,
                billing_cycle_end=now + timedelta(days=30)
            )
        )

    async def generate_plan(
        self,
        disaster_event: DisasterEvent,
        resource_requests: List[ResourceRequest],
        conversation_id: str,
    ) -> Dict[str, Any]:
        """Generate response plan for disaster.

        Args:
            disaster_event: Structured disaster event
            resource_requests: Requested resources
            conversation_id: Conversation ID

        Returns:
            Response plan with allocation
        """
        # Get tenant context
        tenant_context = self._get_tenant_context()

        context = await self.context_manager.get_or_create_context(
            conversation_id=uuid4(),
            agent_id=self.identity.agent_id,
            tenant_context=tenant_context,
        )

        task = Task(
            description=f"Generate response plan for {disaster_event.disaster_type.value}",
            created_by=self.identity.agent_id,
            arguments=[
                TaskArgument(name="disaster_event_id", value=disaster_event.event_id)
            ]
        )

        await self.orchestrator.submit_task(
            task=task,
            created_by=self.identity.agent_id,
        )

        # Simulate plan generation
        plan = self._create_disaster_plan(
            disaster_event,
            resource_requests,
        )

        quality_score = self._evaluate_plan_quality(plan)

        await self.orchestrator.execute_task(
            task=task,
            agent_id=self.identity.agent_id,
            tenant_context=tenant_context,
        )

        context.set_variable("generated_plan", plan)
        context.set_variable("plan_quality", quality_score)

        await self.context_manager.save_session_rehydration(
            message_id=uuid4(),
            context=context,
            status=ExecutionState.COMPLETED,
        )

        return plan

    def _create_disaster_plan(
        self,
        disaster_event: DisasterEvent,
        resource_requests: List[ResourceRequest],
    ) -> Dict[str, Any]:
        """Create structured disaster response plan.

        Args:
            disaster_event: Disaster event data
            resource_requests: Resource requests

        Returns:
            Response plan with phases and allocations
        """
        return {
            "plan_id": str(uuid4()),
            "disaster_type": disaster_event.disaster_type.value,
            "severity": disaster_event.severity.value,
            "phases": self._generate_response_phases(disaster_event),
            "resource_allocation": self._allocate_resources(resource_requests),
            "timeline": self._generate_timeline(disaster_event),
            "estimated_completion": time.time() + 3600,  # 1 hour
            "created_at": time.time(),
        }

    def _generate_response_phases(
        self,
        disaster_event: DisasterEvent,
    ) -> List[Dict[str, Any]]:
        """Generate response phases.

        Args:
            disaster_event: Disaster event

        Returns:
            List of response phases
        """
        phases = [
            {
                "phase_id": 1,
                "name": "Immediate Response",
                "duration_minutes": 15,
                "actions": [
                    "Deploy emergency personnel",
                    "Assess situation",
                    "Secure area",
                ],
            },
            {
                "phase_id": 2,
                "name": "Rescue Operations",
                "duration_minutes": 60,
                "actions": [
                    "Search and rescue",
                    "Medical triage",
                    "Evacuation coordination",
                ],
            },
            {
                "phase_id": 3,
                "name": "Stabilization",
                "duration_minutes": 120,
                "actions": [
                    "Provide shelter",
                    "Distribute supplies",
                    "Medical treatment",
                ],
            },
        ]

        return phases

    def _allocate_resources(
        self,
        resource_requests: List[ResourceRequest],
    ) -> Dict[str, Any]:
        """Allocate resources to needs.

        Args:
            resource_requests: List of resource requests

        Returns:
            Resource allocation map
        """
        allocation = {}

        for request in resource_requests:
            allocation[request.resource_type] = {
                "requested": request.quantity,
                "allocated": int(request.quantity * 0.8),  # Assume 80% fulfillment
                "fulfillment_status": request.fulfillment_status,
                "priority": request.priority,
            }

        return allocation

    def _generate_timeline(
        self,
        disaster_event: DisasterEvent,
    ) -> Dict[str, Any]:
        """Generate response timeline.

        Args:
            disaster_event: Disaster event

        Returns:
            Timeline with milestones
        """
        return {
            "start_time": time.time(),
            "milestones": [
                {
                    "milestone": "Initial Assessment",
                    "target_time_minutes": 15,
                },
                {
                    "milestone": "Rescue Complete",
                    "target_time_minutes": 75,
                },
                {
                    "milestone": "Area Stabilized",
                    "target_time_minutes": 195,
                },
            ],
        }

    def _evaluate_plan_quality(
        self,
        plan: Dict[str, Any],
    ) -> float:
        """Evaluate quality of generated plan.

        Args:
            plan: Generated response plan

        Returns:
            Quality score (0-1)
        """
        score = 0.0

        # Phase coverage (25%)
        if plan.get("phases") and len(plan["phases"]) >= 3:
            score += 0.25

        # Resource allocation (25%)
        if plan.get("resource_allocation"):
            allocation = plan["resource_allocation"]
            fulfillment_rate = sum(
                a["allocated"] / a["requested"]
                for a in allocation.values()
            ) / len(allocation)
            score += fulfillment_rate * 0.25

        # Timeline realism (25%)
        if plan.get("timeline") and plan.get("estimated_completion"):
            score += 0.25

        # Severity-appropriate (25%)
        severity = plan.get("severity", "moderate")
        if severity == "critical" or severity == "high":
            score += 0.25
        elif severity == "moderate":
            score += 0.15
        else:
            score += 0.10

        return min(score, 1.0)


class ResQConnectMCPServer(MCPServer):
    """MCP server for ResQConnect disaster response tools."""

    def __init__(self):
        """Initialize ResQConnect MCP server."""
        tools = [
            MCPTool(
                name="submit_disaster_report",
                description="Submit a disaster report for processing",
                input_schema={
                    "type": "object",
                    "properties": {
                        "report_text": {"type": "string"},
                        "reporter_id": {"type": "string"},
                        "location": {"type": "string"},
                    },
                },
            ),
            MCPTool(
                name="query_response_plan",
                description="Query current response plan status",
                input_schema={
                    "type": "object",
                    "properties": {
                        "conversation_id": {"type": "string"},
                    },
                },
            ),
            MCPTool(
                name="request_resources",
                description="Request additional resources",
                input_schema={
                    "type": "object",
                    "properties": {
                        "resource_type": {"type": "string"},
                        "quantity": {"type": "integer"},
                        "priority": {"type": "integer"},
                    },
                },
            ),
        ]

        super().__init__(
            server_name="resqconnect-mcp",
            version="1.0.0",
            tools=tools,
        )

    async def _execute_tool(
        self,
        tool: MCPTool,
        arguments: Dict[str, Any],
    ) -> Any:
        """Execute tool implementation."""
        if tool.name == "submit_disaster_report":
            return await self._submit_disaster_report_impl(arguments)
        elif tool.name == "query_response_plan":
            return await self._query_response_plan_impl(arguments)
        elif tool.name == "request_resources":
            return await self._request_resources_impl(arguments)

        raise ValueError(f"Unknown tool: {tool.name}")

    async def _submit_disaster_report_impl(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Submit disaster report implementation."""
        return {
            "status": "submitted",
            "report_id": str(uuid4()),
            "message": "Disaster report submitted for processing",
        }

    async def _query_response_plan_impl(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Query response plan implementation."""
        return {
            "conversation_id": args.get("conversation_id", ""),
            "plan_status": "in_progress",
            "current_phase": "rescue_operations",
        }

    async def _request_resources_impl(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Request resources implementation."""
        return {
            "request_id": str(uuid4()),
            "status": "pending",
            "message": "Resource request submitted",
        }


async def main():
    """Run ResQConnect disaster response system."""
    print("Starting ResQConnect Disaster Response System...")

    # In production:
    # 1. Initialize agents with repositories
    # 2. Start MCP server
    # 3. Process disaster reports
    # 4. Coordinate agent collaboration

    print("ResQConnect initialized")


if __name__ == "__main__":
    asyncio.run(main())
