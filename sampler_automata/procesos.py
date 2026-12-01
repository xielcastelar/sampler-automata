"""Procesos aparte: ventanas (Mixer, Acerca de), diálogos y el propio Pd.

pygame maneja una sola ventana por proceso, así que cada ventana extra corre
como otro proceso de este mismo programa (Sampler_Automata_Interfaz.py --mixer,
--acerca...). No usar pygame._sdl2 para tener varias en uno: con pygame 2.6 hace
caer la ventana principal cuando pierde el foco.

La ventana principal y las otras se hablan con líneas de texto: lo que imprime
la ventana aparte le llega a la principal, y la principal le escribe a su
entrada estándar. Cuando la principal se cierra, esa entrada se corta y la
ventana aparte se cierra sola.
"""
import os
import queue
import subprocess
import sys
import threading

CREATE_NO_WINDOW = 0x08000000
_jobs = []      # los "job objects" tienen que vivir lo mismo que este proceso


def program_command(*args):
    """Cómo volver a lanzar este programa con otros argumentos (también si
    algún día está congelado en un .exe)."""
    if getattr(sys, "frozen", False):
        return [sys.executable, *args]
    from .constantes import PROJECT_DIR
    return [sys.executable, os.path.join(PROJECT_DIR, "Sampler_Automata_Interfaz.py"), *args]


def close_with_this_process(proc):
    """Windows cierra proc (y lo que abra) cuando termina este proceso, aunque
    sea de golpe: nunca queda un Pd o una ventana suelta."""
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
        info.BasicLimitInformation.LimitFlags = 0x2000          # KILL_ON_JOB_CLOSE
        kernel32.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info))
        kernel32.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(int(proc._handle)))
        _jobs.append(job)
    except Exception:
        pass


class Child:
    """Otro proceso de este programa (una ventana o un diálogo), con lo que
    imprime disponible línea por línea sin trabar la ventana principal."""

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
        """Sigue abierto, o todavía queda por leer algo de lo que imprimió."""
        return self.proc.poll() is None or self._reader.is_alive()

    def messages(self):
        """Las líneas que imprimió desde la última vez."""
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
    """En la ventana aparte: cola con lo que escribe la principal. Cuando la
    principal se cierra (fin de la entrada), este proceso termina."""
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
    """Cierre de una ventana o diálogo aparte. Se sale con os._exit: con un
    cierre normal, Python intenta cerrar la entrada estándar mientras el hilo
    de listen_to_parent la está leyendo y aborta con "Fatal Python error:
    _enter_buffered_busy"."""
    sys.stdout.flush()
    os._exit(0)
