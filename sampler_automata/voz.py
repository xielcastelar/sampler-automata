"""Ventana Voz: un sample largo (una voz) que suena en loop con el ritmo y que
los instrumentos modifican. En cada paso con kick la voz se transpone (sin
cambiar el tempo), en el paso del snare se repite un fragmento (stutter: el paso
partido en tantas partes como el hueco más largo) y cada golpe de hihat salta a
un lugar al azar; al terminar ese paso la lectura vuelve a donde iba o sigue
desde el salto. Todo eso lo hace Pd ([pd voz]); esta ventana lo elige y lo
muestra.

Corre en su propio proceso (ver procesos.py). Le avisa a la principal lo que
cambia ("on 1", "kick 0", "st -5", "sigue 1", "archivo <nombre>", "cargar") y
la principal le cuenta lo que pasa: "paso <kick> <snare> <partes> <ms>",
"golpes <n>", "pos <ms> <bucle ms> <tipo>" (dónde empieza a leer Pd; tipo 0
normal, 1 stutter, 2 salto), "play 0/1" y "archivo <nombre>" (una voz recién
cargada)."""
import time

import numpy as np
import pygame

from . import archivos
from .constantes import (COLOR_BG, COLOR_DIM, COLOR_GAP, COLOR_GRID, COLOR_READ, COLOR_SCAN, COLOR_STEP, COLOR_TEXT,
                         MARGIN, TITLE_H, VOICE_COLOR, VOICE_FOLDER, VOICE_SEMITONES)
from .controles import Dropdown, Switch, clicked, draw_text, draw_window_frame, open_window, render
from .procesos import finish_child, listen_to_parent

VOICE_SIZE = (360, 542)
LOAD_VOICE = "+ Cargar voz..."
NO_VOICE = "(sin voz)"
EFFECTS = (("kick", "Kick → pitch", COLOR_STEP), ("snare", "Snare → stutter", COLOR_GAP),
           ("hihat", "Hihat → salto", COLOR_SCAN))


class Waveform:
    """La forma de onda de la voz (picos por columna) y su duración en ms."""

    def __init__(self, name, columns):
        self.peaks, self.duration = None, 0.0
        try:
            x, rate = archivos.read_wav(archivos.voice_path(name))
        except (OSError, ValueError):
            return
        if len(x) == 0:
            return
        self.duration = len(x) * 1000.0 / rate
        edges = np.linspace(0, len(x), columns + 1).astype(int)
        peaks = np.array([np.abs(x[a:max(b, a + 1)]).max() for a, b in zip(edges[:-1], edges[1:])])
        self.peaks = peaks / max(float(peaks.max()), 1e-9)

    def draw(self, screen, rect, color, font):
        pygame.draw.rect(screen, COLOR_GRID, rect, 1)
        inner = rect.inflate(-8, -8)
        if self.peaks is None:
            t = render(font, "cargar sample", COLOR_DIM)
            screen.blit(t, t.get_rect(center=inner.center))
            return inner
        for i, peak in enumerate(self.peaks[:inner.w]):
            a = max(1, int(peak * inner.h / 2))
            pygame.draw.line(screen, color, (inner.x + i, inner.centery - a), (inner.x + i, inner.centery + a))
        return inner


def _clock(ms):
    seconds = ms / 1000.0
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


