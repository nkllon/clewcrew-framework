"""
Workflow Engine: Core orchestration for clewcrew workflows.

Provides workflow definition, execution, and management capabilities.
"""

from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import logging

from clewcrew_common.async_utils import AsyncExecutor


class WorkflowStatus(Enum):
    """Workflow execution status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class WorkflowStep:
    """Individual step within a workflow."""

    name: str
    function: Callable
    dependencies: List[str] = field(default_factory=list)
    timeout: Optional[float] = None
    retries: int = 0
    status: WorkflowStatus = WorkflowStatus.PENDING


@dataclass
class WorkflowContext:
    """Context data for workflow execution."""

    workflow_id: str
    data: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


class WorkflowEngine:
    """Core workflow orchestration engine."""

    def __init__(self):
        self.workflows: Dict[str, List[WorkflowStep]] = {}
        self.executor = AsyncExecutor()
        self.logger = logging.getLogger(__name__)

    def register_workflow(self, name: str, steps: List[WorkflowStep]) -> None:
        """Register a new workflow."""
        self.workflows[name] = steps
        self.logger.info(f"Registered workflow: {name} with {len(steps)} steps")

    async def execute_workflow(
        self, name: str, context: WorkflowContext
    ) -> Dict[str, Any]:
        """Execute a registered workflow."""
        if name not in self.workflows:
            raise ValueError(f"Workflow '{name}' not found")

        steps = self.workflows[name]
        results = {}

        self.logger.info(f"Starting workflow: {name}")

        for step in steps:
            try:
                step.status = WorkflowStatus.RUNNING
                result = await self._execute_step(step, context, results)
                results[step.name] = result
                step.status = WorkflowStatus.COMPLETED

            except Exception as e:
                step.status = WorkflowStatus.FAILED
                self.logger.error(f"Step '{step.name}' failed: {e}")
                raise

        self.logger.info(f"Workflow '{name}' completed successfully")
        return results

    async def _execute_step(
        self, step: WorkflowStep, context: WorkflowContext, results: Dict[str, Any]
    ) -> Any:
        """Execute a single workflow step."""
        # Check dependencies
        for dep in step.dependencies:
            if dep not in results:
                raise ValueError(
                    f"Step '{step.name}' depends on '{dep}' which hasn't completed"
                )

        # Execute with timeout if specified
        if step.timeout:
            return await asyncio.wait_for(
                step.function(context, results), timeout=step.timeout
            )
        else:
            return await step.function(context, results)

    def get_workflow_status(self, name: str) -> Optional[List[WorkflowStatus]]:
        """Get status of all steps in a workflow."""
        if name not in self.workflows:
            return None
        return [step.status for step in self.workflows[name]]
