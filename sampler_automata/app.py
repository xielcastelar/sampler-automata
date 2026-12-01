"""La ventana principal: matriz, reproducción sincronizada con Pd, costado
"Reglas", grabación y las ventanas aparte.

El reloj es de Pd: Python nunca temporiza. Pd pide cada fila con /next (en el
último paso de la anterior) y avisa cada paso con /step; Python contesta con
la fila siguiente y la muestra recién cuando empieza a sonar.
"""
import json
import os
import queue
import random
import sys
import threading

import numpy as np
import pygame

from . import archivos, osc, puredata
from .automata import RULE_DEFAULT, RULES, count_neighbors, longest_gap, next_generation, random_board, snare_step
from .constantes import (BPM_DEFAULT, BPM_MAX, BPM_MIN, COLOR_DIM, COLOR_TEXT, FPS, GRID_PX, GRID_SIZE, GRID_SIZES,
                         HEIGHT, INSTRUMENT_COLORS, LAUNCH_PD, LISTEN_PORT, MARGIN, MIX_CHANNELS, MIX_COLORS,
                         MIX_DEFAULT, PD_HOST, PD_PORT, READINGS_W, RECORDINGS_DIR, REC_TEMP, REC_TEMP_TRACKS, SIDE_W,
                         VOICE_COLOR, VOICE_DEFAULTS, VOICE_FOLDER, VOICE_SEMITONES, WIDTH, WRAP)
from .controles import Dropdown, Slider, Switch, clicked, draw_button, draw_text, fit_text, open_window, render
from .dibujo import (draw_background, draw_grid, draw_instruments, draw_laws, draw_reading_box, draw_rec_button,
                     draw_rec_mode, draw_window_box, grid_geometry, grid_origin, instrument_rects, laws_dropdown_rect,
                     rec_mode_halves, size_rects)
from .preferencias import Preferences
from .procesos import Child
from .ventanas import MIXER_SIZE
from .voz import VOICE_SIZE

LOAD_SAMPLE = "+ Cargar sample..."


HISTORY_MAX = 256                       # generaciones anteriores que se recuerdan (para ←)
ARROW_DELAY, ARROW_EVERY = 350, 90      # flechas apretadas: se repiten después de 350 ms, cada 90 ms

ARROWS = (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT)


