"""Ventana Acerca de: una introducción al proyecto, con dibujos y cuadros.

Corre en su propio proceso (ver procesos.py). El contenido está en ABOUT: una
lista de bloques que se dibujan una sola vez sobre una superficie alta, y la
ventana muestra una parte con desplazamiento (rueda, flechas, Re Pág/Av Pág).

En los párrafos, **texto** va en negrita y *texto* en cursiva."""
import math
from functools import lru_cache

import pygame

from .constantes import (COLOR_BG, COLOR_DIM, COLOR_GAP, COLOR_GRID, COLOR_READ, COLOR_SCAN, COLOR_SEPARATOR,
                         COLOR_STEP, COLOR_TEXT, MARGIN, TITLE_H)
from .controles import draw_window_frame, open_window
from .procesos import finish_child, listen_to_parent

ABOUT_SIZE = (980, 660)
LINE_H, SMALL_LINE_H = 21, 18
INSTRUMENT_NAMES = {"Bombo": COLOR_STEP, "Redoblante": COLOR_GAP, "Hihat": COLOR_SCAN}

ABOUT = [
    ("h1", "Sampler Autómata"),
    ("lead", "Una caja de ritmos que no se programa paso a paso: se siembra."),

    ("h2", "Algoritmos"),
    ("p", "Los **algoritmos** son conjuntos ordenados de pasos que permiten resolver un problema, realizar un "
          "cálculo o cumplir una tarea específica. Toman datos de entrada, les aplican una secuencia lógica de "
          "operaciones y producen un resultado."),
    ("flow", ["Entrada", "Operación", "Salida"]),

    ("h2", "Autómatas celulares"),
    ("p", "Un **autómata celular** es una estructura computacional que suma el concepto de *espacio* a los "
          "algoritmos. Es una matriz de celdas en la que cada una puede estar en uno de dos estados (viva o "
          "muerta, blanco o negro, 1 o 0) y se comunica solamente con sus vecinas, es decir, con las celdas que "
          "la rodean, incluidas las diagonales."),
    ("fig", "vecinas", "Cada celda tiene ocho vecinas."),
    ("p", "Un pequeño conjunto de reglas determina el estado siguiente de cada celda a partir de su propio estado "
          "y del de sus vecinas. Ese conjunto se llama **regla de transición**. Aplicada a la vez a todas las "
          "celdas, convierte una configuración de la matriz en la siguiente. Cada una de estas configuraciones "
          "se conoce como **generación**."),
    ("p", "En Sampler Autómata, la grilla está conectada por los bordes: la columna derecha toca a la izquierda "
          "y la fila de arriba a la de abajo, como si se enrollara en una dona (un toroide). Así, todas las "
          "casillas tienen exactamente ocho vecinas, incluso las de los bordes."),
    ("fig", "toroide", "La casilla del borde izquierdo tiene vecinas en la columna de la derecha: la grilla de "
                       "8x8 enrollada une derecha con izquierda y arriba con abajo."),

    ("h2", "El Juego de la Vida"),
    ("p", "La cantidad de reglas posibles es enorme: con dos estados y ocho vecinas existen 2^512 reglas "
          "distintas, un número de más de 150 cifras. La más conocida es la que el matemático John Conway ideó "
          "en 1970 para su \"juego de cero jugadorxs\", el autómata celular *Game of Life* (Juego de la Vida). "
          "Se escribe **B3/S23** (B de *birth*, nacimiento, y S de *survival*, supervivencia) y funciona así:"),
    ("table", ["Estado actual", "Vecinas vivas", "Generación siguiente"],
     [["Muerta", "exactamente 3", "Nace (reproducción)"],
      ["Viva", "2 o 3", "Sobrevive"],
      ["Viva", "0 o 1", "Muere (aislamiento)"],
      ["Viva", "4 o más", "Muere (sobrepoblación)"],
      ["Muerta", "otro número", "Sigue muerta"]], None),
    ("p", "Su evolución queda determinada por el estado inicial, sin necesidad de ninguna intervención "
          "adicional. Es interesante observar cómo pueden surgir patrones complejos a partir de reglas muy "
          "sencillas: figuras que se quedan quietas, otras que oscilan y otras que se desplazan por la grilla, "
          "sin que nadie las haya diseñado."),

    ("h2", "Sembrar un ritmo"),
    ("p", "En **Sampler Autómata** se presenta una matriz de 8x8. Se elige una regla y una disposición inicial "
          "de casillas vivas y muertas, y así podemos decir que **sembramos un ritmo**. Los estados de las "
          "casillas también pueden alterarse en tiempo real, mientras suena. La grilla también puede agrandarse a 64x64: cada fila pasa a ser un compás de 64 pasos, y el ritmo cambia mucho más despacio."),
    ("p", "El corazón de este instrumento es su **forma de lectura**. Tres instrumentos (bombo, redoblante y "
          "hihat, aunque pueden ser otros) leen cada generación fila por fila, de arriba hacia abajo y de "
          "izquierda a derecha. Cada casilla es un paso de un secuenciador y cada fila es un compás de ocho "
          "pasos. Cada instrumento interpreta los bits de una manera particular:"),
    ("table", ["Instrumento", "Cómo lee la fila"],
     [["Bombo", "Suena en cada paso cuya casilla está viva."],
      ["Redoblante", "Suena una sola vez por fila, en el medio del espacio vacío más largo (el grupo más largo "
                     "de casillas muertas seguidas). La fila se lee como un círculo: el último paso toca al "
                     "primero. Por eso nunca coincide con el bombo."],
      ["Hihat", "En cada casilla muerta, suena tantas veces como vecinas vivas tenga (hasta 4), con los golpes "
                "repartidos dentro del paso. Sobre una casilla viva no suena."]], None),
    ("fig", "fila", "Ejemplo: la fila 1 1 0 0 0 0 1 1. Bombo en los pasos 1, 2, 7 y 8; redoblante en el paso 4, "
                    "el medio del hueco que va del 3 al 6; hihat en los pasos 3 a 6, tantas veces como vecinas "
                    "vivas tenga cada casilla."),
    ("p", "Cuando terminan de sonar las ocho filas, el autómata calcula la generación siguiente y el ritmo "
          "cambia solo."),

    ("h2", "Los samples"),
    ("p", "Los samples de los instrumentos están en las carpetas *samples/kick*, *samples/snare* y *samples/hihat*, y se pueden sumar otros desde el selector de cada instrumento (**+ Cargar sample...**). Funcionan mejor así:"),
    ("table", ["Qué", "Cómo"],
     [["Formato", ".wav, de 8, 16, 24 o 32 bits, o float. Cualquier frecuencia de muestreo: se convierte sola."],
      ["Canales", "Mono o estéreo. De un estéreo se usa solo el canal izquierdo."],
      ["Duración", "Cortos. Cada golpe corta al anterior del mismo instrumento, así que lo que dure más que un paso no se escucha entero: a 120 BPM un paso dura medio segundo, y el hihat puede dar hasta cuatro golpes en ese medio segundo."],
      ["Comienzo", "Sin silencio al principio: el golpe tiene que empezar en la primera muestra para caer a tiempo."],
      ["Volumen", "No se normalizan. Conviene que estén parejos entre sí y sin saturar; después se ajustan con los faders del Mixer."]], None),
    ("p", "La **voz** es otra cosa: un .wav largo, de cualquier duración, que se repite en bucle. Conviene que sea algo reconocible (una voz hablada, un canto, una canción), porque los saltos del hihat caen en lugares al azar de todo el archivo y el stutter repite pedacitos. También se usa solo el canal izquierdo."),

    ("h2", "Las otras leyes"),
    ("p", "En este programa se puede elegir entre **cuatro reglas de transición**. La de Conway es la que se "
          "aplica por defecto. Las otras tres funcionan así:"),
    ("table", ["Supervivencia (B36/S23)", "Vecinas vivas", "Resultado"],
     [["Muerta", "3 o 6", "Nace"], ["Viva", "2 o 3", "Sobrevive"], ["Viva", "otro número", "Muere"]],
     "Como la de Conway, pero una casilla muerta también nace con seis vecinas. Se reproduce un poco más y "
     "tarda más en apagarse."),
    ("table", ["Epidemia (B2/S)", "Vecinas vivas", "Resultado"],
     [["Muerta", "exactamente 2", "Nace"], ["Viva", "cualquier número", "Muere"]],
     "Ninguna casilla sobrevive: cada célula vive una sola generación. Da ritmos escasos que cambian por "
     "completo en cada generación."),
    ("table", ["Día y noche (B3678/S34678)", "Vecinas vivas", "Resultado"],
     [["Muerta", "3, 6, 7 u 8", "Nace"], ["Viva", "3, 4, 6, 7 u 8", "Sobrevive"],
      ["Viva", "0, 1, 2 o 5", "Muere"]],
     "Las zonas vivas se comportan igual que las muertas. Forma manchas grandes que crecen, se encogen y duran "
     "mucho: bloques de golpes seguidos y silencios largos."),

    ("h2", "Sobre el proyecto"),
    ("p", "Este proyecto comenzó como trabajo final para la materia **Laboratorio de Creación Algorítmica** de la "
          "Licenciatura en Artes Electrónicas (UNTREF), a cargo de **Damián Anache** y **Ezequiel Abregú**. "
          "Ellos me introdujeron al concepto de autómata celular y a profundizar el algoritmo como medio "
          "creativo. Durante la cursada también nos facilitaron patches de Pure Data y programas en Python; uno "
          "de ellos fue la base del primer autómata sobre el que se construyó este instrumento."),
    ("p", "Usar Python y Pure Data responde a la naturaleza de código abierto con la que empecé el trabajo. Este "
          "es un instrumento abierto: mi intención es presentar una versión descargable que funcione por sí sola "
          "(*stand alone*), y también un repositorio en GitHub con los patches y el código, para quien quiera "
          "adaptarlo a sus preferencias o ampliar sus posibilidades. En un futuro me gustaría hacer una versión "
          "*plug-in* que se pueda integrar a distintos DAW."),
]


