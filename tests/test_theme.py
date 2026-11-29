import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QColor, QImage, QPainter, QPalette
from PySide6.QtWidgets import QApplication, QGraphicsSimpleTextItem, QToolBar

from graphcanvas.layout import NODE_H, NODE_W
from graphcanvas.window import (
    DARK_BG,
    DARK_CONDITIONAL_EDGE,
    DARK_KEYWORD,
    DARK_PLAIN_EDGE,
    DARK_TEXT,
    EdgeItem,
    JUMP_BG,
    JUMP_FG,
    _LIGHT_EDITOR_STYLE,
    LIGHT_CONDITIONAL_EDGE,
    LIGHT_KEYWORD,
    LIGHT_PLAIN_EDGE,
    MainWindow,
    NodeItem,
)
from tests.fixtures import CONDITIONAL, SAMPLE

_DARK = DARK_BG.lower()


def _close(window: MainWindow) -> None:
    window.loaded_text = window.editor.toPlainText()
    window.close()


def _assert_not_dark(case: unittest.TestCase, widget) -> None:
    case.assertNotIn(_DARK, widget.styleSheet().lower())
    palette = widget.palette()
    for role in (
        QPalette.ColorRole.Window,
        QPalette.ColorRole.Base,
        QPalette.ColorRole.Button,
    ):
        case.assertNotEqual(palette.color(role).name().lower(), _DARK)


class ThemeSurfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_empty_window_uses_dark_work_surface_only(self):
        window = MainWindow()
        try:
            self.assertEqual(window.canvas.view.backgroundBrush().color().name().lower(), _DARK)
            sheet = window.editor.styleSheet().lower()
            self.assertIn(_DARK, sheet)
            self.assertIn(DARK_TEXT.lower(), sheet)
            sheet = window.output_view.styleSheet().lower()
            self.assertNotIn(_DARK, sheet)
            self.assertIn("background: #000000", sheet)
            self.assertIn(DARK_TEXT.lower(), sheet)
            self.assertIn("1px solid #000000", sheet)
            _assert_not_dark(self, window.menuBar())
            _assert_not_dark(self, window.statusBar())
            toolbar = window.findChild(QToolBar)
            self.assertIsNotNone(toolbar)
            _assert_not_dark(self, toolbar)
            action = next(item for item in toolbar.actions() if item.text() == "深色背景")
            self.assertIsInstance(action, QAction)
            self.assertTrue(action.isCheckable())
            self.assertTrue(action.isChecked())
        finally:
            _close(window)


def _edge(window: MainWindow, source: str, target: str) -> EdgeItem:
    for item in window.canvas.scene.items():
        if isinstance(item, EdgeItem) and item.source.name == source and item.dest.name == target:
            return item
    raise AssertionError(f"missing edge {source} -> {target}")


def _keyword_color(window: MainWindow) -> str:
    document = window.editor.document()
    index = document.toPlainText().index("def")
    block = document.findBlock(index)
    position = index - block.position()
    for fmt_range in block.layout().formats():
        if fmt_range.start <= position < fmt_range.start + fmt_range.length:
            return fmt_range.format.foreground().color().name().lower()
    raise AssertionError("keyword has no highlight format")


class DarkInkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_default_edges_and_keywords_are_light_on_dark(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(CONDITIONAL, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                plain = _edge(window, "START", "source")
                conditional = _edge(window, "source", "other")
                self.assertEqual(plain.pen().color().name().lower(), DARK_PLAIN_EDGE)
                self.assertEqual(conditional.pen().color().name().lower(), DARK_CONDITIONAL_EDGE)
                labels = [
                    child
                    for child in conditional.childItems()
                    if isinstance(child, QGraphicsSimpleTextItem)
                ]
                self.assertEqual(labels[0].brush().color().name().lower(), DARK_CONDITIONAL_EDGE)
                self.assertEqual(_keyword_color(window), DARK_KEYWORD)
            finally:
                _close(window)


def _paint(node: NodeItem) -> QImage:
    image = QImage(int(NODE_W), int(NODE_H), QImage.Format.Format_ARGB32)
    image.fill(QColor("#ff00ff"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    node.paint(painter, None)
    painter.end()
    return image


def _pixel(image: QImage, x: int, y: int) -> str:
    return QColor(image.pixel(x, y)).name().lower()


class NodeCardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_node_cards_are_black_with_light_gray_ink(self):
        window = MainWindow()
        try:
            ordinary = NodeItem("n", False, window.canvas)
            pending = NodeItem("n", False, window.canvas)
            pending.pending = True
            breakpoint_node = NodeItem("n", False, window.canvas)
            breakpoint_node.breakpoint = True
            ordinary_image = _paint(ordinary)
            pending_image = _paint(pending)
            breakpoint_image = _paint(breakpoint_node)
            self.assertEqual(_pixel(ordinary_image, 20, 60), "#000000")
            self.assertEqual(_pixel(ordinary_image, 0, 36), "#d1d5db")
            self.assertEqual(_pixel(pending_image, 20, 60), "#fde68a")
            self.assertEqual(_pixel(ordinary_image, 80, 32), "#d1d5db")
            self.assertEqual(_pixel(breakpoint_image, 0, 36), "#b91c1c")
        finally:
            _close(window)


class ThemeSwitchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_toggle_recolors_without_reloading(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(SAMPLE, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                window.canvas.notify_click("greet")
                text = window.editor.toPlainText()
                positions = {
                    name: (item.pos().x(), item.pos().y()) for name, item in window.canvas.nodes.items()
                }
                edge = _edge(window, "START", "greet")
                edge_id = id(edge)
                cleared = []
                scene = window.canvas.scene
                original_clear = scene.clear

                def _clear():
                    cleared.append(True)
                    original_clear()

                scene.clear = _clear
                window.theme_action.setChecked(False)
                self.assertEqual(cleared, [])
                self.assertEqual(window.canvas.view.backgroundBrush().style(), Qt.BrushStyle.NoBrush)
                self.assertEqual(window.editor.styleSheet(), _LIGHT_EDITOR_STYLE)
                self.assertNotIn(DARK_BG, window.editor.styleSheet().lower())
                self.assertIn("1px solid #000000", window.canvas.view.styleSheet())
                self.assertEqual(edge.pen().color().name().lower(), LIGHT_PLAIN_EDGE)
                self.assertEqual(_keyword_color(window), LIGHT_KEYWORD)
                mark = window.editor.extraSelections()[0]
                self.assertEqual(mark.format.background().color().name().lower(), JUMP_BG)
                self.assertNotEqual(mark.format.foreground().color().name().lower(), DARK_TEXT)
                window.theme_action.setChecked(True)
                self.assertEqual(cleared, [])
                self.assertEqual(window.canvas.view.backgroundBrush().color().name().lower(), DARK_BG)
                self.assertEqual(edge.pen().color().name().lower(), DARK_PLAIN_EDGE)
                self.assertEqual(id(edge), edge_id)
                mark = window.editor.extraSelections()[0]
                self.assertEqual(mark.format.background().color().name().lower(), JUMP_BG)
                self.assertEqual(mark.format.foreground().color().name().lower(), JUMP_FG)
                self.assertEqual(window.editor.toPlainText(), text)
                for name, (x, y) in positions.items():
                    self.assertEqual(window.canvas.nodes[name].pos().x(), x)
                    self.assertEqual(window.canvas.nodes[name].pos().y(), y)
            finally:
                _close(window)

    def test_light_conditional_edge_uses_the_previous_color(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(CONDITIONAL, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                window.theme_action.setChecked(False)
                conditional = _edge(window, "source", "other")
                self.assertEqual(conditional.pen().color().name().lower(), LIGHT_CONDITIONAL_EDGE)
                labels = [
                    child
                    for child in conditional.childItems()
                    if isinstance(child, QGraphicsSimpleTextItem)
                ]
                self.assertEqual(labels[0].brush().color().name().lower(), LIGHT_CONDITIONAL_EDGE)
            finally:
                _close(window)

    def test_theme_choice_is_not_stored_and_windows_are_independent(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            path = root / "graph.py"
            path.write_text(SAMPLE, encoding="utf-8")
            window = MainWindow()
            other = None
            try:
                self.assertTrue(window.load_path(path))
                window.canvas.persist_positions()
                layout = root / "layout.json"
                self.assertTrue(layout.is_file())
                before = layout.read_bytes()
                names = sorted(item.name for item in root.iterdir())
                window.theme_action.setChecked(False)
                self.assertEqual(layout.read_bytes(), before)
                self.assertEqual(sorted(item.name for item in root.iterdir()), names)
                other = MainWindow()
                self.assertEqual(other.canvas.view.backgroundBrush().color().name().lower(), DARK_BG)
                self.assertIn(DARK_BG, other.editor.styleSheet().lower())
                self.assertTrue(other.theme_action.isChecked())
                self.assertEqual(window.canvas.view.backgroundBrush().style(), Qt.BrushStyle.NoBrush)
                self.assertFalse(window.theme_action.isChecked())
            finally:
                if other is not None:
                    _close(other)
                _close(window)

    def test_loading_a_file_drops_the_previous_jump_mark(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            first = root / "first.py"
            second = root / "second.py"
            first.write_text(SAMPLE, encoding="utf-8")
            second.write_text(CONDITIONAL, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(first))
                window.canvas.notify_click("greet")
                self.assertTrue(window.editor.extraSelections())
                self.assertTrue(window.load_path(second))
                self.assertEqual(window.editor.extraSelections(), [])
                window.theme_action.setChecked(False)
                self.assertEqual(window.editor.extraSelections(), [])
            finally:
                _close(window)
