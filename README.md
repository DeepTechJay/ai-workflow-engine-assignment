# Minimal Agent Workflow Engine — AI Engineering Internship Assignment

This repository implements a small workflow / graph engine for the AI Engineering
internship assignment. It is intentionally minimal but structured in a way that
mirrors real-world agent / workflow systems.

## What this does

- Defines a **graph engine** where:
  - Nodes are Python functions ("tools")
  - A shared `state` dictionary flows between nodes
  - Edges connect nodes and can have conditions (for branching / loops)
- Exposes the engine via **FastAPI**:
  - `POST /graph/create` — register a new graph
  - `POST /graph/run` — run a graph with an initial state
  - `GET /graph/state/{run_id}` — inspect state + log for a run
- Implements **Option A: Code Review Mini-Agent** as an example workflow:
  1. Extract functions from Python source
  2. Compute basic complexity metrics
  3. Detect simple issues / code smells
  4. Suggest improvements and compute a `quality_score`
  5. Loop until `quality_score >= threshold`

Everything is kept in memory for simplicity — no database is required to run.

---

## Project structure

```text
app/
  __init__.py
  main.py          # FastAPI app + API endpoints
  schemas.py       # Pydantic models (API + engine)
  engine/
    __init__.py
    core.py        # Graph engine + tool registry
    tools.py       # Code Review Mini-Agent tools
tests/
  test_engine.py   # Small sanity script (optional)
requirements.txt
README.md
```

On startup, the app registers:

- A set of tools that implement the code-review workflow
- A built-in graph with id: `code_review`

---

## How to run locally

```bash
python -m venv venv
source venv/bin/activate   # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Start the API:

```bash
uvicorn app.main:app --reload
```

The server will listen on `http://127.0.0.1:8000` by default.

---

## Quick manual test

After starting the server, you can check the root endpoint:

```bash
curl http://127.0.0.1:8000/
```

You should see the registered graphs and tools, including the built-in
`code_review` graph.

To run the Code Review Mini-Agent:

```bash
curl -X POST "http://127.0.0.1:8000/graph/run" \\
  -H "Content-Type: application/json" \\
  -d '{
    "graph_id": "code_review",
    "initial_state": {
      "code": "def foo(x):\\n    if x > 0:\\n        print(x)\\n",
      "threshold": 0.8
    }
  }'
```

The response includes:

- `run_id` — identifier for this run
- `final_state` — the final shared state, including:
  - `functions`, `function_count`
  - `complexity_summary`, `avg_complexity`
  - `issues`, `issue_count`
  - `review_attempt`, `quality_score`, `quality_threshold`, `done`
  - `suggestions` (list of human-readable comments)
- `log` — per-node execution trace with timestamps and state snapshots

You can fetch the run state (including log) with:

```bash
curl "http://127.0.0.1:8000/graph/state/<RUN_ID>"
```

---

## Extending the engine

The core ideas are:

- **State-first design** — every tool is a function: `Dict[str, Any] -> Dict[str, Any]`
- **Explicit graph** — nodes + edges + conditions describe the workflow
- **Branching / loops** — conditions on edges decide which node is visited next

Adding a new workflow is just:

1. Implement new tools (functions) in `app/engine/tools.py`
2. Register them in `register_default_tools()` or a similar function
3. Build a new `GraphDefinition` with nodes + edges
4. Call `engine.create_graph()` with a new `graph_id`

This mirrors many modern "agentic" systems, while staying small enough
to read in one sitting.