def run_voice(state):
    """state: {"voz": las opciones (ver VOICE_DEFAULTS), "playing": 0/1}."""
    from_parent = listen_to_parent()
    pygame.init()
    screen = open_window(VOICE_SIZE, "Voz")
    clock = pygame.time.Clock()
    title_font = pygame.font.SysFont("monospace", 18, bold=True)
    line_font = pygame.font.SysFont("monospace", 16)
    small_font = pygame.font.SysFont("monospace", 14)

    voice = dict(state.get("voz", {}))
    box = screen.get_rect().inflate(-2 * MARGIN, -2 * MARGIN)
    x, w = box.x + 12, box.w - 24
    top = pygame.Rect(x, box.y + TITLE_H + 12, w, 166)
    rects = {"kick": pygame.Rect(x, top.bottom + 8, w, 70)}
    rects["snare"] = pygame.Rect(x, rects["kick"].bottom + 8, w, 94)
    rects["hihat"] = pygame.Rect(x, rects["snare"].bottom + 8, w, 94)
    wave_rect = pygame.Rect(top.x + 12, top.y + 50, top.w - 24, 84)

    chooser = Dropdown((top.x + 12, top.y + 10, top.w - 24 - 52, 30), lambda: archivos.list_samples(VOICE_FOLDER),
                       voice.get("archivo") or NO_VOICE, line_font, marker=VOICE_COLOR, action=LOAD_VOICE)
    switches = {"on": Switch(top.right - 48, top.y + 16, VOICE_COLOR, on=bool(voice.get("on")))}
    for key, _, color in EFFECTS:
        switches[key] = Switch(rects[key].right - 48, rects[key].y + 10, color, on=bool(voice.get(key, True)))
    kick_line = rects["kick"].y + 33
    label_w = line_font.size("En cada golpe")[0]
    minus = pygame.Rect(rects["kick"].x + 12 + label_w + 10, kick_line, 22, 22)
    number = pygame.Rect(minus.right + 4, kick_line, 70, 22)
    plus = pygame.Rect(number.right + 4, kick_line, 22, 22)
    then_w = line_font.size("Después")[0]
    mode_rect = pygame.Rect(rects["hihat"].x + 12 + then_w + 10, rects["hihat"].y + 57, 128, 22)
    mode_halves = (pygame.Rect(mode_rect.x, mode_rect.y, 64, 22), pygame.Rect(mode_rect.x + 64, mode_rect.y, 64, 22))

    wave = Waveform(voice.get("archivo", ""), wave_rect.w - 8)
    live = {"kick": 0, "snare": 0, "parts": 0, "ms": 500.0, "hits": 0, "playing": bool(state.get("playing"))}
    head = {"pos": 0.0, "loop": 0.0, "kind": 0, "t": time.monotonic(), "frozen": 0.0}

    def tell(line):
        print(line, flush=True)

    def head_ms():
        """Dónde lee Pd: el último "pos" más lo que pasó desde entonces (la voz
        lee siempre a velocidad normal; el pitch no la cambia)."""
        if not live["playing"]:
            return head["frozen"]
        elapsed = (time.monotonic() - head["t"]) * 1000.0
        p = head["pos"] + (elapsed % head["loop"] if head["loop"] > 0 else elapsed)
        return p % wave.duration if wave.duration else 0.0

    def set_semitones(value):
        lo, hi = VOICE_SEMITONES
        value = max(lo, min(hi, value))
        if value != voice.get("semitonos"):
            voice["semitonos"] = value
            tell(f"st {value}")

    def choose(name):
        nonlocal wave
        chooser.value = name
        voice["archivo"] = name
        wave = Waveform(name, wave_rect.w - 8)
        head.update(pos=0.0, loop=0.0, kind=0, frozen=0.0, t=time.monotonic())

    while True:
        while not from_parent.empty():
            command, _, rest = from_parent.get().partition(" ")
            values = rest.split()
            try:
                if command == "paso" and len(values) == 4:
                    live.update(kick=int(values[0]), snare=int(values[1]), parts=int(values[2]),
                                ms=float(values[3]), hits=0)
                elif command == "golpes" and values:
                    live["hits"] = int(float(values[0]))
                elif command == "pos" and len(values) == 3:
                    head.update(pos=float(values[0]), loop=float(values[1]), kind=int(float(values[2])),
                                t=time.monotonic())
                elif command == "play" and values:
                    head["frozen"] = head_ms()
                    live["playing"] = values[0] == "1"
                    if not live["playing"]:
                        live.update(kick=0, snare=0, hits=0)
                elif command == "archivo" and rest:
                    choose(rest)
            except ValueError:
                pass

        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                finish_child()
            if chooser.handle_event(event):
                if chooser.changed:
                    choose(chooser.value)
                    tell(f"archivo {chooser.value}")
                elif chooser.action_chosen:
                    tell("cargar")
                continue
            for key, switch in switches.items():
                if switch.handle_event(event):
                    voice[key] = switch.on
                    tell(f"{key} {int(switch.on)}")
                    break
            else:
                if wave.peaks is None and clicked(event, wave_rect):       # sin voz: el recuadro la carga
                    tell("cargar")
                elif clicked(event, minus.inflate(6, 6)):
                    set_semitones(voice.get("semitonos", 0) - 1)
                elif clicked(event, plus.inflate(6, 6)):
                    set_semitones(voice.get("semitonos", 0) + 1)
                elif clicked(event, mode_rect):
                    sigue = mode_halves[1].collidepoint(event.pos)
                    if sigue != bool(voice.get("sigue")):
                        voice["sigue"] = sigue
                        tell(f"sigue {int(sigue)}")
                elif event.type == pygame.MOUSEWHEEL and rects["kick"].collidepoint(pygame.mouse.get_pos()):
                    set_semitones(voice.get("semitonos", 0) + event.y)

        # ---- qué actúa en este paso
        on = bool(voice.get("on")) and live["playing"]
        acting = {"kick": on and voice.get("kick") and live["kick"],
                  "snare": on and voice.get("snare") and live["snare"],
                  "hihat": on and voice.get("hihat") and live["hits"] > 0}

        screen.fill(COLOR_BG)
        draw_window_frame(screen, "Voz", title_font)
        pygame.draw.rect(screen, COLOR_GRID, top, 1)
        inner = wave.draw(screen, wave_rect, COLOR_DIM, small_font)
        if wave.peaks is not None:
            here = head_ms()
            span = head["loop"] if head["kind"] == 1 else (live["ms"] / max(live["hits"], 1) if head["kind"] == 2 else 0)
            if span and on:
                x0 = inner.x + int(head["pos"] % wave.duration / wave.duration * inner.w)
                x1 = max(x0 + 3, inner.x + int((head["pos"] % wave.duration + span) / wave.duration * inner.w))
                color = COLOR_GAP if head["kind"] == 1 else COLOR_SCAN
                layer = pygame.Surface((min(x1, inner.right) - x0, inner.h), pygame.SRCALPHA)
                layer.fill(color + (110,))
                screen.blit(layer, (x0, inner.y))
            hx = inner.x + int(here / wave.duration * inner.w)
            pygame.draw.line(screen, COLOR_READ if on else COLOR_DIM, (hx, wave_rect.y + 2), (hx, wave_rect.bottom - 3), 2)
            draw_text(screen, f"{_clock(here)} / {_clock(wave.duration)}", small_font, COLOR_DIM,
                      (wave_rect.x, wave_rect.bottom + 6))
        if not voice.get("on"):
            status = "apagada"
        elif not live["playing"]:
            status = "en pausa"
        elif acting["snare"]:
            status = f"stutter ×{max(live['parts'], 1)}"
        elif acting["hihat"]:
            status = "salto"
        elif acting["kick"]:
            st = voice.get("semitonos", 0)
            status = f"pitch {st:+d} st" if st else "pitch 0 st"
        else:
            status = "leyendo"
        st_surface = render(small_font, status, COLOR_TEXT if on else COLOR_DIM)
        screen.blit(st_surface, (wave_rect.right - st_surface.get_width(), wave_rect.bottom + 6))

        st = voice.get("semitonos", 0)
        semitones = f"{st:+d} st" if st else "0 st"
        parts = live["parts"]
        row_txt = f"Esta fila: {parts} × {live['ms'] / max(parts, 1):.0f} ms" if parts else "Esta fila: sin snare"
        lines = {"kick": [], "snare": ["Partes = hueco más largo", row_txt],
                 "hihat": ["Cada golpe: lugar al azar", ""]}
        for key, title, _ in EFFECTS:
            rect = rects[key]
            color = COLOR_TEXT if acting[key] else COLOR_DIM
            pygame.draw.rect(screen, color, rect, 1)
            draw_text(screen, title, title_font, color, (rect.x + 12, rect.y + 8))
            for i, line in enumerate(lines[key]):
                draw_text(screen, line, line_font, color, (rect.x + 12, rect.y + 36 + i * 24))
        kick_color = COLOR_TEXT if acting["kick"] else COLOR_DIM
        draw_text(screen, "En cada golpe", line_font, kick_color, (rects["kick"].x + 12, rects["kick"].y + 36))
        for rect, sign in ((minus, "-"), (plus, "+")):
            pygame.draw.rect(screen, kick_color, rect, 1)
            t = render(line_font, sign, kick_color)
            screen.blit(t, t.get_rect(center=rect.center))
        t = render(line_font, semitones, COLOR_STEP if acting["kick"] else kick_color)
        screen.blit(t, t.get_rect(center=number.center))
        hihat_color = COLOR_TEXT if acting["hihat"] else COLOR_DIM
        draw_text(screen, "Después", line_font, hihat_color, (rects["hihat"].x + 12, rects["hihat"].y + 60))
        pygame.draw.rect(screen, hihat_color, mode_rect, 1)
        for half, label, chosen in zip(mode_halves, ("Vuelve", "Sigue"),
                                       (not voice.get("sigue"), bool(voice.get("sigue")))):
            if chosen:
                pygame.draw.rect(screen, hihat_color, half)
            t = render(small_font, label, COLOR_BG if chosen else hihat_color)
            screen.blit(t, t.get_rect(center=half.center))
        for switch in switches.values():
            switch.draw(screen)
        chooser.draw(screen)
        chooser.draw_options(screen)
        pygame.display.flip()
        clock.tick(60)
