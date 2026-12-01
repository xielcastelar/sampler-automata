"""Samples y grabaciones en disco."""
import filecmp
import os
import shutil
import struct
import time
from datetime import datetime

import numpy as np

from .constantes import (PROJECT_DIR, RECORDINGS_DIR, REC_TEMP, REC_TEMP_TRACKS, SAMPLE_DEFAULTS, SAMPLES_DIR,
                         VOICE_FOLDER)


# ---- Samples ----
def list_samples(instrument):
    """Nombres (sin .wav) de la carpeta del instrumento, en orden alfabético."""
    try:
        files = os.listdir(os.path.join(SAMPLES_DIR, instrument.lower()))
    except OSError:
        return []
    return sorted((os.path.splitext(f)[0] for f in files if f.lower().endswith(".wav")), key=str.casefold)


def initial_sample(instrument, remembered=None):
    """El sample recordado si sigue en la carpeta; si no, el de por defecto; si
    tampoco está, el primero que haya."""
    available = list_samples(instrument)
    for name in (remembered, SAMPLE_DEFAULTS[instrument]):
        if name and name in available:
            return name
    return available[0] if available else SAMPLE_DEFAULTS[instrument]


def initial_voice(remembered=None):
    """La voz recordada si sigue en samples/voz; si no, la primera ("" si no hay)."""
    available = list_samples(VOICE_FOLDER)
    if remembered in available:
        return remembered
    return available[0] if available else ""


def voice_path(name):
    return os.path.join(SAMPLES_DIR, VOICE_FOLDER.lower(), name + ".wav")


def read_wav(path):
    """(muestras del canal izquierdo como float, frecuencia), como lo carga Pd.
    Lee PCM de 8, 16, 24 y 32 bits y float de 32 y 64 (el módulo wave no lee
    float). ValueError si no es un .wav que entienda."""
    with open(path, "rb") as fh:
        data = fh.read()
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("no es un .wav")
    pos, fmt, raw = 12, None, None
    while pos + 8 <= len(data):
        chunk, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + size]
        if chunk == b"fmt " and len(body) >= 16:
            tag, channels, rate, _, _, bits = struct.unpack("<HHIIHH", body[:16])
            if tag == 0xFFFE and len(body) >= 26:          # WAVE_FORMAT_EXTENSIBLE
                tag = struct.unpack("<H", body[24:26])[0]
            fmt = (tag, channels, rate, bits)
        elif chunk == b"data":
            raw = body
        pos += 8 + size + (size & 1)
    if fmt is None or raw is None or fmt[1] < 1 or fmt[3] % 8:
        raise ValueError("formato no soportado")
    tag, channels, rate, bits = fmt
    width = bits // 8
    frames = len(raw) // (width * channels)
    raw = raw[:frames * width * channels]
    if tag == 3 and width in (4, 8):
        x = np.frombuffer(raw, "<f4" if width == 4 else "<f8").astype(np.float32)
    elif tag == 1 and width == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | b[:, 1] << 8 | b[:, 2] << 16
        x = (np.where(v >= 1 << 23, v - (1 << 24), v) / float(1 << 23)).astype(np.float32)
    elif tag == 1 and width == 1:
        x = ((np.frombuffer(raw, np.uint8).astype(np.float32) - 128) / 128)
    elif tag == 1 and width in (2, 4):
        x = (np.frombuffer(raw, "<i2" if width == 2 else "<i4") / float(1 << (bits - 1))).astype(np.float32)
    else:
        raise ValueError("formato no soportado")
    return x.reshape(-1, channels)[:, 0], rate


def is_wav(path):
    try:
        with open(path, "rb") as fh:
            head = fh.read(12)
    except OSError:
        return False
    return head[:4] == b"RIFF" and head[8:12] == b"WAVE"


def import_samples(instrument, paths):
    """Copia los .wav a samples/<instrumento>/. Si ya hay uno con el mismo
    nombre y distinto contenido, agrega " (2)", " (3)"... Uno idéntico no se
    duplica. Devuelve (nombres importados, archivos rechazados)."""
    folder = os.path.join(SAMPLES_DIR, instrument.lower())
    os.makedirs(folder, exist_ok=True)
    imported, rejected = [], []
    for src in paths:
        if not is_wav(src):
            rejected.append(os.path.basename(src))
            continue
        base = os.path.splitext(os.path.basename(src))[0]
        name, n = base, 2
        while os.path.exists(os.path.join(folder, name + ".wav")):
            existing = os.path.join(folder, name + ".wav")
            if os.path.samefile(src, existing) or filecmp.cmp(src, existing, shallow=False):
                break
            name, n = f"{base} ({n})", n + 1
        dest = os.path.join(folder, name + ".wav")
        try:
            if not os.path.exists(dest):
                shutil.copy2(src, dest)
            imported.append(name)
        except OSError:
            rejected.append(os.path.basename(src))
    return imported, rejected


