import json
import tempfile
import unittest
from pathlib import Path

from graphcanvas.locate import LocateError, LocateSuccess, locate_graph


def _write_config(root: Path, graphs: dict) -> None:
    (root / "langgraph.json").write_text(
        json.dumps({"graphs": graphs}),
        encoding="utf-8",
    )


class LocateTests(unittest.TestCase):
    def test_one_entry_returns_file_and_variable(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "main.py").write_text("x = 1\n", encoding="utf-8")
            _write_config(root, {"simple": "./main.py:graph"})
            before = sorted(path.name for path in root.iterdir())
            result = locate_graph(root)
            after = sorted(path.name for path in root.iterdir())
            self.assertEqual(before, after)
            self.assertIsInstance(result, LocateSuccess)
            assert isinstance(result, LocateSuccess)
            self.assertEqual(result.variable, "graph")
            self.assertEqual(result.source_path.name, "main.py")

    def test_missing_config_creates_nothing(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            result = locate_graph(root)
            self.assertIsInstance(result, LocateError)
            self.assertIn("无法定位", result.message)
            self.assertEqual(list(root.iterdir()), [])

    def test_empty_graphs_creates_nothing(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _write_config(root, {})
            before = sorted(path.name for path in root.iterdir())
            result = locate_graph(root)
            after = sorted(path.name for path in root.iterdir())
            self.assertIsInstance(result, LocateError)
            self.assertEqual(before, after)

    def test_multiple_entries_lists_ids_and_opens_nothing(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "a.py").write_text("a = 1\n", encoding="utf-8")
            (root / "b.py").write_text("b = 1\n", encoding="utf-8")
            _write_config(root, {"alpha": "./a.py:graph", "beta": "./b.py:graph"})
            before = {path.name: path.read_bytes() for path in root.iterdir()}
            result = locate_graph(root)
            after = {path.name: path.read_bytes() for path in root.iterdir()}
            self.assertIsInstance(result, LocateError)
            self.assertIn("alpha", result.message)
            self.assertIn("beta", result.message)
            self.assertEqual(before, after)

    def test_missing_source_is_not_created(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _write_config(root, {"simple": "./missing.py:graph"})
            result = locate_graph(root)
            self.assertIsInstance(result, LocateError)
            self.assertFalse((root / "missing.py").exists())
