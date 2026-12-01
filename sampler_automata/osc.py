"""Mensajes OSC con Pure Data (UDP en localhost).

Python -> Pd (puerto 9000): /bits, /snare, /hueco, /vecinas, /bpm, /play,
/sample, /mix, /rec, /recmulti, /recstop, /patch, /audio, /quit, /voz,
/vozconf, /semilla.
Pd -> Python (puerto 9001): /next, /step, /hits, /hola, /patch, /vozpos.
"""
import socket

import numpy as np
from pythonosc.osc_message import OscMessage, ParseError
from pythonosc.osc_message_builder import OscMessageBuilder

from .automata import longest_gap, snare_step
from .constantes import LISTEN_PORT, MIX_CHANNELS, PD_HOST, PD_PORT, SAMPLE_ARRAYS, VOICE_FOLDER

_out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
_in = None      # se abre en listen(), solo en la ventana principal


def listen():
    """Abre el puerto de escucha. Devuelve False si está ocupado (por ejemplo,
    porque ya hay otra interfaz abierta)."""
    global _in
    try:
        _in = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        _in.bind((PD_HOST, LISTEN_PORT))
        _in.setblocking(False)
        return True
    except OSError:
        _in = None
        return False


def close():
    for sock in (_out, _in):
        if sock is not None:
            sock.close()


def send(address, *values):
    """Manda un mensaje a Pd: los textos como texto y el resto como enteros.
    Si Pd no está abierto, no pasa nada."""
    builder = OscMessageBuilder(address)
    for value in values:
        builder.add_arg(value if isinstance(value, str) else int(value))
    try:
        _out.sendto(builder.build().dgram, (PD_HOST, PD_PORT))
    except OSError:
        pass


def receive():
    """Todo lo que llegó desde Pd: lista de (dirección, argumentos)."""
    messages = []
    while _in is not None:
        try:
            data, _ = _in.recvfrom(1024)
        except OSError:          # no hay más datos pendientes
            break
        try:
            message = OscMessage(data)
            messages.append((message.address, message.params))
        except ParseError:
            pass
    return messages


def send_row(bits, neighbors, enabled):
    """La fila que va a sonar (8 o 64 casillas: Pd toma el largo de /bits). Un instrumento apagado recibe una fila sin
    golpes: bits en 0 (kick), snare 0 o vecinas en 0 (hihat). Como el hihat de
    Pd mira los bits para saber qué casillas están vivas, con el kick apagado a
    las vivas se les manda 0 vecinas. /hueco (el largo del hueco más largo) es
    para el stutter de la voz: en cuántas partes se divide el paso del snare."""
    send("/bits", *(bits if enabled["Kick"] else np.zeros_like(bits)))
    send("/hueco", longest_gap(bits)[0])
    send("/snare", snare_step(bits) if enabled["Snare"] else 0)
    if not enabled["Hihat"]:
        neighbors = np.zeros_like(neighbors)
    elif not enabled["Kick"]:
        neighbors = np.where(bits == 1, 0, neighbors)
    send("/vecinas", *neighbors)


def send_sample(instrument, sample):
    """La ruta es relativa al patch y viaja como un solo texto (admite espacios y tildes)."""
    send("/sample", SAMPLE_ARRAYS[instrument], f"samples/{instrument.lower()}/{sample}.wav")


def send_mix(channel, level):
    """channel: un instrumento o "Master"; level: 0..100 (Pd aplica (nivel/100)^2)."""
    send("/mix", MIX_CHANNELS[channel], level)


def send_voice_file(name):
    """La voz: samples/voz/<nombre>.wav, relativa al patch."""
    send("/voz", f"samples/{VOICE_FOLDER.lower()}/{name}.wav")


def send_voice(voice):
    """/vozconf encendida, kick, snare, hihat (los efectos), semitonos, sigue."""
    send("/vozconf", voice["on"], voice["kick"], voice["snare"], voice["hihat"], voice["semitonos"], voice["sigue"])
