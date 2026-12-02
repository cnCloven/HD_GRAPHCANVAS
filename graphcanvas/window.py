"""画布与整文件编辑器。点击节点只移动光标，不更换文本。"""

from __future__ import annotations

import json
import math
import os
import re
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QMimeData, QPointF, QProcess, QProcessEnvironment, QRectF, Qt
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QFont,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QFileDialog,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from graphcanvas.drop import DropAccept, classify_drop
from graphcanvas.interpreter import (
    InterpreterError,
    choice_file,
    clear_choice,
    plan_install,
    resolve_interpreter,
    run_probe,
    runner_environment,
    runner_source_directory,
    store_selection,
)
from graphcanvas.job import Job
from graphcanvas.layout import (
    NODE_H,
    NODE_W,
    atomic_write_text,
    default_positions,
    merge_positions,
    read_layout_file,
    write_layout_file,
)
from graphcanvas.parse import ParseFailure, ParseSuccess, parse_graph, select_graph_variable
from graphcanvas.run_gates import (
    UnclosedArguments,
    allows_breakpoint,
    ordinary_node_names,
    packaged_launch,
    runner_arguments,
    split_run_arguments,
)

DARK_BG = "#0f172a"
DARK_TEXT = "#e2e8f0"
DARK_PLAIN_EDGE = "#cbd5e1"
DARK_CONDITIONAL_EDGE = "#7dd3fc"
LIGHT_PLAIN_EDGE = "#475569"
LIGHT_CONDITIONAL_EDGE = "#0369a1"
DARK_KEYWORD = "#93c5fd"
LIGHT_KEYWORD = "#1d4ed8"
JUMP_BG = "#fde68a"
JUMP_FG = "#1e293b"
FRAME = "#000000"
NODE_FILL = "#000000"
NODE_INK = "#d1d5db"
NODE_PENDING = "#fde68a"
NODE_PENDING_INK = "#1e293b"
NODE_BREAK = "#b91c1c"
_FRAME = f"border: 1px solid {FRAME};"
_SCROLLBARS = """
QScrollBar:vertical { background: #000000; width: 12px; margin: 0; }
QScrollBar:horizontal { background: #000000; height: 12px; margin: 0; }
QScrollBar::handle:vertical, QScrollBar::handle:horizontal { background: #334155; min-height: 24px; min-width: 24px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; background: #000000; }
QScrollBar::add-page, QScrollBar::sub-page { background: #000000; }
"""
_DARK_EDITOR_STYLE = f"QPlainTextEdit {{ background: {DARK_BG}; color: {DARK_TEXT}; {_FRAME} }}\n{_SCROLLBARS}"
_LIGHT_EDITOR_STYLE = f"QPlainTextEdit {{ {_FRAME} }}"
_DARK_FIND_STYLE = f"QWidget#findbar {{ background: {DARK_BG}; }} QLineEdit {{ background: {DARK_BG}; color: {DARK_TEXT}; }}"
_FIND_WRAPPED = "已从开头继续查找"
_FIND_WRAPPED_BACK = "已从末尾继续查找"
_FIND_MISSED = "未找到"
_FIND_STATUSES = (_FIND_WRAPPED, _FIND_WRAPPED_BACK, _FIND_MISSED)
_DARK_VIEW_STYLE = f"QGraphicsView {{ background: {DARK_BG}; {_FRAME} }}\n{_SCROLLBARS}"
_LIGHT_VIEW_STYLE = f"QGraphicsView {{ {_FRAME} }}"
_PLAIN_FRAME_STYLE = f"QPlainTextEdit {{ {_FRAME} }}"
_INFO_STYLE = f"QPlainTextEdit {{ background: #000000; color: {DARK_TEXT}; {_FRAME} }}\n{_SCROLLBARS}"
_SPLITTER_STYLE = "QSplitter::handle { background: #000000; }"
_PLACEHOLDER = "#64748b"
_INSTALL_STRIP_STYLE = "QWidget#installstrip { background: #000000; }"
_MESSAGE_MIN_HEIGHT = 120
_CLOSE_REST = "#e2e8f0"
_CLOSE_HOVER_BG = "#c42b1c"
_CLOSE_HOVER_INK = "#ffffff"


def _plain_selection(cursor: QTextCursor) -> str:
    """编辑器选区用段落分隔符表示换行，查找串统一成换行。"""
    return cursor.selectedText().replace(" ", "\n")


def _find_literal(document, query: str, start: int) -> tuple[int, int] | None:
    """从 start 起找下一处区分大小写的字面匹配，返回文档位置区间。"""
    if "\n" not in query:
        hit = document.find(query, start)
        if hit.isNull():
            return None
        return hit.selectionStart(), hit.selectionEnd()
    lines = query.split("\n")
    block = document.findBlock(start)
    while block.isValid():
        index = block.text().find(lines[0], max(start - block.position(), 0))
        if index >= 0 and block.text().endswith(lines[0], index):
            end = _span_end(block, lines)
            if end is not None:
                return block.position() + index, end
        start = 0
        block = block.next()
    return None


def _find_literal_before(document, query: str, start: int) -> tuple[int, int] | None:
    """找起点严格小于 start 的最后一处字面匹配。"""
    if start <= 0:
        return None
    if "\n" not in query:
        hit = document.find(query, start, QTextDocument.FindFlag.FindBackward)
        if hit.isNull():
            return None
        return hit.selectionStart(), hit.selectionEnd()
    lines = query.split("\n")
    block = document.findBlock(start - 1)
    limit: int | None = start
    while block.isValid():
        found = _last_span(block, lines, limit)
        if found is not None:
            return found
        limit = None
        block = block.previous()
    return None


def _last_span(block, lines: list[str], limit: int | None) -> tuple[int, int] | None:
    """块内最靠后、且起点小于 limit 的一处跨行匹配。limit 为空则不限起点。"""
    text = block.text()
    first = lines[0]
    begin = 0
    chosen: tuple[int, int] | None = None
    while begin <= len(text):
        index = text.find(first, begin)
        if index < 0:
            return chosen
        pos = block.position() + index
        if text.endswith(first, index) and (limit is None or pos < limit):
            end = _span_end(block, lines)
            if end is not None:
                chosen = (pos, end)
        begin = index + max(len(first), 1)
    return chosen


def _span_end(block, lines: list[str]) -> int | None:
    """首行已对齐时，其余行必须整行相同，返回最后一行结束的文档位置。"""
    for line in lines[1:]:
        block = block.next()
        if not block.isValid() or block.text() != line:
            return None
    return block.position() + len(lines[-1])


