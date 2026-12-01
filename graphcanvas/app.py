"""启动入口。打开空窗口，不读取 langgraph.json。"""

from __future__ import annotations


def run() -> int:
    import os
    from pathlib import Path

    from PySide6.QtWidgets import QApplication

    from graphcanvas.window import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.show()
    smoke = os.environ.get("GRAPHCANVAS_SMOKE_FILE")
    if smoke:
        window.load_path(Path(smoke))
        window.run_graph()
    return app.exec()
