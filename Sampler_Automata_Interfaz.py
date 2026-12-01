"""Sampler Autómata: drum machine generativa con un autómata celular y Pure Data.

    python Sampler_Automata_Interfaz.py

Abre la interfaz; ella abre Pure Data con el patch (oculto) y lo cierra al
salir. El código está en la carpeta sampler_automata/ (ver su __init__.py).
"""
from sampler_automata.inicio import run

if __name__ == "__main__":
    run()
