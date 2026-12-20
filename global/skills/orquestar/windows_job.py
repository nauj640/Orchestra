"""One private Windows Job Object per Mission Control attempt."""
import ctypes as c
from ctypes import wintypes as w
import subprocess
import sys
from pathlib import Path


def _launch():
    # The parent attaches this isolated launcher to the job before releasing
    # the byte gate. Read exactly one byte, leaving any JSON for the adapter.
    if sys.stdin.buffer.raw.read(1) != b"G":
        return 1
    return subprocess.call(sys.argv[1:], shell=False)


if __name__ == "__main__":
    sys.exit(_launch())


def _bind(name, result, *args):
    fn = getattr(c.WinDLL("kernel32", use_last_error=True), name)
    fn.argtypes = args
    fn.restype = result
    return fn


_create = _bind("CreateJobObjectW", w.HANDLE, c.c_void_p, w.LPCWSTR)
_close = _bind("CloseHandle", w.BOOL, w.HANDLE)
_set = _bind("SetInformationJobObject", w.BOOL, w.HANDLE, c.c_int, c.c_void_p, w.DWORD)
_query = _bind("QueryInformationJobObject", w.BOOL, w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.c_void_p)
_attach = _bind("AssignProcessToJobObject", w.BOOL, w.HANDLE, w.HANDLE)
_terminate = _bind("TerminateJobObject", w.BOOL, w.HANDLE, w.UINT)

EXTENDED_LIMITS = 9
KILL_ON_JOB_CLOSE = 0x2000
# Native information class. Probe each job, as this ABI is not public Win32.
FREEZE_INFORMATION = 18


class Limits(c.Structure):
    _fields_ = [
        ("time_limits", c.c_int64 * 2), ("flags", w.DWORD),
        ("working_sets", c.c_size_t * 2), ("active_limit", w.DWORD),
        ("affinity", c.c_size_t), ("priority", w.DWORD), ("scheduling", w.DWORD),
        ("io_counters", c.c_uint64 * 6), ("memory_limits", c.c_size_t * 4),
    ]


class Freeze(c.Structure):
    _fields_ = [("operation", w.DWORD), ("frozen", c.c_ubyte),
                ("swap", c.c_ubyte), ("reserved", c.c_ushort), ("filters", w.DWORD * 2)]


def _check(ok):
    if not ok:
        raise c.WinError(c.get_last_error())


class Job:
    def __init__(self):
        self.handle = _create(None, None)
        _check(self.handle)
        try:
            limits = Limits(flags=KILL_ON_JOB_CLOSE)
            self.set_info(EXTENDED_LIMITS, limits)
            self.can_pause = self.probe()
        except BaseException:
            self.close()
            raise

    def set_info(self, kind, value):
        _check(_set(self.handle, kind, c.byref(value), c.sizeof(value)))

    def freeze(self, enable):
        self.set_info(FREEZE_INFORMATION, Freeze(operation=1, frozen=enable))
        status = Freeze()
        _check(_query(self.handle, FREEZE_INFORMATION, c.byref(status), c.sizeof(status), None))
        if bool(status.frozen) != enable:
            raise OSError("Windows no confirmó el cambio de pausa")

    def probe(self):
        try:
            self.freeze(True)
        except OSError:
            # Never start work inside a job left frozen after a partial probe.
            if _query(self.handle, FREEZE_INFORMATION, c.byref(Freeze()), c.sizeof(Freeze), None):
                self.set_info(FREEZE_INFORMATION, Freeze(operation=1))
            else:
                self.close()
                self.handle = _create(None, None)
                _check(self.handle)
                self.set_info(EXTENDED_LIMITS, Limits(flags=KILL_ON_JOB_CLOSE))
            return False
        self.freeze(False)
        return True

    def start(self, argv, **kwargs):
        feed = kwargs["stdin"] == subprocess.PIPE
        kwargs["stdin"] = subprocess.PIPE
        proc = subprocess.Popen([sys.executable, "-I", "-S", str(Path(__file__).resolve()), *argv], **kwargs)
        try:
            _check(_attach(self.handle, int(proc._handle)))
            proc.stdin.write(b"G")
            proc.stdin.flush()
            if not feed:
                proc.stdin.close()
            return proc
        except BaseException:
            proc.kill()
            proc.wait()
            proc.stdin.close()
            raise

    def stop(self):
        _check(_terminate(self.handle, 1))

    def close(self):
        if self.handle:
            _check(_close(self.handle))
            self.handle = None