# ---- Grabaciones ----
# Pd graba en REC_TEMP; al terminar, Python lo mueve a donde elija el usuario.
_TEMP_PATH = os.path.join(PROJECT_DIR, REC_TEMP)
_TEMP_TRACKS = {name: os.path.join(PROJECT_DIR, path) for name, path in REC_TEMP_TRACKS.items()}


def default_recording_name():
    return datetime.now().strftime("grabacion_%Y-%m-%d_%H-%M-%S.wav")


def wav_has_audio(path):
    """True si el .wav tiene al menos una muestra (el bloque "data" no está vacío)."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
    except OSError:
        return False
    i = head.find(b"data")
    return i >= 0 and int.from_bytes(head[i + 4:i + 8], "little") > 0


def _move(source, destination):
    """Mientras Pd tenga el archivo abierto Windows no deja moverlo, así que se
    reintenta: cuando se mueve, Pd ya terminó de escribirlo."""
    for attempt in range(30):
        try:
            os.replace(source, destination)
            return
        except PermissionError:
            if attempt == 29:
                raise
            time.sleep(0.1)


def _remove(path):
    """Como _move: Pd puede tener el archivo abierto todavía."""
    for attempt in range(30):
        try:
            os.remove(path)
            return
        except FileNotFoundError:
            return
        except PermissionError:
            if attempt == 29:
                return
            time.sleep(0.1)


def store_recording(destination, multitrack=False, unused=()):
    """Mueve la grabación temporal a destination. Devuelve el nombre final, o
    None si Pd no llegó a grabar nada.

    multitrack: destination es una carpeta (si termina en .wav, se le saca) y
    adentro quedan "<nombre> - mezcla.wav" y una pista por instrumento. Las
    pistas de unused (por ejemplo la voz, si no se usó) se descartan."""
    for _ in range(20):
        if os.path.exists(_TEMP_PATH):
            break
        time.sleep(0.05)
    else:
        return None
    if multitrack:
        folder = destination[:-4] if destination.lower().endswith(".wav") else destination
        name = os.path.basename(folder)
        os.makedirs(folder, exist_ok=True)
        for instrument in unused:
            _remove(_TEMP_TRACKS[instrument])
        moves = [(_TEMP_PATH, os.path.join(folder, f"{name} - mezcla.wav"))]
        moves += [(path, os.path.join(folder, f"{name} - {instrument.lower()}.wav"))
                  for instrument, path in _TEMP_TRACKS.items() if os.path.exists(path)]
        for source, target in moves:
            _move(source, target)
        if not wav_has_audio(moves[0][1]):
            for _, target in moves:
                os.remove(target)
            if not os.listdir(folder):
                os.rmdir(folder)
                return None
        return name + "/"
    if not destination.lower().endswith(".wav"):
        destination += ".wav"
    os.makedirs(os.path.dirname(destination) or ".", exist_ok=True)
    _move(_TEMP_PATH, destination)
    if not wav_has_audio(destination):
        os.remove(destination)
        return None
    return os.path.basename(destination)


def prepare_recording():
    """Antes de grabar: crea grabaciones/ y rescata lo que haya quedado de una
    vez anterior (por un cierre de golpe) como recuperada_<fecha>.wav (y sus
    pistas). Devuelve False si Pd todavía tiene abierta la anterior."""
    os.makedirs(RECORDINGS_DIR, exist_ok=True)
    stamp = "recuperada_" + default_recording_name()[len("grabacion_"):-len(".wav")]
    leftovers = [(_TEMP_PATH, stamp + ".wav")]
    leftovers += [(path, f"{stamp} - {name.lower()}.wav") for name, path in _TEMP_TRACKS.items()]
    for source, name in leftovers:
        if not os.path.exists(source):
            continue
        rescued = os.path.join(RECORDINGS_DIR, name)
        try:
            os.replace(source, rescued)
        except PermissionError:
            return False
        if not wav_has_audio(rescued):
            os.remove(rescued)
    return True