# ------------------------------------------------------------------ texto con negrita y cursiva

@lru_cache(maxsize=None)
def font(size, bold=False, italic=False):
    return pygame.font.SysFont("monospace", size, bold=bold, italic=italic)


def words(text):
    """Separa el texto en palabras; cada una es una lista de tramos (texto, negrita, cursiva),
    así la puntuación que sigue a una negrita queda pegada a ella."""
    result, word, piece, bold, italic, i = [], [], "", False, False, 0

    def close_piece():
        nonlocal piece
        if piece:
            word.append((piece, bold, italic))
            piece = ""

    while i < len(text):
        if text.startswith("**", i):
            close_piece()
            bold, i = not bold, i + 2
            continue
        char = text[i]
        if char == "*":
            close_piece()
            italic = not italic
        elif char == " ":
            close_piece()
            if word:
                result.append(word)
                word = []
        else:
            piece += char
        i += 1
    close_piece()
    if word:
        result.append(word)
    return result


def wrap(text, width, size=15, color=COLOR_TEXT, bold=False, italic=False):
    """Renglones listos para dibujar: listas de (superficie, x)."""
    space = font(size).size(" ")[0]
    lines, line, x = [], [], 0
    for word in words(text):
        surfaces = [font(size, bold or b, italic or i).render(t, True, color) for t, b, i in word]
        w = sum(s.get_width() for s in surfaces)
        if x + w > width and line:
            lines.append(line)
            line, x = [], 0
        for s in surfaces:
            line.append((s, x))
            x += s.get_width()
        x += space
    return lines + [line] if line else lines


