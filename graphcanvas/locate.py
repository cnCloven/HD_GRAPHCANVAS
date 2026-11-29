"""从工作目录的 langgraph.json 定位唯一的图源码入口。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LocateSuccess:
    source_path: Path
    variable: str
    graph_id: str


@dataclass(frozen=True)
class LocateError:
    message: str


def locate_graph(cwd: Path) -> LocateSuccess | LocateError:
    """读取 cwd/langgraph.json。恰好一个入口才返回源码路径。

    不读取、不执行图源码。多个入口时只在错误信息里列出 id。
    """
    config = cwd / "langgraph.json"
    if not config.is_file():
        return LocateError("无法定位图源码")
    try:
        data = json.loads(config.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return LocateError("无法定位图源码")
    graphs = data.get("graphs") if isinstance(data, dict) else None
    if not isinstance(graphs, dict) or len(graphs) == 0:
        return LocateError("无法定位图源码")
    if len(graphs) != 1:
        names = "、".join(str(key) for key in graphs)
        return LocateError(f"graphs 含有多个入口：{names}")
    graph_id, value = next(iter(graphs.items()))
    if not isinstance(value, str) or ":" not in value:
        return LocateError("无法定位图源码")
    file_part, variable = value.rsplit(":", 1)
    if not file_part or not variable.isidentifier():
        return LocateError("无法定位图源码")
    source = (config.parent / file_part).resolve()
    if not source.is_file():
        return LocateError(f"无法定位图源码：{source.name} 不存在")
    return LocateSuccess(source_path=source, variable=variable, graph_id=str(graph_id))