class PanelCloseButton(QAbstractButton):
    """面板右上角的叉。静止扁平，悬停铺红底，不随主题变。"""

    _SIZE = 22
    _INSET = 6

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(self._SIZE, self._SIZE)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setToolTip("关闭")
        self._hover = False

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        if self._hover:
            painter.fillRect(self.rect(), QColor(_CLOSE_HOVER_BG))
            color = QColor(_CLOSE_HOVER_INK)
        else:
            painter.fillRect(self.rect(), QColor(0, 0, 0, 0))
            color = QColor(_CLOSE_REST)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        pen = QPen(color)
        pen.setWidth(1)
        painter.setPen(pen)
        inset = self._INSET
        last = self._SIZE - 1 - inset
        painter.drawLine(inset, inset, last, last)
        painter.drawLine(last, inset, inset, last)
        painter.end()

_KEYWORDS = (
    "def",
    "class",
    "return",
    "import",
    "from",
    "if",
    "else",
    "elif",
    "for",
    "while",
    "try",
    "except",
    "with",
    "as",
    "lambda",
    "pass",
    "in",
    "not",
    "and",
    "or",
)


class PythonHighlighter(QSyntaxHighlighter):
    """只给关键字上色，不提供补全。"""

    def __init__(self, document):
        super().__init__(document)
        self._format = QTextCharFormat()
        self._pattern = re.compile(r"\b(" + "|".join(_KEYWORDS) + r")\b")
        self.apply_theme(True)

    def apply_theme(self, dark: bool) -> None:
        self._format.setForeground(QColor(DARK_KEYWORD if dark else LIGHT_KEYWORD))
        self.rehighlight()

    def highlightBlock(self, text: str) -> None:
        for match in self._pattern.finditer(text):
            self.setFormat(match.start(), match.end() - match.start(), self._format)


class EdgeItem(QGraphicsPathItem):
    def __init__(self, source: NodeItem, dest: NodeItem, conditional: bool = False, label: str = ""):
        super().__init__()
        self.source = source
        self.dest = dest
        self.conditional = conditional
        self.label = label
        self.setZValue(0)
        self._text: QGraphicsSimpleTextItem | None = None
        if label:
            self._text = QGraphicsSimpleTextItem(label, self)
        self.apply_colors(source.canvas.dark)

    def apply_colors(self, dark: bool) -> None:
        if self.conditional:
            color = QColor(DARK_CONDITIONAL_EDGE if dark else LIGHT_CONDITIONAL_EDGE)
        else:
            color = QColor(DARK_PLAIN_EDGE if dark else LIGHT_PLAIN_EDGE)
        pen = QPen(color, 1.6)
        pen.setStyle(Qt.PenStyle.DashLine if self.conditional else Qt.PenStyle.SolidLine)
        self.setPen(pen)
        if self._text is not None:
            self._text.setBrush(color)

    def update_path(self) -> None:
        source_top = self.source.scenePos().y()
        dest_top = self.dest.scenePos().y()
        if source_top + NODE_H <= dest_top:
            start = self.source.port_bottom()
            end = self.dest.port_top()
            span = max(abs(end.y() - start.y()) * 0.5, 40.0)
            control_start = QPointF(start.x(), start.y() + span)
            control_end = QPointF(end.x(), end.y() - span)
        elif dest_top + NODE_H <= source_top:
            start = self.source.port_top()
            end = self.dest.port_bottom()
            span = max(abs(end.y() - start.y()) * 0.5, 40.0)
            # 回边仍接在上沿和下沿，控制点稍向右偏，避免和正向边重合。
            bow = 28.0
            control_start = QPointF(start.x() + bow, start.y() - span)
            control_end = QPointF(end.x() + bow, end.y() + span)
        else:
            source_mid_x = self.source.scenePos().x() + NODE_W / 2
            dest_mid_x = self.dest.scenePos().x() + NODE_W / 2
            if dest_mid_x >= source_mid_x:
                start = self.source.port_out()
                end = self.dest.port_in()
                direction = 1.0
            else:
                start = self.source.port_in()
                end = self.dest.port_out()
                direction = -1.0
            span = max(abs(end.x() - start.x()) * 0.5, 40.0)
            control_start = QPointF(start.x() + direction * span, start.y())
            control_end = QPointF(end.x() - direction * span, end.y())
        path = QPainterPath()
        path.moveTo(start)
        path.cubicTo(control_start, control_end, end)
        if self._text is not None:
            mid = QPointF(
                0.125 * start.x() + 0.375 * control_start.x() + 0.375 * control_end.x() + 0.125 * end.x(),
                0.125 * start.y() + 0.375 * control_start.y() + 0.375 * control_end.y() + 0.125 * end.y(),
            )
            bounds = self._text.boundingRect()
            self._text.setPos(mid.x() - bounds.width() / 2, mid.y() - bounds.height() / 2)
        angle = math.atan2(end.y() - start.y(), end.x() - start.x())
        length = 10.0
        path.lineTo(
            QPointF(
                end.x() + length * math.cos(angle + math.radians(150)),
                end.y() + length * math.sin(angle + math.radians(150)),
            )
        )
        path.moveTo(end)
        path.lineTo(
            QPointF(
                end.x() + length * math.cos(angle - math.radians(150)),
                end.y() + length * math.sin(angle - math.radians(150)),
            )
        )
        self.setPath(path)


class NodeItem(QGraphicsItem):
    def __init__(self, name: str, conditional: bool, canvas: GraphCanvas):
        super().__init__()
        self.name = name
        self.conditional = conditional
        self.canvas = canvas
        self.edges: list[EdgeItem] = []
        self.breakpoint = False
        self.pending = False
        self._press_pos: QPointF | None = None
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setZValue(1)

    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, NODE_W, NODE_H)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        if self.breakpoint:
            painter.setPen(QPen(QColor(NODE_BREAK), 2.6))
        else:
            painter.setPen(QPen(QColor(NODE_INK)))
        painter.setBrush(QColor(NODE_PENDING) if self.pending else QColor(NODE_FILL))
        painter.drawRoundedRect(self.boundingRect().adjusted(0.5, 0.5, -0.5, -0.5), 8, 8)
        painter.setPen(QColor(NODE_PENDING_INK) if self.pending else QColor(NODE_INK))
        if self.conditional:
            painter.drawText(QRectF(8, 4, NODE_W - 16, 16), Qt.AlignmentFlag.AlignLeft, "条件")
        painter.drawText(self.boundingRect(), Qt.AlignmentFlag.AlignCenter, self.name)

    def port_out(self) -> QPointF:
        return self.mapToScene(QPointF(NODE_W, NODE_H / 2))

    def port_in(self) -> QPointF:
        return self.mapToScene(QPointF(0, NODE_H / 2))

    def port_top(self) -> QPointF:
        return self.mapToScene(QPointF(NODE_W / 2, 0))

    def port_bottom(self) -> QPointF:
        return self.mapToScene(QPointF(NODE_W / 2, NODE_H))

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            for edge in self.edges:
                edge.update_path()
        return super().itemChange(change, value)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            if self.canvas.on_breakpoint is not None:
                self.canvas.on_breakpoint(self.name)
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = QPointF(self.pos())
            self.canvas.notify_click(self.name)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        self._finish_drag()

    def _finish_drag(self) -> None:
        if self._press_pos is not None and self.pos() != self._press_pos:
            self.canvas.persist_positions()
        self._press_pos = None