def line_width(line):
    return line[-1][1] + line[-1][0].get_width() if line else 0


def blit_lines(surf, lines, x, y, line_h, centered_in=None):
    for n, line in enumerate(lines):
        dx = (centered_in - line_width(line)) // 2 if centered_in else 0
        for s, lx in line:
            surf.blit(s, (x + dx + lx, y + n * line_h))
    return len(lines) * line_h


def tinted_cell(surf, rect, color, alpha):
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    layer.fill(color + (alpha,))
    surf.blit(layer, rect.topleft)


# ------------------------------------------------------------------ dibujos

def draw_flow(surf, y, width, items):
    box_w, box_h, gap = 170, 44, 60
    x0 = (width - len(items) * box_w - (len(items) - 1) * gap) // 2
    for i, item in enumerate(items):
        rect = pygame.Rect(x0 + i * (box_w + gap), y, box_w, box_h)
        middle = i == len(items) // 2
        pygame.draw.rect(surf, COLOR_GRID, rect, 0 if middle else 1)
        label = font(15, True).render(item, True, COLOR_BG if middle else COLOR_TEXT)
        surf.blit(label, label.get_rect(center=rect.center))
        if i:
            tip = rect.x - 4
            pygame.draw.line(surf, COLOR_GRID, (rect.x - gap + 8, rect.centery), (tip - 6, rect.centery), 2)
            pygame.draw.polygon(surf, COLOR_GRID, [(tip - 8, rect.centery - 6), (tip, rect.centery),
                                                   (tip - 8, rect.centery + 6)])
    return box_h


