import os
import sys

if getattr(sys, "frozen", False):
    PROJECT_DIR = os.path.dirname(sys.executable)
else:
    PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES_DIR = os.path.join(PROJECT_DIR, "samples")
RECORDINGS_DIR = os.path.join(PROJECT_DIR, "grabaciones")
REC_TEMP = "grabaciones/.grabando.wav"
REC_TEMP_TRACKS = {"Kick": "grabaciones/.grabando-kick.wav",
                   "Snare": "grabaciones/.grabando-snare.wav",
                   "Hihat": "grabaciones/.grabando-hihat.wav",
                   "Voz": "grabaciones/.grabando-voz.wav"}
PATCH_FILE = os.path.join(PROJECT_DIR, "Sampler_Automata.pd")
PREFERENCES_FILE = os.environ.get("SAMPLER_PREFERENCIAS", os.path.join(PROJECT_DIR, "preferencias.json"))
OLD_CONFIG_FILE = os.path.join(PROJECT_DIR, "configuracion.json")

PD_HOST = "127.0.0.1"
PD_PORT = int(os.environ.get("SAMPLER_PUERTO_PD", 9000))
LISTEN_PORT = int(os.environ.get("SAMPLER_PUERTO_ESCUCHA", 9001))
LAUNCH_PD = os.environ.get("SAMPLER_SIN_PD", "") == ""

GRID_SIZE = 8
GRID_SIZES = (8, 64)
CELL = 52
MARGIN = 20
GRID_PX = GRID_SIZE * CELL
PANEL_H = 206
WIDTH = GRID_PX + MARGIN * 2
HEIGHT = GRID_PX + MARGIN * 2 + PANEL_H
READINGS_W = int(WIDTH * 0.7)
SIDE_W = READINGS_W - MARGIN
WRAP = True
FPS = 60

BPM_MIN, BPM_MAX, BPM_DEFAULT = 20, 500, 120

COLOR_BG = (0, 0, 0)
COLOR_GRID = (255, 255, 255)
COLOR_ALIVE = (255, 255, 255)
COLOR_TEXT = (255, 255, 255)
COLOR_DIM = (130, 130, 130)
COLOR_SEPARATOR = (40, 40, 40)
COLOR_READ = (255, 170, 0)
COLOR_SCAN = (150, 255, 170)
SCAN_FILL_ALPHA = 45
SCAN_LINE_ALPHA = 190
COLOR_STEP = (255, 60, 60)
STEP_ALPHA = 130
STEP_INSET = 6
COLOR_GAP = (60, 150, 255)
GAP_FILL_ALPHA = 110
GAP_CENTER_INSET = 15

TITLE_H = 30
LAWS_ROW_H = 22
LAWS_H = TITLE_H + 10 + 30 + 10 + LAWS_ROW_H * 6 + 12

INSTRUMENTS = ("Kick", "Snare", "Hihat")
INSTRUMENT_COLORS = {"Kick": COLOR_STEP, "Snare": COLOR_GAP, "Hihat": COLOR_SCAN}
READING_BOX_H = {"Kick": 70, "Snare": 94, "Hihat": 118}
SAMPLE_DEFAULTS = {"Kick": "sueños", "Snare": "vacío", "Hihat": "medio tiempo"}
SAMPLE_ARRAYS = {"Kick": "sample1", "Snare": "sample2", "Hihat": "sample3"}

VOICE_COLOR = COLOR_READ
VOICE_FOLDER = "Voz"
VOICE_SEMITONES = (-12, 12)
VOICE_DEFAULTS = {"archivo": "", "on": False, "kick": True, "snare": True, "hihat": True,
                  "semitonos": -5, "sigue": False}

MIX_CHANNELS = {"Kick": 1, "Snare": 2, "Hihat": 3, "Voz": 5, "Master": 4}
MIX_COLORS = dict(INSTRUMENT_COLORS, Voz=VOICE_COLOR, Master=COLOR_GRID)
MIX_DEFAULT = 100