def _mime_paths(mime: QMimeData | None) -> list[str]:
    if mime is None or not mime.hasUrls():
        return []
    return [url.toLocalFile() for url in mime.urls() if url.isLocalFile()]


class CanvasView(QGraphicsView):
    """只在画板上接收文件。放下事件实际落在视口，再转到这里判断。"""

    def __init__(self, scene: QGraphicsScene, canvas: GraphCanvas):
        super().__init__(scene)
        self._canvas = canvas
        self.setAcceptDrops(True)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.viewport().setAcceptDrops(True)
        self.viewport().installEventFilter(self)

    def eventFilter(self, watched, event):
        if watched is self.viewport() and event.type() in (
            QEvent.Type.DragEnter,
            QEvent.Type.DragMove,
            QEvent.Type.Drop,
        ):
            if event.type() == QEvent.Type.DragEnter:
                self.dragEnterEvent(event)
            elif event.type() == QEvent.Type.DragMove:
                self.dragMoveEvent(event)
            else:
                self.dropEvent(event)
            return True
        return super().eventFilter(watched, event)

    def dragEnterEvent(self, event) -> None:
        self._accept_or_explain(event, explain=True)

    def dragMoveEvent(self, event) -> None:
        self._accept_or_explain(event, explain=False)

    def dropEvent(self, event) -> None:
        paths = _mime_paths(event.mimeData())
        if isinstance(classify_drop(paths), DropAccept):
            event.acceptProposedAction()
        else:
            event.ignore()
        if self._canvas.on_paths_dropped is not None:
            self._canvas.on_paths_dropped(paths)

    def _accept_or_explain(self, event, explain: bool) -> None:
        mime = event.mimeData()
        paths = _mime_paths(mime)
        if isinstance(classify_drop(paths), DropAccept):
            event.acceptProposedAction()
            return
        event.ignore()
        if not explain or self._canvas.on_drop_rejected is None:
            return
        if not paths and (mime is None or not mime.hasUrls()):
            return
        result = classify_drop(paths)
        if not isinstance(result, DropAccept):
            self._canvas.on_drop_rejected(result.message)