def draw_neighbours(surf, y, width):
    c = 40
    x0 = width // 2 - c * 3 // 2
    for r in range(3):
        for k in range(3):
            rect = pygame.Rect(x0 + k * c, y + r * c, c, c)
            if (r, k) == (1, 1):
                pygame.draw.rect(surf, COLOR_GRID, rect.inflate(-8, -8))
            else:
                tinted_cell(surf, rect, COLOR_SCAN, 60)
            pygame.draw.rect(surf, COLOR_GRID, rect, 1)
    pygame.draw.rect(surf, COLOR_SCAN, (x0, y, 3 * c, 3 * c), 3)
    return 3 * c


CENTER_CELL = (2, 0)        # fila, columna de la casilla de ejemplo (borde izquierdo)


def neighbourhood(cell=CENTER_CELL, n=8):
    r, k = cell
    return {((r + dr) % n, (k + dk) % n) for dr in (-1, 0, 1) for dk in (-1, 0, 1)} - {cell}


def draw_flat_grid(surf, x, y, c=22):
    near = neighbourhood()
    for r in range(8):
        for k in range(8):
            rect = pygame.Rect(x + k * c, y + r * c, c, c)
            if (r, k) in near:
                tinted_cell(surf, rect, COLOR_SCAN, 80)
            if (r, k) == CENTER_CELL:
                pygame.draw.rect(surf, COLOR_GRID, rect.inflate(-6, -6))
            pygame.draw.rect(surf, COLOR_GRID, rect, 1)
    # los bordes que se unen, en naranja
    pygame.draw.line(surf, COLOR_READ, (x, y - 4), (x, y + 8 * c + 4), 3)
    pygame.draw.line(surf, COLOR_READ, (x + 8 * c, y - 4), (x + 8 * c, y + 8 * c + 4), 3)
    return 8 * c


def draw_torus(surf, cx, cy, big=112, small=44, tilt=1.0):
    """Toroide en alambre con la grilla de 8x8 enrollada: las columnas dan la vuelta
    grande y las filas la vuelta al tubo. Las caras de atrás no se dibujan."""
    cos_t, sin_t = math.cos(tilt), math.sin(tilt)
    turn = -math.pi / 2 - math.pi / 8       # la columna 1 queda adelante; la costura con la 8, a su izquierda

    def point(col, row):
        """Posición en pantalla y cuánto mira hacia quien observa (positivo = cara visible)."""
        u = turn + col * 2 * math.pi / 8
        v = (row - CENTER_CELL[0] - 0.5) * 2 * math.pi / 8 + math.pi / 3
        ring = big + small * math.cos(v)
        x, y, z = ring * math.cos(u), ring * math.sin(u), small * math.sin(v)
        ny, nz = math.cos(v) * math.sin(u), math.sin(v)
        return (cx + x, cy - (y * cos_t + z * sin_t)), -ny * sin_t + nz * cos_t

    steps = 6       # subdivisiones de cada lado de casilla
    near = neighbourhood()
    for r in range(8):
        for k in range(8):
            corners = [point(k + a / steps, r) for a in range(steps + 1)] + \
                      [point(k + 1, r + a / steps) for a in range(steps + 1)] + \
                      [point(k + 1 - a / steps, r + 1) for a in range(steps + 1)] + \
                      [point(k, r + 1 - a / steps) for a in range(steps + 1)]
            if sum(f for _, f in corners) / len(corners) < 0.05:
                continue
            poly = [p for p, _ in corners]
            if (r, k) in near:
                pygame.draw.polygon(surf, (30, 70, 42), poly)
            if (r, k) == CENTER_CELL:
                pygame.draw.polygon(surf, COLOR_GRID, poly)
    for r in range(8):      # vueltas grandes (bordes entre filas)
        line = [point(a / 12, r) for a in range(8 * 12 + 1)]
        for (p, f), (q, g) in zip(line, line[1:]):
            if f > 0 and g > 0:
                pygame.draw.line(surf, COLOR_GRID, p, q, 1)
    for k in range(8):      # vueltas al tubo (bordes entre columnas)
        line = [point(k, a / 12) for a in range(8 * 12 + 1)]
        color = COLOR_READ if k == 0 else COLOR_GRID
        for (p, f), (q, g) in zip(line, line[1:]):
            if f > 0 and g > 0:
                pygame.draw.line(surf, color, p, q, 3 if k == 0 else 1)


