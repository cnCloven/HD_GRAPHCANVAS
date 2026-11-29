"""PyInstaller 入口。源码运行请用 python -m graphcanvas。"""

import sys
from pathlib import Path

if not getattr(sys, "frozen", False):
    root = str(Path(__file__).resolve().parent.parent)
    if root not in sys.path:
        sys.path.insert(0, root)


def main() -> int:
    if "--runner" in sys.argv:
        from graphcanvas.runner import main as run_runner

        return run_runner()
    from graphcanvas.app import run

    return run()


if __name__ == "__main__":
    sys.exit(main())
