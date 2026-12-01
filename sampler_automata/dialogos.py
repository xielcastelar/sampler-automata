"""Diálogos "Guardar como" y "Abrir" de Windows (tkinter). Corren en un proceso
aparte para que la ventana principal siga atendiendo a Pd mientras están
abiertos; imprimen el resultado y terminan."""
import json
import sys

from .procesos import finish_child


def _root():
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    return root


def run_save(initial_dir, initial_name):
    from tkinter import filedialog
    _root()
    path = filedialog.asksaveasfilename(title="Guardar grabación", initialdir=initial_dir,
                                        initialfile=initial_name, defaultextension=".wav",
                                        filetypes=[("Audio WAV", "*.wav")])
    print(path or "", flush=True)
    finish_child()


def run_open(title):
    from tkinter import filedialog
    _root()
    paths = filedialog.askopenfilenames(title=title, filetypes=[("Audio WAV", "*.wav")])
    print(json.dumps(list(paths)), flush=True)
    finish_child()


if __name__ == "__main__":
    print("Usar desde Sampler_Automata_Interfaz.py", file=sys.stderr)
