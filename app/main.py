from __future__ import annotations

from typing import Any, Dict

from fastapi import FastAPI, HTTPException

from app.engine.core import GraphEngine, ToolRegistry
from app.engine import tools as code_tools
from app.schemas import (
    Condition,
    Edge,
    GraphCreateRequest,
    GraphCreateResponse,
    GraphDefinition,
    GraphRunRequest,
    GraphRunResponse,
    NodeConfig,
    RunStateResponse,
)

app = FastAPI(title="Minimal Agent Workflow Engine")

# Global registry and engine
tool_registry = ToolRegistry()
engine = GraphEngine(tool_registry=tool_registry, max_steps=50)

CODE_REVIEW_GRAPH_ID = "code_review"


# -------- Tool + graph registration --------


def register_default_tools() -> None:
    tool_registry.register("extract_functions", code_tools.tool_extract_functions)
    tool_registry.register("check_complexity", code_tools.tool_check_complexity)
    tool_registry.register("detect_issues", code_tools.tool_detect_issues)
    tool_registry.register("suggest_improvements", code_tools.tool_suggest_improvements)


def build_code_review_graph() -> GraphDefinition:
    """
    Option A: Code Review Mini-Agent.

    Nodes:
    - extract
    - complexity
    - issues
    - suggest

    Edges:
    extract    -> complexity
    complexity -> issues
    issues     -> suggest
    suggest    -> extract   (while done == False)
    """
    nodes = [
        NodeConfig(name="extract", tool="extract_functions"),
        NodeConfig(name="complexity", tool="check_complexity"),
        NodeConfig(name="issues", tool="detect_issues"),
        NodeConfig(name="suggest", tool="suggest_improvements"),
    ]

    edges = [
        Edge(from_node="extract", to_node="complexity"),
        Edge(from_node="complexity", to_node="issues"),
        Edge(from_node="issues", to_node="suggest"),
        Edge(
            from_node="suggest",
            to_node="extract",
            condition=Condition(key="done", op="==", value=False),
        ),
    ]

    return GraphDefinition(
        name="Code Review Mini-Agent",
        nodes=nodes,
        edges=edges,
        start_node="extract",
    )


@app.on_event("startup")
async def on_startup() -> None:
    # Register tools and example graph
    register_default_tools()
    graph_def = build_code_review_graph()
    engine.create_graph(graph_def, graph_id=CODE_REVIEW_GRAPH_ID)


# -------- API endpoints --------


@app.get("/")
async def root() -> Dict[str, Any]:
    return {
        "message": "Minimal Agent Workflow Engine",
        "graphs": engine.list_graphs(),
        "tools": tool_registry.list_tools(),
        "example": {
            "graph_id": CODE_REVIEW_GRAPH_ID,
            "run_example": {
                "method": "POST",
                "url": "/graph/run",
                "body": {
                    "graph_id": CODE_REVIEW_GRAPH_ID,
                    "initial_state": {
                        "code": "def foo(x):\n    if x > 0:\n        print(x)\n",
                        "threshold": 0.8,
                    },
                },
            },
        },
    }


@app.post("/graph/create", response_model=GraphCreateResponse)
async def create_graph(payload: GraphCreateRequest) -> GraphCreateResponse:
    graph_def = GraphDefinition(
        name=payload.name,
        nodes=payload.nodes,
        edges=payload.edges,
        start_node=payload.start_node,
    )

    try:
        graph_id = engine.create_graph(graph_def, graph_id=payload.graph_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return GraphCreateResponse(graph_id=graph_id)


@app.post("/graph/run", response_model=GraphRunResponse)
async def run_graph(payload: GraphRunRequest) -> GraphRunResponse:
    try:
        record = await engine.run_graph(
            graph_id=payload.graph_id,
            initial_state=payload.initial_state,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return GraphRunResponse(
        run_id=record.run_id,
        final_state=record.state,
        log=record.log,
    )


@app.get("/graph/state/{run_id}", response_model=RunStateResponse)
async def get_run_state(run_id: str) -> RunStateResponse:
    try:
        record = engine.get_run(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return RunStateResponse(
        run_id=record.run_id,
        graph_id=record.graph_id,
        status=record.status,  # type: ignore[arg-type]
        current_node=record.current_node,
        state=record.state,
        log=record.log,
        started_at=record.started_at,
        finished_at=record.finished_at,
        error=record.error,
    )
