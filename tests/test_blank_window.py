import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QAction, QDropEvent, QKeySequence, QPainterPath
from PySide6.QtWidgets import QApplication, QGraphicsSimpleTextItem

from graphcanvas.layout import default_positions
from graphcanvas.window import EdgeItem, MainWindow
from tests.fixtures import CONDITIONAL, SAMPLE

TWO_COMPILES = "\n".join(
    [
        "def greet_node(state):",
        "    return state",
        "builder = StateGraph(SimpleState)",
        'builder.add_node("greet", greet_node)',
        "other = StateGraph(SimpleState)",
        'other.add_node("nope", greet_node)',
        "left = builder.compile()",
        "right = other.compile()",
        "",
    ]
)


def _drop_event(paths: list[Path]) -> QDropEvent:
    # QDropEvent 不持有 QMimeData。调用期间必须留住 mime，否则读路径会碰到已释放的对象。
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(path)) for path in paths])
    event = QDropEvent(
        QPointF(8, 8),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    event.mime_keepalive = mime
    return event


def _drop(view, paths: list[Path]) -> None:
    # Qt 不会把凭空构造的拖放送进 QApplication.notify，所以直接把放下事件交给画板视图。
    view.dropEvent(_drop_event(paths))


def _close(window: MainWindow) -> None:
    window.loaded_text = window.editor.toPlainText()
    window.close()


class BlankWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_empty_window_draws_nothing_and_creates_no_files(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            previous = Path.cwd()
            os.chdir(root)
            window = MainWindow()
            try:
                window.show()
                QApplication.processEvents()
                self.assertEqual(window.canvas.nodes, {})
                self.assertEqual(window.editor.toPlainText(), "")
                created = [path.name for path in root.iterdir()]
                self.assertFalse(any(name.endswith(".py") or name == "layout.json" for name in created))
            finally:
                os.chdir(previous)
                _close(window)

    def test_two_compile_results_show_text_without_guessing_nodes(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "two.py"
            path.write_text(TWO_COMPILES, encoding="utf-8")
            window = MainWindow()
            try:
                window.show()
                self.assertTrue(window.load_path(path))
                QApplication.processEvents()
                self.assertEqual(window.editor.toPlainText(), path.read_text(encoding="utf-8"))
                self.assertEqual(window.canvas.nodes, {})
                self.assertIn("无法识别构建器", window.canvas.error_label.text())
            finally:
                _close(window)

    def test_loading_sample_uses_node_name_not_function_name(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "sample.py"
            path.write_text(SAMPLE, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                self.assertEqual(window.editor.toPlainText(), path.read_text(encoding="utf-8"))
                self.assertIn("greet", window.canvas.nodes)
                self.assertNotIn("greet_node", window.canvas.nodes)
            finally:
                _close(window)

    def test_cancel_keeps_edits_and_discard_loads_the_other_file(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            first = root / "first.py"
            second = root / "second.py"
            first.write_text(SAMPLE, encoding="utf-8")
            second.write_text("x = 1\n", encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(first))
                original = first.read_bytes()
                window.editor.setPlainText(window.editor.toPlainText() + "# dirty\n")
                dirty = window.editor.toPlainText()
                window._ask_unsaved = lambda: "cancel"
                self.assertFalse(window.load_path(second))
                self.assertEqual(window.editor.toPlainText(), dirty)
                self.assertEqual(first.read_bytes(), original)

                window._ask_unsaved = lambda: "discard"
                self.assertTrue(window.load_path(second))
                self.assertEqual(window.editor.toPlainText(), second.read_text(encoding="utf-8"))
                self.assertEqual(window.source_path, second)
                self.assertEqual(first.read_bytes(), original)
            finally:
                _close(window)

    def test_save_with_nothing_open_creates_no_file(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            previous = Path.cwd()
            os.chdir(root)
            window = MainWindow()
            try:
                window.show()
                before = sorted(path.name for path in root.iterdir())
                self.assertFalse(window.save())
                QApplication.processEvents()
                after = sorted(path.name for path in root.iterdir())
                self.assertEqual(before, after)
                self.assertIn("尚未打开文件", window.statusBar().currentMessage())
            finally:
                os.chdir(previous)
                _close(window)

    def test_canvas_drop_loads_one_python_file_and_rejects_two(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            sample = root / "sample.py"
            other = root / "other.py"
            sample.write_text(SAMPLE, encoding="utf-8")
            other.write_text("y = 2\n", encoding="utf-8")
            window = MainWindow()
            try:
                window.show()
                window.editor.setPlainText("stay")
                window.loaded_text = window.editor.toPlainText()
                _drop(window.canvas.view, [sample, other])
                QApplication.processEvents()
                self.assertEqual(window.editor.toPlainText(), "stay")
                self.assertIn("一次只能打开一个文件", window.statusBar().currentMessage())

                _drop(window.canvas.view, [sample])
                QApplication.processEvents()
                self.assertEqual(window.editor.toPlainText(), sample.read_text(encoding="utf-8"))
                self.assertIn("greet", window.canvas.nodes)
                self.assertFalse(window.editor.acceptDrops())
            finally:
                _close(window)

    def test_editor_drop_does_not_load(self):
        with tempfile.TemporaryDirectory() as raw:
            sample = Path(raw) / "sample.py"
            sample.write_text(SAMPLE, encoding="utf-8")
            window = MainWindow()
            try:
                window.editor.setPlainText("stay")
                window.loaded_text = "stay"
                self.assertFalse(window.editor.acceptDrops())
                self.assertFalse(window.editor.event(_drop_event([sample])))
                self.assertEqual(window.editor.toPlainText(), "stay")
                self.assertEqual(window.canvas.nodes, {})
            finally:
                _close(window)

    def test_open_action_uses_system_open_shortcut_and_same_load_as_drop(self):
        with tempfile.TemporaryDirectory() as raw:
            sample = Path(raw) / "sample.py"
            sample.write_text(SAMPLE, encoding="utf-8")
            opened = MainWindow()
            dropped = MainWindow()
            try:
                actions = [action for action in opened.findChildren(QAction) if action.text() == "打开"]
                self.assertEqual(len(actions), 1)
                self.assertEqual(actions[0].shortcut(), QKeySequence(QKeySequence.StandardKey.Open))
                menus = [action.text() for action in opened.menuBar().actions()]
                self.assertIn("文件", menus)

                opened.editor.setPlainText("keep")
                opened._pick_open_path = lambda: ""
                actions[0].trigger()
                self.assertEqual(opened.editor.toPlainText(), "keep")

                opened.loaded_text = opened.editor.toPlainText()
                opened._pick_open_path = lambda: str(sample)
                actions[0].trigger()

                _drop(dropped.canvas.view, [sample])
                self.assertEqual(opened.editor.toPlainText(), dropped.editor.toPlainText())
                self.assertEqual(set(opened.canvas.nodes), set(dropped.canvas.nodes))
                self.assertIn("greet", opened.canvas.nodes)
                self.assertNotIn("greet_node", opened.canvas.nodes)
            finally:
                _close(opened)
                _close(dropped)


BACK = """
def auto_fix_node(state):
    return state

def verify_node(state):
    return state

builder = StateGraph(S)
builder.add_node("auto_fix", auto_fix_node)
builder.add_node("verify", verify_node)
builder.add_edge(START, "auto_fix")
builder.add_edge("auto_fix", "verify")
builder.add_edge("verify", "auto_fix")
builder.add_edge("verify", END)
graph = builder.compile()
"""


def _edge(window: MainWindow, source: str, target: str) -> EdgeItem:
    for item in window.canvas.scene.items():
        if isinstance(item, EdgeItem) and item.source.name == source and item.dest.name == target:
            return item
    raise AssertionError(f"missing edge {source} -> {target}")


def _curve_ends(edge: EdgeItem):
    path = edge.path()
    start = path.elementAt(0)
    end = None
    for index in range(path.elementCount()):
        element = path.elementAt(index)
        if element.type == QPainterPath.ElementType.CurveToDataElement:
            end = element
    return start, end


def _close_to(case: unittest.TestCase, element, point: QPointF) -> None:
    case.assertAlmostEqual(element.x, point.x())
    case.assertAlmostEqual(element.y, point.y())


class EdgeShapeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_downward_edge_uses_vertical_ports_and_conditional_is_dashed(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(CONDITIONAL, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                downward = _edge(window, "source", "other")
                start, end = _curve_ends(downward)
                _close_to(self, start, window.canvas.nodes["source"].port_bottom())
                _close_to(self, end, window.canvas.nodes["other"].port_top())
                self.assertEqual(downward.pen().style(), Qt.PenStyle.DashLine)
                labels = [child for child in downward.childItems() if isinstance(child, QGraphicsSimpleTextItem)]
                self.assertEqual([item.text() for item in labels], ["a"])
                plain = _edge(window, "START", "source")
                self.assertEqual(plain.pen().style(), Qt.PenStyle.SolidLine)
            finally:
                _close(window)

    def test_upward_edge_between_stacked_nodes_uses_vertical_ports(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(BACK, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                back = _edge(window, "verify", "auto_fix")
                self.assertGreater(window.canvas.nodes["verify"].pos().y(), window.canvas.nodes["auto_fix"].pos().y())
                start, end = _curve_ends(back)
                _close_to(self, start, window.canvas.nodes["verify"].port_top())
                _close_to(self, end, window.canvas.nodes["auto_fix"].port_bottom())
                down = _edge(window, "auto_fix", "verify")
                down_start, down_end = _curve_ends(down)
                _close_to(self, down_start, window.canvas.nodes["auto_fix"].port_bottom())
                _close_to(self, down_end, window.canvas.nodes["verify"].port_top())
            finally:
                _close(window)


class RelayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_relayout_without_a_graph_does_nothing(self):
        with tempfile.TemporaryDirectory() as raw:
            previous = Path.cwd()
            os.chdir(raw)
            window = MainWindow()
            try:
                window.relayout()
                self.assertIsNone(window.model)
                self.assertEqual(list(Path(raw).iterdir()), [])
            finally:
                os.chdir(previous)
                _close(window)

    def test_relayout_rewrites_saved_positions_without_touching_source(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(SAMPLE, encoding="utf-8")
            before = path.read_bytes()
            layout = path.parent / "layout.json"
            layout.write_text(
                '{"nodes": {"START": {"x": 50, "y": 80}, "greet": {"x": 3, "y": 4},'
                ' "process": {"x": 9, "y": 9}, "END": {"x": 1, "y": 2}}}\n',
                encoding="utf-8",
            )
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                self.assertIn("重新排列", [action.text() for action in window.findChildren(QAction)])
                self.assertEqual(window.canvas.nodes["START"].pos().x(), 50)
                self.assertEqual(window.canvas.nodes["START"].pos().y(), 80)
                editor_before = window.editor.toPlainText()
                window.relayout()
                names = [node.name for node in window.model.nodes]
                edges = [(edge.source, edge.target) for edge in window.model.edges]
                expected = default_positions(names, edges)
                for name, (x, y) in expected.items():
                    self.assertEqual(window.canvas.nodes[name].pos().x(), x)
                    self.assertEqual(window.canvas.nodes[name].pos().y(), y)
                stored = layout.read_text(encoding="utf-8")
                self.assertIn('"x": 0.0', stored)
                self.assertNotIn('"x": 50', stored)
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(window.editor.toPlainText(), editor_before)
            finally:
                _close(window)
