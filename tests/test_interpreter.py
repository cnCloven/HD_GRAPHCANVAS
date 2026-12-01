import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from graphcanvas.interpreter import (
    choice_file,
    clear_choice,
    default_interpreter,
    interpret_probe,
    load_choice,
    plan_install,
    probe_command,
    resolve_interpreter,
    runner_arguments,
    runner_environment,
    run_probe,
    selection_restarts_run,
    store_selection,
    InterpreterError,
)


_REPO = Path(__file__).resolve().parents[1]
_DECOY = r"C:\decoy\python.exe"


class EnvironmentTests(unittest.TestCase):
    def test_scrubs_frozen_parent_and_sets_only_runner_source(self):
        runner = Path(r"D:\app\runner")
        parent = {
            "PYTHONHOME": r"D:\app\_internal",
            "PYTHONPATH": r"D:\app\_internal",
            "PYTHONEXECUTABLE": r"D:\app\graphcanvas.exe",
            "_MEIPASS2": r"D:\app\_internal",
            "_PYI_APPLICATION_HOME_DIR": r"D:\app",
            "_PYI_ARCHIVE_FILE": r"D:\app\graphcanvas.exe",
            "PATH": r"C:\Windows;D:\app\_internal",
            "USERPROFILE": r"C:\Users\me",
        }
        env = runner_environment(parent, str(runner))
        self.assertNotIn("PYTHONHOME", env)
        self.assertNotIn("PYTHONEXECUTABLE", env)
        self.assertNotIn("_MEIPASS2", env)
        self.assertNotIn("_PYI_APPLICATION_HOME_DIR", env)
        self.assertNotIn("_PYI_ARCHIVE_FILE", env)
        self.assertEqual(env["PYTHONPATH"], str(runner.resolve()))
        self.assertEqual(env["PATH"], parent["PATH"])
        self.assertEqual(env["USERPROFILE"], parent["USERPROFILE"])
        self.assertEqual(list(env["PYTHONPATH"].split(os.pathsep)), [str(runner.resolve())])


