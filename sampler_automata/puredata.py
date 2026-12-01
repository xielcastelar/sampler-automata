"""Pure Data: encontrarlo, abrirlo oculto con el patch, cerrarlo y conocer sus
salidas de audio.

Pd se abre con el complemento de pd_gui/, que oculta la consola y el patch (el
interruptor "Patch" del Mixer lo muestra) y hace que cerrar la ventana del
patch solo la oculte. Si al arrancar el puerto 9000 ya está ocupado, se asume
que Pd ya está abierto a mano y se usa ese.
"""
import os
import shutil
import socket
import subprocess
import tempfile

from . import osc
from .constantes import PATCH_FILE, PROJECT_DIR
from .procesos import CREATE_NO_WINDOW, close_with_this_process


def find_pd(custom=""):
    """Ruta de pd.exe: la indicada en las preferencias o la de una instalación habitual."""
    candidates = [custom]
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                 os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
        candidates.append(os.path.join(base, "Pd", "bin", "pd.exe"))
    candidates.append(shutil.which("pd") or "")
    return next((c for c in candidates if c and os.path.isfile(c)), None)


def port_in_use(port):
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.bind(("0.0.0.0", port))
        return False
    except OSError:
        return True
    finally:
        probe.close()


def ascii_project_dir():

    if PROJECT_DIR.isascii() or os.name != "nt":
        return PROJECT_DIR
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetShortPathNameW(PROJECT_DIR, buf, 1024) and buf.value.isascii():
            return buf.value
    except Exception:
        pass
    link = os.path.join(tempfile.gettempdir(), "sampler_automata_proyecto")
    if link.isascii():
        try:
            if not os.path.exists(link):
                subprocess.run(["cmd", "/c", "mklink", "/J", link, PROJECT_DIR],
                               capture_output=True, creationflags=CREATE_NO_WINDOW)
            if os.path.exists(os.path.join(link, os.path.basename(PATCH_FILE))):
                return link
        except OSError:
            pass
    return PROJECT_DIR


def start(pd_exe):
    """Abre Pd con el patch y el complemento; se cierra solo si este proceso termina."""
    folder = ascii_project_dir()
    proc = subprocess.Popen([pd_exe, "-path", os.path.join(folder, "pd_gui"),
                             "-open", os.path.join(folder, os.path.basename(PATCH_FILE))], cwd=folder)
    close_with_this_process(proc)
    return proc


def stop(proc):
    """Le pide a Pd que se cierre (/quit) y, si no lo hace en 2 s, lo termina."""
    if proc is None or proc.poll() is not None:
        return
    osc.send("/quit")
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        proc.terminate()


def audio_outputs(pd_exe):
    """Salidas de audio que ve Pd con la API de sus preferencias, en el orden
    que usa "audio-dialog" (empieza en 0). Lista vacía si no se pudo."""
    console = os.path.join(os.path.dirname(pd_exe), "pd.com")
    try:
        result = subprocess.run([console if os.path.isfile(console) else pd_exe,
                                 "-nogui", "-noaudio", "-listdev", "-send", "pd quit"],
                                capture_output=True, timeout=15, creationflags=CREATE_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return []
    outputs, in_outputs = [], False
    for line in (result.stdout + result.stderr).decode("utf-8", "replace").splitlines():
        if line.strip().lower().startswith("audio output devices"):
            in_outputs = True
        elif in_outputs:
            number, dot, name = line.strip().partition(". ")
            if not dot or not number.isdigit():
                break
            outputs.append(name.strip())
    return outputs


def prefs_output_name():
    """Salida de audio guardada en las preferencias de Pd (registro de Windows)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Pure-Data") as key:
            return winreg.QueryValueEx(key, "audiooutdevname1")[0]
    except (ImportError, OSError):
        return ""


def short_device_name(name):
    return name.replace("Windows WASAPI: ", "WASAPI: ").replace("Windows DirectSound: ", "DirectSound: ")


def device_key(name):
    """Para comparar nombres de dispositivos aunque las tildes vengan mal codificadas."""
    return "".join(ch for ch in name.lower() if ch.isascii() and ch.isalnum())


def find_device(outputs, name):
    """Índice de la salida llamada name (o -1)."""
    keys = [device_key(o) for o in outputs]
    key = device_key(name or "")
    return keys.index(key) if key and key in keys else -1
