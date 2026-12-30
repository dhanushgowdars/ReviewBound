"""Run one stage in a child process that cannot outlive its time, its memory or its supervisor.

Windows only. The child waits for a signal until it is inside a job object. Windows ends the
whole job when the supervisor closes it, or dies, so no worker is left behind.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
import os
from pathlib import Path
import subprocess
import sys
import time

GO = "go"


class Stopped(RuntimeError):
    """The stage was ended or failed. It published nothing complete."""


def wait_for_signal() -> None:
    """The child's first step. Without a supervisor there is no signal, and it ends."""
    if sys.stdin is None or sys.stdin.readline().strip() != GO:
        raise SystemExit("this stage must be started by its supervisor")


def _limited_job(memory_bytes: int):
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64),
                    ("flags", wintypes.DWORD), ("smallest", ctypes.c_size_t), ("largest", ctypes.c_size_t),
                    ("processes", wintypes.DWORD), ("affinity", ctypes.c_size_t),
                    ("priority", wintypes.DWORD), ("scheduling", wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("process_memory", ctypes.c_size_t),
                    ("job_memory", ctypes.c_size_t), ("peak_process", ctypes.c_size_t),
                    ("peak_job", ctypes.c_size_t)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    kernel.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    job = kernel.CreateJobObjectW(None, None)
    limits = Extended()
    limits.basic.flags = 0x2000 | 0x200  # End everything on close, and limit the memory of the job.
    limits.job_memory = memory_bytes
    if not job or not kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
        raise Stopped("Windows refused the limits, so nothing was started")
    return kernel, job


def supervise(arguments: Sequence[str], *, seconds: float, memory_bytes: int, folder: Path,
              tick: Callable[[float], None] = lambda elapsed: None) -> float:
    """Run `python arguments` to the end inside the limits. Returns the seconds used."""
    if os.name != "nt":
        raise Stopped("the limits are only enforced on Windows, so nothing was started")
    kernel, job = _limited_job(memory_bytes)
    started, child = time.monotonic(), None
    try:
        # The virtual environment's python.exe starts a second process. Starting the base
        # interpreter directly, as multiprocessing does, keeps the worker inside the job.
        child = subprocess.Popen(
            [sys._base_executable, *arguments], cwd=folder, stdin=subprocess.PIPE,
            env={**os.environ, "__PYVENV_LAUNCHER__": sys.executable})
        if not kernel.AssignProcessToJobObject(job, int(child._handle)):
            raise Stopped("Windows refused to place the worker under its limits")
        child.stdin.write(f"{GO}\n".encode())
        child.stdin.close()
        while True:
            left = seconds - (time.monotonic() - started)
            if left <= 0:
                raise Stopped(f"stopped at its limit of {seconds:.0f} seconds")
            try:
                code = child.wait(timeout=min(left, 1))
                break
            except subprocess.TimeoutExpired:
                tick(time.monotonic() - started)
    finally:
        kernel.CloseHandle(job)
        if child is not None:
            child.kill()  # Only matters if it never entered the job.
            child.wait()
    if code:
        raise Stopped(f"the stage failed with exit code {code}. Over the memory limit is one possible cause")
    return time.monotonic() - started
