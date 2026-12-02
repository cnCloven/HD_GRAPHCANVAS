import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from langgraph.graph import END, START, StateGraph

from graphcanvas.runner import attach_session_checkpointer

RUN_GRAPH = """from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class SimpleState(TypedDict):
    message: str
    processed: bool

def greet_node(state: SimpleState) -> dict:
    print("GREET-RAN", flush=True)
    return {"message": "你好！" + state["message"]}

def process_node(state: SimpleState) -> dict:
    print("PROCESS-RAN", flush=True)
    return {"processed": True}

builder = StateGraph(SimpleState)
builder.add_node("greet", greet_node)
builder.add_node("process", process_node)
builder.add_edge(START, "greet")
builder.add_edge("greet", "process")
builder.add_edge("process", END)
graph = builder.compile()
if __name__ == "__main__":
    graph.invoke({"message": "世界", "processed": False})
"""

RAISE_GRAPH = """from langgraph.graph import StateGraph, START, END

def greet_node(state):
    raise RuntimeError("node-broke")

builder = StateGraph(dict)
builder.add_node("greet", greet_node)
builder.add_edge(START, "greet")
builder.add_edge("greet", END)
graph = builder.compile()
if __name__ == "__main__":
    graph.invoke({})
"""

BYTES_GRAPH = """from langgraph.graph import StateGraph, START, END

def node(state):
    return {"blob": b"abc"}

builder = StateGraph(dict)
builder.add_node("n", node)
builder.add_edge(START, "n")
builder.add_edge("n", END)
graph = builder.compile()
if __name__ == "__main__":
    graph.invoke({})
"""

class RunnerClient:
    def __init__(self, cwd: Path):
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        root = str(Path(__file__).resolve().parents[1])
        env["PYTHONPATH"] = root + os.pathsep + env.get("PYTHONPATH", "")
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "graphcanvas.runner"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd,
            env=env,
        )
        self.events: queue.Queue[bytes] = queue.Queue()
        self.stdout_parts: list[str] = []
        threading.Thread(target=self._read_stderr, daemon=True).start()
        threading.Thread(target=self._read_stdout, daemon=True).start()

    def _read_stderr(self) -> None:
        assert self.proc.stderr is not None
        for line in self.proc.stderr:
            self.events.put(line)

    def _read_stdout(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self.stdout_parts.append(line.decode("utf-8", errors="replace"))

    def send(self, command: dict) -> None:
        assert self.proc.stdin is not None
        payload = (json.dumps(command, ensure_ascii=False) + "\n").encode("utf-8")
        self.proc.stdin.write(payload)
        self.proc.stdin.flush()

    def event(self, timeout: float = 20) -> dict:
        line = self.events.get(timeout=timeout)
        return json.loads(line.decode("utf-8"))

    def signal(self, timeout: float = 20) -> dict:
        while True:
            event = self.event(timeout)
            if event.get("event") != "node":
                return event

    def stdout_text(self) -> str:
        return "".join(self.stdout_parts)

    def wait_stdout(self, text: str, timeout: float = 5) -> str:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            current = self.stdout_text()
            if text in current:
                return current
            time.sleep(0.02)
        return self.stdout_text()

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=5)
        for stream in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
            if stream is None:
                continue
            try:
                stream.close()
            except OSError:
                pass


def _start(path: Path, variable: str = "graph", interrupt_before=None) -> dict:
    return {
        "cmd": "start",
        "path": str(path),
        "variable": variable,
        "interrupt_before": [] if interrupt_before is None else interrupt_before,
    }


