from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, ConfigDict


class Condition(BaseModel):
    """
    Simple condition over the shared state:
    check: state[key] op value
    """

    key: str
    op: Literal["==", "!=", ">", ">=", "<", "<="]
    value: Any

    def evaluate(self, state: Dict[str, Any]) -> bool:
        left = state.get(self.key, None)
        right = self.value
        if left is None:
            return False

        try:
            if self.op == "==":
                return left == right
            if self.op == "!=":
                return left != right
            if self.op == ">":
                return left > right
            if self.op == ">=":
                return left >= right
            if self.op == "<":
                return left < right
            if self.op == "<=":
                return left <= right
        except TypeError:
            # If types cannot be compared, treat condition as false
            return False

        return False


class Edge(BaseModel):
    """
    Directed edge from one node to another.

    JSON uses `from` / `to`, but internally we keep `from_node` / `to_node`.
    """

    model_config = ConfigDict(populate_by_name=True)

    from_node: str = Field(..., alias="from")
    to_node: str = Field(..., alias="to")
    condition: Optional[Condition] = None


class NodeConfig(BaseModel):
    """
    Node configuration: name + tool it invokes.
    """

    name: str
    tool: str


class GraphDefinition(BaseModel):
    """
    In-memory graph definition.
    """

    name: str
    nodes: List[NodeConfig]
    edges: List[Edge]
    start_node: str

    @property
    def node_map(self) -> Dict[str, NodeConfig]:
        return {n.name: n for n in self.nodes}


class GraphCreateRequest(BaseModel):
    name: str
    nodes: List[NodeConfig]
    edges: List[Edge]
    start_node: str
    graph_id: Optional[str] = None


class GraphCreateResponse(BaseModel):
    graph_id: str


class GraphRunRequest(BaseModel):
    graph_id: str
    initial_state: Dict[str, Any] = Field(default_factory=dict)


class StepLogEntry(BaseModel):
    """
    Trace of a single node execution.
    """

    node: str
    entered_at: datetime
    state_snapshot: Dict[str, Any]
    info: Optional[str] = None


class GraphRunResponse(BaseModel):
    run_id: str
    final_state: Dict[str, Any]
    log: List[StepLogEntry]


class RunStateResponse(BaseModel):
    run_id: str
    graph_id: str
    status: Literal["pending", "running", "completed", "failed"]
    current_node: Optional[str]
    state: Dict[str, Any]
    log: List[StepLogEntry]
    started_at: datetime
    finished_at: Optional[datetime] = None
    error: Optional[str] = None
