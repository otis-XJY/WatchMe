"""任务工作流引擎（自研内核 + 可选LangGraph桥接）"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, List, Optional

from loguru import logger


WorkflowHandler = Callable[[str, Dict[str, Any]], Awaitable[Dict[str, Any]]]


@dataclass
class WorkflowResult:
    """统一工作流输出"""

    status: str
    summary: str
    steps: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    started_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    finished_at: str = ""

    def finish(self):
        self.finished_at = datetime.utcnow().isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "summary": self.summary,
            "steps": self.steps,
            "metadata": self.metadata,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
        }


class WorkflowEngineLite:
    """
    轻量任务编排器：
    - 自研可控，不依赖外部框架
    - 支持按任务类型路由
    - 支持重试
    """

    def __init__(self, retry_count: int = 1):
        self.retry_count = max(0, retry_count)
        self._handlers: Dict[str, WorkflowHandler] = {}

    def register_handler(self, task_type: str, handler: WorkflowHandler):
        self._handlers[task_type] = handler

    async def execute(
        self,
        task_description: str,
        context: Optional[Dict[str, Any]] = None,
        task_type: str = "default",
    ) -> WorkflowResult:
        context = context or {}
        result = WorkflowResult(
            status="pending",
            summary=f"Task accepted: {task_description}",
            metadata={"engine": "lite", "task_type": task_type},
        )

        handler = self._handlers.get(task_type) or self._handlers.get("default")

        if not handler:
            result.status = "created"
            result.steps.append(
                {
                    "name": "enqueue",
                    "status": "done",
                    "detail": "No handler registered. Task kept as pending for later execution.",
                }
            )
            result.finish()
            return result

        last_error = None
        for attempt in range(self.retry_count + 1):
            try:
                payload = await handler(task_description, context)
                result.status = payload.get("status", "completed")
                result.summary = payload.get("summary", result.summary)
                result.steps.extend(payload.get("steps", []))
                result.metadata.update(payload.get("metadata", {}))
                result.metadata["attempt"] = attempt + 1
                result.finish()
                return result
            except Exception as exc:
                last_error = str(exc)
                logger.exception("WorkflowEngineLite handler failed")
                await asyncio.sleep(min(2, attempt + 1))

        result.status = "failed"
        result.summary = "Task failed after retries"
        result.steps.append(
            {"name": "execute", "status": "failed", "detail": last_error or "unknown error"}
        )
        result.finish()
        return result


class LangGraphWorkflowBridge:
    """
    LangGraph 桥接层（可选）：
    - 环境未安装langgraph时自动降级
    - 仅用于复杂任务链路，不影响常驻监控主循环
    """

    def __init__(self, enabled: bool = False):
        self.enabled = enabled
        self.available = False
        self._graph = None
        self._init_graph()

    def _init_graph(self):
        if not self.enabled:
            return

        try:
            from langgraph.graph import END, StateGraph
        except Exception:
            logger.warning("LangGraph is not available, fallback to WorkflowEngineLite")
            return

        class TaskState(dict):
            pass

        def plan_node(state: TaskState) -> TaskState:
            text = state.get("task_description", "")
            state["plan"] = [f"analyze: {text}", "route_to_skill", "collect_result"]
            return state

        def finalize_node(state: TaskState) -> TaskState:
            state["result"] = {
                "status": "created",
                "summary": f"LangGraph planned task: {state.get('task_description')}",
                "steps": [{"name": step, "status": "planned"} for step in state.get("plan", [])],
                "metadata": {"engine": "langgraph"},
            }
            return state

        graph = StateGraph(TaskState)
        graph.add_node("plan", plan_node)
        graph.add_node("finalize", finalize_node)
        graph.set_entry_point("plan")
        graph.add_edge("plan", "finalize")
        graph.add_edge("finalize", END)

        self._graph = graph.compile()
        self.available = True

    async def execute(
        self, task_description: str, context: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        if not (self.enabled and self.available and self._graph):
            return None

        state = {
            "task_description": task_description,
            "context": context or {},
            "created_at": datetime.utcnow().isoformat(),
        }

        result = await self._graph.ainvoke(state)
        return result.get("result")
