import socket

import numpy as np
from pythonosc.osc_message import OscMessage, ParseError
from pythonosc.osc_message_builder import OscMessageBuilder

from .automata import longest_gap, snare_step
from .constantes import LISTEN_PORT, MIX_CHANNELS, PD_HOST, PD_PORT, SAMPLE_ARRAYS, VOICE_FOLDER

_out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
_in = None


def listen():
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
    builder = OscMessageBuilder(address)
    for value in values:
        builder.add_arg(value if isinstance(value, str) else int(value))
    try:
        _out.sendto(builder.build().dgram, (PD_HOST, PD_PORT))
    except OSError:
        pass


def receive():
    messages = []
    while _in is not None:
        try:
            data, _ = _in.recvfrom(1024)
        except OSError:
            break
        try:
            message = OscMessage(data)
            messages.append((message.address, message.params))
        except ParseError:
            pass
    return messages


def send_row(bits, neighbors, enabled):
    send("/bits", *(bits if enabled["Kick"] else np.zeros_like(bits)))
    send("/hueco", longest_gap(bits)[0])
    send("/snare", snare_step(bits) if enabled["Snare"] else 0)
    if not enabled["Hihat"]:
        neighbors = np.zeros_like(neighbors)
    elif not enabled["Kick"]:
        neighbors = np.where(bits == 1, 0, neighbors)
    send("/vecinas", *neighbors)


def send_sample(instrument, sample):
    send("/sample", SAMPLE_ARRAYS[instrument], f"samples/{instrument.lower()}/{sample}.wav")


def send_mix(channel, level):
    send("/mix", MIX_CHANNELS[channel], level)


def send_voice_file(name):
    send("/voz", f"samples/{VOICE_FOLDER.lower()}/{name}.wav")


def send_voice(voice):
    send("/vozconf", voice["on"], voice["kick"], voice["snare"], voice["hihat"], voice["semitonos"], voice["sigue"])
