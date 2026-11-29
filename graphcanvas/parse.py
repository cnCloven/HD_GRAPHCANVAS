"""用语法树抽出静态图。不导入、不执行图源码。"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field


@dataclass(frozen=True)
class NodeInfo:
    name: str
    conditional: bool = False


@dataclass(frozen=True)
class EdgeInfo:
    source: str
    target: str
    conditional: bool = False
    label: str = ""


@dataclass(frozen=True)
class JumpInfo:
    kind: str
    start_line: int | None = None
    end_line: int | None = None


@dataclass
class ParseSuccess:
    nodes: list[NodeInfo] = field(default_factory=list)
    edges: list[EdgeInfo] = field(default_factory=list)
    jumps: dict[str, JumpInfo] = field(default_factory=dict)


@dataclass(frozen=True)
class ParseFailure:
    message: str


def parse_graph(source: str, variable: str) -> ParseSuccess | ParseFailure:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        line = f"（第 {exc.lineno} 行）" if exc.lineno else ""
        return ParseFailure(f"语法错误：{exc.msg}{line}")

    functions = _module_functions(tree)
    imported = _module_imports(tree)
    builder_name = _builder_for(tree, variable)
    if builder_name is None:
        return ParseFailure("无法识别构建器")

    nodes: dict[str, NodeInfo] = {}
    edges: list[EdgeInfo] = []
    jumps: dict[str, JumpInfo] = {}

    def touch(name: str) -> None:
        nodes.setdefault(name, NodeInfo(name))

    for call in _builder_calls(tree, builder_name):
        attr = call.func.attr  # type: ignore[attr-defined]
        if attr == "add_node" and call.args:
            node_name = _endpoint(call.args[0])
            if node_name is None:
                continue
            touch(node_name)
            if len(call.args) >= 2:
                jumps[node_name] = _classify(call.args[1], functions, imported)
        elif attr == "add_edge" and len(call.args) >= 2:
            source_name = _endpoint(call.args[0])
            target_name = _endpoint(call.args[1])
            if source_name is None or target_name is None:
                continue
            touch(source_name)
            touch(target_name)
            _replace_with_normal(edges, source_name, target_name)
        elif attr == "add_conditional_edges" and call.args:
            source_name = _endpoint(call.args[0])
            if source_name is None:
                continue
            touch(source_name)
            nodes[source_name] = NodeInfo(source_name, True)
            for label, target_name in _literal_targets(call):
                touch(target_name)
                _append_conditional(edges, source_name, target_name, label)

    return ParseSuccess(list(nodes.values()), edges, jumps)


def _module_functions(tree: ast.AST) -> dict[str, tuple[int, int]]:
    found: dict[str, tuple[int, int]] = {}
    for stmt in getattr(tree, "body", []):
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            start = stmt.lineno
            if stmt.decorator_list:
                start = min(start, *(item.lineno for item in stmt.decorator_list))
            found[stmt.name] = (start, stmt.end_lineno or stmt.lineno)
    return found


def _module_imports(tree: ast.AST) -> set[str]:
    names: set[str] = set()
    for stmt in getattr(tree, "body", []):
        if isinstance(stmt, ast.Import):
            for alias in stmt.names:
                names.add(alias.asname or alias.name.split(".", 1)[0])
        elif isinstance(stmt, ast.ImportFrom):
            for alias in stmt.names:
                if alias.name == "*":
                    continue
                names.add(alias.asname or alias.name)
    return names


def select_graph_variable(source: str) -> str | None:
    """选出编译结果变量。有 graph 用 graph，否则仅有一处时用那一处。

    只看模块级 `名字 = 构建器.compile()`。构建器必须在同模块里被赋过 StateGraph。
    不执行源码。无法唯一确定时返回 None。
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    builders, compiled = _scan_assignments(tree)
    valid = [name for name, builder in compiled.items() if builder in builders]
    if "graph" in valid:
        return "graph"
    if len(valid) == 1:
        return valid[0]
    return None


