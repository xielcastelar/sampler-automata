"""Medidas, colores, puertos, carpetas e instrumentos."""
import os
import sys

# ---- Carpetas ----
# Congelado (instalador), los archivos están junto al ejecutable.
if getattr(sys, "frozen", False):
    PROJECT_DIR = os.path.dirname(sys.executable)
else:
    PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES_DIR = os.path.join(PROJECT_DIR, "samples")
RECORDINGS_DIR = os.path.join(PROJECT_DIR, "grabaciones")
REC_TEMP = "grabaciones/.grabando.wav"          # relativa al patch
REC_TEMP_TRACKS = {"Kick": "grabaciones/.grabando-kick.wav",      # multipista: una por instrumento
                   "Snare": "grabaciones/.grabando-snare.wav",
                   "Hihat": "grabaciones/.grabando-hihat.wav",
                   "Voz": "grabaciones/.grabando-voz.wav"}
PATCH_FILE = os.path.join(PROJECT_DIR, "Sampler_Automata.pd")
PREFERENCES_FILE = os.environ.get("SAMPLER_PREFERENCIAS", os.path.join(PROJECT_DIR, "preferencias.json"))
OLD_CONFIG_FILE = os.path.join(PROJECT_DIR, "configuracion.json")     # nombre anterior

# ---- Conexión con Pure Data (las variables de entorno son para las pruebas) ----
PD_HOST = "127.0.0.1"
PD_PORT = int(os.environ.get("SAMPLER_PUERTO_PD", 9000))            # Python -> Pd
LISTEN_PORT = int(os.environ.get("SAMPLER_PUERTO_ESCUCHA", 9001))    # Pd -> Python
LAUNCH_PD = os.environ.get("SAMPLER_SIN_PD", "") == ""                # abrir Pd al arrancar

# ---- Matriz ----
GRID_SIZE = 8                                   # tamaño por defecto (casillas por lado)
GRID_SIZES = (8, 64)                            # los que se pueden elegir
CELL = 52                                       # lado de la casilla en 8x8 (las grandes se achican)
MARGIN = 20
GRID_PX = GRID_SIZE * CELL
PANEL_H = 206
WIDTH = GRID_PX + MARGIN * 2
HEIGHT = GRID_PX + MARGIN * 2 + PANEL_H
READINGS_W = int(WIDTH * 0.7)                   # ancho del costado "Reglas"
SIDE_W = READINGS_W - MARGIN                    # ancho de los cuadros del costado
WRAP = True                                     # bordes conectados (toroide)
FPS = 60

BPM_MIN, BPM_MAX, BPM_DEFAULT = 20, 500, 120

# ---- Colores ----
COLOR_BG = (0, 0, 0)
COLOR_GRID = (255, 255, 255)
COLOR_ALIVE = (255, 255, 255)
COLOR_TEXT = (255, 255, 255)
COLOR_DIM = (130, 130, 130)
COLOR_SEPARATOR = (40, 40, 40)
COLOR_READ = (255, 170, 0)          # fila que suena
COLOR_SCAN = (150, 255, 170)        # las 9 casillas que mira el hihat
SCAN_FILL_ALPHA = 45
SCAN_LINE_ALPHA = 190
COLOR_STEP = (255, 60, 60)          # casilla del paso actual
STEP_ALPHA = 130
STEP_INSET = 6
COLOR_GAP = (60, 150, 255)          # hueco más largo y paso del snare
GAP_FILL_ALPHA = 110
GAP_CENTER_INSET = 15

# ---- Costado "Reglas" ----
TITLE_H = 30                        # franja blanca de los títulos
LAWS_ROW_H = 22
LAWS_H = TITLE_H + 10 + 30 + 10 + LAWS_ROW_H * 6 + 12

# ---- Instrumentos ----
INSTRUMENTS = ("Kick", "Snare", "Hihat")
INSTRUMENT_COLORS = {"Kick": COLOR_STEP, "Snare": COLOR_GAP, "Hihat": COLOR_SCAN}
READING_BOX_H = {"Kick": 70, "Snare": 94, "Hihat": 118}
SAMPLE_DEFAULTS = {"Kick": "sueños", "Snare": "vacío", "Hihat": "medio tiempo"}     # los mismos que carga el patch
SAMPLE_ARRAYS = {"Kick": "sample1", "Snare": "sample2", "Hihat": "sample3"}

# ---- Voz: un sample largo que los instrumentos modifican ----
VOICE_COLOR = COLOR_READ
VOICE_FOLDER = "Voz"                # samples/voz
VOICE_SEMITONES = (-12, 12)         # rango del pitch del kick
VOICE_DEFAULTS = {"archivo": "", "on": False, "kick": True, "snare": True, "hihat": True,
                  "semitonos": -5, "sigue": False}

# ---- Mixer: canal de Pd de cada fader (100 = volumen original), en el orden en que se ven ----
MIX_CHANNELS = {"Kick": 1, "Snare": 2, "Hihat": 3, "Voz": 5, "Master": 4}
MIX_COLORS = dict(INSTRUMENT_COLORS, Voz=VOICE_COLOR, Master=COLOR_GRID)
MIX_DEFAULT = 100
