from __future__ import annotations

import ast
from statistics import mean
from typing import Any, Dict, List


def _parse_functions(source: str) -> List[Dict[str, Any]]:
    """
    Parse Python source and return a list of functions with basic metadata.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    functions: List[Dict[str, Any]] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            lines = [n.lineno for n in ast.walk(node) if hasattr(n, "lineno")] or [node.lineno]
            start_line = min(lines)
            end_line = max(lines)
            length = end_line - start_line + 1

            functions.append(
                {
                    "name": node.name,
                    "start_line": start_line,
                    "end_line": end_line,
                    "length": length,
                }
            )
    return functions


def tool_extract_functions(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Step 1: extract functions from `state["code"]`.
    """
    code = state.get("code", "") or ""
    functions = _parse_functions(code)
    return {
        "functions": functions,
        "function_count": len(functions),
    }


def tool_check_complexity(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Step 2: compute a very rough complexity score per function.
    """
    code = state.get("code", "") or ""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return {
            "complexity_summary": {},
            "avg_complexity": 0.0,
        }

    complexity_summary: Dict[str, float] = {}

    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            branch_count = sum(
                isinstance(n, (ast.If, ast.For, ast.While, ast.Try, ast.With))
                for n in ast.walk(node)
            )
            lines = [n.lineno for n in ast.walk(node) if hasattr(n, "lineno")] or [node.lineno]
            length = max(lines) - min(lines) + 1

            complexity = branch_count + length / 10.0
            complexity_summary[node.name] = round(complexity, 2)

    avg_complexity = round(mean(complexity_summary.values()), 2) if complexity_summary else 0.0

    return {
        "complexity_summary": complexity_summary,
        "avg_complexity": avg_complexity,
    }


def tool_detect_issues(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Step 3: detect very simple code smells.

    - Long functions (length > 50 lines)
    - High complexity (> 10)
    - print() calls (debug-style logging)
    """
    code = state.get("code", "") or ""
    functions = state.get("functions", []) or []
    complexity_summary = state.get("complexity_summary", {}) or {}

    issues: List[str] = []

    for fn in functions:
        name = fn.get("name", "<unknown>")
        length = int(fn.get("length", 0))
        complexity = float(complexity_summary.get(name, 0.0))

        if length > 50:
            issues.append(
                f"Function '{name}' is long ({length} lines). Consider splitting it into smaller functions."
            )
        if complexity > 10:
            issues.append(
                f"Function '{name}' has high complexity ({complexity}). Try simplifying conditionals and loops."
            )

    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "print":
                issues.append(
                    "Found print() calls. For production code, consider using a logger instead."
                )
                break
    except SyntaxError:
        pass

    issue_count = len(issues)

    return {
        "issues": issues,
        "issue_count": issue_count,
    }


def tool_suggest_improvements(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Step 4: suggest improvements and compute a quality score.

    The quality score is a simple heuristic that improves on each
    review iteration, simulating a loop where the user applies fixes.
    """
    function_count = int(state.get("function_count", 0) or 0)
    if function_count <= 0:
        function_count = 1

    issue_count = int(state.get("issue_count", 0) or 0)
    avg_complexity = float(state.get("avg_complexity", 0.0) or 0.0)
    previous_attempts = int(state.get("review_attempt", 0) or 0)
    threshold = float(state.get("threshold", 0.8) or 0.8)

    suggestions: List[str] = []

    if issue_count == 0:
        suggestions.append(
            "No major structural issues detected. Code looks reasonably clean."
        )
    else:
        suggestions.append(
            f"{issue_count} potential issues detected. Focus on refactoring the most complex or longest functions first."
        )

    if avg_complexity > 10:
        suggestions.append(
            "Average complexity is high. Consider breaking complex functions into smaller, testable units."
        )
    elif avg_complexity > 5:
        suggestions.append(
            "Average complexity is moderate. Some targeted refactoring could improve readability."
        )

    suggestions.append(
        "Add or improve docstrings and type hints to make the code easier to maintain."
    )

    # Base quality score: penalise issues, complexity, and many functions.
    base_score = max(
        0.0,
        1.0
        - 0.05 * issue_count
        - 0.02 * avg_complexity
        - 0.01 * (function_count - 1),
    )

    # Simulate improvement across review iterations.
    improved_score = min(1.0, base_score + 0.08 * previous_attempts)

    done = improved_score >= threshold

    suggestions.append(
        f"Computed quality_score={improved_score:.2f} (threshold={threshold:.2f})."
    )
    if not done:
        suggestions.append(
            "Quality below threshold. Apply the suggestions and run the review again."
        )
    else:
        suggestions.append(
            "Quality threshold reached. Code is in a good state for now."
        )

    return {
        "review_attempt": previous_attempts + 1,
        "quality_score": round(improved_score, 2),
        "quality_threshold": threshold,
        "suggestions": suggestions,
        "done": done,
    }
