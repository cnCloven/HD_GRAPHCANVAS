"""判断拖进画板的路径是不是恰好一个 Python 文件。不读盘。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DropAccept:
    path: str


@dataclass(frozen=True)
class DropReject:
    message: str


def classify_drop(paths: list[str]) -> DropAccept | DropReject:
    """恰好一个 .py（忽略大小写）才接受。其余情况说明原因，不猜测该打开哪一个。"""
    if len(paths) != 1:
        return DropReject("一次只能打开一个文件")
    if Path(paths[0]).suffix.lower() != ".py":
        return DropReject("只能打开 .py 文件")
    return DropAccept(paths[0])
