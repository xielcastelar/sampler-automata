"""Punto de entrada. Sin argumentos abre la ventana principal; con --mixer,
--voz, --acerca, --guardar o --abrir corre una ventana o un diálogo aparte (así los
lanza la principal, ver procesos.py)."""
import json
import sys


def run(argv=None):
    args = sys.argv[1:] if argv is None else argv
    mode = args[0] if args else ""
    if mode == "--mixer":
        from .ventanas import run_mixer
        run_mixer(json.loads(args[1]) if len(args) > 1 else {})
    elif mode == "--voz":
        from .voz import run_voice
        run_voice(json.loads(args[1]) if len(args) > 1 else {})
    elif mode == "--acerca":
        from .acerca import run_about
        run_about()
    elif mode == "--guardar":
        from .dialogos import run_save
        run_save(args[1], args[2])
    elif mode == "--abrir":
        from .dialogos import run_open
        run_open(args[1])
    else:
        from .app import App
        App().run()
