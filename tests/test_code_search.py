import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeySequence, QTextCursor
from PySide6.QtWidgets import QApplication

from graphcanvas.window import DARK_BG, DARK_TEXT, MainWindow
from tests.fixtures import SAMPLE


def _close(window: MainWindow) -> None:
    window.loaded_text = window.editor.toPlainText()
    window.close()


def _menu(window: MainWindow, title: str):
    for action in window.menuBar().actions():
        if action.text() == title:
            menu = action.menu()
            if menu is not None:
                return menu
    raise AssertionError(title)


def _action(window: MainWindow, menu_title: str, text: str):
    for action in _menu(window, menu_title).actions():
        if action.text() == text:
            return action
    raise AssertionError(text)


def _select(window: MainWindow, text: str, start: int = 0) -> None:
    source = window.editor.toPlainText()
    index = source.find(text, start)
    if index < 0:
        raise AssertionError(text)
    cursor = window.editor.textCursor()
    cursor.setPosition(index)
    cursor.setPosition(index + len(text), QTextCursor.MoveMode.KeepAnchor)
    window.editor.setTextCursor(cursor)


def _place(window: MainWindow, position: int) -> None:
    cursor = window.editor.textCursor()
    cursor.setPosition(position)
    window.editor.setTextCursor(cursor)


def _selected(window: MainWindow) -> str:
    return window.editor.textCursor().selectedText().replace(" ", "\n")


def _trigger(action) -> None:
    action.trigger()
    QApplication.instance().processEvents()


class FindBarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_bar_starts_hidden_and_sits_above_the_editor(self):
        window = MainWindow()
        window.resize(1200, 720)
        window.show()
        self._app.processEvents()
        try:
            self.assertFalse(window.find_bar.isVisible())
            window.find_bar.show()
            self._app.processEvents()
            self.assertLess(window.find_bar.geometry().bottom(), window.editor.geometry().top())
            canvas_top = window.canvas.mapToGlobal(window.canvas.rect().topLeft())
            find_top = window.find_bar.mapToGlobal(window.find_bar.rect().topLeft())
            self.assertGreaterEqual(find_top.x(), canvas_top.x() + window.canvas.width())
        finally:
            _close(window)

    def test_edit_menu_lists_find_and_find_next(self):
        window = MainWindow()
        try:
            find = _action(window, "编辑", "查找")
            nxt = _action(window, "编辑", "查找下一个")
            prev = _action(window, "编辑", "查找上一个")
            self.assertEqual(find.shortcut(), QKeySequence(QKeySequence.StandardKey.Find))
            self.assertEqual(nxt.shortcut(), QKeySequence(Qt.Key.Key_F3))
            self.assertEqual(prev.shortcut(), QKeySequence("Shift+F3"))
            self.assertEqual(find.shortcutContext(), Qt.ShortcutContext.WindowShortcut)
            self.assertEqual(nxt.shortcutContext(), Qt.ShortcutContext.WindowShortcut)
            self.assertEqual(prev.shortcutContext(), Qt.ShortcutContext.WindowShortcut)
        finally:
            _close(window)

    def test_ctrl_f_copies_selection_without_moving_it(self):
        window = MainWindow()
        window.show()
        self._app.processEvents()
        try:
            window.editor.setPlainText(SAMPLE)
            _select(window, "greet")
            before = window.editor.textCursor().selectionStart()
            _trigger(_action(window, "编辑", "查找"))
            self.assertTrue(window.find_bar.isVisible())
            self.assertIs(self._app.focusWidget(), window.find_edit)
            self.assertEqual(window.find_edit.text(), "greet")
            self.assertEqual(_selected(window), "greet")
            self.assertEqual(window.editor.textCursor().selectionStart(), before)
        finally:
            _close(window)

    def test_escape_only_hides_the_bar(self):
        window = MainWindow()
        try:
            window.editor.setPlainText(SAMPLE)
            _select(window, "greet")
            window.show_find_bar()
            cursor = window.editor.textCursor()
            hide = next(
                action
                for action in window.actions()
                if action.shortcut() == QKeySequence(Qt.Key.Key_Escape)
            )
            _trigger(hide)
            self.assertFalse(window.find_bar.isVisible())
            self.assertEqual(window.editor.toPlainText(), SAMPLE)
            after = window.editor.textCursor()
            self.assertEqual(after.position(), cursor.position())
            self.assertEqual(after.selectionStart(), cursor.selectionStart())
            self.assertEqual(after.selectionEnd(), cursor.selectionEnd())
        finally:
            _close(window)

    def test_find_bar_follows_the_editor_colors(self):
        window = MainWindow()
        try:
            self.assertIn(DARK_BG, window.find_bar.styleSheet().lower())
            self.assertIn(DARK_TEXT, window.find_bar.styleSheet().lower())
            window.theme_action.setChecked(False)
            window.show_find_bar()
            sheet = window.find_bar.styleSheet().lower()
            self.assertNotIn(DARK_BG, sheet)
            self.assertNotIn("#000000", sheet)
        finally:
            _close(window)


class FindNextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_f3_replaces_the_query_with_the_selection(self):
        window = MainWindow()
        window.show()
        self._app.processEvents()
        try:
            window.editor.setPlainText("old next next")
            window.find_edit.setText("old")
            _select(window, "next")
            _trigger(_action(window, "编辑", "查找下一个"))
            self.assertTrue(window.find_bar.isVisible())
            self.assertEqual(window.find_edit.text(), "next")
            self.assertEqual(_selected(window), "next")
            self.assertEqual(window.editor.textCursor().selectionStart(), len("old next "))
        finally:
            _close(window)

    def test_f3_without_selection_uses_the_bar(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("greet greet")
            window.find_edit.setText("greet")
            _place(window, 0)
            window.find_next_from_selection()
            self.assertEqual(window.editor.textCursor().selectionStart(), 0)
            self.assertEqual(_selected(window), "greet")
        finally:
            _close(window)

    def test_f3_does_nothing_without_a_query(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("greet")
            _place(window, 2)
            window.find_next_from_selection()
            self.assertEqual(window.editor.textCursor().position(), 2)
            self.assertFalse(window.editor.textCursor().hasSelection())
        finally:
            _close(window)

    def test_empty_bar_does_not_consume_the_selection(self):
        window = MainWindow()
        try:
            window.editor.setPlainText(SAMPLE)
            _select(window, "greet")
            window.find_next_from_bar()
            self.assertEqual(_selected(window), "greet")
            self.assertEqual(window.find_edit.text(), "")
        finally:
            _close(window)

    def test_next_starts_after_the_selection(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("aa aa")
            window.find_edit.setText("aa")
            _select(window, "aa")
            window.find_next_button.click()
            self.assertEqual(window.editor.textCursor().selectionStart(), 3)
        finally:
            _close(window)

    def test_enter_matches_the_button(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("greet greet")
            window.find_edit.setText("greet")
            _place(window, 0)
            window.find_edit.returnPressed.emit()
            by_enter = (
                window.editor.textCursor().selectionStart(),
                window.editor.textCursor().selectionEnd(),
            )
            window.editor.setPlainText("greet greet")
            _place(window, 0)
            window.find_next_from_bar()
            self.assertEqual(
                (window.editor.textCursor().selectionStart(), window.editor.textCursor().selectionEnd()),
                by_enter,
            )
        finally:
            _close(window)

    def test_case_and_a_dot_are_literal(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("Name nameX")
            window.find_edit.setText("name.")
            _place(window, 0)
            window.find_next_from_bar()
            self.assertEqual(window.editor.textCursor().position(), 0)
            self.assertFalse(window.editor.textCursor().hasSelection())
        finally:
            _close(window)

    def test_cursor_already_at_a_match_selects_it(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("xx greet")
            window.find_edit.setText("greet")
            _place(window, 3)
            window.find_next_from_selection()
            self.assertEqual(window.editor.textCursor().selectionStart(), 3)
            self.assertEqual(_selected(window), "greet")
        finally:
            _close(window)

    def test_search_wraps_to_the_start(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("greet\n\ngreet")
            _select(window, "greet", 6)
            window.find_next_from_selection()
            self.assertEqual(window.editor.textCursor().selectionStart(), 0)
            self.assertEqual(window.statusBar().currentMessage(), "已从开头继续查找")
        finally:
            _close(window)

    def test_a_miss_keeps_the_cursor(self):
        window = MainWindow()
        try:
            window.editor.setPlainText(SAMPLE)
            _select(window, "greet")
            before = window.editor.textCursor()
            window.find_edit.setText("missing")
            window.find_next_from_bar()
            after = window.editor.textCursor()
            self.assertEqual(after.selectionStart(), before.selectionStart())
            self.assertEqual(after.selectionEnd(), before.selectionEnd())
            self.assertEqual(window.statusBar().currentMessage(), "未找到")
        finally:
            _close(window)

    def test_a_forward_hit_clears_only_the_find_status(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("greet")
            window.statusBar().showMessage("未找到")
            window.find_edit.setText("greet")
            _place(window, 0)
            window.find_next_from_bar()
            self.assertEqual(window.statusBar().currentMessage(), "")
            window.editor.setPlainText("greet greet")
            window.statusBar().showMessage("保存失败")
            _select(window, "greet")
            window.find_next_from_bar()
            self.assertEqual(window.statusBar().currentMessage(), "保存失败")
        finally:
            _close(window)

    def test_finding_does_not_edit_the_buffer(self):
        window = MainWindow()
        try:
            window.editor.setPlainText(SAMPLE)
            window.editor.document().setModified(False)
            window.find_edit.setText("greet")
            _place(window, 0)
            window.find_next_from_bar()
            self.assertEqual(window.editor.toPlainText(), SAMPLE)
            self.assertFalse(window.editor.document().isModified())
        finally:
            _close(window)

    def test_a_hit_drops_the_function_mark(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(SAMPLE, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                window.canvas.notify_click("greet")
                self.assertTrue(window.editor.extraSelections())
                window.find_edit.setText("return")
                window.find_next_from_bar()
                self.assertEqual(window.editor.extraSelections(), [])
                window.theme_action.setChecked(False)
                window.theme_action.setChecked(True)
                self.assertEqual(window.editor.extraSelections(), [])
            finally:
                _close(window)

    def test_a_miss_keeps_the_function_mark(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(SAMPLE, encoding="utf-8")
            window = MainWindow()
            try:
                self.assertTrue(window.load_path(path))
                window.canvas.notify_click("greet")
                span = (
                    window.editor.textCursor().selectionStart(),
                    window.editor.textCursor().selectionEnd(),
                )
                window.find_edit.setText("missing")
                window.find_next_from_bar()
                self.assertTrue(window.editor.extraSelections())
                cursor = window.editor.textCursor()
                self.assertGreaterEqual(cursor.position(), span[0])
                self.assertLessEqual(cursor.position(), span[1])
            finally:
                _close(window)

    def test_two_lines_match_with_the_same_break(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("alpha\nbeta\n\nalpha\nbeta")
            _select(window, "alpha\nbeta")
            window.find_next_from_selection()
            self.assertIn("\n", window.find_edit.text())
            self.assertEqual(_selected(window), "alpha\nbeta")
            self.assertEqual(window.editor.textCursor().selectionStart(), len("alpha\nbeta\n\n"))
        finally:
            _close(window)

    def test_the_message_bar_is_not_searched(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("source")
            window.output_view.setPlainText("only-here")
            _place(window, 0)
            window.find_edit.setText("only-here")
            window.find_next_from_bar()
            self.assertEqual(window.editor.textCursor().position(), 0)
            self.assertFalse(window.editor.textCursor().hasSelection())
            self.assertEqual(window.output_view.toPlainText(), "only-here")
        finally:
            _close(window)

    def test_shift_f3_selects_the_previous_match(self):
        window = MainWindow()
        window.show()
        self._app.processEvents()
        try:
            window.editor.setPlainText("aa aa aa")
            window.find_edit.setText("old")
            _select(window, "aa", 3)
            _trigger(_action(window, "编辑", "查找上一个"))
            self.assertTrue(window.find_bar.isVisible())
            self.assertEqual(window.find_edit.text(), "aa")
            self.assertEqual(window.editor.textCursor().selectionStart(), 0)
            self.assertEqual(_selected(window), "aa")
        finally:
            _close(window)

    def test_shift_f3_without_selection_uses_the_bar(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("aa aa aa")
            window.find_edit.setText("aa")
            _place(window, 8)
            window.find_previous_from_selection()
            self.assertEqual(window.editor.textCursor().selectionStart(), 6)
        finally:
            _close(window)

    def test_shift_f3_wraps_to_the_end(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("aa xx aa")
            window.find_edit.setText("aa")
            _place(window, 0)
            window.find_previous_from_selection()
            self.assertEqual(window.editor.textCursor().selectionStart(), len("aa xx "))
            self.assertEqual(window.statusBar().currentMessage(), "已从末尾继续查找")
        finally:
            _close(window)

    def test_shift_f3_on_the_only_match_wraps_to_itself(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("xx aa yy")
            _select(window, "aa")
            window.find_previous_from_selection()
            self.assertEqual(_selected(window), "aa")
            self.assertEqual(window.statusBar().currentMessage(), "已从末尾继续查找")
        finally:
            _close(window)

    def test_a_backward_miss_keeps_the_cursor(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("aa")
            _place(window, 1)
            window.find_edit.setText("missing")
            window.find_previous_from_selection()
            self.assertEqual(window.editor.textCursor().position(), 1)
            self.assertFalse(window.editor.textCursor().hasSelection())
            self.assertEqual(window.statusBar().currentMessage(), "未找到")
        finally:
            _close(window)

    def test_a_forward_hit_clears_the_backward_wrap_message(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("aa xx aa")
            window.statusBar().showMessage("已从末尾继续查找")
            window.find_edit.setText("aa")
            _place(window, 0)
            window.find_next_from_bar()
            self.assertEqual(window.statusBar().currentMessage(), "")
        finally:
            _close(window)

    def test_shift_f3_matches_two_lines_backward(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("alpha\nbeta\n\nalpha\nbeta")
            _select(window, "alpha\nbeta", len("alpha\nbeta\n\n"))
            window.find_previous_from_selection()
            self.assertEqual(_selected(window), "alpha\nbeta")
            self.assertEqual(window.editor.textCursor().selectionStart(), 0)
            self.assertEqual(window.statusBar().currentMessage(), "")
        finally:
            _close(window)

    def test_shift_f3_does_nothing_without_a_query(self):
        window = MainWindow()
        try:
            window.editor.setPlainText("aa aa")
            _place(window, 5)
            window.find_previous_from_selection()
            self.assertEqual(window.editor.textCursor().position(), 5)
            self.assertFalse(window.editor.textCursor().hasSelection())
        finally:
            _close(window)

    def test_one_shift_f3_keypress_jumps_once(self):
        window = MainWindow()
        window.show()
        self._app.processEvents()
        try:
            window.editor.setPlainText("aa aa aa")
            window.editor.setFocus()
            _select(window, "aa", 6)
            self._app.sendEvent(window.editor, _key(QEvent.Type.KeyPress, Qt.Key.Key_F3, Qt.KeyboardModifier.ShiftModifier))
            self._app.processEvents()
            self.assertEqual(window.editor.textCursor().selectionStart(), 3)
        finally:
            _close(window)

    def test_escape_key_press_hides_only_when_shown(self):
        window = MainWindow()
        window.show()
        self._app.processEvents()
        try:
            window.show_find_bar()
            self._app.sendEvent(window.find_edit, _key(QEvent.Type.KeyPress, Qt.Key.Key_Escape))
            self._app.processEvents()
            self.assertFalse(window.find_bar.isVisible())
        finally:
            _close(window)


def _key(kind, key, modifiers=Qt.KeyboardModifier.NoModifier):
    from PySide6.QtGui import QKeyEvent

    return QKeyEvent(kind, key, modifiers)