def _scan_assignments(tree: ast.AST) -> tuple[set[str], dict[str, str]]:
    builders: set[str] = set()
    compiled: dict[str, str] = {}
    for stmt in getattr(tree, "body", []):
        if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
            continue
        target_node = stmt.targets[0]
        if not isinstance(target_node, ast.Name) or not isinstance(stmt.value, ast.Call):
            if isinstance(target_node, ast.Name) and target_node.id in builders:
                builders.discard(target_node.id)
            continue
        target = target_node.id
        if _is_state_graph(stmt.value):
            builders.add(target)
            continue
        builder_name = _compile_builder_name(stmt.value)
        if builder_name is not None:
            compiled[target] = builder_name
        if target in builders:
            builders.discard(target)
    return builders, compiled


def _builder_for(tree: ast.AST, variable: str) -> str | None:
    builders, compiled = _scan_assignments(tree)
    builder_name = compiled.get(variable)
    if builder_name is None or builder_name not in builders:
        return None
    return builder_name


def _builder_calls(tree: ast.AST, builder_name: str) -> list[ast.Call]:
    found: list[ast.Call] = []
    for stmt in getattr(tree, "body", []):
        if not isinstance(stmt, ast.Expr) or not isinstance(stmt.value, ast.Call):
            continue
        call = stmt.value
        func = call.func
        if not isinstance(func, ast.Attribute) or not isinstance(func.value, ast.Name):
            continue
        if func.value.id != builder_name:
            continue
        if func.attr not in {"add_node", "add_edge", "add_conditional_edges"}:
            continue
        found.append(call)
    return found


def _is_state_graph(call: ast.Call) -> bool:
    func = call.func
    if isinstance(func, ast.Name):
        return func.id == "StateGraph"
    if isinstance(func, ast.Attribute):
        return func.attr == "StateGraph"
    return False


def _compile_builder_name(call: ast.Call) -> str | None:
    func = call.func
    if isinstance(func, ast.Attribute) and func.attr == "compile" and isinstance(func.value, ast.Name):
        return func.value.id
    return None


def _endpoint(expr: ast.AST) -> str | None:
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return expr.value
    if isinstance(expr, ast.Name):
        return expr.id
    return None


def _literal_targets(call: ast.Call) -> list[tuple[str, str]]:
    """字典字面量里写明的目标。不是字面量时不猜测。"""
    positional = call.args[2] if len(call.args) >= 3 else None
    keyword = next((item.value for item in call.keywords if item.arg == "path_map"), None)
    mapping = positional if positional is not None else keyword
    if not isinstance(mapping, ast.Dict):
        return []
    found: list[tuple[str, str]] = []
    for key, value in zip(mapping.keys, mapping.values):
        if key is None or not isinstance(key, ast.Constant) or not isinstance(key.value, str):
            continue
        target = _endpoint(value)
        if target is None:
            continue
        found.append((key.value, target))
    return found


def _replace_with_normal(edges: list[EdgeInfo], source: str, target: str) -> None:
    """普通边优先。同一对节点上已有的条件边换成普通边，避免画两条重合的线。"""
    kept: list[EdgeInfo] = []
    placed = False
    for edge in edges:
        if edge.source != source or edge.target != target:
            kept.append(edge)
            continue
        if not placed:
            kept.append(edge if not edge.conditional else EdgeInfo(source, target))
            placed = True
    if not placed:
        kept.append(EdgeInfo(source, target))
    edges[:] = kept


def _append_conditional(edges: list[EdgeInfo], source: str, target: str, label: str) -> None:
    if any(edge.source == source and edge.target == target for edge in edges):
        return
    edges.append(EdgeInfo(source, target, True, label))


def _classify(expr: ast.AST, functions: dict[str, tuple[int, int]], imported: set[str]) -> JumpInfo:
    if isinstance(expr, ast.Name):
        span = functions.get(expr.id)
        if span is not None:
            return JumpInfo("function", span[0], span[1])
        if expr.id in imported:
            return JumpInfo("other_file")
        return JumpInfo("no_body")
    if isinstance(expr, ast.Attribute):
        return JumpInfo("other_file")
    return JumpInfo("no_body")
