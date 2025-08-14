"""
Tests for the WorkflowEngine module.
"""

import pytest

from clewcrew_framework.workflow_engine import (
    WorkflowEngine,
    WorkflowStep,
    WorkflowContext,
    WorkflowStatus,
)


@pytest.fixture
def workflow_engine():
    """Create a workflow engine for testing."""
    return WorkflowEngine()


@pytest.fixture
def sample_context():
    """Create a sample workflow context."""
    return WorkflowContext("test_workflow", {"test_data": "value"})


@pytest.fixture
def sample_steps():
    """Create sample workflow steps."""

    def step1(context, results):
        return {"step1_result": "data1"}

    def step2(context, results):
        return {"step2_result": f"processed_{results['step1']['step1_result']}"}

    return [
        WorkflowStep("step1", step1),
        WorkflowStep("step2", step2, dependencies=["step1"]),
    ]


class TestWorkflowEngine:
    """Test cases for WorkflowEngine."""

    def test_init(self, workflow_engine):
        """Test workflow engine initialization."""
        assert workflow_engine.workflows == {}
        assert workflow_engine.executor is not None
        assert workflow_engine.logger is not None

    def test_register_workflow(self, workflow_engine, sample_steps):
        """Test workflow registration."""
        workflow_engine.register_workflow("test_workflow", sample_steps)

        assert "test_workflow" in workflow_engine.workflows
        assert len(workflow_engine.workflows["test_workflow"]) == 2
        assert workflow_engine.workflows["test_workflow"] == sample_steps

    def test_register_workflow_overwrite(self, workflow_engine, sample_steps):
        """Test that registering a workflow overwrites existing one."""
        workflow_engine.register_workflow("test_workflow", sample_steps)

        new_steps = [WorkflowStep("new_step", lambda c, r: "new_result")]
        workflow_engine.register_workflow("test_workflow", new_steps)

        assert len(workflow_engine.workflows["test_workflow"]) == 1
        assert workflow_engine.workflows["test_workflow"] == new_steps

    @pytest.mark.asyncio
    async def test_execute_workflow_success(
        self, workflow_engine, sample_steps, sample_context
    ):
        """Test successful workflow execution."""
        workflow_engine.register_workflow("test_workflow", sample_steps)

        results = await workflow_engine.execute_workflow(
            "test_workflow", sample_context
        )

        assert "step1" in results
        assert "step2" in results
        assert results["step1"]["step1_result"] == "data1"
        assert results["step2"]["step2_result"] == "processed_data1"

    @pytest.mark.asyncio
    async def test_execute_workflow_not_found(self, workflow_engine, sample_context):
        """Test executing non-existent workflow."""
        with pytest.raises(ValueError, match="Workflow 'missing_workflow' not found"):
            await workflow_engine.execute_workflow("missing_workflow", sample_context)

    @pytest.mark.asyncio
    async def test_execute_workflow_with_dependencies(
        self, workflow_engine, sample_context
    ):
        """Test workflow execution with dependencies."""

        def step1(context, results):
            return {"step1_result": "data1"}

        def step2(context, results):
            return {"step2_result": f"processed_{results['step1']['step1_result']}"}

        def step3(context, results):
            return {"step3_result": f"final_{results['step2']['step2_result']}"}

        steps = [
            WorkflowStep("step1", step1),
            WorkflowStep("step2", step2, dependencies=["step1"]),
            WorkflowStep("step3", step3, dependencies=["step2"]),
        ]

        workflow_engine.register_workflow("dependency_workflow", steps)
        results = await workflow_engine.execute_workflow(
            "dependency_workflow", sample_context
        )

        assert len(results) == 3
        assert results["step3"]["step3_result"] == "final_processed_data1"

    @pytest.mark.asyncio
    async def test_execute_workflow_dependency_missing(
        self, workflow_engine, sample_context
    ):
        """Test workflow execution with missing dependency."""

        def step1(context, results):
            return {"step1_result": "data1"}

        def step2(context, results):
            return {"step2_result": "should_not_run"}

        steps = [
            WorkflowStep("step1", step1),
            WorkflowStep("step2", step2, dependencies=["missing_step"]),
        ]

        workflow_engine.register_workflow("missing_dep_workflow", steps)

        with pytest.raises(
            ValueError,
            match="Step 'step2' depends on 'missing_step' which hasn't completed",
        ):
            await workflow_engine.execute_workflow(
                "missing_dep_workflow", sample_context
            )

    @pytest.mark.asyncio
    async def test_execute_workflow_step_failure(self, workflow_engine, sample_context):
        """Test workflow execution with step failure."""

        def failing_step(context, results):
            raise RuntimeError("Step failed")

        steps = [WorkflowStep("failing_step", failing_step)]
        workflow_engine.register_workflow("failing_workflow", steps)

        with pytest.raises(RuntimeError, match="Step failed"):
            await workflow_engine.execute_workflow("failing_workflow", sample_context)

    def test_get_workflow_status(self, workflow_engine, sample_steps):
        """Test getting workflow status."""
        workflow_engine.register_workflow("test_workflow", sample_steps)

        status = workflow_engine.get_workflow_status("test_workflow")
        assert status is not None
        assert len(status) == 2
        assert all(s == WorkflowStatus.PENDING for s in status)

    def test_get_workflow_status_not_found(self, workflow_engine):
        """Test getting status of non-existent workflow."""
        status = workflow_engine.get_workflow_status("missing_workflow")
        assert status is None


class TestWorkflowStep:
    """Test cases for WorkflowStep."""

    def test_workflow_step_init(self):
        """Test WorkflowStep initialization."""

        def test_func(context, results):
            return "test"

        step = WorkflowStep("test_step", test_func, ["dep1"], 30.0, 3)

        assert step.name == "test_step"
        assert step.function == test_func
        assert step.dependencies == ["dep1"]
        assert step.timeout == 30.0
        assert step.retries == 3
        assert step.status == WorkflowStatus.PENDING

    def test_workflow_step_defaults(self):
        """Test WorkflowStep default values."""

        def test_func(context, results):
            return "test"

        step = WorkflowStep("test_step", test_func)

        assert step.dependencies == []
        assert step.timeout is None
        assert step.retries == 0
        assert step.status == WorkflowStatus.PENDING


class TestWorkflowContext:
    """Test cases for WorkflowContext."""

    def test_workflow_context_init(self):
        """Test WorkflowContext initialization."""
        context = WorkflowContext("test_id", {"key": "value"}, {"meta": "data"})

        assert context.workflow_id == "test_id"
        assert context.data == {"key": "value"}
        assert context.metadata == {"meta": "data"}

    def test_workflow_context_defaults(self):
        """Test WorkflowContext default values."""
        context = WorkflowContext("test_id")

        assert context.data == {}
        assert context.metadata == {}


if __name__ == "__main__":
    pytest.main([__file__])
