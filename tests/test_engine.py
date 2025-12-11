import asyncio

from app.engine.core import GraphEngine, ToolRegistry
from app.engine import tools as code_tools
from app.schemas import Condition, Edge, GraphDefinition, NodeConfig


async def _run_sample() -> None:
    registry = ToolRegistry()
    registry.register("extract_functions", code_tools.tool_extract_functions)
    registry.register("check_complexity", code_tools.tool_check_complexity)
    registry.register("detect_issues", code_tools.tool_detect_issues)
    registry.register("suggest_improvements", code_tools.tool_suggest_improvements)

    engine = GraphEngine(tool_registry=registry, max_steps=20)

    graph_def = GraphDefinition(
        name="Code Review Mini-Agent",
        nodes=[
            NodeConfig(name="extract", tool="extract_functions"),
            NodeConfig(name="complexity", tool="check_complexity"),
            NodeConfig(name="issues", tool="detect_issues"),
            NodeConfig(name="suggest", tool="suggest_improvements"),
        ],
        edges=[
            Edge(from_node="extract", to_node="complexity"),
            Edge(from_node="complexity", to_node="issues"),
            Edge(from_node="issues", to_node="suggest"),
            Edge(
                from_node="suggest",
                to_node="extract",
                condition=Condition(key="done", op="==", value=False),
            ),
        ],
        start_node="extract",
    )

    engine.create_graph(graph_def, graph_id="test_graph")

    code = """
def foo(x):
    if x > 0:
        print(x)
"""

    record = await engine.run_graph(
        graph_id="test_graph",
        initial_state={"code": code, "threshold": 0.5},
    )

    assert record.status == "completed"
    assert "quality_score" in record.state
    assert isinstance(record.state["quality_score"], float)
    assert len(record.log) > 0


if __name__ == "__main__":
    asyncio.run(_run_sample())
