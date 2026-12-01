import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPointF, QProcess
from PySide6.QtGui import QEnterEvent, QPalette
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from graphcanvas.window import MainWindow

_SKIP = {".git", "__pycache__", "dist", ".venv", "venv", ".pytest_cache"}


def _close(window: MainWindow) -> None:
    window.loaded_text = window.editor.toPlainText()
    window.close()


def _show(app: QApplication, window: MainWindow) -> None:
    window.resize(1200, 720)
    window.show()
    app.processEvents()


def _names(root: Path) -> list[str]:
    found = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in _SKIP for part in path.parts):
            continue
        found.append(path.relative_to(root).as_posix())
    return sorted(found)


def _panel_close(window: MainWindow, name: str):
    button = window.findChild(QWidget, name)
    if button is None:
        raise AssertionError(name)
    return button


def _pixel(button, x: int, y: int):
    image = button.grab().toImage()
    ratio = image.devicePixelRatio()
    return image.pixelColor(round(x * ratio), round(y * ratio))


def _enter(button) -> None:
    pos = QPointF(1, 1)
    button.enterEvent(QEnterEvent(pos, pos, pos))
    button.repaint()


def _leave(button) -> None:
    button.leaveEvent(QEvent(QEvent.Type.Leave))
    button.repaint()


def _menu(window: MainWindow, title: str):
    for action in window.menuBar().actions():
        if action.text() == title:
            menu = action.menu()
            if menu is not None:
                return menu
    raise AssertionError(title)


class MessageBarLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_dragging_to_the_minimum_keeps_the_message_bar(self):
        window = MainWindow()
        try:
            _show(self._app, window)
            self.assertFalse(window.panel_splitter.childrenCollapsible())
            self.assertIn("#000000", window.panel_splitter.styleSheet())
            window.panel_splitter.setSizes([8000, 0])
            self._app.processEvents()
            self.assertTrue(window.message_panel.isVisible())
            self.assertTrue(window._message_action.isChecked())
            self.assertGreaterEqual(window.panel_splitter.sizes()[1], window.output_view.minimumHeight())
            self.assertGreaterEqual(window.output_view.minimumHeight(), 120)
        finally:
            _close(window)


class MessageBarVisibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_close_and_check_again_keeps_the_text(self):
        window = MainWindow()
        try:
            _show(self._app, window)
            self.assertTrue(window._message_action.isChecked())
            self.assertTrue(window.message_panel.isVisible())
            window.output_view.setPlainText("保留")
            close = _panel_close(window, "messageClose")
            self.assertEqual(close.text(), "")
            self.assertEqual(close.toolTip(), "关闭")
            close.click()
            self._app.processEvents()
            self.assertFalse(window._message_action.isChecked())
            self.assertFalse(window.message_panel.isVisible())
            self.assertEqual(len([view for view in (window.output_view,) if view.isReadOnly()]), 1)
            window._message_action.setChecked(True)
            self._app.processEvents()
            self.assertTrue(window.message_panel.isVisible())
            self.assertEqual(window.output_view.toPlainText(), "保留")
        finally:
            _close(window)

    def test_two_windows_stay_independent(self):
        first = MainWindow()
        second = MainWindow()
        try:
            _show(self._app, first)
            _show(self._app, second)
            first._message_action.setChecked(False)
            self._app.processEvents()
            self.assertFalse(first.message_panel.isVisible())
            self.assertTrue(second.message_panel.isVisible())
            self.assertTrue(second._message_action.isChecked())
        finally:
            _close(first)
            _close(second)

    def test_toggle_writes_no_file(self):
        repo = Path(__file__).resolve().parents[1]
        before = _names(repo)
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            window = MainWindow()
            window._choice_override = root / "interpreter.json"
            try:
                _show(self._app, window)
                window._message_action.setChecked(False)
                window._message_action.setChecked(True)
                window._install_action.setChecked(False)
                window.panel_splitter.setSizes([400, 200])
                self._app.processEvents()
                self.assertEqual(list(root.iterdir()), [])
            finally:
                _close(window)
        self.assertEqual(_names(repo), before)


class MessageBarRevealTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_run_reveals_once(self):
        window = MainWindow()
        try:
            _show(self._app, window)
            window._message_action.setChecked(False)
            window._launch({"cmd": "start", "path": "x", "variable": "g", "interrupt_before": []})
            self._app.processEvents()
            self.assertTrue(window._message_action.isChecked())
            self.assertTrue(window.message_panel.isVisible())
            window._message_action.setChecked(False)
            window._append_output("later-line\n")
            self.assertFalse(window._message_action.isChecked())
            self.assertFalse(window.message_panel.isVisible())
            self.assertIn("later-line", window.output_view.toPlainText())
        finally:
            window._stop_process()
            _close(window)

    def test_install_reveals_once(self):
        window = MainWindow()
        try:
            _show(self._app, window)
            window._message_action.setChecked(False)
            window.install_edit.setText("numpy")
            with patch.object(QProcess, "start", lambda *args, **kwargs: None):
                window.install_button.click()
            self._app.processEvents()
            self.assertTrue(window._message_action.isChecked())
            window._message_action.setChecked(False)
            window._append_output("later-install\n")
            self.assertFalse(window._message_action.isChecked())
            self.assertIn("later-install", window.output_view.toPlainText())
        finally:
            window._stop_install()
            _close(window)


class InstallStripTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_install_lives_on_the_window_menu(self):
        window = MainWindow()
        try:
            _show(self._app, window)
            titles = [action.text() for action in window.menuBar().actions()]
            self.assertLess(titles.index("工具"), titles.index("窗口"))
            tools = [action.text() for action in _menu(window, "工具").actions()]
            self.assertNotIn("安装包", tools)
            self.assertIn("解释器", tools)
            entries = [action.text() for action in _menu(window, "窗口").actions()]
            self.assertEqual(entries, ["底部消息栏", "安装包"])
            self.assertTrue(window._install_action.isChecked())
            self.assertTrue(window.install_strip.isVisible())
            self.assertEqual(window.install_edit.placeholderText(), "请输入要安装的python包")
            self.assertEqual(window.install_edit.text(), "")
            self.assertEqual(
                window.install_edit.palette().color(QPalette.ColorRole.PlaceholderText).name().lower(),
                "#64748b",
            )
            self.assertIn("background: #000000", window.install_strip.styleSheet().lower())
            window.theme_action.setChecked(False)
            self._app.processEvents()
            self.assertEqual(
                window.install_edit.palette().color(QPalette.ColorRole.PlaceholderText).name().lower(),
                "#64748b",
            )
            self.assertIn("background: #000000", window.install_strip.styleSheet().lower())
        finally:
            _close(window)

    def test_hiding_only_the_message_leaves_one_row(self):
        window = MainWindow()
        try:
            _show(self._app, window)
            window._message_action.setChecked(False)
            self._app.processEvents()
            self.assertFalse(window.message_panel.isVisible())
            self.assertTrue(window.install_strip.isVisible())
            self.assertTrue(window._bottom.isVisible())
            self.assertLessEqual(window._bottom.height(), window.install_strip.height() + 4)
            window._install_action.setChecked(False)
            self._app.processEvents()
            self.assertFalse(window._bottom.isVisible())
        finally:
            _close(window)


class CloseCrossTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_crosses_replace_the_labeled_buttons(self):
        window = MainWindow()
        try:
            _show(self._app, window)
            install_close = _panel_close(window, "installClose")
            message_close = _panel_close(window, "messageClose")
            self.assertEqual(install_close.text(), "")
            self.assertEqual(message_close.text(), "")
            self.assertEqual(install_close.toolTip(), "关闭")
            self.assertEqual(message_close.toolTip(), "关闭")
            install_layout = window.install_strip.layout()
            self.assertIs(install_layout.itemAt(install_layout.count() - 1).widget(), install_close)
            self.assertIs(install_layout.itemAt(install_layout.count() - 2).widget(), window.install_button)
            message_row = window.message_panel.layout().itemAt(0).layout()
            self.assertIs(message_row.itemAt(message_row.count() - 1).widget(), message_close)
            self.assertEqual(message_row.itemAt(message_row.count() - 2).widget().text(), "清空")
            labeled = [
                button.text()
                for button in window.findChildren(QPushButton)
                if button.text() == "关闭"
            ]
            self.assertEqual(labeled, [])
        finally:
            _close(window)

    def test_install_cross_hides_only_the_strip(self):
        window = MainWindow()
        try:
            _show(self._app, window)
            _panel_close(window, "installClose").click()
            self._app.processEvents()
            self.assertFalse(window.install_strip.isVisible())
            self.assertFalse(window._install_action.isChecked())
            self.assertTrue(window.message_panel.isVisible())
            self.assertTrue(window._message_action.isChecked())
            self.assertTrue(window.isVisible())
        finally:
            _close(window)

    def test_cross_paint_ignores_the_theme(self):
        window = MainWindow()
        try:
            _show(self._app, window)
            button = _panel_close(window, "installClose")
            for dark in (True, False):
                window.theme_action.setChecked(dark)
                self._app.processEvents()
                _leave(button)
                stroke = _pixel(button, 8, 8)
                edge = _pixel(button, 0, 11)
                self.assertEqual(stroke.name().lower(), "#e2e8f0")
                self.assertNotEqual(edge.name().lower(), "#e2e8f0")
                self.assertLess(edge.alpha(), 255)
                _enter(button)
                self.assertEqual(_pixel(button, 0, 11).name().lower(), "#c42b1c")
                self.assertEqual(_pixel(button, 8, 8).name().lower(), "#ffffff")
                _leave(button)
                self.assertEqual(_pixel(button, 8, 8).name().lower(), "#e2e8f0")
        finally:
            _close(window)
