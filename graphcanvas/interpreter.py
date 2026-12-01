"""选择跑图的解释器，并准备它的环境。不启动图，也不打开窗口。"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path


_DROPPED = frozenset({"PYTHONHOME", "PYTHONPATH", "PYTHONEXECUTABLE", "_MEIPASS2"})
_PROBE = "import langgraph.pregel, langgraph.checkpoint.memory"
_CHOICE_NAME = "interpreter.json"


class InterpreterError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class LoadedChoice:
    status: str
    executable: str = ""
    message: str = ""


@dataclass(frozen=True)
class Selection:
    saved: bool
    message: str | None = None


@dataclass(frozen=True)
class InstallPlan:
    arguments: list[str] | None
    message: str | None


def runner_arguments(executable: str) -> list[str]:
    return [str(Path(executable).resolve()), "-m", "graphcanvas.runner"]


def default_interpreter(
    *,
    frozen: bool,
    tool_dir: Path | str,
    window_executable: str,
    search_path: str | None = None,
) -> str:
    """没有已保存的选择时用哪一个解释器。search_path 不会被读取。"""
    del search_path
    if frozen:
        return str((Path(tool_dir) / "python" / "python.exe").resolve())
    return str(Path(window_executable).resolve())


def runner_source_directory(*, frozen: bool, tool_dir: Path | str, source_root: Path | str) -> Path:
    if frozen:
        return Path(tool_dir) / "runner"
    return Path(source_root)


def runner_environment(parent: dict[str, str], runner_source: str) -> dict[str, str]:
    env: dict[str, str] = {}
    for key, value in parent.items():
        upper = key.upper()
        if upper in _DROPPED or upper.startswith("_PYI_"):
            continue
        env[key] = value
    env["PYTHONPATH"] = str(Path(runner_source).resolve())
    return env


def choice_file(*, frozen: bool, tool_dir: Path | str, user_dir: Path | str) -> Path:
    if frozen:
        return Path(tool_dir) / _CHOICE_NAME
    return Path(user_dir) / "graphcanvas" / _CHOICE_NAME


def load_choice(record: Path) -> LoadedChoice:
    if not record.is_file():
        return LoadedChoice("default")
    try:
        payload = json.loads(record.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return LoadedChoice("missing", message="解释器记录无法读取")
    if not isinstance(payload, dict):
        return LoadedChoice("missing", message="解释器记录无法读取")
    source = payload.get("source")
    if source == "default":
        return LoadedChoice("default")
    if source != "custom":
        return LoadedChoice("missing", message="解释器记录无法读取")
    executable = payload.get("executable")
    if not isinstance(executable, str) or not executable:
        return LoadedChoice("missing", message="解释器记录无法读取")
    if not Path(executable).is_file():
        return LoadedChoice("missing", executable=executable, message=f"找不到所选的解释器：{executable}")
    return LoadedChoice("custom", executable=executable)


def resolve_interpreter(
    *,
    frozen: bool,
    tool_dir: Path | str,
    window_executable: str,
    record: Path,
    search_path: str | None = None,
) -> str:
    loaded = load_choice(record)
    if loaded.status == "missing":
        raise InterpreterError(loaded.message)
    if loaded.status == "custom":
        return loaded.executable
    return default_interpreter(
        frozen=frozen,
        tool_dir=tool_dir,
        window_executable=window_executable,
        search_path=search_path,
    )


def store_selection(record: Path, *, executable: str, probe_message: str | None) -> Selection:
    if probe_message:
        return Selection(False, probe_message)
    record.parent.mkdir(parents=True, exist_ok=True)
    payload = {"source": "custom", "executable": executable}
    record.write_text(json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8")
    return Selection(True, None)


def clear_choice(record: Path) -> None:
    if record.is_file():
        record.unlink()


def selection_restarts_run(running: bool) -> bool:
    """选择解释器从不替换已经启动的运行进程。"""
    del running
    return False


def probe_command(executable: str) -> list[str]:
    return [str(Path(executable).resolve()), "-c", _PROBE]


def interpret_probe(returncode: int, output: str) -> str | None:
    if returncode == 0:
        return None
    if "langgraph" in output:
        return "不能导入 langgraph"
    text = output.strip()
    return text or "无法作为 Python 启动"


def run_probe(executable: str, parent_env: dict[str, str], runner_source: str) -> str | None:
    if not Path(executable).is_file():
        return "无法作为 Python 启动"
    command = probe_command(executable)
    env = runner_environment(parent_env, runner_source)
    completed = subprocess.run(
        command,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    output = f"{completed.stdout or ''}{completed.stderr or ''}"
    return interpret_probe(completed.returncode, output)


def plan_install(*, executable: str, requirement: str | None, running: bool) -> InstallPlan:
    if running:
        return InstallPlan(None, "运行还没结束，安装未执行")
    if requirement is None or not requirement.strip():
        return InstallPlan(None, None)
    return InstallPlan(
        [str(Path(executable).resolve()), "-m", "pip", "install", requirement],
        None,
    )
