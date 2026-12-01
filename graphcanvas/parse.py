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
    located = _builder_for(tree, variable)
    if located is None:
        return ParseFailure("无法识别构建器")
    builder_name, statements = located

    nodes: dict[str, NodeInfo] = {}
    edges: list[EdgeInfo] = []
    jumps: dict[str, JumpInfo] = {}

    def touch(name: str) -> None:
        nodes.setdefault(name, NodeInfo(name))

    for call in _builder_calls(statements, builder_name):
        attr = call.func.attr  # type: ignore[attr-defined]
        if attr == "add_node" and call.args:
            node_name = _endpoint(call.args[0])
            if node_name is None:
                continue
            touch(node_name)
            if len(call.args) >= 2:
                jumps[node_name] = _classify(call.args[1], functions, imported)
        elif attr == "add_edge" and len(call.args) >= 2:
            target_name = _endpoint(call.args[1])
            if target_name is None:
                continue
            for source_name in _edge_sources(call.args[0]):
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
    """选出编译结果。有 graph 用 graph，否则仅有一处时用那一处。

    模块级 `名字 = 构建器.compile()` 优先，构建器必须在同模块里被赋过 StateGraph。
    没有这种赋值时，接受工厂函数：函数直接语句里创建 StateGraph，并 return 它的 compile()。
    返回值赋给了模块级名字就用那个名字；没赋名且恰好一个工厂函数时用函数名。
    多个工厂、且没有模块级赋值时，被另一个工厂以函数名调用的不算，剩下恰好一个就用它。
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
    if valid:
        return None
    factories = _factory_sites(tree)
    bindings = _factory_bindings(tree, set(factories))
    if "graph" in bindings:
        return "graph"
    if len(bindings) == 1:
        return next(iter(bindings))
    if bindings:
        return None
    if len(factories) == 1:
        return next(iter(factories))
    called = _called_inner_factories(tree, set(factories))
    outer = [name for name in factories if name not in called]
    if len(outer) == 1:
        return outer[0]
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


def _factory_sites(tree: ast.AST) -> dict[str, str]:
    """模块级工厂函数：函数名 -> 函数内的 StateGraph 变量名。"""
    found: dict[str, str] = {}
    for stmt in getattr(tree, "body", []):
        if not isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        builder_name = _factory_builder_name(stmt)
        if builder_name is not None:
            found[stmt.name] = builder_name
    return found


def _factory_builder_name(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> str | None:
    """函数直接语句里创建并交回的那一个构建器。写在 if 或循环里的不算。"""
    builders: set[str] = set()
    compiled: dict[str, str] = {}
    returned: list[str] = []
    for stmt in fn.body:
        if isinstance(stmt, ast.Return):
            if stmt.value is None:
                continue
            builder_name = _returned_builder(stmt.value, builders, compiled)
            if builder_name is not None:
                returned.append(builder_name)
            continue
        if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
            continue
        target_node = stmt.targets[0]
        if not isinstance(target_node, ast.Name) or not isinstance(stmt.value, ast.Call):
            if isinstance(target_node, ast.Name):
                builders.discard(target_node.id)
                compiled.pop(target_node.id, None)
            continue
        target = target_node.id
        if _is_state_graph(stmt.value):
            builders.add(target)
            compiled.pop(target, None)
            continue
        builder_name = _compile_builder_name(stmt.value)
        if builder_name is not None and builder_name in builders:
            compiled[target] = builder_name
            builders.discard(target)
            continue
        builders.discard(target)
        compiled.pop(target, None)
    if len(returned) != 1:
        return None
    return returned[0]


def _returned_builder(expr: ast.AST, builders: set[str], compiled: dict[str, str]) -> str | None:
    if isinstance(expr, ast.Call):
        builder_name = _compile_builder_name(expr)
        if builder_name is not None and builder_name in builders:
            return builder_name
    if isinstance(expr, ast.Name):
        return compiled.get(expr.id)
    return None


def _called_inner_factories(tree: ast.AST, factories: set[str]) -> set[str]:
    """被另一个工厂以函数名调用的工厂。自己调用自己、属性调用和别名调用不算。"""
    bodies: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {}
    for stmt in getattr(tree, "body", []):
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name in factories:
            bodies[stmt.name] = stmt
    called: set[str] = set()
    for name, fn in bodies.items():
        for child in fn.body:
            for node in ast.walk(child):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id in factories
                    and node.func.id != name
                ):
                    called.add(node.func.id)
    return called


def _factory_bindings(tree: ast.AST, factories: set[str]) -> dict[str, str]:
    """模块级 `名字 = 工厂函数()`。带参数的调用不算。"""
    bound: dict[str, str] = {}
    for stmt in getattr(tree, "body", []):
        if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
            continue
        target_node = stmt.targets[0]
        if not isinstance(target_node, ast.Name):
            continue
        target = target_node.id
        call = stmt.value
        if (
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id in factories
            and not call.args
            and not call.keywords
        ):
            bound[target] = call.func.id
            continue
        bound.pop(target, None)
    return bound


def _function_body(tree: ast.AST, name: str) -> list[ast.stmt] | None:
    for stmt in getattr(tree, "body", []):
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name == name:
            return stmt.body
    return None


def _builder_for(tree: ast.AST, variable: str) -> tuple[str, list[ast.stmt]] | None:
    builders, compiled = _scan_assignments(tree)
    builder_name = compiled.get(variable)
    if builder_name is not None and builder_name in builders:
        return builder_name, list(getattr(tree, "body", []))
    factories = _factory_sites(tree)
    bindings = _factory_bindings(tree, set(factories))
    func_name = bindings.get(variable)
    if func_name is None and variable in factories:
        func_name = variable
    if func_name is None:
        return None
    body = _function_body(tree, func_name)
    if body is None:
        return None
    return factories[func_name], body


def _builder_calls(statements: list[ast.stmt], builder_name: str) -> list[ast.Call]:
    found: list[ast.Call] = []
    for stmt in statements:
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


def _edge_sources(expr: ast.AST) -> list[str]:
    """一个起点，或列表字面量里每个认得出的起点。其他写法不猜。"""
    if isinstance(expr, ast.List):
        found: list[str] = []
        for item in expr.elts:
            name = _endpoint(item)
            if name is not None:
                found.append(name)
        return found
    name = _endpoint(expr)
    if name is None:
        return []
    return [name]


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