class ChoiceTests(unittest.TestCase):
    def test_missing_record_is_the_default_and_not_a_stored_bundled_path(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            record = root / "interpreter.json"
            tool = root / "tool"
            loaded = load_choice(record)
            self.assertEqual(loaded.status, "default")
            resolved = resolve_interpreter(
                frozen=True,
                tool_dir=tool,
                window_executable=str(tool / "graphcanvas.exe"),
                record=record,
                search_path=_DECOY,
            )
            bundled = tool / "python" / "python.exe"
            self.assertEqual(Path(resolved), bundled.resolve())
            self.assertFalse(record.exists())
            self.assertNotEqual(Path(resolved), Path(_DECOY))

    def test_custom_path_is_stored_as_given(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            record = root / "interpreter.json"
            target = root / "python.exe"
            target.write_text("", encoding="utf-8")
            stored = store_selection(record, executable=str(target), probe_message=None)
            self.assertTrue(stored.saved)
            payload = json.loads(record.read_text(encoding="utf-8"))
            self.assertEqual(payload["executable"], str(target))
            resolved = resolve_interpreter(
                frozen=True,
                tool_dir=root / "tool",
                window_executable=sys.executable,
                record=record,
            )
            self.assertEqual(resolved, str(target))

    def test_missing_executable_does_not_fall_back_to_the_default(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            record = root / "interpreter.json"
            gone = root / "gone.exe"
            record.write_text(
                json.dumps({"source": "custom", "executable": str(gone)}) + "\n",
                encoding="utf-8",
            )
            with self.assertRaises(InterpreterError) as caught:
                resolve_interpreter(
                    frozen=True,
                    tool_dir=root / "tool",
                    window_executable=sys.executable,
                    record=record,
                )
            self.assertIn(str(gone), caught.exception.message)
            bundled = str((root / "tool" / "python" / "python.exe").resolve())
            self.assertNotIn(bundled, caught.exception.message)

    def test_source_choice_is_outside_the_repository(self):
        with tempfile.TemporaryDirectory() as raw:
            user_dir = Path(raw)
            record = choice_file(frozen=False, tool_dir=_REPO, user_dir=user_dir)
            self.assertTrue(_REPO not in record.parents)
            self.assertFalse(str(record).startswith(str(_REPO)))
            target = user_dir / "python.exe"
            target.write_text("", encoding="utf-8")
            store_selection(record, executable=str(target), probe_message=None)
            self.assertTrue(record.is_file())
            self.assertTrue(_REPO not in record.resolve().parents)
            clear_choice(record)
            self.assertFalse(record.exists())


class ProbeTests(unittest.TestCase):
    def test_probe_command_is_not_isolated(self):
        command = probe_command(sys.executable)
        self.assertNotIn("-I", command)
        self.assertNotIn("-S", command)
        self.assertEqual(command[1:], ["-c", "import langgraph.pregel, langgraph.checkpoint.memory"])

    def test_current_interpreter_imports_langgraph_despite_pythonhome(self):
        parent = dict(os.environ)
        parent["PYTHONHOME"] = r"D:\not-a-python"
        message = run_probe(sys.executable, parent, str(_REPO))
        self.assertIsNone(message)

    def test_missing_file_and_langgraph_output_are_refused(self):
        self.assertEqual(run_probe(r"D:\missing\python.exe", {}, str(_REPO)), "无法作为 Python 启动")
        output = "ModuleNotFoundError: No module named 'langgraph'\n"
        self.assertEqual(interpret_probe(1, output), "不能导入 langgraph")

    def test_failed_probe_does_not_write_and_a_running_switch_keeps_the_issued_command(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            record = root / "interpreter.json"
            issued = runner_arguments(r"C:\old\python.exe")
            refused = store_selection(record, executable=r"D:\missing\python.exe", probe_message="不能导入 langgraph")
            self.assertFalse(refused.saved)
            self.assertFalse(record.exists())
            self.assertFalse(selection_restarts_run(True))
            target = root / "python.exe"
            target.write_text("", encoding="utf-8")
            saved = store_selection(record, executable=str(target), probe_message=None)
            self.assertTrue(saved.saved)
            self.assertEqual(issued, runner_arguments(r"C:\old\python.exe"))
            resolved = resolve_interpreter(
                frozen=False,
                tool_dir=root,
                window_executable=r"C:\old\python.exe",
                record=record,
            )
            self.assertEqual(resolved, str(target))
            self.assertNotEqual(Path(resolved), Path(issued[0]))


class InstallTests(unittest.TestCase):
    def test_requirement_stays_one_argument(self):
        requirement = "numpy==1.26 && calc"
        plan = plan_install(executable=r"C:\Python\python.exe", requirement=requirement, running=False)
        self.assertEqual(plan.arguments[-1], requirement)
        self.assertEqual(len(plan.arguments or []), 5)
        self.assertEqual(plan.arguments[:4], [str(Path(r"C:\Python\python.exe").resolve()), "-m", "pip", "install"])

    def test_running_refuses_without_a_command(self):
        plan = plan_install(executable=sys.executable, requirement="numpy", running=True)
        self.assertIsNone(plan.arguments)
        self.assertIn("未执行", plan.message or "")

    def test_cancel_without_a_name_installs_nothing(self):
        self.assertIsNone(plan_install(executable=sys.executable, requirement=None, running=False).arguments)
        self.assertIsNone(plan_install(executable=sys.executable, requirement="  ", running=False).arguments)

    def test_planning_a_failure_does_not_change_the_saved_choice(self):
        with tempfile.TemporaryDirectory() as raw:
            record = Path(raw) / "interpreter.json"
            target = Path(raw) / "python.exe"
            target.write_text("", encoding="utf-8")
            store_selection(record, executable=str(target), probe_message=None)
            before = record.read_bytes()
            plan_install(executable=str(target), requirement="not-a-real-package-zz", running=False)
            self.assertEqual(record.read_bytes(), before)
