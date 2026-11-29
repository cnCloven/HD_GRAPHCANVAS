import sys
import unittest
from unittest.mock import patch

from graphcanvas.run_gates import (
    allows_breakpoint,
    ordinary_node_names,
    packaged_launch,
    runner_arguments,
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
    def test_frozen_relaunches_itself(self):
        args = runner_arguments(r"D:\dist\graphcanvas.exe", True)
        self.assertEqual(args, [r"D:\dist\graphcanvas.exe", "--runner"])
        self.assertTrue(args)
        self.assertIn("--runner", args)

    def test_source_uses_module(self):
        args = runner_arguments(r"C:\Python\python.exe", False)
        self.assertEqual(args, [r"C:\Python\python.exe", "-m", "graphcanvas.runner"])
        self.assertNotIn("--runner", args)


class FrozenTests(unittest.TestCase):
    def test_explicit_flag(self):
        self.assertTrue(packaged_launch(True))
        self.assertFalse(packaged_launch(False))

    def test_reads_sys_frozen(self):
        with patch.object(sys, "frozen", True, create=True):
            self.assertTrue(packaged_launch())
        with patch.object(sys, "frozen", False, create=True):
            self.assertFalse(packaged_launch())