class BootTests(unittest.TestCase):
    def test_main_waits_for_start_and_uses_the_file_directory(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            home = root / "home"
            graph_dir = root / "graph"
            home.mkdir()
            graph_dir.mkdir()
            source = graph_dir / "graph.py"
            source.write_text(
                "from pathlib import Path\n"
                "if __name__ == '__main__':\n"
                "    Path('ran.marker').write_text(__name__, encoding='utf-8')\n",
                encoding="utf-8",
            )
            marker = graph_dir / "ran.marker"
            client = RunnerClient(home)
            try:
                self.assertFalse(marker.exists())
                self.assertFalse((home / "ran.marker").exists())
                client.send(_start(source))
                event = client.signal()
                self.assertEqual(event["event"], "done")
                text = client.wait_stdout("这次没有调用图")
                self.assertIn("这次没有调用图", text)
                self.assertTrue(marker.is_file())
                self.assertEqual(marker.read_text(encoding="utf-8"), "__main__")
                self.assertFalse((home / "ran.marker").exists())
            finally:
                client.close()


class RunToEndTests(unittest.TestCase):
    def test_copy_keeps_the_original_checkpointer(self):
        builder = StateGraph(dict)
        builder.add_node("n", lambda state: state)
        builder.add_edge(START, "n")
        builder.add_edge("n", END)
        original = builder.compile()
        running = attach_session_checkpointer(original)
        self.assertIsNone(original.checkpointer)
        self.assertIsNot(running, original)
        self.assertIsNotNone(running.checkpointer)
        self.assertIsNone(original.checkpointer)

    def test_empty_interrupt_emits_done_without_writing_the_file(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(RUN_GRAPH, encoding="utf-8")
            before = path.read_bytes()
            client = RunnerClient(Path(raw))
            try:
                client.send(_start(path, interrupt_before=[]))
                event = client.signal()
                self.assertEqual(event["event"], "done")
                self.assertEqual(event["next"], [])
                self.assertIn("你好！世界", event["values"]["message"])
                self.assertIs(event["values"]["processed"], True)
                text = client.wait_stdout("GREET-RAN")
                self.assertLess(text.index("进入 greet"), text.index("GREET-RAN"))
                self.assertIn("进入 process", text)
                self.assertNotIn("进入 START", text)
                self.assertNotIn("进入 END", text)
                self.assertEqual(path.read_bytes(), before)
            finally:
                client.close()

    def test_silent_node_still_logs_its_name(self):
        source = """from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class SimpleState(TypedDict):
    message: str

def quiet(state: SimpleState) -> dict:
    return {"message": state["message"] + "!"}

builder = StateGraph(SimpleState)
builder.add_node("quiet", quiet)
builder.add_edge(START, "quiet")
builder.add_edge("quiet", END)
graph = builder.compile()
if __name__ == "__main__":
    graph.invoke({"message": "静"})
"""
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(source, encoding="utf-8")
            client = RunnerClient(Path(raw))
            try:
                client.send(_start(path))
                event = client.signal()
                self.assertEqual(event["event"], "done")
                text = client.wait_stdout("进入 quiet")
                self.assertIn("进入 quiet", text)
                self.assertNotIn("进入 START", text)
                self.assertNotIn("进入 END", text)
            finally:
                client.close()


class BreakpointTests(unittest.TestCase):
    def _graph(self, raw: str) -> tuple[Path, Path]:
        root = Path(raw)
        path = root / "graph.py"
        path.write_text(RUN_GRAPH, encoding="utf-8")
        return root, path

    def test_stops_before_each_listed_node(self):
        with tempfile.TemporaryDirectory() as raw:
            root, path = self._graph(raw)
            client = RunnerClient(root)
            try:
                client.send(_start(path, interrupt_before=["greet", "process"]))
                paused = client.signal()
                self.assertEqual(paused["event"], "paused")
                self.assertEqual(paused["next"], ["greet"])
                self.assertEqual(paused["values"]["message"], "世界")
                seen = client.wait_stdout("进入 greet")
                self.assertNotIn("GREET-RAN", seen)
                client.send({"cmd": "resume", "interrupt_before": ["process"]})
                nxt = client.signal()
                self.assertEqual(nxt["event"], "paused")
                self.assertEqual(nxt["next"], ["process"])
                self.assertIn("你好！世界", nxt["values"]["message"])
                self.assertIs(nxt["values"]["processed"], False)
                self.assertIn("GREET-RAN", client.stdout_text())
                self.assertNotIn("PROCESS-RAN", client.stdout_text())
            finally:
                client.close()

    def test_resume_without_a_later_breakpoint_finishes(self):
        with tempfile.TemporaryDirectory() as raw:
            root, path = self._graph(raw)
            client = RunnerClient(root)
            try:
                client.send(_start(path, interrupt_before=["greet"]))
                self.assertEqual(client.signal()["next"], ["greet"])
                client.send({"cmd": "resume", "interrupt_before": []})
                done = client.signal()
                self.assertEqual(done["event"], "done")
                self.assertIn("你好！世界", done["values"]["message"])
                self.assertIs(done["values"]["processed"], True)
            finally:
                client.close()


class StepTests(unittest.TestCase):
    def test_step_visits_ordinary_nodes_and_does_not_stop_on_end(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            path = root / "graph.py"
            path.write_text(RUN_GRAPH, encoding="utf-8")
            client = RunnerClient(root)
            try:
                nodes = ["greet", "process"]
                client.send(_start(path, interrupt_before=nodes))
                first = client.signal()
                self.assertEqual(first["event"], "paused")
                self.assertEqual(first["next"], ["greet"])
                self.assertEqual(first["values"]["message"], "世界")
                client.send({"cmd": "resume", "interrupt_before": nodes})
                second = client.signal()
                self.assertEqual(second["event"], "paused")
                self.assertEqual(second["next"], ["process"])
                self.assertNotIn("END", second["next"])
                client.send({"cmd": "resume", "interrupt_before": nodes})
                done = client.signal()
                self.assertEqual(done["event"], "done")
                self.assertEqual(done["next"], [])
                self.assertNotIn("END", done["next"])
                self.assertIs(done["values"]["processed"], True)
            finally:
                client.close()


class LoopTests(unittest.TestCase):
    def test_two_invokes_log_in_order(self):
        source = """from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class SimpleState(TypedDict):
    message: str

def greet(state: SimpleState) -> dict:
    print("GREET-" + state["message"], flush=True)
    return {"message": state["message"]}

builder = StateGraph(SimpleState)
builder.add_node("greet", greet)
builder.add_edge(START, "greet")
builder.add_edge("greet", END)
graph = builder.compile()
if __name__ == "__main__":
    graph.invoke({"message": "一"})
    graph.invoke({"message": "二"})
"""
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "graph.py"
            path.write_text(source, encoding="utf-8")
            client = RunnerClient(Path(raw))
            try:
                client.send(_start(path))
                event = client.signal()
                self.assertEqual(event["event"], "done")
                text = client.wait_stdout("GREET-二")
                self.assertLess(text.index("进入 greet"), text.index("GREET-一"))
                self.assertLess(text.index("GREET-一"), text.rindex("进入 greet"))
                self.assertLess(text.rindex("进入 greet"), text.index("GREET-二"))
            finally:
                client.close()


class SingleFileTests(unittest.TestCase):
    def test_neighbor_module_is_not_imported(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "graphcanvas_only_neighbor.py").write_text(
                'from pathlib import Path\nPath("neighbor.marker").write_text("ran", encoding="utf-8")\n',
                encoding="utf-8",
            )
            graph = root / "graph.py"
            graph.write_text(
                "import graphcanvas_only_neighbor\n"
                "from langgraph.graph import StateGraph, START, END\n"
                "builder = StateGraph(dict)\n"
                'builder.add_node("n", lambda state: state)\n'
                'builder.add_edge(START, "n")\n'
                'builder.add_edge("n", END)\n'
                "graph = builder.compile()\n",
                encoding="utf-8",
            )
            client = RunnerClient(root)
            try:
                client.send(_start(graph, interrupt_before=[]))
                event = client.signal()
                self.assertEqual(event["event"], "error")
                self.assertIn("graphcanvas_only_neighbor", event["message"])
                self.assertFalse((root / "neighbor.marker").exists())
            finally:
                client.close()


ARGV_GRAPH = """import json
import sys
from pathlib import Path
from langgraph.graph import StateGraph, START, END

def node(state):
    return {}

builder = StateGraph(dict)
builder.add_node("n", node)
builder.add_edge(START, "n")
builder.add_edge("n", END)
graph = builder.compile()
if __name__ == "__main__":
    Path("ran.marker").write_text("ran", encoding="utf-8")
    print("ARGV " + json.dumps(sys.argv, ensure_ascii=False), flush=True)
    graph.invoke({})
"""


def _printed_argv(text: str) -> list:
    lines = [line for line in text.splitlines() if line.startswith("ARGV ")]
    if len(lines) != 1:
        raise AssertionError(text)
    return json.loads(lines[0][len("ARGV ") :])


class ArgvTests(unittest.TestCase):
    def _source(self, raw: str) -> tuple[Path, Path]:
        root = Path(raw)
        path = root / "graph.py"
        path.write_text(ARGV_GRAPH, encoding="utf-8")
        return root, path

    def test_missing_and_empty_arguments_leave_argv_alone(self):
        with tempfile.TemporaryDirectory() as raw:
            root, path = self._source(raw)
            seen = []
            for extra in ({}, {"arguments": []}):
                client = RunnerClient(root)
                try:
                    client.send({**_start(path, interrupt_before=[]), **extra})
                    self.assertEqual(client.signal()["event"], "done")
                    seen.append(_printed_argv(client.wait_stdout("ARGV ")))
                finally:
                    client.close()
            self.assertEqual(seen[0], seen[1])
            self.assertNotEqual(seen[0][0], str(path))

    def test_arguments_become_sys_argv_after_the_file_path(self):
        with tempfile.TemporaryDirectory() as raw:
            root, path = self._source(raw)
            client = RunnerClient(root)
            try:
                command = _start(path, interrupt_before=[])
                command["arguments"] = ["alpha", "beta gamma"]
                client.send(command)
                self.assertEqual(client.signal()["event"], "done")
                self.assertEqual(
                    _printed_argv(client.wait_stdout("ARGV ")),
                    [str(path), "alpha", "beta gamma"],
                )
            finally:
                client.close()

    def test_non_string_argument_errors_before_the_file_runs(self):
        with tempfile.TemporaryDirectory() as raw:
            root, path = self._source(raw)
            client = RunnerClient(root)
            try:
                command = _start(path, interrupt_before=[])
                command["arguments"] = ["alpha", 1]
                client.send(command)
                event = client.signal()
                self.assertEqual(event["event"], "error")
                self.assertIn("arguments", event["message"])
                self.assertFalse((root / "ran.marker").exists())
            finally:
                client.close()

    def test_resume_does_not_print_argv_again(self):
        with tempfile.TemporaryDirectory() as raw:
            root, path = self._source(raw)
            client = RunnerClient(root)
            try:
                command = _start(path, interrupt_before=["n"])
                command["arguments"] = ["alpha"]
                client.send(command)
                paused = client.signal()
                self.assertEqual(paused["event"], "paused")
                printed = _printed_argv(client.wait_stdout("ARGV "))
                self.assertEqual(printed, [str(path), "alpha"])
                client.send({"cmd": "resume", "interrupt_before": []})
                self.assertEqual(client.signal()["event"], "done")
                self.assertEqual(_printed_argv(client.stdout_text()), printed)
            finally:
                client.close()


class FailureTests(unittest.TestCase):
    def test_exception_emits_error_and_exits(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            path = root / "graph.py"
            path.write_text(RAISE_GRAPH, encoding="utf-8")
            client = RunnerClient(root)
            try:
                client.send(_start(path, interrupt_before=[]))
                event = client.signal()
                self.assertEqual(event["event"], "error")
                self.assertIn("node-broke", event["traceback"])
                self.assertIsNotNone(client.proc.wait(timeout=5))
                self.assertNotEqual(client.proc.returncode, 0)
                with self.assertRaises(OSError):
                    client.send({"cmd": "resume", "interrupt_before": []})
            finally:
                client.close()

    def test_non_json_state_includes_repr(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            path = root / "graph.py"
            path.write_text(BYTES_GRAPH, encoding="utf-8")
            client = RunnerClient(root)
            try:
                client.send(_start(path, interrupt_before=[]))
                event = client.signal()
                self.assertEqual(event["event"], "done")
                self.assertFalse(event["serializable"])
                self.assertIn("b'abc'", event["repr"])
            finally:
                client.close()
