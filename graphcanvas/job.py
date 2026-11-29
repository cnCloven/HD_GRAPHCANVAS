"""把运行进程放进会随句柄关闭而结束的 Windows Job。"""

from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

_KILL_ON_JOB_CLOSE = 0x2000
_JOB_EXTENDED_LIMIT = 9
_PROCESS_TERMINATE = 0x0001
_PROCESS_SET_QUOTA = 0x0100

_KERNEL32 = None


class _BasicLimit(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class _IoCounters(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_ulonglong),
        ("WriteOperationCount", ctypes.c_ulonglong),
        ("OtherOperationCount", ctypes.c_ulonglong),
        ("ReadTransferCount", ctypes.c_ulonglong),
        ("WriteTransferCount", ctypes.c_ulonglong),
        ("OtherTransferCount", ctypes.c_ulonglong),
    ]


class _ExtendedLimit(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicLimit),
        ("IoInfo", _IoCounters),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def _kernel32():
    global _KERNEL32
    if _KERNEL32 is not None:
        return _KERNEL32
    library = ctypes.WinDLL("kernel32", use_last_error=True)
    library.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    library.CreateJobObjectW.restype = wintypes.HANDLE
    library.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
    ]
    library.SetInformationJobObject.restype = wintypes.BOOL
    library.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    library.OpenProcess.restype = wintypes.HANDLE
    library.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    library.AssignProcessToJobObject.restype = wintypes.BOOL
    library.CloseHandle.argtypes = [wintypes.HANDLE]
    library.CloseHandle.restype = wintypes.BOOL
    _KERNEL32 = library
    return library


class Job:
    """带 KILL_ON_JOB_CLOSE 的进程组。最后一个句柄关闭后，组里的进程结束。"""

    def __init__(self) -> None:
        self._handle = None
        if os.name != "nt":
            return
        kernel = _kernel32()
        handle = kernel.CreateJobObjectW(None, None)
        if not handle:
            return
        info = _ExtendedLimit()
        info.BasicLimitInformation.LimitFlags = _KILL_ON_JOB_CLOSE
        if not kernel.SetInformationJobObject(handle, _JOB_EXTENDED_LIMIT, ctypes.byref(info), ctypes.sizeof(info)):
            kernel.CloseHandle(handle)
            return
        self._handle = handle

    def assign(self, pid: int) -> bool:
        """把进程号放进组。失败时返回 False，调用方仍可继续运行。"""
        if os.name != "nt":
            return True
        if not self._handle or not pid:
            return False
        kernel = _kernel32()
        process = kernel.OpenProcess(_PROCESS_SET_QUOTA | _PROCESS_TERMINATE, False, pid)
        if not process:
            return False
        try:
            return bool(kernel.AssignProcessToJobObject(self._handle, process))
        finally:
            kernel.CloseHandle(process)

    def close(self) -> None:
        """关闭这一侧的句柄。组里还活着的进程会一起结束。"""
        handle = self._handle
        self._handle = None
        if not handle or os.name != "nt":
            return
        try:
            _kernel32().CloseHandle(handle)
        except Exception:
            return

    def __del__(self) -> None:
        self.close()
