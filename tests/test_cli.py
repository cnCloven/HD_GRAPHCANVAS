import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


class CliTests(unittest.TestCase):
    def test_launch_without_langgraph_json_stays_open(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            self._assert_stays_open(root)

    def test_multiple_entries_still_open_an_empty_window(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "a.py").write_text("a = 1\n", encoding="utf-8")
            (root / "b.py").write_text("b = 1\n", encoding="utf-8")
            (root / "langgraph.json").write_text(
                '{"graphs": {"alpha": "./a.py:graph", "beta": "./b.py:graph"}}',
                encoding="utf-8",
            )
            self._assert_stays_open(root)

    def _assert_stays_open(self, root: Path) -> None:
        before = {path.name: path.read_bytes() for path in root.iterdir()}
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.Popen(
            [sys.executable, "-m", "graphcanvas"],
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
        exited_early = False
        code = None
        err = ""
        try:
            try:
                _out, err = proc.communicate(timeout=2)
                exited_early = True
                code = proc.returncode
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    _out, err = proc.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    _out, err = proc.communicate()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
        after = {path.name: path.read_bytes() for path in root.iterdir()}
        self.assertEqual(before, after)
        self.assertNotIn("无法定位", err or "")
        self.assertFalse(exited_early, f"进程已退出，退出码 {code}，stderr={err!r}")

    def test_import_does_not_create_qapplication(self):
        script = textwrap.dedent(
            """
            import graphcanvas
            from PySide6.QtWidgets import QApplication
            raise SystemExit(0 if QApplication.instance() is None else 1)
            """
        )
        proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
