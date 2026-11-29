"""启动入口。打开空窗口，不读取 langgraph.json。"""

from __future__ import annotations


def run() -> int:
    from PySide6.QtWidgets import QApplication

    from graphcanvas.window import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.show()
    return app.exec()
