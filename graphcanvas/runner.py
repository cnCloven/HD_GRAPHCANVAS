"""在独立进程里执行用户文件的 __main__。协议在 stderr，用户打印留在 stdout。"""

from __future__ import annotations

import json
import os
import sys
import threading
import traceback
from pathlib import Path


_bypass = threading.local()
_emit_lock = threading.Lock()


def emit(event: dict) -> None:
    line = json.dumps(event, ensure_ascii=False) + "\n"
    with _emit_lock:
        sys.stderr.buffer.write(line.encode("utf-8"))
        sys.stderr.buffer.flush()


def pack_values(values) -> dict:
    plain = dict(values) if isinstance(values, dict) else values
    try:
        json.dumps(plain)
    except TypeError:
        return {"values": None, "repr": repr(plain), "serializable": False}
    return {"values": plain, "serializable": True}


def attach_session_checkpointer(graph):
    """复制一张图再放上内存检查点，不改调用方手里的那张。"""
    from langgraph.checkpoint.memory import MemorySaver

    return graph.copy(update={"checkpointer": MemorySaver()})


def _is_graph_folder(entry: str, folder: Path) -> bool:
    if entry in ("", "."):
        return True
    try:
        return Path(entry).resolve() == folder
    except OSError:
        return False


def _prepare_folder(path: Path) -> None:
    folder = path.parent.resolve()
    os.chdir(folder)
    # 不把图所在目录放进 sys.path，旁边的模块不会被导入。
    sys.path = [entry for entry in sys.path if not _is_graph_folder(entry, folder)]


def _write_stdout(text: str) -> None:
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.buffer.flush()


def _announce(name: str) -> None:
    _write_stdout(f"进入 {name}\n")
    emit({"event": "node", "name": name})


def _task_start_name(chunk) -> str | None:
    if not isinstance(chunk, dict):
        return None
    if "input" not in chunk or "result" in chunk:
        return None
    name = chunk.get("name")
    if not isinstance(name, str) or name in ("", "START", "END"):
        return None
    return name


class RunControl:
    def __init__(self) -> None:
        self.interrupt_before: list[str] = []
        self.resume_event = threading.Event()
        self.paused = False
        self.called = 0
        self.last_values = None
        self._serial = 0

    def drive(self, graph, value):
        """跑用户的一次 invoke。参数原样传给副本，不替换、不补充。"""
        self.called += 1
        self._serial += 1
        config = {"configurable": {"thread_id": f"canvas-{self._serial}"}}
        _bypass.on = True
        try:
            session_graph = attach_session_checkpointer(graph)
            announced: set[str] = set()
            incoming = value
            while True:
                for chunk in session_graph.stream(
                    incoming,
                    config,
                    stream_mode="tasks",
                    interrupt_before=list(self.interrupt_before),
                    durability="sync",
                ):
                    name = _task_start_name(chunk)
                    if name is None:
                        continue
                    if name in announced:
                        announced.discard(name)
                        continue
                    _announce(name)
                snapshot = session_graph.get_state(config)
                self.last_values = snapshot.values
                nxt = [str(name) for name in snapshot.next if str(name) not in ("START", "END")]
                if not nxt:
                    return snapshot.values
                self.resume_event.clear()
                self.paused = True
                for name in nxt:
                    _announce(name)
                    announced.add(name)
                emit({"event": "paused", "next": nxt, **pack_values(snapshot.values)})
                self.resume_event.wait()
                self.paused = False
                incoming = None
        finally:
            _bypass.on = False


def _install_hook(control: RunControl):
    from langgraph.pregel import Pregel

    original = Pregel.invoke

    def hooked(self, input, config=None, **kwargs):
        if getattr(_bypass, "on", False):
            return original(self, input, config, **kwargs)
        return control.drive(self, input)

    Pregel.invoke = hooked
    return original


def _restore_hook(original) -> None:
    from langgraph.pregel import Pregel

    Pregel.invoke = original


def _exec_as_main(path: Path, arguments: list[str] | None) -> None:
    _prepare_folder(path)
    if arguments is not None:
        sys.argv = [str(path), *arguments]
    source = path.read_text(encoding="utf-8")
    namespace = {
        "__name__": "__main__",
        "__file__": str(path),
        "__package__": None,
    }
    # 本模块开了 postponed annotations。compile 默认会把这个开关继承给用户文件，
    # LangGraph 随后到 runner 的 __main__ 里找 Annotated，而不是用户文件的全局。
    exec(compile(source, str(path), "exec", dont_inherit=True), namespace)


def _run_user_file(path: Path, control: RunControl, arguments: list[str] | None) -> None:
    original = _install_hook(control)
    try:
        try:
            _exec_as_main(path, arguments)
        except Exception as exc:
            emit({"event": "error", "message": str(exc), "traceback": traceback.format_exc()})
            os._exit(1)
        if control.called == 0:
            _write_stdout("这次没有调用图\n")
            emit({"event": "done", "next": [], "values": {}, "serializable": True})
            return
        emit({"event": "done", "next": [], **pack_values(control.last_values)})
    finally:
        _restore_hook(original)


def _read_command() -> dict | None:
    line = sys.stdin.buffer.readline()
    if line == b"":
        return None
    text = line.decode("utf-8").strip()
    if not text:
        return {}
    return json.loads(text)


def _run_command(control: RunControl, worker: threading.Thread | None, command: dict) -> threading.Thread | None:
    kind = command.get("cmd")
    interrupt_before = list(command.get("interrupt_before") or [])
    if kind == "start":
        raw_arguments = command.get("arguments")
        arguments: list[str] | None = None
        if raw_arguments not in (None, []):
            if not isinstance(raw_arguments, list) or any(not isinstance(item, str) for item in raw_arguments):
                raise RuntimeError("arguments 必须是字符串列表")
            arguments = list(raw_arguments)
        control.interrupt_before = interrupt_before
        control.resume_event = threading.Event()
        control.paused = False
        control.called = 0
        control.last_values = None
        thread = threading.Thread(
            target=_run_user_file,
            args=(Path(command["path"]), control, arguments),
            daemon=True,
        )
        thread.start()
        return thread
    if kind == "resume":
        if worker is None or not worker.is_alive() or not control.paused:
            raise RuntimeError("没有可继续的运行")
        control.interrupt_before = interrupt_before
        control.resume_event.set()
        return worker
    raise RuntimeError("未知命令")


def main() -> int:
    control = RunControl()
    worker: threading.Thread | None = None
    while True:
        try:
            command = _read_command()
        except json.JSONDecodeError as exc:
            emit({"event": "error", "message": str(exc), "traceback": traceback.format_exc()})
            return 1
        if command is None:
            return 0
        if command == {}:
            continue
        try:
            worker = _run_command(control, worker, command)
        except Exception as exc:
            emit({"event": "error", "message": str(exc), "traceback": traceback.format_exc()})
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
