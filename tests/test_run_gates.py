import sys
import unittest
from unittest.mock import patch

from pathlib import Path

from graphcanvas.interpreter import default_interpreter
from graphcanvas.run_gates import (
    UnclosedArguments,
    allows_breakpoint,
    ordinary_node_names,
    packaged_launch,
    runner_arguments,
    split_run_arguments,
)


class BreakpointGateTests(unittest.TestCase):
    def test_ordinary_node_can_be_a_breakpoint(self):
        names = ["START", "greet", "process", "END"]
        self.assertTrue(allows_breakpoint("greet", names))
        self.assertTrue(allows_breakpoint("process", names))
        self.assertEqual(ordinary_node_names(names), ["greet", "process"])

    def test_start_end_and_unknown_names_are_rejected(self):
        names = ["START", "greet", "END"]
        self.assertFalse(allows_breakpoint("START", names))
        self.assertFalse(allows_breakpoint("END", names))
        self.assertFalse(allows_breakpoint("nope", names))
        self.assertFalse(allows_breakpoint("START", ["START"]))


class RunnerCommandTests(unittest.TestCase):
    def test_frozen_default_is_the_bundled_interpreter_not_path(self):
        tool = Path(r"D:\dist\graphcanvas")
        decoy = r"C:\decoy\python.exe"
        chosen = default_interpreter(
            frozen=True,
            tool_dir=tool,
            window_executable=str(tool / "graphcanvas.exe"),
            search_path=decoy,
        )
        args = runner_arguments(chosen)
        self.assertEqual(Path(args[0]), (tool / "python" / "python.exe").resolve())
        self.assertEqual(args[1:], ["-m", "graphcanvas.runner"])
        self.assertNotIn("--runner", args)
        self.assertNotEqual(Path(args[0]), Path(decoy))

    def test_source_uses_the_window_python_not_path(self):
        decoy = r"C:\decoy\python.exe"
        chosen = default_interpreter(
            frozen=False,
            tool_dir=Path(r"D:\repo"),
            window_executable=r"C:\Python\python.exe",
            search_path=decoy,
        )
        args = runner_arguments(chosen)
        self.assertEqual(args, [str(Path(r"C:\Python\python.exe").resolve()), "-m", "graphcanvas.runner"])
        self.assertNotEqual(Path(args[0]), Path(decoy))
        self.assertNotIn("--runner", args)


class RunArgumentSplitTests(unittest.TestCase):
    def test_two_words(self):
        self.assertEqual(split_run_arguments("alpha beta"), ["alpha", "beta"])

    def test_double_quotes_keep_the_space_and_drop_the_marks(self):
        self.assertEqual(split_run_arguments('alpha "beta gamma"'), ["alpha", "beta gamma"])

    def test_single_quotes_keep_the_space_and_drop_the_marks(self):
        self.assertEqual(split_run_arguments("alpha 'beta gamma'"), ["alpha", "beta gamma"])

    def test_backslash_and_hash_stay_literal(self):
        self.assertEqual(split_run_arguments(r"C:\temp\a #keep"), [r"C:\temp\a", "#keep"])

    def test_empty_quotes_are_one_empty_argument(self):
        self.assertEqual(split_run_arguments('alpha "" beta'), ["alpha", "", "beta"])

    def test_quotes_glue_to_the_adjacent_word(self):
        self.assertEqual(split_run_arguments('foo"bar baz"'), ["foobar baz"])

    def test_blank_text_is_no_arguments(self):
        self.assertEqual(split_run_arguments(""), [])
        self.assertEqual(split_run_arguments(" \t "), [])

    def test_unclosed_quotes_fail_without_raising(self):
        for text in ('"alpha', "'alpha"):
            result = split_run_arguments(text)
            self.assertIsInstance(result, UnclosedArguments)
            self.assertIn("引号没有成对", result.message)


class FrozenTests(unittest.TestCase):
    def test_explicit_flag(self):
        self.assertTrue(packaged_launch(True))
        self.assertFalse(packaged_launch(False))

    def test_reads_sys_frozen(self):
        with patch.object(sys, "frozen", True, create=True):
            self.assertTrue(packaged_launch())
        with patch.object(sys, "frozen", False, create=True):
            self.assertFalse(packaged_launch())
