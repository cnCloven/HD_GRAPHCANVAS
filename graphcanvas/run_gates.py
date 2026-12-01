"""运行前的纯判断。不导入图，也不启动进程。"""

from __future__ import annotations

import sys

_NOT_BREAKPOINT = frozenset({"START", "END"})


def allows_breakpoint(name: str, node_names: list[str] | set[str]) -> bool:
    """只有当前图里 add_node 的节点能打断点。START 和 END 不行。"""
    if name in _NOT_BREAKPOINT:
        return False
    return name in set(node_names)


def ordinary_node_names(node_names: list[str]) -> list[str]:
    return [name for name in node_names if name not in _NOT_BREAKPOINT]


def packaged_launch(frozen: bool | None = None) -> bool:
    if frozen is None:
        frozen = getattr(sys, "frozen", False)
    return bool(frozen)


def runner_arguments(executable: str) -> list[str]:
    """用绝对路径启动解释器，再执行运行器模块。"""
    from graphcanvas.interpreter import runner_arguments as build

    return build(executable)