class App:
    def __init__(self):
        self.prefs = Preferences()
        self.listening = osc.listen()
        pygame.init()
        self.readings_open = bool(self.prefs.get("costado", False))
        self.screen = self._set_mode()
        self.clock = pygame.time.Clock()
        self.font_big = pygame.font.SysFont("monospace", 34, bold=True)
        self.font = pygame.font.SysFont("monospace", 18)
        self.font_small = pygame.font.SysFont("monospace", 14)
        self.font_title = pygame.font.SysFont("monospace", 18, bold=True)
        self.font_line = pygame.font.SysFont("monospace", 16)
        self._build_layout()
        self._build_controls()

        # Matriz y reproducción. Cada tamaño recuerda su propia matriz.
        size = self.prefs.get("grilla", GRID_SIZE)
        self.size = size if size in GRID_SIZES else GRID_SIZE
        self.cells = self.load_board(self.size)
        self.running = False
        self.reset_reading()
        self.last_sent = None           # (fila, bits, vecinas) que Pd tiene cargada
        self.last_sent_bpm = None
        self.waiting_for_pd = False     # hasta el primer mensaje de Pd tras el play
        self.play_started_ms = 0
        self.last_pd_ms = None
        self.painting, self.paint_value = False, 1

        # Mixer, ventanas aparte y diálogos
        levels = self.prefs.section("niveles")
        self.mix_levels = {name: int(levels.get(name, MIX_DEFAULT)) for name in MIX_CHANNELS}
        self.windows = {}               # "mixer" / "acerca" / "voz" -> Child
        self.save_dialog = None         # (Child, nombre propuesto)
        self.sample_dialog = None       # (Child, instrumento o "Voz")
        self.rec_state, self.rec_started_ms = "idle", 0
        self.rec_multitrack = bool(self.prefs.get("multipista", False))    # Mezcla / Pistas
        self.rec_take_multitrack = False        # el modo de la toma en curso
        self.rec_take_voice = False             # si la voz sonó en la toma (si no, su pista se descarta)

        # Voz: la sección de las preferencias misma (cambiarla la guarda)
        self.voice = self.prefs.section("voz")
        for key, value in VOICE_DEFAULTS.items():
            if not isinstance(self.voice.get(key), type(value)):
                self.voice[key] = value
        self.voice["archivo"] = archivos.initial_voice(self.voice["archivo"])
        self.notice = None              # (texto, hasta_ms): aviso breve en la línea de estado

        # Pure Data
        self.pd_exe = puredata.find_pd(self.prefs.get("pd", ""))
        self.pd_proc = None
        self.pd_external = puredata.port_in_use(PD_PORT)      # ya hay un Pd abierto a mano
        self.pd_ready = False
        self.pd_started_ms = 0
        self.pd_restarts = 0
        self.patch_visible = self.pd_external
        self.audio_outputs = None       # salidas de audio de Pd (las busca un hilo)
        self.audio_index = -1
        self._outputs_found = queue.Queue()
        if self.pd_exe is not None:
            threading.Thread(target=lambda: self._outputs_found.put(puredata.audio_outputs(self.pd_exe)),
                             daemon=True).start()
            if LAUNCH_PD and not self.pd_external:
                self.launch_pd()
        self.send_state()

    # ------------------------------------------------------------ armado
    def _set_mode(self):
        return open_window((WIDTH + (READINGS_W if self.readings_open else 0), HEIGHT), "Sampler autómata")

    def _build_layout(self):
        panel_y = MARGIN + GRID_PX + MARGIN
        self.panel_y = panel_y
        self.grid_rect = pygame.Rect(MARGIN, MARGIN, GRID_PX, GRID_PX)
        self.reading_rect = pygame.Rect(MARGIN, panel_y, GRID_PX, 78)
        self.readings_button = pygame.Rect(MARGIN, panel_y + 86, 84, 34)
        self.voice_button = pygame.Rect(MARGIN + 92, panel_y + 86, 56, 34)
        self.rec_mode_rect = pygame.Rect(MARGIN + 156, panel_y + 86, 116, 34)
        self.rec_button = pygame.Rect(MARGIN + 280, panel_y + 86, GRID_PX - 280, 34)
        self.box_rects = instrument_rects(WIDTH)
        self.mixer_box = pygame.Rect(WIDTH, max(r.bottom for r in self.box_rects.values()) + 8, SIDE_W, 44)
        self.about_box = pygame.Rect(WIDTH, HEIGHT - MARGIN - 34, SIDE_W, 34)

    def _build_controls(self):
        prefs = self.prefs
        rule = prefs.get("ley") if prefs.get("ley") in RULES else RULE_DEFAULT
        self.laws_dropdown = Dropdown(laws_dropdown_rect(WIDTH), RULES, rule, self.font_line)
        remembered_samples = prefs.section("samples")
        self.sample_dropdowns = {
            name: Dropdown((rect.x + 80, rect.y + 7, rect.w - 140, 24),
                           lambda name=name: archivos.list_samples(name),
                           archivos.initial_sample(name, remembered_samples.get(name)),
                           self.font_small, marker=INSTRUMENT_COLORS[name], action=LOAD_SAMPLE)
            for name, rect in self.box_rects.items()}
        self.dropdowns = [self.laws_dropdown, *self.sample_dropdowns.values()]
        enabled = prefs.section("instrumentos")
        self.switches = {name: Switch(rect.right - 48, rect.y + 10, INSTRUMENT_COLORS[name],
                                      on=bool(enabled.get(name, True)))
                         for name, rect in self.box_rects.items()}
        bpm = prefs.get("bpm", BPM_DEFAULT)
        self.slider = Slider(MARGIN, self.panel_y + 160, GRID_PX, BPM_MIN, BPM_MAX,
                             bpm if isinstance(bpm, int) else BPM_DEFAULT)

    # ------------------------------------------------------------ Pure Data
    def launch_pd(self):
        self.pd_proc = puredata.start(self.pd_exe)
        self.pd_ready, self.patch_visible = False, False
        self.pd_started_ms = pygame.time.get_ticks()

    def send_state(self):
        """Todo lo que Pd tiene que saber de la interfaz (al abrirse o reabrirse)."""
        self.sync_bpm(force=True)
        for name, dropdown in self.sample_dropdowns.items():
            osc.send_sample(name, dropdown.value)
        for name, level in self.mix_levels.items():
            osc.send_mix(name, level)
        if self.prefs.get("salida_audio") and self.audio_index >= 0:
            osc.send("/audio", self.audio_index)
        osc.send("/semilla", random.randrange(1, 1 << 30))      # los saltos del hihat, distintos cada vez
        if self.voice["archivo"]:
            osc.send_voice_file(self.voice["archivo"])
        osc.send_voice(self.voice)

    def on_pd_hello(self):
        """El patch avisa que se abrió: recibe el estado y, si se estaba
        reproduciendo (Pd se reinició), vuelve a arrancar."""
        self.pd_ready = True
        self.patch_visible = self.pd_proc is None       # uno abierto a mano muestra su patch
        self.tell_mixer(f"patch {int(self.patch_visible)}")
        self.send_state()
        if self.running:
            self.resume_playback()                      # Pd se reinició: sigue desde donde iba

    def handle_pd_control(self, address, params):
        """Mensajes de Pd que no son del ritmo. True si era uno de esos."""
        if address == "/hola":
            self.on_pd_hello()
        elif address == "/patch" and params:
            self.patch_visible = bool(int(params[0]))
            self.tell_mixer(f"patch {int(self.patch_visible)}")
        elif address == "/vozpos" and len(params) >= 3:
            self.tell_window("voz", "pos " + " ".join(f"{float(p):.1f}" for p in params[:3]))
        else:
            return False
        return True

    def watch_pd(self):
        """Si el Pd que abrió la interfaz se cerró o se cayó, se vuelve a abrir."""
        if self.pd_proc is None or self.pd_proc.poll() is None or self.pd_restarts >= 5:
            return
        if pygame.time.get_ticks() - self.pd_started_ms >= 3000:
            self.pd_restarts += 1
            self.show_notice("Pd se cerró: se volvió a abrir")
            self.launch_pd()

    def check_audio_outputs(self):
        """Cuando el hilo terminó de listar las salidas de audio."""
        if self._outputs_found.empty():
            return
        self.audio_outputs = self._outputs_found.get()
        chosen = self.prefs.get("salida_audio")
        self.audio_index = puredata.find_device(self.audio_outputs, chosen or puredata.prefs_output_name())
        if chosen and self.audio_index >= 0 and self.pd_ready:
            osc.send("/audio", self.audio_index)
        self.tell_mixer("devices " + json.dumps({"devices": self.audio_outputs, "device": self.audio_index}))

    def choose_audio_output(self, index):
        """Cambia la salida de audio de Pd en vivo y la recuerda."""
        if self.audio_outputs and 0 <= index < len(self.audio_outputs):
            self.audio_index = index
            osc.send("/audio", index)
            self.prefs.set("salida_audio", self.audio_outputs[index])

    # ------------------------------------------------------------ tamaño de la grilla
    @staticmethod
    def board_key(size):
        """En las preferencias: "matriz" (8x8, lista) y "matriz_64"
        (texto de 0 y 1, más corto que una lista de miles de números)."""
        return "matriz" if size == GRID_SIZE else f"matriz_{size}"

    def load_board(self, size):
        saved = self.prefs.get(self.board_key(size))
        if isinstance(saved, str):
            saved = [int(ch) for ch in saved if ch in "01"]
        if isinstance(saved, list) and len(saved) == size * size:
            return np.array(saved, dtype=int).reshape(size, size).clip(0, 1)
        return random_board(self.laws_dropdown.value, size)

    def store_board(self):
        values = self.cells.flatten().tolist()
        self.prefs.set(self.board_key(self.size), values if self.size == GRID_SIZE else "".join(map(str, values)))

    def set_size(self, size):
        """Cambia el tamaño de la grilla. La matriz del tamaño anterior queda
        guardada; sonando, la lectura vuelve a arrancar desde la fila 1."""
        if size == self.size or size not in GRID_SIZES:
            return
        playing = self.running
        if playing:
            self.stop_playback()
        self.store_board()
        self.size = size
        self.prefs.set("grilla", size)
        self.cells = self.load_board(size)
        self.reset_reading()
        self.last_sent = None
        if playing:
            self.start_playback()

    # ------------------------------------------------------------ secuenciador
    def reset_reading(self):
        self.next_row = 0               # próxima fila a enviar (self.size = ya se enviaron todas)
        self.shown_row = self.shown_bits = self.shown_neighbors = None
        self.shown_step = self.shown_hits = None
        self.queued_row = None          # fila ya enviada, que suena desde el próximo paso 1
        self.generation = 0
        self.history = []               # generaciones anteriores, para volver con ←
        self.held_arrow = None          # (flecha apretada, cuándo se repite)

    def enabled(self):
        return {name: switch.on for name, switch in self.switches.items()}

    def sync_bpm(self, force=False):
        if force or self.slider.value != self.last_sent_bpm:
            osc.send("/bpm", self.slider.value)
            self.last_sent_bpm = self.slider.value
            self.prefs.set("bpm", self.slider.value)

    def send_next_row(self):
        """Manda la fila siguiente; tras la última, evoluciona la matriz."""
        board, generation = self.cells, self.generation
        if self.next_row == self.size:
            board = next_generation(self.cells, WRAP, self.laws_dropdown.value)
            generation += 1
            self.next_row = 0
        row = self.next_row
        bits, neighbors = board[row].copy(), count_neighbors(board, WRAP)[row]
        self.queued_row = (board, row, bits, neighbors, generation)
        osc.send_row(bits, neighbors, self.enabled())
        self.last_sent = (bits, neighbors)
        self.next_row += 1

    def resend_last_row(self):
        """Al prender o apagar un instrumento: que se escuche desde el paso siguiente."""
        if self.last_sent is not None:
            osc.send_row(*self.last_sent, self.enabled())

    def replace_board(self, board):
        """Matriz nueva (R al azar, L limpia). Detenido con ENTER, la lectura vuelve a la fila 1.
        Sonando o en pausa, sigue en la misma fila y el mismo paso: la fila que está en Pd
        (la que suena o, si ya la pidió, la que viene) se reemplaza por la de la matriz nueva."""
        self.cells = board
        if self.queued_row is None and self.shown_row is None:
            self.reset_reading()
            return
        self.generation = 0
        self.history = []
        row = self.queued_row[1] if self.queued_row is not None else self.shown_row
        bits, neighbors = board[row].copy(), count_neighbors(board, WRAP)[row]
        if self.queued_row is not None:
            self.queued_row = (board, row, bits, neighbors, 0)
        else:
            self.shown_bits, self.shown_neighbors = bits, neighbors
        if self.running:                # en pausa la manda resume_playback
            osc.send_row(bits, neighbors, self.enabled())
            self.last_sent = (bits, neighbors)

    def jump_row(self, delta):
        """Flechas: pasa a la fila de arriba (-1) o de abajo (+1), en el mismo paso,
        dentro de la misma generación (de la última fila se pasa a la primera).
        Sonando, se escucha desde el paso siguiente; en pausa, desde donde se retome."""
        if self.shown_row is None:
            row = 0 if delta > 0 else self.size - 1
        else:
            row = (self.shown_row + delta) % self.size
        bits, neighbors = self.cells[row].copy(), count_neighbors(self.cells, WRAP)[row]
        if self.running and self.queued_row is not None:     # último paso: la que viene ya estaba pedida
            self.queued_row = (self.cells, row, bits, neighbors, self.generation)
        else:
            self.shown_row, self.shown_bits, self.shown_neighbors = row, bits, neighbors
        self.next_row = row + 1
        if self.running:
            osc.send_row(bits, neighbors, self.enabled())
            self.last_sent = (bits, neighbors)

    def jump_generation(self, delta):
        """Flechas ←/→: la generación anterior (-1) o la siguiente (+1), en la misma fila y el
        mismo paso. La anterior sale del historial (el autómata no se calcula hacia atrás), así
        que se puede volver hasta la generación con la que se empezó (al abrir, con R o con L).
        Sonando, se escucha desde el paso siguiente; en pausa, desde donde se retome."""
        old = self.generation
        if delta < 0:
            if not self.history:
                self.show_notice("no hay generación anterior", 2)
                return
            self.cells = self.history.pop()
            self.generation -= 1
        else:
            self.history.append(self.cells)
            del self.history[:-HISTORY_MAX]
            self.cells = next_generation(self.cells, WRAP, self.laws_dropdown.value)
            self.generation += 1
        if self.shown_row is not None:
            row = self.shown_row
            self.shown_bits, self.shown_neighbors = self.cells[row].copy(), count_neighbors(self.cells, WRAP)[row]
        queued = self.queued_row
        if queued is None and self.shown_row is None:
            return
        if queued is not None:      # ya pedida: se reemplaza (y si era de la generación que venía, también)
            crossing = queued[4] != old
            board = next_generation(self.cells, WRAP, self.laws_dropdown.value) if crossing else self.cells
            row = queued[1]
            bits, neighbors = board[row].copy(), count_neighbors(board, WRAP)[row]
            self.queued_row = (board, row, bits, neighbors, self.generation + crossing)
        else:
            bits, neighbors = self.shown_bits, self.shown_neighbors
        if self.running:            # en pausa la manda resume_playback
            osc.send_row(bits, neighbors, self.enabled())
            self.last_sent = (bits, neighbors)

    def show_queued_row(self):
        if self.queued_row is not None:
            if self.queued_row[4] == self.generation + 1:     # pasó a la generación siguiente
                self.history.append(self.cells)
                del self.history[:-HISTORY_MAX]
            self.cells, self.shown_row, self.shown_bits, self.shown_neighbors, self.generation = self.queued_row
            self.queued_row = None
            self.shown_step = None

    def show_step(self, step):
        if step == 1:
            self.show_queued_row()
        self.shown_step, self.shown_hits = step, None      # Pd manda los golpes justo después

    def _discard_rhythm_messages(self):
        for address, params in osc.receive():           # los del ritmo que quedaron se descartan
            if address == "/hola":
                self.pd_ready = True                     # el estado se manda después igual
            else:
                self.handle_pd_control(address, params)

    def _play(self, first_step):
        """/desde: el paso anterior al primero que suena (el reloj suma 1 antes de sonar)."""
        self.send_state()
        osc.send("/desde", (first_step - 1) % self.size)
        osc.send("/play", 1)
        self.running, self.waiting_for_pd = True, True
        self.play_started_ms, self.last_pd_ms = pygame.time.get_ticks(), None
        self.tell_window("voz", "play 1")

    def start_playback(self):
        """Desde el paso 1 de la fila 1 (o de la generación siguiente, si ya se
        habían enviado todas las filas)."""
        self._discard_rhythm_messages()
        if self.next_row != self.size:
            self.next_row = 0                            # siempre desde la fila 1
        self.send_next_row()                             # la fila 1 cargada ANTES del play
        self.show_queued_row()
        self._play(0)

    def resume_playback(self):
        """Después de una pausa con ESPACIO: desde el paso siguiente al último que
        sonó, con la fila tal como está ahora en la matriz (si se pintó, R o C)."""
        if self.shown_row is None:
            self.start_playback()
            return
        self._discard_rhythm_messages()
        done = self.shown_step or 0                      # pasos de esta fila que ya sonaron
        if done >= self.size:                            # justo terminó la fila: sigue la próxima
            self.next_row = self.shown_row + 1
            self.send_next_row()
            self.show_queued_row()
            done = 0
        else:
            row = self.shown_row
            bits, neighbors = self.cells[row].copy(), count_neighbors(self.cells, WRAP)[row]
            self.shown_bits, self.shown_neighbors = bits, neighbors
            osc.send_row(bits, neighbors, self.enabled())
            self.last_sent = (bits, neighbors)
            self.next_row = row + 1
        self._play(done)

    def stop_playback(self):
        """Pausa: la lectura queda donde estaba (ESPACIO la retoma)."""
        self.running = False
        osc.send("/play", 0)
        self.show_queued_row()
        self.tell_window("voz", "play 0")

    def rewind(self):
        """ENTER: la próxima vez arranca desde el paso 1 de la fila 1."""
        self.next_row = 0
        self.queued_row = None
        self.shown_row = self.shown_bits = self.shown_neighbors = self.shown_step = self.shown_hits = None

    def tell_voice_step(self):
        """Para la ventana Voz: qué instrumentos actúan en el paso que empieza."""
        bits, step = self.shown_bits, self.shown_step
        if "voz" not in self.windows or bits is None or step is None:
            return
        on = self.enabled()
        kick = int(on["Kick"] and bits[step - 1] == 1)
        center = snare_step(bits) if on["Snare"] else 0
        parts = longest_gap(bits)[0] if center else 0
        self.tell_window("voz", f"paso {kick} {int(center == step)} {parts} {60000 / self.slider.value:.1f}")

    def receive_from_pd(self):
        row_sent = False
        for address, params in osc.receive():
            if self.handle_pd_control(address, params) or not self.running:
                continue
            self.waiting_for_pd = False
            self.last_pd_ms = pygame.time.get_ticks()
            if address == "/next" and not row_sent:      # una fila por ciclo (se ignoran duplicados)
                self.send_next_row()
                row_sent = True
            elif address == "/step" and params:
                self.show_step(int(params[0]))
                self.tell_voice_step()
            elif address == "/hits" and params:
                self.shown_hits = int(params[0])
                self.tell_window("voz", f"golpes {self.shown_hits}")

    def paint_cell(self, pos, value=None):
        cell, _ = grid_geometry(self.size)
        x0, y0 = grid_origin(self.size)
        r, c = (pos[1] - y0) // cell, (pos[0] - x0) // cell
        if not (0 <= r < self.size and 0 <= c < self.size):     # el borde que rodea a las grandes
            return
        if value is None:
            value = self.paint_value = 1 - self.cells[r, c]
        self.cells[r, c] = value
        if self.queued_row is not None:     # que no se pierda en la generación ya calculada
            self.queued_row[0][r, c] = value

    # ------------------------------------------------------------ ventanas aparte
    def window_position(self, width, dx=12):
        """A la derecha de la ventana principal (a la izquierda si no entra).
        Se le pregunta a Windows: pygame._sdl2 no se usa (ver procesos.py)."""
        try:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            rect = wintypes.RECT()
            if not user32.GetWindowRect(pygame.display.get_wm_info()["window"], ctypes.byref(rect)):
                return None
            x = rect.right + dx
            if x + width > user32.GetSystemMetrics(0):
                x = max(0, rect.left - width - dx - 16)
            return x, max(0, rect.top + 31)
        except Exception:
            return None

    def window_open(self, kind):
        window = self.windows.get(kind)
        return window is not None and window.alive()

    def open_window(self, kind):
        if self.window_open(kind):
            return
        if kind == "mixer":
            state = {"levels": self.mix_levels, "devices": self.audio_outputs or [],
                     "device": self.audio_index, "patch": int(self.patch_visible)}
            self.windows[kind] = Child("--mixer", json.dumps(state), position=self.window_position(MIXER_SIZE[0]))
        elif kind == "voz":
            state = {"voz": self.voice, "playing": int(self.running)}
            self.windows[kind] = Child("--voz", json.dumps(state), position=self.window_position(VOICE_SIZE[0]))
        else:
            self.windows[kind] = Child("--acerca")

    def tell_window(self, kind, line):
        if kind in self.windows:
            self.windows[kind].tell(line)

    def tell_mixer(self, line):
        self.tell_window("mixer", line)

    def read_voice_window(self):
        """"on 1", "kick 0", "snare 1", "hihat 1", "sigue 1", "st -5",
        "archivo <nombre>", "cargar"."""
        if "voz" not in self.windows:
            return
        changed = False
        for line in self.windows["voz"].messages():
            key, _, value = line.partition(" ")
            if key in ("on", "kick", "snare", "hihat", "sigue") and value in ("0", "1"):
                self.voice[key] = value == "1"
                changed = True
                if key == "on" and self.voice["on"] and self.rec_state == "recording":
                    self.rec_take_voice = True
            elif key == "st" and value.lstrip("-").isdigit():
                lo, hi = VOICE_SEMITONES
                self.voice["semitonos"] = max(lo, min(hi, int(value)))
                changed = True
            elif key == "archivo" and value:
                self.choose_voice(value, tell=False)
            elif key == "cargar" and self.sample_dialog is None:
                self.sample_dialog = (Child("--abrir", "Cargar voz"), VOICE_FOLDER)
        if changed:
            osc.send_voice(self.voice)
            self.prefs.changed()

    def choose_voice(self, name, tell=True):
        self.voice["archivo"] = name
        self.prefs.changed()
        osc.send_voice_file(name)
        if tell:
            self.tell_window("voz", f"archivo {name}")

    def read_mixer(self):
        """"Kick 80" / "Master 70" (niveles), "audio 2", "patch 1"."""
        if "mixer" not in self.windows:
            return
        for line in self.windows["mixer"].messages():
            key, _, value = line.partition(" ")
            if not value.isdigit():
                continue
            if key in self.mix_levels:
                self.mix_levels[key] = int(value)
                self.prefs.section("niveles")[key] = int(value)
                self.prefs.changed()
            elif key == "audio":
                self.choose_audio_output(int(value))
            elif key == "patch":
                osc.send("/patch", int(value))

    # ------------------------------------------------------------ samples
    def choose_sample(self, name, sample):
        self.sample_dropdowns[name].value = sample
        osc.send_sample(name, sample)
        self.prefs.section("samples")[name] = sample
        self.prefs.changed()

    def poll_sample_dialog(self):
        if self.sample_dialog is None or self.sample_dialog[0].alive():
            return
        dialog, name = self.sample_dialog
        self.sample_dialog = None
        try:
            paths = json.loads((dialog.messages() or ["[]"])[-1])
        except ValueError:
            paths = []
        if not paths:
            return
        imported, rejected = archivos.import_samples(name, paths)
        if imported and name == VOICE_FOLDER:
            self.choose_voice(imported[0])
        elif imported:
            self.choose_sample(name, imported[0])
        if rejected:
            self.show_notice(f"no es un .wav válido: {rejected[0]}")
        elif imported:
            self.show_notice(f"cargado: {imported[0]}" if len(imported) == 1 else f"{len(imported)} samples cargados")

    # ------------------------------------------------------------ grabación
    def show_notice(self, text, seconds=6):
        self.notice = (text, pygame.time.get_ticks() + seconds * 1000)

    def toggle_recording(self):
        if self.rec_state == "idle":
            try:
                ready = archivos.prepare_recording()
            except OSError as error:
                self.show_notice(f"no se puede grabar ({error.strerror})")
                return
            if not ready:
                self.show_notice("Pd todavía está cerrando la grabación anterior")
                return
            if self.rec_multitrack:     # un solo mensaje: Pd abre y arranca todo en el mismo instante
                osc.send("/recmulti", REC_TEMP, *REC_TEMP_TRACKS.values())
            else:
                osc.send("/rec", REC_TEMP)
            self.rec_take_multitrack = self.rec_multitrack
            self.rec_take_voice = self.voice["on"]
            self.rec_state, self.rec_started_ms = "recording", pygame.time.get_ticks()
        elif self.rec_state == "recording":
            osc.send("/recstop")
            self.rec_state = "saving"
            name = archivos.default_recording_name()
            self.save_dialog = (Child("--guardar", RECORDINGS_DIR, name), name)

    def unused_tracks(self):
        """Pistas que no se guardan: la de la voz si no sonó en la toma."""
        return () if self.rec_take_voice else (VOICE_FOLDER,)

    def poll_save_dialog(self):
        """Al cerrarse el diálogo se guarda la toma; si se canceló, queda en
        grabaciones/ con el nombre propuesto (no se pierde)."""
        if self.save_dialog is None or self.save_dialog[0].alive():
            return
        dialog, name = self.save_dialog
        self.save_dialog, self.rec_state = None, "idle"
        chosen = (dialog.messages() or [""])[-1].strip()
        try:
            saved = archivos.store_recording(chosen or os.path.join(RECORDINGS_DIR, name), self.rec_take_multitrack,
                                             self.unused_tracks())
        except OSError as error:
            self.show_notice(f"no se pudo guardar ({error.strerror})")
            return
        self.show_notice(f"guardado: {saved}" if saved else "no se grabó: ¿Pd abierto y DSP encendido?")

    # ------------------------------------------------------------ eventos
    def toggle_readings(self):
        self.readings_open = not self.readings_open
        for dropdown in self.dropdowns:          # que no quede uno abierto escondido
            dropdown.open = False
        self.screen = self._set_mode()
        self.prefs.set("costado", self.readings_open)

    def handle_side_panel(self, event):
        """El costado "Reglas". True si el evento fue suyo."""
        opened = [d for d in self.dropdowns if d.open]      # uno abierto se queda con el click
        handler = next((d for d in opened or self.dropdowns if d.handle_event(event)), None)
        if handler is self.laws_dropdown:
            if handler.changed:
                self.prefs.set("ley", handler.value)
            return True
        if handler is not None:
            name = next(n for n, d in self.sample_dropdowns.items() if d is handler)
            if handler.changed:
                self.choose_sample(name, handler.value)
            elif handler.action_chosen and self.sample_dialog is None:
                self.sample_dialog = (Child("--abrir", f"Cargar samples para {name}"), name)
            return True
        if clicked(event, self.mixer_box):
            self.open_window("mixer")
            return True
        if clicked(event, self.about_box):
            self.open_window("acerca")
            return True
        for name, switch in self.switches.items():
            if switch.handle_event(event):
                self.resend_last_row()
                self.prefs.section("instrumentos")[name] = switch.on
                self.prefs.changed()
                return True
        return False

    def arrow(self, key):
        """↑/↓ cambian de fila; ←/→, de generación."""
        if key in (pygame.K_UP, pygame.K_DOWN):
            self.jump_row(-1 if key == pygame.K_UP else 1)
        else:
            self.jump_generation(-1 if key == pygame.K_LEFT else 1)

    def repeat_arrow(self):
        """Una flecha que se mantiene apretada se repite (las demás teclas, no)."""
        if self.held_arrow is None:
            return
        key, due = self.held_arrow
        now = pygame.time.get_ticks()
        if now >= due:
            self.arrow(key)
            self.held_arrow = (key, now + ARROW_EVERY)

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.quit()
        if (event.type == pygame.KEYUP and self.held_arrow and event.key == self.held_arrow[0]) \
                or event.type == pygame.WINDOWFOCUSLOST:
            self.held_arrow = None
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.quit()
            elif event.key == pygame.K_SPACE:            # pausa / sigue desde donde quedó
                self.stop_playback() if self.running else self.resume_playback()
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):     # stop / arranca desde el principio
                if self.running:
                    self.stop_playback()
                    self.rewind()
                else:
                    self.rewind()
                    self.start_playback()
            elif event.key in ARROWS:
                self.arrow(event.key)
                self.held_arrow = (event.key, pygame.time.get_ticks() + ARROW_DELAY)
            elif event.key in (pygame.K_r, pygame.K_l):
                self.replace_board(random_board(self.laws_dropdown.value, self.size) if event.key == pygame.K_r
                                   else np.zeros((self.size, self.size), int))
            return
        size = next((n for n, rect in size_rects(self.reading_rect).items() if clicked(event, rect)), None)
        if size is not None:
            self.set_size(size)
        elif clicked(event, self.readings_button):
            self.toggle_readings()
        elif clicked(event, self.voice_button):
            self.open_window("voz")
        elif self.readings_open and self.handle_side_panel(event):
            pass
        elif clicked(event, self.rec_mode_rect):
            if self.rec_state == "idle":
                self.rec_multitrack = rec_mode_halves(self.rec_mode_rect)[1].collidepoint(event.pos)
                self.prefs.set("multipista", self.rec_multitrack)
        elif clicked(event, self.rec_button):
            self.toggle_recording()
        elif self.slider.handle_event(event):
            pass
        elif clicked(event, self.grid_rect):
            self.paint_cell(event.pos)
            self.painting = True
        elif event.type == pygame.MOUSEMOTION and self.painting and self.grid_rect.collidepoint(event.pos):
            self.paint_cell(event.pos, self.paint_value)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.painting = False

    # ------------------------------------------------------------ dibujo
    def status_text(self):
        now = pygame.time.get_ticks()
        if self.notice is not None and now < self.notice[1]:
            return self.notice[0]
        if not self.listening:
            return f"puerto {LISTEN_PORT} ocupado"
        if self.pd_exe is None and not self.pd_external:
            return "no se encontró Pure Data"
        if self.pd_proc is not None and not self.pd_ready:
            return "abriendo Pd..." if now - self.pd_started_ms < 10000 else "Pd no responde (¿se abrió el patch?)"
        if not self.running:
            return f"-> Pd {PD_HOST}:{PD_PORT}"
        ref = self.last_pd_ms if self.last_pd_ms is not None else self.play_started_ms
        if now - ref > 16 * 60000.0 / self.slider.value + 2000:     # 16 pasos sin noticias (llega una por paso)
            return "Pd no responde"
        return "esperando a Pd..." if self.waiting_for_pd else "sincronizado con Pd"

    def draw(self):
        screen, visible = self.screen, self.enabled()
        draw_background(screen)
        draw_grid(screen, self.cells, self.shown_row, self.shown_step, self.shown_bits, visible)
        draw_reading_box(screen, self.reading_rect, (self.font_big, self.font, self.font_small),
                         self.shown_row, self.shown_bits, self.shown_step, self.generation, self.size)
        draw_button(screen, self.readings_button, self.font, "Reglas", self.readings_open)
        draw_button(screen, self.voice_button, self.font, "Voz", self.window_open("voz"))
        if self.voice["on"]:                    # la voz suena aunque su ventana esté cerrada
            pygame.draw.circle(screen, VOICE_COLOR, (self.voice_button.right - 8, self.voice_button.y + 8), 3)
        draw_rec_mode(screen, self.rec_mode_rect, self.font_small, self.rec_multitrack, self.rec_state == "idle")
        draw_rec_button(screen, self.rec_button, self.font, self.rec_state,
                        (pygame.time.get_ticks() - self.rec_started_ms) // 1000)

        if self.readings_open:
            box_fonts = (self.font_title, self.font_small)
            draw_window_box(screen, self.mixer_box, box_fonts, "Mixer", f"{len(MIX_CHANNELS)} canales",
                            self.mix_levels, MIX_COLORS)
            draw_window_box(screen, self.about_box, box_fonts, "Acerca de")
            draw_laws(screen, WIDTH, (self.font_title, self.font_line, self.font_small), self.laws_dropdown.value)
            self.laws_dropdown.draw(screen)
            draw_instruments(screen, WIDTH, (self.font_title, self.font_line), self.shown_bits,
                             self.shown_neighbors, self.shown_step, self.shown_hits, visible)
            for switch in self.switches.values():
                switch.draw(screen)
            for dropdown in self.sample_dropdowns.values():
                dropdown.draw(screen)
            for dropdown in self.dropdowns:
                dropdown.draw_options(screen)

        speed = f"Velocidad: {self.slider.value} BPM"
        draw_text(screen, speed, self.font, COLOR_TEXT, (MARGIN, self.panel_y + 128))
        status = self.status_text()
        if status:
            room = GRID_PX - self.font.size(speed)[0] - 16
            st = render(self.font_small, fit_text(self.font_small, status, room), COLOR_DIM)
            screen.blit(st, (MARGIN + GRID_PX - st.get_width(), self.panel_y + 132))
        self.slider.draw(screen)
        state = "REPRODUCIENDO" if self.running else "PAUSA" if self.shown_row is not None else "DETENIDO"
        draw_text(screen, f"[ESPACIO] {state}   [R] azar   [L] limpiar", self.font_small, COLOR_DIM,
                  (MARGIN, self.panel_y + 180))
        pygame.display.flip()

    # ------------------------------------------------------------ ciclo
    def run(self):
        while True:
            for event in pygame.event.get():
                self.handle_event(event)
            self.repeat_arrow()
            self.sync_bpm()
            self.check_audio_outputs()
            self.read_mixer()
            self.read_voice_window()
            self.poll_save_dialog()
            self.poll_sample_dialog()
            self.watch_pd()
            self.receive_from_pd()
            self.prefs.save_if_due()
            self.draw()
            self.clock.tick(FPS)

    def quit(self):
        osc.send("/play", 0)
        if self.rec_state != "idle":            # lo grabado no se pierde: queda en grabaciones/
            osc.send("/recstop")
            if self.save_dialog is not None:
                self.save_dialog[0].close()
            try:
                archivos.store_recording(os.path.join(RECORDINGS_DIR, archivos.default_recording_name()),
                                         self.rec_take_multitrack, self.unused_tracks())
            except OSError:
                pass
        for child in [*self.windows.values(), *(d[0] for d in (self.sample_dialog,) if d)]:
            child.close()
        self.store_board()
        self.prefs.save()
        puredata.stop(self.pd_proc)
        osc.close()
        pygame.quit()
        sys.exit()
