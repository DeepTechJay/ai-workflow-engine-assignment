from __future__ import annotations

import inspect
import uuid
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from app.schemas import Edge, GraphDefinition, StepLogEntry


ToolCallable = Callable[[Dict[str, Any]], Any]


class ToolRegistry:
    """
    Registry mapping tool names to callables.
    """

    def __init__(self) -> None:
        self._tools: Dict[str, ToolCallable] = {}

    def register(self, name: str, func: ToolCallable) -> None:
        if not callable(func):
            raise TypeError(f"Tool {name!r} is not callable")
        self._tools[name] = func

    def get(self, name: str) -> ToolCallable:
        if name not in self._tools:
            raise KeyError(f"Tool {name!r} not found")
        return self._tools[name]

    def list_tools(self) -> List[str]:
        return sorted(self._tools.keys())


@dataclass
class RunRecord:
    run_id: str
    graph_id: str
    status: str
    current_node: Optional[str]
    state: Dict[str, Any]
    log: List[StepLogEntry] = field(default_factory=list)
    started_at: datetime = field(default_factory=datetime.utcnow)
    finished_at: Optional[datetime] = None
    error: Optional[str] = None


class GraphEngine:
    """
    Minimal workflow engine.

    - Graphs are `GraphDefinition` objects.
    - Tools are registered in a `ToolRegistry`.
    - Each run has an in-memory `RunRecord`.
    """

    def __init__(self, tool_registry: ToolRegistry, max_steps: int = 1000) -> None:
        self._tool_registry = tool_registry
        self._graphs: Dict[str, GraphDefinition] = {}
        self._runs: Dict[str, RunRecord] = {}
        self._max_steps = max_steps

    # -------- Graph management --------

    def create_graph(self, graph_def: GraphDefinition, graph_id: Optional[str] = None) -> str:
        if graph_id is None:
            graph_id = str(uuid.uuid4())

        if graph_id in self._graphs:
            raise ValueError(f"Graph {graph_id!r} already exists")

        # Basic validation: start node must exist
        if graph_def.start_node not in graph_def.node_map:
            raise ValueError(f"Start node {graph_def.start_node!r} is not defined")

        # Validate edges
        for edge in graph_def.edges:
            if edge.from_node not in graph_def.node_map:
                raise ValueError(f"Edge 'from' node {edge.from_node!r} is not defined")
            if edge.to_node not in graph_def.node_map:
                raise ValueError(f"Edge 'to' node {edge.to_node!r} is not defined")

        self._graphs[graph_id] = graph_def
        return graph_id

    def get_graph(self, graph_id: str) -> GraphDefinition:
        try:
            return self._graphs[graph_id]
        except KeyError as exc:
            raise KeyError(f"Graph {graph_id!r} not found") from exc

    def list_graphs(self) -> Dict[str, str]:
        return {gid: g.name for gid, g in self._graphs.items()}

    # -------- Run management --------

    def get_run(self, run_id: str) -> RunRecord:
        try:
            return self._runs[run_id]
        except KeyError as exc:
            raise KeyError(f"Run {run_id!r} not found") from exc

    # -------- Execution --------

    async def run_graph(self, graph_id: str, initial_state: Dict[str, Any]) -> RunRecord:
        graph = self.get_graph(graph_id)
        run_id = str(uuid.uuid4())
        state = deepcopy(initial_state)

        record = RunRecord(
            run_id=run_id,
            graph_id=graph_id,
            status="running",
            current_node=graph.start_node,
            state=state,
        )
        self._runs[run_id] = record

        current_node = graph.start_node
        steps = 0

        try:
            while current_node is not None:
                steps += 1
                if steps > self._max_steps:
                    raise RuntimeError(
                        f"Max steps {self._max_steps} exceeded (possible infinite loop)"
                    )

                node_cfg = graph.node_map[current_node]
                tool = self._tool_registry.get(node_cfg.tool)

                # Call the tool (sync or async)
                result = tool(state)
                if inspect.isawaitable(result):
                    result = await result  # type: ignore[assignment]

                if result is None:
                    result = {}
                if not isinstance(result, dict):
                    raise TypeError(
                        f"Tool {node_cfg.tool!r} must return dict or None, "
                        f"got {type(result)}"
                    )

                # Merge result into shared state
                state.update(result)

                # Log this step
                log_entry = StepLogEntry(
                    node=current_node,
                    entered_at=datetime.utcnow(),
                    state_snapshot=deepcopy(state),
                )
                record.log.append(log_entry)
                record.current_node = current_node
                record.state = state

                # Choose next node
                next_node = self._select_next_node(graph, current_node, state)
                current_node = next_node

            record.status = "completed"
            record.current_node = None
            record.finished_at = datetime.utcnow()
            return record

        except Exception as exc:
            record.status = "failed"
            record.error = str(exc)
            record.finished_at = datetime.utcnow()
            record.log.append(
                StepLogEntry(
                    node=current_node or "<unknown>",
                    entered_at=datetime.utcnow(),
                    state_snapshot=deepcopy(state),
                    info=f"Exception: {exc}",
                )
            )
            return record

    @staticmethod
    def _edges_from(graph: GraphDefinition, node_name: str) -> List[Edge]:
        return [e for e in graph.edges if e.from_node == node_name]

    def _select_next_node(
        self,
        graph: GraphDefinition,
        current_node: str,
        state: Dict[str, Any],
    ) -> Optional[str]:
        edges = self._edges_from(graph, current_node)
        if not edges:
            # No outgoing edges => end of workflow
            return None

        conditional = [e for e in edges if e.condition is not None]
        unconditional = [e for e in edges if e.condition is None]

        # Evaluate conditional edges first
        for edge in conditional:
            if edge.condition and edge.condition.evaluate(state):
                return edge.to_node

        # Fallback: first unconditional edge
        if unconditional:
            return unconditional[0].to_node

        # No edge taken
        return None
