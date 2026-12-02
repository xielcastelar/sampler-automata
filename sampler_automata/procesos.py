import os
import queue
import subprocess
import sys
import threading

CREATE_NO_WINDOW = 0x08000000
_jobs = []


def program_command(*args):
    if getattr(sys, "frozen", False):
        return [sys.executable, *args]
    from .constantes import PROJECT_DIR
    return [sys.executable, os.path.join(PROJECT_DIR, "Sampler_Automata_Interfaz.py"), *args]


def close_with_this_process(proc):
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import wintypes

        class Basic(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class Extended(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", ctypes.c_ulonglong * 6),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        kernel32 = ctypes.windll.kernel32
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        job = kernel32.CreateJobObjectW(None, None)
        info = Extended()
        info.BasicLimitInformation.LimitFlags = 0x2000
        kernel32.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info))
        kernel32.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(int(proc._handle)))
        _jobs.append(job)
    except Exception:
        pass


class Child:
    def __init__(self, *args, position=None):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYGAME_HIDE_SUPPORT_PROMPT="1")
        if position is not None:
            env["SDL_VIDEO_WINDOW_POS"] = f"{position[0]},{position[1]}"
        else:
            env["SDL_VIDEO_CENTERED"] = "1"
        self.proc = subprocess.Popen(program_command(*args), stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, env=env)
        close_with_this_process(self.proc)
        self.lines = queue.Queue()
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def _read(self):
        for raw in self.proc.stdout:
            self.lines.put(raw.decode("utf-8", "replace").rstrip("\r\n"))

    def alive(self):
        return self.proc.poll() is None or self._reader.is_alive()

    def messages(self):
        out = []
        while not self.lines.empty():
            out.append(self.lines.get())
        return out

    def tell(self, line):
        if not self.alive():
            return
        try:
            self.proc.stdin.write((line + "\n").encode("utf-8"))
            self.proc.stdin.flush()
        except OSError:
            pass

    def close(self):
        if self.alive():
            self.proc.terminate()


def listen_to_parent():
    lines = queue.Queue()

    def watch():
        try:
            for raw in sys.stdin.buffer:
                lines.put(raw.decode("utf-8", "replace").strip())
        except (OSError, ValueError):
            pass
        os._exit(0)
    threading.Thread(target=watch, daemon=True).start()
    return lines


def finish_child():
    sys.stdout.flush()
    os._exit(0)
