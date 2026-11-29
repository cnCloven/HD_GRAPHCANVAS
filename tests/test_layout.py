import json
import tempfile
import unittest
from pathlib import Path

from graphcanvas.layout import (
    LAYER_STEP,
    NODE_H,
    NODE_W,
    default_positions,
    merge_positions,
    read_layout_file,
    write_layout_file,
)
from graphcanvas.parse import ParseSuccess, parse_graph
from tests.fixtures import SAMPLE

FORK = """
def severity_node(state):
    return state

def escalate_node(state):
    return state

def auto_fix_node(state):
    return state

def verify_node(state):
    return state

def route(state):
    return "urgent"

builder = StateGraph(TicketState)
builder.add_node("severity", severity_node)
builder.add_node("escalate", escalate_node)
builder.add_node("auto_fix", auto_fix_node)
builder.add_node("verify", verify_node)
builder.add_edge(START, "severity")
builder.add_conditional_edges("severity", route, {"urgent": "escalate", "normal": "auto_fix"})
builder.add_edge("auto_fix", "verify")
builder.add_conditional_edges("verify", route, {"retry": "auto_fix", "done": END})
builder.add_edge("escalate", END)
graph = builder.compile()
"""


def _rects_overlap(left, right) -> bool:
    lx, ly = left
    rx, ry = right
    separated = lx + NODE_W <= rx or rx + NODE_W <= lx or ly + NODE_H <= ry or ry + NODE_H <= ly
    return not separated


class DefaultLayoutTests(unittest.TestCase):
    def test_sample_layers_do_not_overlap(self):
        parsed = parse_graph(SAMPLE, "graph")
        assert isinstance(parsed, ParseSuccess)
        names = [node.name for node in parsed.nodes]
        edges = [(edge.source, edge.target) for edge in parsed.edges]
        positions = default_positions(names, edges)
        self.assertGreater(positions["process"][1], positions["greet"][1])
        self.assertGreater(positions["process"][1] - positions["greet"][1], NODE_H)
        points = list(positions.values())
        for index, left in enumerate(points):
            for right in points[index + 1 :]:
                self.assertFalse(_rects_overlap(left, right))

    def test_linear_chain_stacks_in_one_column(self):
        parsed = parse_graph(SAMPLE, "graph")
        assert isinstance(parsed, ParseSuccess)
        names = [node.name for node in parsed.nodes]
        edges = [(edge.source, edge.target) for edge in parsed.edges]
        positions = default_positions(names, edges)
        order = ["START", "greet", "process", "END"]
        for above, below in zip(order, order[1:]):
            self.assertGreater(positions[below][1], positions[above][1])
            self.assertEqual(positions[below][0], positions[above][0])
        self.assertEqual(positions["START"][1], min(point[1] for point in positions.values()))
        self.assertEqual(positions["END"][1], max(point[1] for point in positions.values()))

    def test_branch_columns_keep_end_below_a_cycle(self):
        parsed = parse_graph(FORK, "graph")
        assert isinstance(parsed, ParseSuccess)
        names = [node.name for node in parsed.nodes]
        edges = [(edge.source, edge.target) for edge in parsed.edges]
        positions = default_positions(names, edges)
        self.assertEqual(positions["auto_fix"][0], positions["verify"][0])
        self.assertEqual(positions["verify"][1] - positions["auto_fix"][1], LAYER_STEP)
        self.assertGreater(positions["END"][1], positions["verify"][1])
        self.assertGreater(positions["END"][1], positions["auto_fix"][1])
        self.assertLess(positions["escalate"][0], positions["auto_fix"][0])
        self.assertEqual(
            positions["severity"][0],
            (positions["escalate"][0] + positions["auto_fix"][0]) / 2,
        )
        points = list(positions.values())
        for index, left in enumerate(points):
            for right in points[index + 1 :]:
                self.assertFalse(_rects_overlap(left, right))

    def test_unreachable_node_stays_in_its_own_column(self):
        positions = default_positions(
            ["START", "greet", "lone"],
            [("START", "greet")],
        )
        self.assertGreater(positions["lone"][0], positions["greet"][0] + NODE_W)
        self.assertFalse(_rects_overlap(positions["lone"], positions["greet"]))
        self.assertFalse(_rects_overlap(positions["lone"], positions["START"]))


class SidecarTests(unittest.TestCase):
    def test_write_roundtrip_does_not_touch_source_or_store_edges(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            source = root / "main.py"
            source.write_bytes(b"print('keep')\n")
            before = source.read_bytes()
            layout = root / "layout.json"
            write_layout_file(layout, {"greet": (1.5, 2.5), "START": (0.0, 0.0)})
            self.assertEqual(source.read_bytes(), before)
            payload = json.loads(layout.read_text(encoding="utf-8"))
            self.assertEqual(set(payload), {"nodes"})
            stored, warning = read_layout_file(layout)
            self.assertIsNone(warning)
            self.assertEqual(stored, {"greet": (1.5, 2.5), "START": (0.0, 0.0)})

    def test_missing_and_extra_keys(self):
        parsed = parse_graph(SAMPLE, "graph")
        assert isinstance(parsed, ParseSuccess)
        names = [node.name for node in parsed.nodes]
        edges = [(edge.source, edge.target) for edge in parsed.edges]
        defaults = default_positions(names, edges)
        stored = {"process": (999.0, 10.0), "missing-old": (1.0, 1.0)}
        merged = merge_positions(names, edges, stored)
        self.assertEqual(set(merged), set(names))
        self.assertNotIn("missing-old", merged)
        self.assertEqual(merged["process"], (999.0, 10.0))
        self.assertNotEqual(merged["process"], defaults["process"])
        self.assertEqual(merged["greet"], defaults["greet"])

    def test_empty_file_is_ignored(self):
        with tempfile.TemporaryDirectory() as raw:
            layout = Path(raw) / "layout.json"
            layout.write_text("", encoding="utf-8")
            stored, warning = read_layout_file(layout)
            self.assertIsNone(stored)
            self.assertEqual(warning, "坐标文件无法识别，已忽略")

    def test_absent_file_uses_defaults(self):
        with tempfile.TemporaryDirectory() as raw:
            stored, warning = read_layout_file(Path(raw) / "layout.json")
            self.assertIsNone(stored)
            self.assertIsNone(warning)
            merged = merge_positions(["START", "greet"], [("START", "greet")], stored)
            self.assertEqual(merged, default_positions(["START", "greet"], [("START", "greet")]))
