import pytest

from watchme.core.workflow_engine import WorkflowEngineLite


@pytest.mark.asyncio
async def test_workflow_engine_lite_execute_with_handler():
    engine = WorkflowEngineLite(retry_count=0)

    async def handler(task_description, context):
        return {
            "status": "completed",
            "summary": f"handled: {task_description}",
            "steps": [{"name": "handle", "status": "done"}],
            "metadata": {"source": context.get("source", "unknown")},
        }

    engine.register_handler("default", handler)
    result = await engine.execute("demo task", context={"source": "test"})

    assert result.status == "completed"
    assert result.summary == "handled: demo task"
    assert result.metadata["engine"] == "lite"
    assert result.metadata["attempt"] == 1
    assert result.steps[0]["name"] == "handle"


@pytest.mark.asyncio
async def test_workflow_engine_lite_execute_without_handler():
    engine = WorkflowEngineLite(retry_count=1)
    result = await engine.execute("no handler task")

    assert result.status == "created"
    assert "No handler registered" in result.steps[0]["detail"]
