import ctypes
import json
import os
import sys
import tempfile
import time
import unittest
from ctypes import wintypes
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QProcess, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication, QGraphicsSceneMouseEvent, QLineEdit, QPushButton, QToolBar
from unittest.mock import patch

from graphcanvas.run_gates import ordinary_node_names
from graphcanvas.window import EdgeItem, MainWindow
from tests.test_runner import RAISE_GRAPH, RUN_GRAPH

ONLY_PROCESS = """from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class SimpleState(TypedDict):
    message: str
    processed: bool

def process_node(state: SimpleState) -> dict:
    return {"processed": True}

builder = StateGraph(SimpleState)
builder.add_node("process", process_node)
builder.add_edge(START, "process")
builder.add_edge("process", END)
graph = builder.compile()
"""

CONDITIONAL_RUN = """from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class SimpleState(TypedDict):
    message: str

def source_fn(state):
    return state

def other_fn(state):
    return {"message": "reached-other"}

def path(state):
    return "a"

builder = StateGraph(SimpleState)
builder.add_node("source", source_fn)
builder.add_node("other", other_fn)
builder.add_edge(START, "source")
builder.add_conditional_edges("source", path, {"a": "other"})
builder.add_edge("other", END)
graph = builder.compile()
if __name__ == "__main__":
    graph.invoke({"message": "x"})
"""

UNRECOGNIZED = "x = 1\n"

ARGV_WINDOW = """import json
import sys
from langgraph.graph import StateGraph, START, END

def node(state):
    return {}

builder = StateGraph(dict)
builder.add_node("n", node)
builder.add_edge(START, "n")
builder.add_edge("n", END)
graph = builder.compile()
if __name__ == "__main__":
    print("ARGV " + json.dumps(sys.argv, ensure_ascii=False), flush=True)
    graph.invoke({})
"""


def _window_argv(window: MainWindow) -> list:
    lines = [line for line in window.output_view.toPlainText().splitlines() if line.startswith("ARGV ")]
    if len(lines) != 1:
        raise AssertionError(window.output_view.toPlainText())
    return json.loads(lines[0][len("ARGV ") :])


def _press(item, button) -> None:
    event = QGraphicsSceneMouseEvent(QEvent.Type.GraphicsSceneMousePress)
    event.setButton(button)
    event.setButtons(button)
    event.setScenePos(item.mapToScene(item.boundingRect().center()))
    item.mousePressEvent(event)


def _wait(predicate, timeout: float = 25) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        QApplication.processEvents()
        if predicate():
            return True
        time.sleep(0.02)
    return False


def _close(window: MainWindow) -> None:
    window.loaded_text = window.editor.toPlainText()
    window.close()


def _main_toolbar(window: MainWindow) -> QToolBar:
    bars = [bar for bar in window.findChildren(QToolBar) if bar.windowTitle() == "main"]
    if len(bars) != 1:
        raise AssertionError(f"expected one main toolbar, found {len(bars)}")
    return bars[0]


def _debug_button(window: MainWindow, label: str) -> QPushButton:
    buttons = [button for button in window.findChildren(QPushButton) if button.text() == label]
    if len(buttons) != 1:
        raise AssertionError(f"expected one {label!r} button, found {len(buttons)}")
    return buttons[0]


def _widget_in(widget, ancestor) -> bool:
    parent = widget.parentWidget()
    while parent is not None:
        if parent is ancestor:
            return True
        parent = parent.parentWidget()
    return False


def _assert_only_run(test: unittest.TestCase, window: MainWindow) -> None:
    QApplication.processEvents()
    test.assertTrue(window.run_button.isVisible())
    test.assertFalse(window.step_button.isVisible())
    test.assertFalse(window.continue_button.isVisible())
    test.assertFalse(window.stop_button.isVisible())


def _assert_running_buttons(test: unittest.TestCase, window: MainWindow) -> None:
    QApplication.processEvents()
    test.assertFalse(window.run_button.isVisible())
    test.assertTrue(window.step_button.isVisible())
    test.assertTrue(window.continue_button.isVisible())
    test.assertTrue(window.stop_button.isVisible())


class BreakpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_right_click_toggles_without_moving_the_cursor_or_the_file(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            path = root / "graph.py"
            path.write_text(RUN_GRAPH, encoding="utf-8")
            other = root / "other.py"
            other.write_text(ONLY_PROCESS, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                before = path.read_bytes()
                greet = window.canvas.nodes["greet"]
                _press(greet, Qt.MouseButton.LeftButton)
                self.assertTrue(window.editor.extraSelections())
                window.editor.moveCursor(QTextCursor.MoveOperation.Start)
                position = window.editor.textCursor().position()
                _press(greet, Qt.MouseButton.RightButton)
                self.assertEqual(window.editor.textCursor().position(), position)
                self.assertTrue(window.editor.extraSelections())
                self.assertIn("greet", window.breakpoints)
                self.assertTrue(window.canvas.nodes["greet"].breakpoint)
                self.assertEqual(path.read_bytes(), before)
                _press(window.canvas.nodes["START"], Qt.MouseButton.RightButton)
                _press(window.canvas.nodes["END"], Qt.MouseButton.RightButton)
                self.assertNotIn("START", window.breakpoints)
                self.assertNotIn("END", window.breakpoints)
                window._show_model(window.model)
                self.assertTrue(window.canvas.nodes["greet"].breakpoint)
                window.editor.setPlainText(ONLY_PROCESS)
                self.assertTrue(window.save())
                self.assertNotIn("greet", window.breakpoints)
                window._toggle_breakpoint("process")
                self.assertIn("process", window.breakpoints)
                self.assertTrue(window.load_path(other))
                self.assertEqual(window.breakpoints, set())
            finally:
                _close(window)


class DebugButtonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_buttons_are_on_the_main_toolbar(self):
        window = MainWindow()
        try:
            bar = _main_toolbar(window)
            labels = [action.text() for action in bar.actions()]
            self.assertIn("保存", labels)
            self.assertIn("重新排列", labels)
            window.show()
            self._app.processEvents()
            run = _debug_button(window, "运行")
            for label in ("运行", "单步", "继续", "停止"):
                self.assertTrue(_widget_in(_debug_button(window, label), bar))
            self.assertLess(
                run.mapToGlobal(run.rect().center()).y(),
                window.canvas.mapToGlobal(window.canvas.rect().center()).y(),
            )
        finally:
            _close(window)

    def test_argument_field_stays_left_of_run(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(RUN_GRAPH, encoding="utf-8")
            window = MainWindow()
            try:
                self._show(window)
                edit = window.argument_edit
                self.assertIsInstance(edit, QLineEdit)
                self.assertEqual(edit.placeholderText(), "命令行参数")
                self.assertEqual(edit.maximumWidth(), 320)
                self.assertNotIn(edit, window._debug_actions)
                self.assertTrue(edit.isVisible())
                self.assertTrue(_widget_in(edit, _main_toolbar(window)))
                self.assertLess(
                    edit.mapToGlobal(edit.rect().center()).x(),
                    window.run_button.mapToGlobal(window.run_button.rect().center()).x(),
                )
                labels = [action.text() for action in _main_toolbar(window).actions()]
                self.assertIn("保存", labels)
                self.assertIn("深色背景", labels)
                edit.returnPressed.emit()
                self.assertEqual(window.statusBar().currentMessage(), "尚未打开文件")
                window.statusBar().clearMessage()
                window.run_button.click()
                self.assertEqual(window.statusBar().currentMessage(), "尚未打开文件")

                self.assertTrue(window.load_path(path))
                window._toggle_breakpoint("greet")
                window.run_graph()
                self.assertTrue(_wait(lambda: window._process_alive()))
                self.assertTrue(edit.isVisible())
                self.assertFalse(window.run_button.isVisible())
                _assert_running_buttons(self, window)
            finally:
                _close(window)

    def test_idle_shows_only_run(self):
        window = MainWindow()
        try:
            self._show(window)
            _assert_only_run(self, window)
            actions = {action.text(): action for action in _main_toolbar(window).actions()}
            self.assertTrue(actions["保存"].isVisible())
            self.assertTrue(actions["重新排列"].isVisible())
        finally:
            _close(window)

    def test_live_paused_finished_failed_stop_and_load(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            path = root / "graph.py"
            path.write_text(RUN_GRAPH, encoding="utf-8")
            other = root / "other.py"
            other.write_text(RUN_GRAPH, encoding="utf-8")
            broken = root / "broken.py"
            broken.write_text(RAISE_GRAPH, encoding="utf-8")
            window = MainWindow()
            try:
                self._show(window)
                self.assertTrue(window.load_path(path))
                window._toggle_breakpoint("greet")
                window.run_graph()
                self.assertTrue(_wait(lambda: window._process_alive()))
                _assert_running_buttons(self, window)
                actions = {action.text(): action for action in _main_toolbar(window).actions()}
                self.assertTrue(actions["保存"].isVisible())
                self.assertTrue(actions["重新排列"].isVisible())
                self.assertTrue(_wait(lambda: window.paused))
                _assert_running_buttons(self, window)
                window.stop_graph()
                self.assertFalse(window._process_alive())
                _assert_only_run(self, window)

                window.run_graph()
                self.assertTrue(_wait(lambda: window.paused and window._process_alive()))
                self.assertTrue(window.load_path(other))
                self.assertFalse(window._process_alive())
                _assert_only_run(self, window)

                self.assertTrue(window.load_path(path))
                window.run_graph()
                self.assertTrue(_wait(lambda: window._process_alive() and not window.paused and "运行结束" in window.statusBar().currentMessage()))
                _assert_running_buttons(self, window)
                window.stop_graph()
                _assert_only_run(self, window)

                self.assertTrue(window.load_path(broken))
                window.run_graph()
                self.assertTrue(_wait(lambda: window.proc is None and "运行失败" in window.statusBar().currentMessage()))
                _assert_only_run(self, window)
            finally:
                _close(window)

    def test_refused_start_keeps_only_run(self):
        with tempfile.TemporaryDirectory() as raw:
            plain = Path(raw) / "plain.py"
            plain.write_text(UNRECOGNIZED, encoding="utf-8")
            path = Path(raw) / "graph.py"
            path.write_text(RUN_GRAPH, encoding="utf-8")
            window = MainWindow()
            try:
                self._show(window)
                window.run_graph()
                self.assertIsNone(window.proc)
                _assert_only_run(self, window)
                self.assertTrue(window.load_path(plain))
                window.run_graph()
                self.assertIsNone(window.proc)
                _assert_only_run(self, window)
                self.assertTrue(window.load_path(path))
                window.editor.setPlainText(window.editor.toPlainText() + "# dirty\n")
                window._ask_save_or_cancel = lambda: "cancel"
                window.run_graph()
                self.assertIsNone(window.proc)
                _assert_only_run(self, window)
            finally:
                _close(window)

    def _show(self, window: MainWindow) -> None:
        window.show()
        self._app.processEvents()


class ArgumentRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def _open(self, window: MainWindow, path: Path) -> None:
        window.show()
        self._app.processEvents()
        self.assertTrue(window.load_path(path))

    def _finished(self, window: MainWindow) -> bool:
        return "运行结束" in window.statusBar().currentMessage() and "ARGV " in window.output_view.toPlainText()

    def test_blank_and_whitespace_leave_argv_unchanged(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(ARGV_WINDOW, encoding="utf-8")
            window = MainWindow()
            try:
                self._open(window, path)
                window.run_graph()
                self.assertTrue(_wait(lambda: self._finished(window)))
                blank = _window_argv(window)
                self.assertNotEqual(blank[0], str(path))
                self.assertNotIn("arguments", window.sent_commands[-1])
                window.argument_edit.setText(" \t ")
                window.run_graph()
                self.assertTrue(_wait(lambda: window.statusBar().currentMessage() == "正在运行" or self._finished(window)))
                self.assertTrue(_wait(lambda: self._finished(window)))
                self.assertEqual(_window_argv(window), blank)
                self.assertNotIn("arguments", window.sent_commands[-1])
            finally:
                _close(window)

    def test_quoted_text_is_sent_as_argv(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(ARGV_WINDOW, encoding="utf-8")
            window = MainWindow()
            try:
                self._open(window, path)
                window.argument_edit.setText('alpha "beta gamma"')
                window.run_graph()
                self.assertTrue(_wait(lambda: self._finished(window)))
                self.assertEqual(_window_argv(window), [str(path), "alpha", "beta gamma"])
                self.assertEqual(window.sent_commands[-1]["arguments"], ["alpha", "beta gamma"])
            finally:
                _close(window)

    def test_unclosed_quote_does_not_start(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(ARGV_WINDOW, encoding="utf-8")
            window = MainWindow()
            try:
                self._open(window, path)
                window.argument_edit.setText('"alpha')
                window.run_graph()
                QApplication.processEvents()
                self.assertIsNone(window.proc)
                self.assertEqual(window.sent_commands, [])
                _assert_only_run(self, window)
                self.assertIn("引号没有成对", window.statusBar().currentMessage())
            finally:
                _close(window)

    def test_step_keeps_the_argv_from_startup(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(ARGV_WINDOW, encoding="utf-8")
            window = MainWindow()
            try:
                self._open(window, path)
                window.argument_edit.setText("alpha")
                window._toggle_breakpoint("n")
                window.run_graph()
                self.assertTrue(_wait(lambda: window.paused and window._process_alive() and "ARGV " in window.output_view.toPlainText()))
                printed = _window_argv(window)
                pid = int(window.proc.processId())
                window.argument_edit.setText("changed")
                window.step_graph()
                self.assertTrue(_wait(lambda: self._finished(window)))
                self.assertEqual(_window_argv(window), printed)
                self.assertEqual(int(window.proc.processId()), pid)
                resume = [command for command in window.sent_commands if command.get("cmd") == "resume"]
                self.assertEqual(resume, [{"cmd": "resume", "interrupt_before": ["n"]}])
            finally:
                _close(window)


class ArgumentFieldLifetimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_switching_files_clears_and_the_same_path_keeps_text(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            path = root / "graph.py"
            other = root / "other.py"
            path.write_text(ARGV_WINDOW, encoding="utf-8")
            other.write_text(ARGV_WINDOW, encoding="utf-8")
            window = MainWindow()
            try:
                window.show()
                self._app.processEvents()
                self.assertEqual(window.argument_edit.text(), "")
                self.assertFalse((root / "layout.json").exists())
                self.assertTrue(window.load_path(path))
                window.argument_edit.setText("alpha")
                self.assertTrue(window.load_path(path))
                self.assertEqual(window.argument_edit.text(), "alpha")
                self.assertEqual(window.source_path, path)
                self.assertTrue(window.load_path(other))
                self.assertEqual(window.argument_edit.text(), "")
                self.assertEqual(window.source_path, other)
            finally:
                _close(window)

    def test_cancelled_load_and_read_failure_keep_the_text(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            path = root / "graph.py"
            other = root / "other.py"
            bad = root / "bad.py"
            path.write_text(ARGV_WINDOW, encoding="utf-8")
            other.write_text(ARGV_WINDOW, encoding="utf-8")
            bad.write_bytes(b"\xff")
            window = MainWindow()
            try:
                window.show()
                self.assertTrue(window.load_path(path))
                window.editor.setPlainText(window.editor.toPlainText() + "# dirty\n")
                window.argument_edit.setText("alpha")
                window._ask_unsaved = lambda: "cancel"
                self.assertFalse(window.load_path(other))
                self.assertEqual(window.argument_edit.text(), "alpha")
                self.assertEqual(window.source_path, path)
                window.editor.setPlainText(window.loaded_text)
                self.assertFalse(window.load_path(bad))
                self.assertEqual(window.argument_edit.text(), "alpha")
                self.assertEqual(window.source_path, path)
                self.assertFalse((root / "layout.json").exists())
            finally:
                _close(window)


class RefuseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_buttons_and_read_only_views_exist(self):
        window = MainWindow()
        try:
            window.show()
            self._app.processEvents()
            _assert_only_run(self, window)
            self.assertTrue(window.output_view.isReadOnly())
            self.assertFalse(hasattr(window, "initial_state"))
            self.assertFalse(hasattr(window, "state_view"))
            self.assertFalse(window.editor.isReadOnly())
            self.assertEqual(window.clear_output_button.text(), "清空")
        finally:
            _close(window)

    def test_clear_button_empties_the_log(self):
        window = MainWindow()
        try:
            window.output_view.setPlainText("旧消息")
            window.clear_output_button.click()
            self.assertEqual(window.output_view.toPlainText(), "")
        finally:
            _close(window)

    def test_run_clears_the_log_only_when_it_starts(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(RUN_GRAPH, encoding="utf-8")
            window = MainWindow()
            try:
                window.output_view.setPlainText("旧消息")
                window.run_graph()
                self.assertIn("旧消息", window.output_view.toPlainText())
                self.assertTrue(window.load_path(path))
                window.output_view.setPlainText("旧消息")
                window.run_graph()
                self.assertNotIn("旧消息", window.output_view.toPlainText())
            finally:
                _close(window)

    def test_no_file_and_unrecognized_graph_do_not_start(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "plain.py"
            path.write_text(UNRECOGNIZED, encoding="utf-8")
            window = MainWindow()
            try:
                window.run_graph()
                self.assertIn("尚未打开文件", window.statusBar().currentMessage())
                self.assertIsNone(window.proc)
                self.assertTrue(window.load_path(path))
                window.run_graph()
                self.assertIn("无法识别构建器", window.statusBar().currentMessage())
                self.assertIsNone(window.proc)
                self.assertEqual(window.sent_commands, [])
            finally:
                _close(window)

    def test_invalid_json_and_frozen_launch_do_not_start(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(RUN_GRAPH, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                window._choice_override = Path(raw) / "no-choice.json"
                with patch("graphcanvas.window.packaged_launch", return_value=True), patch(
                    "graphcanvas.window.QProcess.start",
                    return_value=None,
                ):
                    window.run_graph()
                bundled = Path(sys.executable).resolve().parent / "python" / "python.exe"
                self.assertEqual(Path(window.launch_args[0]), bundled.resolve())
                self.assertEqual(window.launch_args[1:], ["-m", "graphcanvas.runner"])
                self.assertNotIn("--runner", window.launch_args)
                self.assertNotIn("PYTHONHOME", {key.upper() for key in window.launch_env})
            finally:
                _close(window)

    def test_cancel_or_failed_save_does_not_run_and_successful_save_does(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(RUN_GRAPH, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                original = path.read_bytes()
                window.editor.setPlainText(window.editor.toPlainText() + "# dirty\n")
                window._ask_save_or_cancel = lambda: "cancel"
                window.run_graph()
                self.assertEqual(path.read_bytes(), original)
                self.assertIsNone(window.proc)
                window._ask_save_or_cancel = lambda: "save"
                with patch("graphcanvas.window.atomic_write_text", side_effect=OSError("disk")):
                    window.run_graph()
                self.assertEqual(path.read_bytes(), original)
                self.assertIsNone(window.proc)
                window.run_graph()
                self.assertIn("# dirty", path.read_text(encoding="utf-8"))
                self.assertTrue(_wait(lambda: window.proc is not None))
                self.assertTrue(window.sent_commands)
                self.assertEqual(window.sent_commands[-1]["cmd"], "start")
            finally:
                _close(window)


class SessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def _open(self, root: Path) -> MainWindow:
        path = root / "graph.py"
        path.write_text(RUN_GRAPH, encoding="utf-8")
        window = MainWindow()
        window.show()
        self.assertTrue(window.load_path(path))
        return window

    def test_run_to_end_keeps_prints_out_of_the_editor(self):
        with tempfile.TemporaryDirectory() as raw:
            window = self._open(Path(raw))
            try:
                window.run_graph()
                self.assertTrue(
                    _wait(
                        lambda: "进入 greet" in window.output_view.toPlainText()
                        and "GREET-RAN" in window.output_view.toPlainText()
                        and not any(item.pending for item in window.canvas.nodes.values())
                    ),
                    window.output_view.toPlainText(),
                )
                self.assertEqual(window.editor.toPlainText(), (Path(raw) / "graph.py").read_text(encoding="utf-8"))
                self.assertFalse(any(item.pending for item in window.canvas.nodes.values()))
                self.assertTrue(window.isVisible())
            finally:
                _close(window)

    def test_breakpoint_stop_load_and_close_end_the_process(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            window = self._open(root)
            try:
                window._toggle_breakpoint("greet")
                window.run_graph()
                self.assertTrue(
                    _wait(lambda: window.canvas.nodes["greet"].pending and "进入 greet" in window.output_view.toPlainText()),
                    window.output_view.toPlainText(),
                )
                self.assertNotIn("GREET-RAN", window.output_view.toPlainText())
                proc = window.proc
                window.stop_graph()
                self.assertEqual(proc.state(), QProcess.ProcessState.NotRunning)
                self.assertIsNone(window.proc)
                self.assertFalse(window.canvas.nodes["greet"].pending)
                self.assertTrue(window.isVisible())
                window.run_graph()
                self.assertTrue(_wait(lambda: window.paused))
                proc = window.proc
                other = root / "other.py"
                other.write_text(ONLY_PROCESS, encoding="utf-8")
                self.assertTrue(window.load_path(other))
                self.assertEqual(proc.state(), QProcess.ProcessState.NotRunning)
                self.assertIsNone(window.proc)
                window.load_path(root / "graph.py")
                window._toggle_breakpoint("greet")
                window.run_graph()
                self.assertTrue(_wait(lambda: window.paused))
                proc = window.proc
                window.loaded_text = window.editor.toPlainText()
                window.close()
                self.assertEqual(proc.state(), QProcess.ProcessState.NotRunning)
            finally:
                if window.isVisible():
                    _close(window)


class ResumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_continue_does_nothing_until_paused(self):
        window = MainWindow()
        try:
            window.continue_graph()
            window.step_graph()
            self.assertEqual(window.sent_commands, [])
        finally:
            _close(window)

    def test_step_and_continue_ignore_the_state_view(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(RUN_GRAPH, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                names = ordinary_node_names([node.name for node in window.model.nodes])
                window._toggle_breakpoint("greet")
                window.run_graph()
                self.assertTrue(_wait(lambda: window.paused and window.canvas.nodes["greet"].pending))
                self.assertEqual(window.sent_commands[-1]["cmd"], "start")
                self.assertNotIn("state", window.sent_commands[-1])
                self.assertEqual(window.sent_commands[-1]["interrupt_before"], ["greet"])
                window.breakpoints.clear()
                window.output_view.setPlainText("hacked")
                window.step_graph()
                command = window.sent_commands[-1]
                self.assertEqual(command["cmd"], "resume")
                self.assertEqual(command["interrupt_before"], names)
                self.assertNotIn("state", command)
                self.assertNotIn("hacked", json.dumps(command, ensure_ascii=False))
                self.assertTrue(_wait(lambda: window.canvas.nodes["process"].pending))
                window.continue_graph()
                done = window.sent_commands[-1]
                self.assertEqual(done["cmd"], "resume")
                self.assertEqual(done["interrupt_before"], [])
                self.assertNotIn("hacked", json.dumps(done, ensure_ascii=False))
                self.assertTrue(_wait(lambda: not window.paused and "运行结束" in window.statusBar().currentMessage()))
            finally:
                _close(window)

    def test_step_does_not_replace_a_live_run(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(RUN_GRAPH, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                window._toggle_breakpoint("greet")
                window.run_graph()
                self.assertTrue(_wait(lambda: window.paused and window._process_alive()))
                proc = window.proc
                sent = len(window.sent_commands)
                window.paused = False
                window.step_graph()
                self.assertIs(window.proc, proc)
                self.assertEqual(len(window.sent_commands), sent)
            finally:
                _close(window)

    def test_run_does_not_draw_conditional_targets(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(CONDITIONAL_RUN, encoding="utf-8")
            before = path.read_bytes()
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                edges = [(edge.source, edge.target) for edge in window.model.edges]
                count = sum(isinstance(item, EdgeItem) for item in window.canvas.scene.items())
                self.assertIn(("source", "other"), edges)
                window.run_graph()
                self.assertTrue(
                    _wait(lambda: "进入 other" in window.output_view.toPlainText()),
                    window.output_view.toPlainText(),
                )
                self.assertEqual([(edge.source, edge.target) for edge in window.model.edges], edges)
                self.assertEqual(sum(isinstance(item, EdgeItem) for item in window.canvas.scene.items()), count)
                self.assertEqual(path.read_bytes(), before)
            finally:
                _close(window)


_STILL_ACTIVE = 259
_JOB_PROCESS_ID_LIST = 3


class _ProcessIdList(ctypes.Structure):
    _fields_ = [
        ("NumberOfAssignedProcesses", wintypes.DWORD),
        ("NumberOfProcessIdsInList", wintypes.DWORD),
        ("ProcessIdList", ctypes.c_size_t * 8),
    ]


def _process_exit_code(pid: int) -> int | None:
    """打不开这个进程号时返回 None。259 表示进程还在跑。"""
    if pid <= 0 or os.name != "nt":
        return None
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel.GetExitCodeProcess.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return None
    code = wintypes.DWORD()
    ok = kernel.GetExitCodeProcess(handle, ctypes.byref(code))
    kernel.CloseHandle(handle)
    if not ok:
        return None
    return int(code.value)


def _job_contains(job, pid: int) -> bool:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.QueryInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.LPVOID,
    ]
    kernel.QueryInformationJobObject.restype = wintypes.BOOL
    info = _ProcessIdList()
    if not kernel.QueryInformationJobObject(
        job._handle, _JOB_PROCESS_ID_LIST, ctypes.byref(info), ctypes.sizeof(info), None
    ):
        return False
    count = int(info.NumberOfProcessIdsInList)
    return pid in [int(info.ProcessIdList[index]) for index in range(count)]


class RunnerLifetimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def _running_window(self, root: Path) -> tuple[MainWindow, int]:
        root.mkdir(parents=True, exist_ok=True)
        path = root / "graph.py"
        path.write_text(RUN_GRAPH, encoding="utf-8")
        window = MainWindow()
        window.show()
        self.assertTrue(window.load_path(path))
        window._toggle_breakpoint("greet")
        window.run_graph()
        self.assertTrue(
            _wait(lambda: window.paused and window.proc is not None and int(window.proc.processId()) > 0),
            window.output_view.toPlainText() + window.statusBar().currentMessage(),
        )
        pid = int(window.proc.processId())
        self.assertEqual(_process_exit_code(pid), _STILL_ACTIVE)
        self.assertTrue(_job_contains(window._job, pid), window.statusBar().currentMessage())
        return window, pid

    def test_close_removes_the_runner_pid(self):
        with tempfile.TemporaryDirectory() as raw:
            window, pid = self._running_window(Path(raw))
            try:
                killed = []
                proc = window.proc
                kill = proc.kill

                def _kill():
                    killed.append(pid)
                    return kill()

                proc.kill = _kill
                window.loaded_text = window.editor.toPlainText()
                window.close()
                self.assertEqual(killed, [pid])
                self.assertTrue(_wait(lambda: _process_exit_code(pid) is None, timeout=5), _process_exit_code(pid))
            finally:
                if window.isVisible():
                    _close(window)

    def test_cancel_unsaved_close_leaves_the_runner(self):
        with tempfile.TemporaryDirectory() as raw:
            window, pid = self._running_window(Path(raw))
            try:
                window.editor.setPlainText(window.editor.toPlainText() + "\n# dirty\n")
                window._ask_unsaved = lambda: "cancel"
                window.close()
                deadline = time.time() + 0.6
                while time.time() < deadline:
                    QApplication.processEvents()
                    self.assertTrue(window.isVisible())
                    self.assertEqual(_process_exit_code(pid), _STILL_ACTIVE)
                    time.sleep(0.05)
                self.assertIsNotNone(window._job)
                self.assertTrue(window._job._handle)
            finally:
                _close(window)

    def test_closing_one_window_leaves_the_other_runner(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            first, first_pid = self._running_window(root / "a")
            second, second_pid = self._running_window(root / "b")
            try:
                self.assertNotEqual(first_pid, second_pid)
                self.assertTrue(_job_contains(second._job, second_pid))
                first.loaded_text = first.editor.toPlainText()
                first.close()
                self.assertTrue(_wait(lambda: _process_exit_code(first_pid) is None, timeout=5))
                self.assertTrue(second.isVisible())
                self.assertEqual(_process_exit_code(second_pid), _STILL_ACTIVE)
                self.assertTrue(_job_contains(second._job, second_pid))
            finally:
                if first.isVisible():
                    _close(first)
                if second.isVisible():
                    _close(second)


def _menu_action(window: MainWindow, text: str):
    for top in window.menuBar().actions():
        menu = top.menu()
        if menu is None:
            continue
        for action in menu.actions():
            if action.text() == text:
                return action
    raise AssertionError(text)


class InterpreterMenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_cancel_or_failed_probe_keeps_the_choice_file(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            record = root / "interpreter.json"
            record.write_text("keep-me\n", encoding="utf-8")
            window = MainWindow()
            window._choice_override = record
            try:
                window._ask_interpreter_choice = lambda: "cancel"
                _menu_action(window, "解释器").trigger()
                self.assertEqual(record.read_text(encoding="utf-8"), "keep-me\n")
                window._ask_interpreter_choice = lambda: "browse"
                window._ask_python_file = lambda: str(root / "missing.exe")
                _menu_action(window, "解释器").trigger()
                self.assertEqual(record.read_text(encoding="utf-8"), "keep-me\n")
                self.assertIn("无法作为 Python 启动", window.statusBar().currentMessage())
                self.assertIsNone(window.proc)
            finally:
                _close(window)

    def test_restore_default_removes_the_choice_file(self):
        with tempfile.TemporaryDirectory() as raw:
            record = Path(raw) / "interpreter.json"
            record.write_text("keep-me\n", encoding="utf-8")
            window = MainWindow()
            window._choice_override = record
            try:
                window._ask_interpreter_choice = lambda: "default"
                _menu_action(window, "解释器").trigger()
                self.assertFalse(record.exists())
                self.assertIn("默认", window.statusBar().currentMessage())
            finally:
                _close(window)


class InstallMenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_install_while_running_does_not_run_pip_or_edit_source(self):
        window = MainWindow()
        window.show()
        proc = QProcess()
        window.proc = proc
        window.launch_args = [r"C:\old\python.exe", "-m", "graphcanvas.runner"]
        window.editor.setPlainText("source stays")
        window.output_view.setPlainText("已有输出")
        window._message_action.setChecked(False)
        try:
            with patch.object(window, "_process_alive", return_value=True), patch.object(
                QProcess, "start", side_effect=AssertionError("不应启动 pip")
            ):
                window.install_edit.setText("numpy")
                window.install_button.click()
            self.assertIn("未执行", window.output_view.toPlainText())
            self.assertIn("已有输出", window.output_view.toPlainText())
            self.assertTrue(window._message_action.isChecked())
            self.assertEqual(window.editor.toPlainText(), "source stays")
            self.assertEqual(window.launch_args, [r"C:\old\python.exe", "-m", "graphcanvas.runner"])
            self.assertIs(window.proc, proc)
        finally:
            window.proc = None
            _close(window)

    def test_blank_input_installs_nothing(self):
        window = MainWindow()
        window.show()
        window.output_view.setPlainText("已有")
        window._message_action.setChecked(False)
        try:
            with patch.object(QProcess, "start", side_effect=AssertionError("不应启动 pip")):
                window.install_edit.setText("   ")
                window.install_button.click()
                window.install_edit.returnPressed.emit()
            self.assertEqual(window.output_view.toPlainText(), "已有")
            self.assertFalse(window._message_action.isChecked())
        finally:
            _close(window)

    def test_requirement_with_spaces_is_one_argument(self):
        window = MainWindow()
        calls: list[tuple] = []

        def capture(proc, program, arguments=None, *args):
            calls.append((program, [] if arguments is None else list(arguments)))

        try:
            window.install_edit.setText("numpy==1.26 && calc")
            with patch.object(QProcess, "start", capture):
                window.install_edit.returnPressed.emit()
            self.assertEqual(len(calls), 1)
            program, arguments = calls[0]
            self.assertIsInstance(program, str)
            self.assertEqual(arguments[:3], ["-m", "pip", "install"])
            self.assertEqual(arguments[-1], "numpy==1.26 && calc")
            self.assertNotIn("&&", program)
        finally:
            window._stop_install()
            _close(window)

    def test_closing_the_strip_does_not_stop_install(self):
        window = MainWindow()
        window.show()
        proc = QProcess()
        proc.start(sys.executable, ["-c", "import time; time.sleep(30)"])
        self.assertTrue(proc.waitForStarted(5000))
        window._install_proc = proc
        try:
            window._install_action.setChecked(False)
            self.assertEqual(proc.state(), QProcess.ProcessState.Running)
            self.assertFalse(window.install_strip.isVisible())
            window.loaded_text = window.editor.toPlainText()
            window.close()
            self.assertEqual(proc.state(), QProcess.ProcessState.NotRunning)
        finally:
            if proc.state() != QProcess.ProcessState.NotRunning:
                proc.kill()
                proc.waitForFinished(1000)
            if window.isVisible():
                _close(window)