class GraphCanvas(QWidget):
    def __init__(self):
        super().__init__()
        self.layout_path: Path | None = None
        self.on_node_clicked = None
        self.on_persist_error = None
        self.on_paths_dropped = None
        self.on_drop_rejected = None
        self.on_breakpoint = None
        self.nodes: dict[str, NodeItem] = {}
        self.dark = True
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        self.scene = QGraphicsScene()
        self.view = CanvasView(self.scene, self)
        self.view.setBackgroundBrush(QColor(DARK_BG))
        self.view.setStyleSheet(_DARK_VIEW_STYLE)
        layout.addWidget(self.error_label)
        layout.addWidget(self.view, 1)

    def show_message(self, text: str) -> None:
        self.error_label.setText(text)
        self.error_label.show()

    def clear_message(self) -> None:
        self.error_label.hide()
        self.error_label.clear()

    def notify_click(self, name: str) -> None:
        if self.on_node_clicked is not None:
            self.on_node_clicked(name)

    def draw(self, model: ParseSuccess, positions: dict[str, tuple[float, float]]) -> None:
        self.scene.clear()
        self.nodes = {}
        for node in model.nodes:
            item = NodeItem(node.name, node.conditional, self)
            x, y = positions[node.name]
            item.setPos(x, y)
            self.scene.addItem(item)
            self.nodes[node.name] = item
        for edge in model.edges:
            source = self.nodes.get(edge.source)
            dest = self.nodes.get(edge.target)
            if source is None or dest is None:
                continue
            drawn = EdgeItem(source, dest, edge.conditional, edge.label)
            self.scene.addItem(drawn)
            source.edges.append(drawn)
            dest.edges.append(drawn)
            drawn.update_path()
        self.view.setSceneRect(self.scene.itemsBoundingRect().adjusted(-40, -40, 40, 40))

    def recolor_edges(self) -> None:
        for item in self.scene.items():
            if isinstance(item, EdgeItem):
                item.apply_colors(self.dark)

    def persist_positions(self) -> None:
        if self.layout_path is None:
            return
        positions = {name: (item.pos().x(), item.pos().y()) for name, item in self.nodes.items()}
        try:
            write_layout_file(self.layout_path, positions)
        except OSError as exc:
            if self.on_persist_error is not None:
                self.on_persist_error(str(exc))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.source_path: Path | None = None
        self.variable = ""
        self.model: ParseSuccess | None = None
        self.breakpoints: set[str] = set()
        self.pending: set[str] = set()
        self.proc: QProcess | None = None
        self._install_proc: QProcess | None = None
        self._job: Job | None = None
        self._token: object | None = None
        self._stderr_buf = ""
        self.sent_commands: list[dict] = []
        self.launch_args: list[str] = []
        self.launch_env: dict[str, str] = {}
        self._choice_override: Path | None = None
        self.paused = False
        self._jump_range: tuple[int, int] | None = None
        self.setWindowTitle("LangGraph 画布")
        self.resize(1200, 720)

        self.canvas = GraphCanvas()
        self.canvas.on_node_clicked = self._on_node
        self.canvas.on_persist_error = self._layout_error
        self.canvas.on_paths_dropped = self._on_paths_dropped
        self.canvas.on_drop_rejected = self._on_drop_rejected
        self.canvas.on_breakpoint = self._toggle_breakpoint

        self.editor = QPlainTextEdit()
        self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.editor.setFont(QFont("Consolas", 10))
        # 普通文本框，不挂 QCompleter，也不接收文件拖放。
        self.editor.setAcceptDrops(False)
        self.editor.setFrameShape(QPlainTextEdit.Shape.NoFrame)
        self.editor.setStyleSheet(_DARK_EDITOR_STYLE)
        self.editor.setPlainText("")
        self.loaded_text = self.editor.toPlainText()
        self.editor.document().setModified(False)
        self.highlighter: PythonHighlighter | None
        try:
            self.highlighter = PythonHighlighter(self.editor.document())
        except Exception:
            self.highlighter = None

        self._message_action = QAction("底部消息栏", self)
        self._message_action.setCheckable(True)
        self._message_action.setChecked(True)
        self._install_action = QAction("安装包", self)
        self._install_action.setCheckable(True)
        self._install_action.setChecked(True)

        self.find_bar = QWidget()
        self.find_bar.setObjectName("findbar")
        find_row = QHBoxLayout(self.find_bar)
        find_row.setContentsMargins(0, 0, 0, 0)
        self.find_edit = QLineEdit()
        self.find_edit.returnPressed.connect(self.find_next_from_bar)
        self.find_next_button = QPushButton("下一个")
        self.find_next_button.clicked.connect(self.find_next_from_bar)
        find_row.addWidget(self.find_edit, 1)
        find_row.addWidget(self.find_next_button)
        self.find_bar.hide()

        editor_column = QWidget()
        column = QVBoxLayout(editor_column)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self.find_bar)
        column.addWidget(self.editor, 1)

        work = QSplitter()
        work.setStyleSheet(_SPLITTER_STYLE)
        work.setChildrenCollapsible(False)
        work.addWidget(self.canvas)
        work.addWidget(editor_column)
        work.setSizes([640, 560])

        self._bottom = QWidget()
        self._bottom.setObjectName("bottomstack")
        bottom_layout = QVBoxLayout(self._bottom)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(0)
        bottom_layout.addWidget(self._build_install_strip())
        bottom_layout.addWidget(self._build_run_bar(), 1)

        self.panel_splitter = QSplitter(Qt.Orientation.Vertical)
        self.panel_splitter.setObjectName("panels")
        self.panel_splitter.setStyleSheet(_SPLITTER_STYLE)
        self.panel_splitter.setChildrenCollapsible(False)
        self.panel_splitter.addWidget(work)
        self.panel_splitter.addWidget(self._bottom)
        self.panel_splitter.setStretchFactor(0, 1)
        self.panel_splitter.setStretchFactor(1, 0)
        hint = self._bottom.minimumSizeHint().height()
        self.panel_splitter.setSizes([max(720 - hint, 1), hint])

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.panel_splitter)
        self.setCentralWidget(root)

        self._message_action.toggled.connect(self._sync_panels)
        self._install_action.toggled.connect(self._sync_panels)

        open_action = QAction("打开", self)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        open_action.triggered.connect(self.open_file)
        self.menuBar().addMenu("文件").addAction(open_action)
        edit_menu = self.menuBar().addMenu("编辑")
        find_action = QAction("查找", self)
        find_action.setShortcut(QKeySequence.StandardKey.Find)
        find_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        find_action.triggered.connect(self.show_find_bar)
        edit_menu.addAction(find_action)
        find_next_action = QAction("查找下一个", self)
        find_next_action.setShortcut(QKeySequence(Qt.Key.Key_F3))
        find_next_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        find_next_action.triggered.connect(self.find_next_from_selection)
        self.addAction(find_next_action)
        edit_menu.addAction(find_next_action)
        find_prev_action = QAction("查找上一个", self)
        find_prev_action.setShortcut(QKeySequence("Shift+F3"))
        find_prev_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        find_prev_action.triggered.connect(self.find_previous_from_selection)
        self.addAction(find_prev_action)
        edit_menu.addAction(find_prev_action)
        hide_find_action = QAction(self)
        hide_find_action.setShortcut(QKeySequence(Qt.Key.Key_Escape))
        hide_find_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        hide_find_action.triggered.connect(self.hide_find_bar)
        self.addAction(hide_find_action)
        tools = self.menuBar().addMenu("工具")
        choose_action = QAction("解释器", self)
        choose_action.triggered.connect(self.choose_interpreter)
        tools.addAction(choose_action)
        window_menu = self.menuBar().addMenu("窗口")
        window_menu.addAction(self._message_action)
        window_menu.addAction(self._install_action)

        save_action = QAction("保存", self)
        save_action.setShortcut(QKeySequence.StandardKey.Save)
        save_action.triggered.connect(self.save)
        toolbar = self.addToolBar("main")
        toolbar.addAction(save_action)
        relayout_action = QAction("重新排列", self)
        relayout_action.triggered.connect(self.relayout)
        toolbar.addAction(relayout_action)
        toolbar.addSeparator()
        self.argument_edit = QLineEdit()
        self.argument_edit.setPlaceholderText("命令行参数")
        self.argument_edit.setMaximumWidth(320)
        self.argument_edit.returnPressed.connect(self.run_graph)
        toolbar.addWidget(self.argument_edit)
        self.run_button = QPushButton("运行")
        self.step_button = QPushButton("单步")
        self.continue_button = QPushButton("继续")
        self.stop_button = QPushButton("停止")
        self.run_button.clicked.connect(self.run_graph)
        self.step_button.clicked.connect(self.step_graph)
        self.continue_button.clicked.connect(self.continue_graph)
        self.stop_button.clicked.connect(self.stop_graph)
        # 工具栏会按动作的可见性重新显示控件，只藏按钮会被盖回去。
        self._debug_actions = {
            button: toolbar.addWidget(button)
            for button in (self.run_button, self.step_button, self.continue_button, self.stop_button)
        }
        self.theme_action = QAction("深色背景", self)
        self.theme_action.setCheckable(True)
        self.theme_action.toggled.connect(self.apply_theme)
        toolbar.addAction(self.theme_action)
        self.theme_action.setChecked(True)
        self.statusBar()
        self._sync_debug_buttons()

    def apply_theme(self, dark: bool) -> None:
        self.canvas.dark = dark
        if dark:
            self.canvas.view.setBackgroundBrush(QColor(DARK_BG))
            self.canvas.view.setStyleSheet(_DARK_VIEW_STYLE)
            self.editor.setStyleSheet(_DARK_EDITOR_STYLE)
            self.find_bar.setStyleSheet(_DARK_FIND_STYLE)
        else:
            self.canvas.view.setBackgroundBrush(QBrush(Qt.BrushStyle.NoBrush))
            self.canvas.view.setStyleSheet(_LIGHT_VIEW_STYLE)
            self.editor.setStyleSheet(_LIGHT_EDITOR_STYLE)
            self.find_bar.setStyleSheet("")
        self.canvas.recolor_edges()
        if self.highlighter is not None:
            self.highlighter.apply_theme(dark)
        if self._jump_range is not None:
            self._select_lines(*self._jump_range)
        self._paint_install_edit()

    def relayout(self) -> None:
        if self.model is None:
            return
        names = [node.name for node in self.model.nodes]
        edges = [(edge.source, edge.target) for edge in self.model.edges]
        positions = default_positions(names, edges)
        for name, (x, y) in positions.items():
            item = self.canvas.nodes.get(name)
            if item is not None:
                item.setPos(x, y)
        self.canvas.persist_positions()

    def _layout_error(self, message: str) -> None:
        self.statusBar().showMessage(f"坐标写入失败：{message}")

    def _show_model(self, model: ParseSuccess) -> None:
        self.model = model
        stored, warning = read_layout_file(self.canvas.layout_path)
        names = [node.name for node in model.nodes]
        edges = [(edge.source, edge.target) for edge in model.edges]
        self.canvas.draw(model, merge_positions(names, edges, stored))
        self._prune_breakpoints()
        self._apply_marks()
        if warning:
            self.canvas.show_message(warning)
        else:
            self.canvas.clear_message()

    def show_find_bar(self, _checked: bool = False) -> None:
        cursor = self.editor.textCursor()
        if cursor.hasSelection():
            self.find_edit.setText(_plain_selection(cursor))
        self.find_bar.show()
        self.find_edit.setFocus()
        self.find_edit.selectAll()
        if cursor.hasSelection() and not self.editor.textCursor().hasSelection():
            self.editor.setTextCursor(cursor)

    def hide_find_bar(self, _checked: bool = False) -> None:
        if self.find_bar.isVisible():
            self.find_bar.hide()

    def _query_from_selection_or_bar(self) -> str:
        cursor = self.editor.textCursor()
        if cursor.hasSelection():
            query = _plain_selection(cursor)
            self.find_edit.setText(query)
            self.find_bar.show()
            return query
        return self.find_edit.text()

    def find_next_from_selection(self, _checked: bool = False) -> None:
        query = self._query_from_selection_or_bar()
        if not query:
            return
        self._find_forward(query)

    def find_previous_from_selection(self, _checked: bool = False) -> None:
        query = self._query_from_selection_or_bar()
        if not query:
            return
        self._find_backward(query)

    def find_next_from_bar(self, _checked: bool = False) -> None:
        query = self.find_edit.text()
        if not query:
            return
        self._find_forward(query)

    def _find_forward(self, query: str) -> None:
        cursor = self.editor.textCursor()
        start = cursor.selectionEnd() if cursor.hasSelection() else cursor.position()
        hit = _find_literal(self.editor.document(), query, start)
        wrapped = False
        if hit is None and start != 0:
            hit = _find_literal(self.editor.document(), query, 0)
            wrapped = hit is not None
        self._show_find_hit(hit, _FIND_WRAPPED if wrapped else None)

    def _find_backward(self, query: str) -> None:
        cursor = self.editor.textCursor()
        start = cursor.selectionStart() if cursor.hasSelection() else cursor.position()
        document = self.editor.document()
        hit = _find_literal_before(document, query, start)
        wrapped = False
        end = document.characterCount()
        if hit is None and start < end:
            hit = _find_literal_before(document, query, end)
            wrapped = hit is not None
        self._show_find_hit(hit, _FIND_WRAPPED_BACK if wrapped else None)

    def _show_find_hit(self, hit: tuple[int, int] | None, wrapped_message: str | None) -> None:
        if hit is None:
            self.statusBar().showMessage(_FIND_MISSED)
            return
        self._jump_range = None
        self.editor.setExtraSelections([])
        found = QTextCursor(self.editor.document())
        found.setPosition(hit[0])
        found.setPosition(hit[1], QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(found)
        self.editor.ensureCursorVisible()
        message = self.statusBar().currentMessage()
        if wrapped_message:
            self.statusBar().showMessage(wrapped_message)
        elif message in _FIND_STATUSES:
            self.statusBar().clearMessage()

    def _on_node(self, name: str) -> None:
        if self.model is None:
            return
        jump = self.model.jumps.get(name)
        if jump is None:
            return
        if jump.kind != "function" or jump.start_line is None or jump.end_line is None:
            if jump.kind == "other_file":
                self.statusBar().showMessage("函数在其他文件")
            else:
                self.statusBar().showMessage("没有函数体")
            return
        self.statusBar().clearMessage()
        self._select_lines(jump.start_line, jump.end_line)

    def _select_lines(self, start_line: int, end_line: int) -> None:
        self._jump_range = (start_line, end_line)
        document = self.editor.document()
        start_block = document.findBlockByNumber(start_line - 1)
        end_block = document.findBlockByNumber(end_line - 1)
        if not start_block.isValid() or not end_block.isValid():
            return
        cursor = self.editor.textCursor()
        cursor.setPosition(start_block.position())
        cursor.setPosition(end_block.position() + max(end_block.length() - 1, 0), QTextCursor.MoveMode.KeepAnchor)
        self.editor.setTextCursor(cursor)
        extra = QTextEdit.ExtraSelection()
        extra.cursor = QTextCursor(cursor)
        extra.format.setBackground(QColor(JUMP_BG))
        if self.canvas.dark:
            extra.format.setForeground(QColor(JUMP_FG))
        self.editor.setExtraSelections([extra])
        self.editor.ensureCursorVisible()

    def _on_drop_rejected(self, message: str) -> None:
        self.statusBar().showMessage(message)

    def _on_paths_dropped(self, paths: list[str]) -> None:
        result = classify_drop(paths)
        if not isinstance(result, DropAccept):
            self.statusBar().showMessage(result.message)
            return
        self.load_path(Path(result.path))

    def open_file(self) -> None:
        selected = self._pick_open_path()
        if not selected:
            return
        self.load_path(Path(selected))

    def _pick_open_path(self) -> str:
        directory = str(self.source_path.parent) if self.source_path is not None else ""
        path, _chosen = QFileDialog.getOpenFileName(self, "打开", directory, "Python (*.py)")
        return path

    def load_path(self, path: Path) -> bool:
        if self.editor.toPlainText() != self.loaded_text:
            choice = self._ask_unsaved()
            if choice == "cancel":
                return False
            if choice == "save" and not self.save():
                return False
        return self._read_into_window(path)

    def _read_into_window(self, path: Path) -> bool:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            self.statusBar().showMessage(f"无法读取：{exc}")
            return False
        switching = self.source_path != path
        if switching:
            self.breakpoints.clear()
        self._stop_process()
        variable = select_graph_variable(text)
        parsed = parse_graph(text, variable if variable is not None else "")
        self.source_path = path
        self.variable = variable or ""
        self.canvas.layout_path = path.parent / "layout.json"
        self.editor.setPlainText(text)
        self.loaded_text = self.editor.toPlainText()
        self.editor.document().setModified(False)
        self.editor.setExtraSelections([])
        self._jump_range = None
        if isinstance(parsed, ParseSuccess):
            self._show_model(parsed)
        else:
            self.model = None
            self.breakpoints.clear()
            self.pending.clear()
            self.canvas.nodes = {}
            self.canvas.scene.clear()
            self.canvas.show_message(f"无法识别图结构：{parsed.message}")
        if switching:
            self.argument_edit.clear()
        return True

    def save(self) -> bool:
        path = self.source_path
        if path is None:
            self.statusBar().showMessage("尚未打开文件")
            return False
        text = self.editor.toPlainText()
        try:
            atomic_write_text(path, text)
        except OSError as exc:
            self.statusBar().showMessage(f"保存失败：{exc}")
            return False
        self.loaded_text = text
        self.editor.document().setModified(False)
        parsed = parse_graph(text, self.variable)
        if isinstance(parsed, ParseFailure):
            self.canvas.show_message(f"无法识别图结构：{parsed.message}")
            self.statusBar().showMessage("无法识别图结构")
            return True
        self._show_model(parsed)
        self.statusBar().showMessage("已保存")
        return True

    def closeEvent(self, event) -> None:
        if self.editor.toPlainText() == self.loaded_text:
            self._release_processes()
            event.accept()
            return
        choice = self._ask_unsaved()
        if choice == "save":
            if self.save():
                self._release_processes()
                event.accept()
            else:
                event.ignore()
        elif choice == "discard":
            self._release_processes()
            event.accept()
        else:
            # 取消关闭：不结束 runner，也不关掉 Job 句柄。
            event.ignore()

    def _ask_unsaved(self) -> str:
        box = QMessageBox(self)
        box.setWindowTitle("未保存的修改")
        box.setText("源码已修改，是否保存？")
        save_button = box.addButton("保存", QMessageBox.ButtonRole.AcceptRole)
        discard_button = box.addButton("丢弃", QMessageBox.ButtonRole.DestructiveRole)
        cancel_button = box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save_button:
            return "save"
        if clicked is discard_button:
            return "discard"
        if clicked is cancel_button:
            return "cancel"
        return "cancel"

    def _build_install_strip(self) -> QWidget:
        strip = QWidget()
        strip.setObjectName("installstrip")
        strip.setStyleSheet(_INSTALL_STRIP_STYLE)
        layout = QHBoxLayout(strip)
        layout.setContentsMargins(8, 4, 8, 4)
        self.install_edit = QLineEdit()
        self.install_edit.setPlaceholderText("请输入要安装的python包")
        self.install_edit.returnPressed.connect(self.install_package)
        self.install_button = QPushButton("安装")
        self.install_button.clicked.connect(self.install_package)
        close = PanelCloseButton()
        close.setObjectName("installClose")
        close.clicked.connect(lambda: self._install_action.setChecked(False))
        layout.addWidget(self.install_edit, 1)
        layout.addWidget(self.install_button)
        layout.addWidget(close)
        self.install_strip = strip
        self._paint_install_edit()
        return strip

    def _paint_install_edit(self) -> None:
        palette = self.install_edit.palette()
        palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(_PLACEHOLDER))
        palette.setColor(QPalette.ColorRole.Text, QColor(DARK_TEXT))
        palette.setColor(QPalette.ColorRole.Base, QColor("#000000"))
        self.install_edit.setPalette(palette)

    def _build_run_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("runbar")
        bar.setStyleSheet("QWidget#runbar { background: #000000; }")
        bar.setMinimumHeight(_MESSAGE_MIN_HEIGHT)
        layout = QVBoxLayout(bar)
        layout.setContentsMargins(8, 4, 8, 8)
        row = QHBoxLayout()
        row.addStretch(1)
        self.clear_output_button = QPushButton("清空")
        self.clear_output_button.clicked.connect(self.clear_output)
        row.addWidget(self.clear_output_button)
        close = PanelCloseButton()
        close.setObjectName("messageClose")
        close.clicked.connect(lambda: self._message_action.setChecked(False))
        row.addWidget(close)
        layout.addLayout(row)
        self.output_view = QPlainTextEdit()
        self.output_view.setReadOnly(True)
        self.output_view.setPlaceholderText("运行消息")
        self.output_view.setMinimumHeight(_MESSAGE_MIN_HEIGHT)
        self.output_view.setFrameShape(QPlainTextEdit.Shape.NoFrame)
        self.output_view.setStyleSheet(_INFO_STYLE)
        layout.addWidget(self.output_view)
        self.message_panel = bar
        return bar

    def _sync_panels(self, _checked: bool = False) -> None:
        show_message = self._message_action.isChecked()
        show_install = self._install_action.isChecked()
        if not show_message and not show_install:
            self.message_panel.setVisible(False)
            self.install_strip.setVisible(False)
            self._bottom.setVisible(False)
            return
        self._bottom.setVisible(True)
        self.message_panel.setVisible(show_message)
        self.install_strip.setVisible(show_install)
        if show_message:
            self._bottom.setMinimumHeight(0)
            self._bottom.setMaximumHeight(16777215)
            hint = max(self._bottom.minimumSizeHint().height(), _MESSAGE_MIN_HEIGHT)
            sizes = self.panel_splitter.sizes()
            if len(sizes) == 2 and sizes[1] < hint:
                total = sum(sizes) or self.height() or 720
                self.panel_splitter.setSizes([max(total - hint, 1), hint])
            return
        height = max(self.install_strip.sizeHint().height(), self.install_strip.minimumSizeHint().height(), 1)
        self._bottom.setMinimumHeight(height)
        self._bottom.setMaximumHeight(height)
        sizes = self.panel_splitter.sizes()
        total = sum(sizes) or self.height() or 720
        self.panel_splitter.setSizes([max(total - height, 1), height])

    def _show_message_panel(self) -> None:
        if not self._message_action.isChecked():
            self._message_action.setChecked(True)

    def _append_output(self, text: str) -> None:
        if not text:
            return
        self.output_view.moveCursor(QTextCursor.MoveOperation.End)
        self.output_view.insertPlainText(text)
        self._mirror_smoke()

    def _release_processes(self) -> None:
        self._stop_process()
        self._stop_install()
        self._close_job()

    def _node_names(self) -> list[str]:
        if self.model is None:
            return []
        return [node.name for node in self.model.nodes]

    def _interrupt_before(self, step: bool) -> list[str]:
        names = ordinary_node_names(self._node_names())
        if step:
            return names
        return [name for name in names if name in self.breakpoints]

    def _toggle_breakpoint(self, name: str) -> None:
        if not allows_breakpoint(name, self._node_names()):
            return
        if name in self.breakpoints:
            self.breakpoints.remove(name)
        else:
            self.breakpoints.add(name)
        self._apply_marks()

    def _prune_breakpoints(self) -> None:
        names = self._node_names()
        self.breakpoints = {name for name in self.breakpoints if allows_breakpoint(name, names)}
        self.pending = {name for name in self.pending if name in self.canvas.nodes}

    def _apply_marks(self) -> None:
        self.pending = {name for name in self.pending if name in self.canvas.nodes}
        for name, item in self.canvas.nodes.items():
            item.breakpoint = name in self.breakpoints
            item.pending = name in self.pending
            item.update()

    def _ask_save_or_cancel(self) -> str:
        box = QMessageBox(self)
        box.setWindowTitle("未保存的修改")
        box.setText("源码已修改，是否保存后运行？")
        save_button = box.addButton("保存", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is save_button:
            return "save"
        return "cancel"

    def _ensure_saved_for_run(self) -> bool:
        if self.editor.toPlainText() == self.loaded_text:
            return True
        if self._ask_save_or_cancel() != "save":
            return False
        return self.save()

    def _refuse(self, message: str) -> None:
        self.statusBar().showMessage(message)

    def clear_output(self, _checked: bool = False) -> None:
        self.output_view.clear()

    def run_graph(self, _checked: bool = False) -> None:
        self._begin(step=False)

    def step_graph(self, _checked: bool = False) -> None:
        if not (self.paused and self._process_alive()):
            return
        self._resume(step=True)

    def continue_graph(self, _checked: bool = False) -> None:
        if not (self.paused and self._process_alive()):
            return
        self._resume(step=False)

    def stop_graph(self, _checked: bool = False) -> None:
        self._stop_process()
        self.statusBar().showMessage("已停止")

    def _begin(self, step: bool) -> None:
        if self.source_path is None:
            self._refuse("尚未打开文件")
            return
        if self.model is None or not self.variable:
            self._refuse("无法识别构建器")
            return
        if not self._ensure_saved_for_run():
            return
        if self.source_path is None or self.model is None or not self.variable:
            self._refuse("无法识别构建器")
            return
        arguments = split_run_arguments(self.argument_edit.text())
        if isinstance(arguments, UnclosedArguments):
            self._refuse(arguments.message)
            return
        command = {
            "cmd": "start",
            "path": str(self.source_path),
            "variable": self.variable,
            "interrupt_before": self._interrupt_before(step),
        }
        if arguments:
            command["arguments"] = arguments
        self._launch(command)

    def _resume(self, step: bool) -> None:
        if not (self.paused and self._process_alive()):
            return
        self._write_command({"cmd": "resume", "interrupt_before": self._interrupt_before(step)})

    def _process_alive(self) -> bool:
        return self.proc is not None and self.proc.state() != QProcess.ProcessState.NotRunning

    def _sync_debug_buttons(self) -> None:
        running = self._process_alive()
        self._debug_actions[self.run_button].setVisible(not running)
        for button in (self.step_button, self.continue_button, self.stop_button):
            self._debug_actions[button].setVisible(running)

    def _launch(self, command: dict) -> None:
        try:
            executable = self._resolved_interpreter()
        except InterpreterError as exc:
            self._refuse(exc.message)
            return
        self._show_message_panel()
        self._stop_process()
        self.clear_output()
        self.paused = False
        self.pending.clear()
        self._apply_marks()
        self._stderr_buf = ""
        proc = QProcess(self)
        token = object()
        self._token = token
        self.proc = proc
        env = self._child_environment()
        self.launch_env = env
        proc.setProcessEnvironment(_qenv(env))
        proc.readyReadStandardOutput.connect(lambda token=token: self._read_stdout(token))
        proc.readyReadStandardError.connect(lambda token=token: self._read_stderr(token))
        proc.finished.connect(lambda code, status, token=token: self._on_finished(token))
        proc.started.connect(lambda token=token, command=command: self._on_started(token, command))
        arguments = runner_arguments(executable)
        self.launch_args = arguments
        proc.start(arguments[0], arguments[1:])
        self.statusBar().showMessage("正在运行")
        self._sync_debug_buttons()

    def _tool_dir(self) -> Path:
        if packaged_launch():
            return Path(sys.executable).resolve().parent
        return Path(__file__).resolve().parent.parent

    def _runner_source(self) -> Path:
        return runner_source_directory(
            frozen=packaged_launch(),
            tool_dir=self._tool_dir(),
            source_root=Path(__file__).resolve().parent.parent,
        )

    def _choice_record(self) -> Path:
        if self._choice_override is not None:
            return self._choice_override
        if packaged_launch():
            return choice_file(frozen=True, tool_dir=self._tool_dir(), user_dir=Path("."))
        appdata = os.environ.get("APPDATA")
        user_dir = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return choice_file(frozen=False, tool_dir=self._tool_dir(), user_dir=user_dir)

    def _resolved_interpreter(self) -> str:
        return resolve_interpreter(
            frozen=packaged_launch(),
            tool_dir=self._tool_dir(),
            window_executable=sys.executable,
            record=self._choice_record(),
        )

    def _mirror_smoke(self) -> None:
        target = os.environ.get("GRAPHCANVAS_SMOKE_OUT")
        if not target:
            return
        Path(target).write_text(self.output_view.toPlainText(), encoding="utf-8")

    def _parent_env(self) -> dict[str, str]:
        system = QProcessEnvironment.systemEnvironment()
        return {key: system.value(key) for key in system.keys()}

    def _child_environment(self) -> dict[str, str]:
        env = runner_environment(self._parent_env(), str(self._runner_source()))
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        env["PYTHONUNBUFFERED"] = "1"
        return env

    def _ask_interpreter_choice(self) -> str:
        box = QMessageBox(self)
        box.setWindowTitle("解释器")
        box.setText("选择跑图和安装包所用的 Python。")
        browse = box.addButton("选择文件", QMessageBox.ButtonRole.AcceptRole)
        default = box.addButton("恢复默认", QMessageBox.ButtonRole.ResetRole)
        box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is browse:
            return "browse"
        if clicked is default:
            return "default"
        return "cancel"

    def _ask_python_file(self) -> str | None:
        path, _selected = QFileDialog.getOpenFileName(self, "解释器", "", "Python (python.exe)")
        return path or None

    def choose_interpreter(self, _checked: bool = False) -> None:
        choice = self._ask_interpreter_choice()
        record = self._choice_record()
        if choice == "cancel":
            return
        if choice == "default":
            clear_choice(record)
            self.statusBar().showMessage("已恢复默认解释器")
            return
        path = self._ask_python_file()
        if not path:
            return
        message = run_probe(path, self._parent_env(), str(self._runner_source()))
        if message:
            self.statusBar().showMessage(message)
            return
        store_selection(record, executable=path, probe_message=None)
        if self._process_alive():
            self.statusBar().showMessage("已选择解释器，下一次运行使用它")
            return
        self.statusBar().showMessage("已选择解释器")

    def _install_running(self) -> bool:
        proc = self._install_proc
        return proc is not None and proc.state() != QProcess.ProcessState.NotRunning

    def install_package(self, _checked: bool = False) -> None:
        if self._install_running():
            return
        if self._process_alive():
            self._show_message_panel()
            plan = plan_install(executable=sys.executable, requirement="unused", running=True)
            if plan.message:
                self.output_view.appendPlainText(plan.message)
            return
        requirement = self.install_edit.text()
        if not requirement.strip():
            return
        try:
            executable = self._resolved_interpreter()
        except InterpreterError as exc:
            self._show_message_panel()
            self.output_view.appendPlainText(exc.message)
            return
        plan = plan_install(executable=executable, requirement=requirement, running=False)
        if plan.arguments is None:
            if plan.message:
                self._show_message_panel()
                self.output_view.appendPlainText(plan.message)
            return
        self._show_message_panel()
        self._start_install(plan.arguments)

    def _start_install(self, arguments: list[str]) -> None:
        proc = QProcess(self)
        self._install_proc = proc
        proc.setProcessEnvironment(_qenv(self._child_environment()))
        proc.readyReadStandardOutput.connect(self._read_install)
        proc.readyReadStandardError.connect(self._read_install)
        proc.finished.connect(self._on_install_finished)
        self.install_button.setEnabled(False)
        proc.start(arguments[0], arguments[1:])

    def _read_install(self) -> None:
        proc = self._install_proc
        if proc is None:
            return
        out = bytes(proc.readAllStandardOutput()).decode("utf-8", errors="replace")
        err = bytes(proc.readAllStandardError()).decode("utf-8", errors="replace")
        self._append_output(out + err)

    def _on_install_finished(self, code: int, _status) -> None:
        if self.sender() is not self._install_proc:
            return
        if code != 0:
            self.output_view.appendPlainText("安装失败")
        self._install_proc = None
        self.install_button.setEnabled(True)

    def _stop_install(self) -> None:
        proc = self._install_proc
        if proc is None:
            return
        self._install_proc = None
        proc.blockSignals(True)
        if proc.state() != QProcess.ProcessState.NotRunning:
            proc.kill()
            proc.waitForFinished(3000)
        self.install_button.setEnabled(True)

    def _on_started(self, token: object, command: dict) -> None:
        if token != self._token or self.proc is None:
            return
        if not self._assign_runner(int(self.proc.processId())):
            self.statusBar().showMessage("这次没能把运行进程收进进程组")
        self._write_command(command)

    def _assign_runner(self, pid: int) -> bool:
        if self._job is None:
            self._job = Job()
        return self._job.assign(pid)

    def _close_job(self) -> None:
        job = self._job
        self._job = None
        if job is not None:
            job.close()

    def _write_command(self, command: dict) -> None:
        if self.proc is None:
            return
        self.sent_commands.append(command)
        payload = (json.dumps(command, ensure_ascii=False) + "\n").encode("utf-8")
        self.proc.write(payload)

    def _read_stdout(self, token: object) -> None:
        if token != self._token or self.proc is None:
            return
        text = bytes(self.proc.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._append_output(text)

    def _read_stderr(self, token: object) -> None:
        if token != self._token or self.proc is None:
            return
        text = bytes(self.proc.readAllStandardError()).decode("utf-8", errors="replace")
        self._stderr_buf += text
        while "\n" in self._stderr_buf:
            line, self._stderr_buf = self._stderr_buf.split("\n", 1)
            self._take_event_line(line.strip())

    def _take_event_line(self, line: str) -> None:
        if not line:
            return
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            self.output_view.appendPlainText(line)
            return
        if not isinstance(event, dict) or "event" not in event:
            self.output_view.appendPlainText(line)
            return
        kind = event["event"]
        if kind == "node":
            name = str(event.get("name") or "")
            if name in self.canvas.nodes:
                self.pending = {name}
                self._apply_marks()
            return
        if kind in ("paused", "done"):
            self.paused = kind == "paused"
            self.pending = set(event.get("next") or []) if self.paused else set()
            self._apply_marks()
            self.statusBar().showMessage("已停下" if self.paused else "运行结束")
            self._mirror_smoke()
            return
        if kind == "error":
            self.paused = False
            self.pending.clear()
            self._apply_marks()
            detail = event.get("traceback") or event.get("message") or ""
            self.output_view.appendPlainText(str(detail))
            self.statusBar().showMessage("运行失败")
            self._mirror_smoke()

    def _on_finished(self, token: object) -> None:
        if token != self._token:
            return
        self.proc = None
        self.paused = False
        self.pending.clear()
        self._apply_marks()
        self._sync_debug_buttons()

    def _stop_process(self) -> None:
        proc = self.proc
        if proc is None:
            self.paused = False
            self.pending.clear()
            self._apply_marks()
            self._sync_debug_buttons()
            return
        self.proc = None
        self.paused = False
        self._token = None
        if proc.state() != QProcess.ProcessState.NotRunning:
            proc.kill()
            proc.waitForFinished(3000)
        self.pending.clear()
        self._apply_marks()
        self._sync_debug_buttons()


def _qenv(values: dict[str, str]) -> QProcessEnvironment:
    env = QProcessEnvironment()
    for key, value in values.items():
        env.insert(key, value)
    return env
