import subprocess
import sys
import time
import unittest

from graphcanvas.job import Job

_WAIT = "import time; time.sleep(120)"


def _exited(proc: subprocess.Popen, timeout: float = 5) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            return True
        time.sleep(0.02)
    return proc.poll() is not None


def _reap(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=5)


class JobTests(unittest.TestCase):
    def test_closing_the_last_handle_removes_only_the_assigned_process(self):
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        assigned = subprocess.Popen([sys.executable, "-c", _WAIT], creationflags=flags)
        other = subprocess.Popen([sys.executable, "-c", _WAIT], creationflags=flags)
        job = Job()
        try:
            self.assertIsNone(assigned.poll())
            self.assertIsNone(other.poll())
            self.assertTrue(job.assign(assigned.pid))
            self.assertIsNone(assigned.poll())
            self.assertIsNone(other.poll())
            job.close()
            self.assertTrue(_exited(assigned), "放进组的进程还在")
            self.assertIsNone(other.poll(), "没放进组的进程被结束了")
        finally:
            job.close()
            _reap(assigned)
            _reap(other)