def draw_torus_figure(surf, y, width):
    grid_x = width // 2 - 330
    h = 230
    draw_flat_grid(surf, grid_x, y + (h - 8 * 22) // 2)
    label = font(13).render("se enrolla", True, COLOR_DIM)
    ax = grid_x + 8 * 22 + 30
    surf.blit(label, (ax + 4, y + h // 2 - 26))
    pygame.draw.line(surf, COLOR_DIM, (ax, y + h // 2), (ax + 80, y + h // 2), 2)
    pygame.draw.polygon(surf, COLOR_DIM, [(ax + 80, y + h // 2 - 6), (ax + 90, y + h // 2),
                                          (ax + 80, y + h // 2 + 6)])
    draw_torus(surf, width // 2 + 170, y + h // 2)
    return h


def draw_row_example(surf, y, width):
    bits = [1, 1, 0, 0, 0, 0, 1, 1]
    neighbours = [5, 4, 4, 3, 4, 5, 5, 5]
    c, gap = 46, 8
    x0 = (width - 8 * c) // 2 + 40
    y += 18
    for i in range(8):
        n = font(13).render(str(i + 1), True, COLOR_DIM)
        surf.blit(n, (x0 + i * c + (c - n.get_width()) // 2, y - 18))
    rows = [("fila", COLOR_TEXT), ("Bombo", COLOR_STEP), ("Redoblante", COLOR_GAP), ("Hihat", COLOR_SCAN)]
    for j, (name, color) in enumerate(rows):
        ry = y + j * (c + gap)
        label = font(13, True).render(name, True, color)
        surf.blit(label, (x0 - 14 - label.get_width(), ry + (c - label.get_height()) // 2))
        for i in range(8):
            rect = pygame.Rect(x0 + i * c, ry, c, c)
            if name == "fila" and bits[i]:
                pygame.draw.rect(surf, COLOR_GRID, rect.inflate(-6, -6))
            elif name == "Bombo" and bits[i]:
                pygame.draw.circle(surf, color, rect.center, 9)
            elif name == "Redoblante":
                if 2 <= i <= 5:
                    tinted_cell(surf, rect, COLOR_GAP, 90)
                if i == 3:
                    pygame.draw.rect(surf, color, rect.inflate(-24, -24))
            elif name == "Hihat" and not bits[i]:
                hits = min(neighbours[i], 4)
                for k in range(hits):
                    pygame.draw.rect(surf, color, (rect.x + 5 + k * (c - 10) / hits, rect.bottom - 14,
                                                   (c - 10) / hits - 3, 8))
                n = font(13).render(str(hits), True, COLOR_TEXT)
                surf.blit(n, (rect.centerx - n.get_width() // 2, rect.y + 8))
            pygame.draw.rect(surf, COLOR_GRID, rect, 1)
    pygame.draw.rect(surf, COLOR_READ, (x0 - 3, y - 3, 8 * c + 6, c + 6), 3)
    return 18 + 4 * (c + gap)


FIGURES = {"vecinas": draw_neighbours, "toroide": draw_torus_figure, "fila": draw_row_example}


def draw_table(surf, y, width, head, rows, note):
    shares = (.24, .76) if len(head) == 2 else (.36, .26, .38)
    widths = [int(width * s) for s in shares]
    head_h = 28
    pygame.draw.rect(surf, COLOR_GRID, (0, y, width, head_h))
    x = 0
    for title, w in zip(head, widths):
        surf.blit(font(13, True).render(title, True, COLOR_BG), (x + 10, y + 6))
        x += w
    top, cy = y, y + head_h
    for row in rows:
        color = INSTRUMENT_NAMES.get(row[0])
        cells = [wrap(text, w - 20, 13, color if k == 0 and color else COLOR_TEXT, bold=k == 0 and bool(color))
                 for k, (text, w) in enumerate(zip(row, widths))]
        row_h = max(len(c) for c in cells) * SMALL_LINE_H + 12
        x = 0
        for lines, w in zip(cells, widths):
            blit_lines(surf, lines, x + 10, cy + 6, SMALL_LINE_H)
            x += w
        cy += row_h
        pygame.draw.line(surf, COLOR_DIM, (0, cy), (width, cy))
    pygame.draw.rect(surf, COLOR_GRID, (0, top, width, cy - top), 1)
    x = 0
    for w in widths[:-1]:
        x += w
        pygame.draw.line(surf, COLOR_DIM, (x, top + head_h), (x, cy))
    if note:
        cy += 6 + blit_lines(surf, wrap(note, width, 13, COLOR_DIM, italic=True), 0, cy + 6, SMALL_LINE_H)
    return cy - y


# ------------------------------------------------------------------ armado

def build_page(width):
    """Dibuja todo el contenido una vez sobre una superficie alta."""
    page = pygame.Surface((width, 5000))
    page.fill(COLOR_BG)
    y = 0
    for block in ABOUT:
        kind = block[0]
        if kind == "h1":
            page.blit(font(22, True).render(block[1], True, COLOR_TEXT), (0, y))
            y += 34
        elif kind == "lead":
            page.blit(font(15).render(block[1], True, COLOR_READ), (0, y))
            y += 36
        elif kind == "h2":
            y += 14
            page.blit(font(17, True).render(block[1], True, COLOR_TEXT), (0, y))
            pygame.draw.line(page, COLOR_DIM, (0, y + 26), (width, y + 26))
            y += 40
        elif kind == "p":
            y += blit_lines(page, wrap(block[1], width), 0, y, LINE_H) + 12
        elif kind == "flow":
            y += 6 + draw_flow(page, y + 6, width, block[1]) + 22
        elif kind == "fig":
            y += 12 + FIGURES[block[1]](page, y + 12, width) + 12
            y += blit_lines(page, wrap(block[2], width - 120, 13, COLOR_DIM, italic=True), 60, y, SMALL_LINE_H,
                            centered_in=width - 120) + 20
        elif kind == "table":
            y += 4 + draw_table(page, y + 4, width, *block[1:]) + 16
    return page.subsurface((0, 0, width, y)).copy()


def run_about():
    """La ventana Acerca de, con desplazamiento si el contenido no entra."""
    listen_to_parent()
    pygame.init()
    screen = open_window(ABOUT_SIZE, "Acerca de")
    clock = pygame.time.Clock()
    title_font = pygame.font.SysFont("monospace", 18, bold=True)
    box = screen.get_rect().inflate(-2 * MARGIN, -2 * MARGIN)
    view = pygame.Rect(box.x + 24, box.y + TITLE_H + 16, box.w - 60, box.h - TITLE_H - 32)
    page = build_page(view.w)
    max_scroll, scroll = max(0, page.get_height() - view.h), 0
    steps = {pygame.K_DOWN: 40, pygame.K_UP: -40, pygame.K_PAGEDOWN: view.h - 40, pygame.K_PAGEUP: 40 - view.h,
             pygame.K_HOME: -10 ** 6, pygame.K_END: 10 ** 6}
    knob_h = max(30, int(view.h * view.h / page.get_height()))
    bar = pygame.Rect(box.right - 24, view.y, 20, view.h)        # zona de la barra que se puede tocar
    grab = None                                                  # al arrastrar: dónde se agarró la perilla

    def knob_y():
        return view.y + int((view.h - knob_h) * scroll / max_scroll) if max_scroll else view.y

    def scroll_for(y):
        """El desplazamiento que deja la perilla con su borde de arriba en y."""
        return round((y - view.y) / max(view.h - knob_h, 1) * max_scroll)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                finish_child()
            if event.type == pygame.KEYDOWN:
                scroll += steps.get(event.key, 0)
            elif event.type == pygame.MOUSEWHEEL:
                scroll -= event.y * 40
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and max_scroll and bar.collidepoint(event.pos):
                top = knob_y()
                if top <= event.pos[1] < top + knob_h:           # se agarra la perilla donde se tocó
                    grab = event.pos[1] - top
                else:                                            # en el riel: la perilla salta ahí
                    grab = knob_h // 2
                    scroll = scroll_for(event.pos[1] - grab)
            elif event.type == pygame.MOUSEMOTION and grab is not None:
                scroll = scroll_for(event.pos[1] - grab)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                grab = None
        scroll = max(0, min(scroll, max_scroll))

        screen.fill(COLOR_BG)
        draw_window_frame(screen, "Acerca de", title_font)
        screen.blit(page, view.topleft, (0, scroll, view.w, view.h))
        if max_scroll:      # barra de desplazamiento: se arrastra la perilla o se toca el riel
            pygame.draw.rect(screen, COLOR_SEPARATOR, (box.right - 16, view.y, 4, view.h))
            width = 8 if grab is not None or bar.collidepoint(pygame.mouse.get_pos()) else 4
            pygame.draw.rect(screen, COLOR_GRID, (box.right - 14 - width // 2, knob_y(), width, knob_h))
        pygame.display.flip()
        clock.tick(60)
