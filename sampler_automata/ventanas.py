"""Ventana Mixer (Acerca de está en acerca.py). Cada una corre en su propio proceso
(ver procesos.py)."""
import json

import pygame

from . import osc
from .constantes import (COLOR_BG, COLOR_DIM, COLOR_GRID, COLOR_SEPARATOR, COLOR_TEXT, MARGIN, MIX_CHANNELS,
                         MIX_COLORS, MIX_DEFAULT)
from .controles import Dropdown, Switch, draw_text, draw_window_frame, open_window, render
from .procesos import finish_child, listen_to_parent
from .puredata import short_device_name

MIXER_SIZE = (420, 560)
DEFAULT_OUTPUT = "Predeterminada de Pd"
NO_DEVICES = "buscando salidas..."


def _fonts():
    return pygame.font.SysFont("monospace", 18, bold=True), pygame.font.SysFont("monospace", 14)


def run_mixer(state):
    """Un fader vertical por canal (0..100: Kick, Snare, Hihat, Voz y Master),
    la salida de audio de Pd y el interruptor que muestra u oculta el patch.

    state: {"levels": {canal: nivel}, "devices": [...], "device": índice o -1, "patch": 0/1}.
    Le avisa a la ventana principal (imprimiendo) "Kick 80", "audio 2", "patch 1";
    la principal le contesta "patch 0" o "devices <json>"."""
    from_parent = listen_to_parent()
    pygame.init()
    screen = open_window(MIXER_SIZE, "Mixer")
    clock = pygame.time.Clock()
    title_font, small_font = _fonts()

    channels = list(MIX_CHANNELS)
    levels = {name: int(state.get("levels", {}).get(name, MIX_DEFAULT)) for name in channels}
    box = screen.get_rect().inflate(-2 * MARGIN, -2 * MARGIN)
    col_w = box.w // len(channels)
    top, bottom = box.y + 80, box.y + 300
    centers = {name: box.x + col_w * i + col_w // 2 for i, name in enumerate(channels)}
    tracks = {name: pygame.Rect(cx - 14, top, 28, bottom - top) for name, cx in centers.items()}
    dragging = None

    audio_box = pygame.Rect(box.x + 12, bottom + 50, box.w - 24, 76)
    patch_box = pygame.Rect(box.x + 12, audio_box.bottom + 12, box.w - 24, 44)
    devices = list(state.get("devices", []))

    def labels():
        return [short_device_name(d) for d in devices] or [NO_DEVICES]

    def label_of(index):
        return labels()[index] if 0 <= index < len(devices) else DEFAULT_OUTPUT

    output = Dropdown((audio_box.x + 12, audio_box.y + 38, audio_box.w - 24, 26), labels,
                      label_of(state.get("device", -1)), small_font)
    patch_switch = Switch(patch_box.right - 48, patch_box.y + 13, COLOR_GRID, on=bool(state.get("patch")))

    def set_level(name, value):
        value = max(0, min(100, int(round(value))))
        if value != levels[name]:
            levels[name] = value
            osc.send_mix(name, value)
            print(f"{name} {value}", flush=True)

    def level_at(y):
        return (bottom - y) / (bottom - top) * 100

    while True:
        while not from_parent.empty():
            command, _, rest = from_parent.get().partition(" ")
            if command == "patch":
                patch_switch.on = rest == "1"
            elif command == "devices":
                data = json.loads(rest)
                devices[:] = data["devices"]
                output.value = label_of(data["device"])

        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                finish_child()
            if output.handle_event(event):
                if output.changed and devices and output.value in labels():
                    print(f"audio {labels().index(output.value)}", flush=True)
            elif patch_switch.handle_event(event):
                print(f"patch {int(patch_switch.on)}", flush=True)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                dragging = next((n for n, t in tracks.items() if t.inflate(16, 24).collidepoint(event.pos)), None)
                if dragging:
                    set_level(dragging, level_at(event.pos[1]))
            elif event.type == pygame.MOUSEMOTION and dragging:
                set_level(dragging, level_at(event.pos[1]))
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                dragging = None
            elif event.type == pygame.MOUSEWHEEL:
                mouse = pygame.mouse.get_pos()
                for name, track in tracks.items():
                    if track.inflate(40, 24).collidepoint(mouse):
                        set_level(name, levels[name] + 2 * event.y)

        screen.fill(COLOR_BG)
        draw_window_frame(screen, "Mixer", title_font)
        for i, name in enumerate(channels):
            cx = centers[name]
            t = render(title_font, name, COLOR_TEXT)
            screen.blit(t, (cx - t.get_width() // 2, box.y + 44))
            if i:       # separador; más marcado antes de Master
                x = box.x + col_w * i
                master = name == "Master"
                pygame.draw.line(screen, COLOR_DIM if master else COLOR_SEPARATOR, (x, box.y + 40),
                                 (x, bottom + 34), 1)
            pygame.draw.rect(screen, COLOR_DIM, (cx - 2, top, 4, bottom - top))
            hy = bottom - int((bottom - top) * levels[name] / 100)
            pygame.draw.rect(screen, MIX_COLORS[name], (cx - 2, hy, 4, bottom - hy))
            pygame.draw.rect(screen, COLOR_GRID, (cx - 14, hy - 5, 28, 10))
            v = render(small_font, str(levels[name]), COLOR_TEXT if dragging == name else COLOR_DIM)
            screen.blit(v, (cx - v.get_width() // 2, bottom + 12))

        pygame.draw.rect(screen, COLOR_GRID, audio_box, 1)
        draw_text(screen, "Salida de audio", title_font, COLOR_TEXT, (audio_box.x + 12, audio_box.y + 8))
        output.draw(screen)
        pygame.draw.rect(screen, COLOR_GRID, patch_box, 1)
        draw_text(screen, "Patch", title_font, COLOR_TEXT, (patch_box.x + 12, patch_box.y + 11))
        draw_text(screen, "a la vista" if patch_switch.on else "oculto", small_font, COLOR_DIM,
                  (patch_box.x + 84, patch_box.y + 14))
        patch_switch.draw(screen)
        output.draw_options(screen)
        pygame.display.flip()
        clock.tick(60)
