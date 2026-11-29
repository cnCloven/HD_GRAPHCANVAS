"""节点坐标。layout.json 只存坐标，不存边。"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

NODE_W = 160.0
NODE_H = 72.0
LAYER_STEP = NODE_H + 48.0
COL_STEP = NODE_W + 48.0

_IGNORED = "坐标文件无法识别，已忽略"


def atomic_write_text(path: Path, text: str) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(path)


def default_positions(
    node_names: list[str],
    edges: list[tuple[str, str]],
) -> dict[str, tuple[float, float]]:
    """START 在最上，END 在最下。同一分支同一列，分叉按源码顺序向右展开。"""
    names = list(dict.fromkeys(node_names))
    present = set(names)
    forward = _forward_edges(names, edges)
    children, preds = _adjacency(forward)
    reachable = _reachable(names, children)
    joins = {name for name in reachable if len(preds[name]) > 1}
    tree_children = {
        name: [child for child in children[name] if child not in joins] for name in reachable
    }
    rank = _longest_ranks(names, reachable, preds)
    col, placed = _assign_columns(names, reachable, joins, preds, tree_children)
    _resolve_overlaps(rank, col, joins, preds, tree_children)

    positions: dict[str, tuple[float, float]] = {}
    for name, layer in rank.items():
        if name == "END" or name not in col:
            continue
        positions[name] = (col[name] * COL_STEP, layer * LAYER_STEP)

    side_x = max((point[0] for point in positions.values()), default=-COL_STEP) + COL_STEP
    side_y = LAYER_STEP if "START" in positions else 0.0
    for name in names:
        if name in positions or name == "END":
            continue
        positions[name] = (side_x, side_y)
        side_y += LAYER_STEP

    if "END" in present:
        end_x = col["END"] * COL_STEP if "END" in col else _center_x(positions)
        below = max((point[1] for name, point in positions.items() if name != "END"), default=-LAYER_STEP)
        positions["END"] = (end_x, below + LAYER_STEP)
    return positions


def _forward_edges(names: list[str], edges: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """去掉回边。互指时后出现的是回边；其余从 START 深度优先，指回栈上的也是回边。"""
    present = set(names)
    indexed = [(index, source, target) for index, (source, target) in enumerate(edges) if source in present and target in present]
    first: dict[tuple[str, str], int] = {}
    for index, source, target in indexed:
        first.setdefault((source, target), index)
    mutual = {
        pair
        for pair, index in first.items()
        if (pair[1], pair[0]) in first and index > first[(pair[1], pair[0])]
    }
    back = {index for index, source, target in indexed if (source, target) in mutual}
    adjacent: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for index, source, target in indexed:
        if index not in back:
            adjacent[source].append((index, target))

    color: dict[str, str] = {}

    def walk(node: str) -> None:
        color[node] = "gray"
        for index, nxt in adjacent.get(node, []):
            if index in back:
                continue
            state = color.get(nxt)
            if state == "gray":
                back.add(index)
            elif state is None:
                walk(nxt)
        color[node] = "black"

    if "START" in present:
        walk("START")
    return [
        (source, target)
        for index, source, target in indexed
        if index not in back and color.get(source) == "black" and color.get(target) == "black"
    ]


def _adjacency(
    forward: list[tuple[str, str]],
) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    children: dict[str, list[str]] = defaultdict(list)
    preds: dict[str, list[str]] = defaultdict(list)
    for source, target in forward:
        if target not in children[source]:
            children[source].append(target)
        if source not in preds[target]:
            preds[target].append(source)
        children.setdefault(target, [])
        preds.setdefault(source, [])
    return children, preds


def _reachable(names: list[str], children: dict[str, list[str]]) -> set[str]:
    """没有 START 时主图为空。START 自己即使没有出边也算在主图里。"""
    if "START" not in names:
        return set()
    found: set[str] = set()
    stack = ["START"]
    while stack:
        current = stack.pop()
        if current in found:
            continue
        found.add(current)
        stack.extend(children.get(current, []))
    return found


def _longest_ranks(
    names: list[str],
    reachable: set[str],
    preds: dict[str, list[str]],
) -> dict[str, int]:
    rank: dict[str, int] = {}
    remaining = {
        name: len([pred for pred in preds.get(name, []) if pred in reachable]) for name in reachable
    }
    ready = [name for name in names if name in reachable and remaining[name] == 0]
    while ready:
        current = ready.pop(0)
        incoming = [rank[pred] for pred in preds.get(current, []) if pred in rank]
        rank[current] = 0 if current == "START" or not incoming else max(incoming) + 1
        for name in names:
            if name not in reachable or name in rank or remaining[name] == 0:
                continue
            if all(pred in rank for pred in preds.get(name, []) if pred in reachable):
                remaining[name] = 0
                ready.append(name)
    if "START" in rank:
        rank["START"] = 0
    return rank


def _assign_columns(
    names: list[str],
    reachable: set[str],
    joins: set[str],
    preds: dict[str, list[str]],
    tree_children: dict[str, list[str]],
) -> tuple[dict[str, float], set[str]]:
    col: dict[str, float] = {}
    placed: set[str] = set()

    def width(node: str, stack: set[str] | None = None) -> int:
        seen = stack or set()
        if node in seen:
            return 1
        kids = [child for child in tree_children.get(node, []) if child not in placed]
        if not kids:
            return 1
        nested = seen | {node}
        return sum(width(child, nested) for child in kids)

    def place_block(node: str, left: float) -> int:
        kids = [child for child in tree_children.get(node, []) if child not in placed]
        if not kids:
            col[node] = float(left)
            placed.add(node)
            return 1
        widths = [width(child) for child in kids]
        if len(kids) == 1:
            place_block(kids[0], left)
            col[node] = col[kids[0]]
            placed.add(node)
            return widths[0]
        cursor = float(left)
        for child, child_width in zip(kids, widths):
            place_block(child, cursor)
            cursor += child_width
        col[node] = sum(col[child] for child in kids) / len(kids)
        placed.add(node)
        return sum(widths)

    def place_centered(node: str) -> None:
        kids = [child for child in tree_children.get(node, []) if child not in placed]
        if not kids:
            placed.add(node)
            return
        widths = [width(child) for child in kids]
        cursor = col[node] - (sum(widths) - 1) / 2.0
        for child, child_width in zip(kids, widths):
            place_block(child, cursor)
            cursor += child_width
        placed.add(node)

    if "START" in reachable:
        place_block("START", 0.0)

    for node in _topo(names, reachable, preds):
        if node in placed or node not in joins:
            continue
        incoming = [pred for pred in preds.get(node, []) if pred in col]
        if not incoming:
            continue
        col[node] = sum(col[pred] for pred in incoming) / len(incoming)
        place_centered(node)
    return col, placed


def _topo(names: list[str], reachable: set[str], preds: dict[str, list[str]]) -> list[str]:
    remaining = {name: len([pred for pred in preds.get(name, []) if pred in reachable]) for name in reachable}
    ready = [name for name in names if name in reachable and remaining[name] == 0]
    ordered: list[str] = []
    children: dict[str, list[str]] = defaultdict(list)
    for name in reachable:
        for pred in preds.get(name, []):
            if pred in reachable:
                children[pred].append(name)
    while ready:
        current = ready.pop(0)
        ordered.append(current)
        for child in children.get(current, []):
            remaining[child] -= 1
            if remaining[child] == 0:
                ready.append(child)
    return ordered


def _resolve_overlaps(
    rank: dict[str, int],
    col: dict[str, float],
    joins: set[str],
    preds: dict[str, list[str]],
    tree_children: dict[str, list[str]],
) -> None:
    def close(left: float, right: float) -> bool:
        return abs(left - right) < 1e-6

    def shift(target: float, delta: float, *, joins_only: bool) -> None:
        for name in list(col):
            if joins_only and name not in joins:
                continue
            if not joins_only and name in joins:
                continue
            if close(col[name], target):
                col[name] += delta

    for _ in range(len(col) * 4 + 2):
        moved = False
        by_rank: dict[int, list[str]] = defaultdict(list)
        for name, layer in rank.items():
            if name == "END" or name not in col:
                continue
            by_rank[layer].append(name)
        for group in by_rank.values():
            group.sort(key=lambda name: col[name])
            for left, right in zip(group, group[1:]):
                gap = col[right] - col[left]
                if gap < 1 - 1e-6:
                    shift(col[right], 1 - gap, joins_only=right in joins)
                    moved = True
                    break
            if moved:
                break
        for name, kids in tree_children.items():
            live = [child for child in kids if child in col]
            if len(live) < 2 or name not in col or name in joins:
                continue
            average = sum(col[child] for child in live) / len(live)
            if not close(col[name], average):
                shift(col[name], average - col[name], joins_only=False)
                moved = True
        for name in list(joins):
            incoming = [pred for pred in preds.get(name, []) if pred in col]
            if name not in col or not incoming:
                continue
            average = sum(col[pred] for pred in incoming) / len(incoming)
            if not close(col[name], average):
                shift(col[name], average - col[name], joins_only=True)
                moved = True
        if not moved:
            return


def _center_x(positions: dict[str, tuple[float, float]]) -> float:
    if not positions:
        return 0.0
    return sum(point[0] for point in positions.values()) / len(positions)


def merge_positions(
    node_names: list[str],
    edges: list[tuple[str, str]],
    stored: dict[str, tuple[float, float]] | None,
) -> dict[str, tuple[float, float]]:
    defaults = default_positions(node_names, edges)
    if not stored:
        return defaults
    merged: dict[str, tuple[float, float]] = {}
    for name in node_names:
        merged[name] = stored[name] if name in stored else defaults[name]
    return merged


def read_layout_file(path: Path) -> tuple[dict[str, tuple[float, float]] | None, str | None]:
    if not path.exists():
        return None, None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None, _IGNORED
    nodes = data.get("nodes") if isinstance(data, dict) else None
    if not isinstance(nodes, dict):
        return None, _IGNORED
    stored: dict[str, tuple[float, float]] = {}
    for key, value in nodes.items():
        if not isinstance(value, dict):
            continue
        try:
            stored[str(key)] = (float(value["x"]), float(value["y"]))
        except (KeyError, TypeError, ValueError):
            continue
    return stored, None


def write_layout_file(path: Path, positions: dict[str, tuple[float, float]]) -> None:
    payload = {
        "nodes": {
            name: {"x": float(point[0]), "y": float(point[1])}
            for name, point in positions.items()
        }
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    atomic_write_text(path, text)
