"""Lo que dibuja la ventana principal: matriz, recorridos, lectura y costado.

Optimización: las capas transparentes (hueco del snare, cuadrado del hihat,
marcador del paso) y las líneas de la cuadrícula se arman una vez y se
reutilizan, en vez de crear superficies nuevas en cada cuadro.
"""
from functools import lru_cache

import numpy as np
import pygame

from .automata import RULES, longest_gap, snare_step
from .constantes import (CELL, COLOR_ALIVE, COLOR_BG, COLOR_DIM, COLOR_GAP, COLOR_GRID, COLOR_READ,
                         COLOR_SCAN, COLOR_STEP, COLOR_TEXT, GAP_CENTER_INSET, GAP_FILL_ALPHA, GRID_PX,
                         GRID_SIZE, INSTRUMENTS, LAWS_H, LAWS_ROW_H, MARGIN, PD_HOST, PD_PORT,
                         READING_BOX_H, SCAN_FILL_ALPHA, SCAN_LINE_ALPHA, SIDE_W, STEP_ALPHA, STEP_INSET,
                         TITLE_H, WRAP, GRID_SIZES)
from .controles import blit_centered_y, draw_open_icon, draw_text, draw_titled_box, render


# ---------------------------------------------------------------- matriz
def grid_geometry(size):
    """(lado de la casilla, corrimiento): la matriz ocupa el cuadrado de GRID_PX
    de lado; las grandes usan casillas enteras y quedan centradas en él."""
    cell = GRID_PX // size
    return cell, (GRID_PX - cell * size) // 2


def grid_origin(size):
    _, offset = grid_geometry(size)
    return MARGIN + offset, MARGIN + offset


@lru_cache(maxsize=len(GRID_SIZES))
def _grid_lines(size):
    """En 8x8, todas las líneas. En las grandes, solo el borde."""
    cell, _ = grid_geometry(size)
    px = cell * size
    layer = pygame.Surface((px + 1, px + 1), pygame.SRCALPHA)
    every = 1 if size == GRID_SIZE else size
    for i in range(0, size + 1, every):
        p = i * cell
        pygame.draw.line(layer, COLOR_GRID, (0, p), (px, p))
        pygame.draw.line(layer, COLOR_GRID, (p, 0), (p, px))
    return layer


@lru_cache(maxsize=256)
def _gap_layer(bits):
    """Hueco más largo de la fila (relleno azul) y el paso del snare (cuadrado).
    Como la fila es un círculo, el hueco puede partirse en los bordes."""
    size = len(bits)
    cell, _ = grid_geometry(size)
    layer = pygame.Surface((cell * size, cell), pygame.SRCALPHA)
    gap_length, gap_start = longest_gap(bits)
    if gap_length in (0, size):
        return layer
    big = size == GRID_SIZE
    for i in range(gap_length):
        col = (gap_start + i) % size
        rect = (col * cell + 2, 2, cell - 3, cell - 3) if big else (col * cell, 0, cell, cell)
        pygame.draw.rect(layer, COLOR_GAP + (GAP_FILL_ALPHA,), rect)
    center = snare_step(bits) - 1
    inset = GAP_CENTER_INSET if big else 0
    pygame.draw.rect(layer, COLOR_GAP + (255,), (center * cell + inset, inset, cell - 2 * inset, cell - 2 * inset))
    return layer


@lru_cache(maxsize=GRID_SIZE * GRID_SIZE)
def _scan_layer(row, col, size):
    """La casilla (row, col) y sus 8 vecinas, enmarcadas. Con WRAP el cuadrado
    se parte en los bordes y sigue del otro lado, igual que las vecinas."""
    cell, _ = grid_geometry(size)

    def norm(r, c):
        return (r % size, c % size) if WRAP else (r, c)
    box = {norm(row + dr, col + dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1)}
    box = {(r, c) for r, c in box if 0 <= r < size and 0 <= c < size}
    pad = 2      # lugar para el grosor de la línea en los bordes
    layer = pygame.Surface((cell * size + 2 * pad, cell * size + 2 * pad), pygame.SRCALPHA)
    line, width = COLOR_SCAN + (SCAN_LINE_ALPHA,), (3 if size == GRID_SIZE else 1)
    for r, c in box:
        x, y = pad + c * cell, pad + r * cell
        pygame.draw.rect(layer, COLOR_SCAN + (SCAN_FILL_ALPHA,), (x, y, cell, cell))
        for (dr, dc), start, end in (((-1, 0), (x, y), (x + cell, y)),
                                     ((1, 0), (x, y + cell), (x + cell, y + cell)),
                                     ((0, -1), (x, y), (x, y + cell)),
                                     ((0, 1), (x + cell, y), (x + cell, y + cell))):
            if norm(r + dr, c + dc) not in box:
                pygame.draw.line(layer, line, start, end, width)
    return layer


@lru_cache(maxsize=4)
def _cells_image(packed, size):
    """Las casillas vivas de una grilla grande como imagen. Con casillas de más
    de 3 píxeles queda una separación de 1 píxel entre ellas."""
    cell, _ = grid_geometry(size)
    cells = np.frombuffer(packed, dtype=np.uint8).reshape(size, size)
    pattern = np.ones((cell, cell), np.uint8)
    if cell > 3:
        pattern[-1, :] = pattern[:, -1] = 0
    alive = np.kron(cells, pattern).T           # surfarray va (x, y)
    rgb = np.zeros(alive.shape + (3,), np.uint8)
    rgb[alive == 1] = COLOR_ALIVE
    return pygame.surfarray.make_surface(rgb)


@lru_cache(maxsize=1)
def _step_marker():
    size = CELL - 2 * STEP_INSET
    marker = pygame.Surface((size, size), pygame.SRCALPHA)
    marker.fill(COLOR_STEP + (STEP_ALPHA,))
    return marker


def draw_grid(screen, cells, row, step, bits, visible):
    """Matriz y recorridos. row/step/bits: lo que está sonando (o None).
    visible: instrumento -> si se muestra su recorrido. En las grillas grandes
    las casillas son de pocos píxeles: el paso se marca entero y además con
    una rayita arriba y abajo de la matriz."""
    size = len(cells)
    cell, _ = grid_geometry(size)
    x0, y0 = grid_origin(size)
    px = cell * size
    small = size != GRID_SIZE
    if small:       # miles de casillas: una sola imagen, rehecha solo cuando cambia la matriz
        screen.blit(_cells_image(cells.astype(np.uint8).tobytes(), size), (x0, y0))
    else:
        for r, c in zip(*cells.nonzero()):
            pygame.draw.rect(screen, COLOR_ALIVE, (x0 + c * cell + 4, y0 + r * cell + 4, cell - 7, cell - 7))
    screen.blit(_grid_lines(size), (x0, y0))
    if row is None:
        return
    if bits is not None and visible["Snare"]:
        screen.blit(_gap_layer(tuple(int(b) for b in bits)), (x0, y0 + row * cell))
    if step is not None:
        if visible["Hihat"]:
            screen.blit(_scan_layer(row, step - 1, size), (x0 - 2, y0 - 2))
        if visible["Kick"]:
            sx = x0 + (step - 1) * cell
            if small:
                pygame.draw.rect(screen, COLOR_STEP, (sx, y0 + row * cell, cell, cell))
                pygame.draw.rect(screen, COLOR_STEP, (sx, y0 - 10, cell, 6))
                pygame.draw.rect(screen, COLOR_STEP, (sx, y0 + px + 5, cell, 6))
            else:
                screen.blit(_step_marker(), (sx + STEP_INSET, y0 + row * cell + STEP_INSET))
    if visible["Kick"]:
        if small:
            pygame.draw.rect(screen, COLOR_READ, (x0 - 2, y0 + row * cell - 2, px + 5, cell + 5), 2)
        else:
            pygame.draw.rect(screen, COLOR_READ, (x0 - 1, y0 + row * cell - 1, px + 3, cell + 3), 3)


def step_block(step, size):
    """El bloque de 8 pasos donde está el paso (1..size): (primer paso, último)."""
    first = ((step or 1) - 1) // GRID_SIZE * GRID_SIZE + 1
    return first, min(first + GRID_SIZE - 1, size)


def size_rects(rect):
    """Los segmentos del selector de tamaño (arriba a la derecha del cuadro de lectura)."""
    seg_w, h = 40, 18
    x = rect.right - 10 - seg_w * len(GRID_SIZES)
    return {n: pygame.Rect(x + i * seg_w, rect.y + 6, seg_w, h) for i, n in enumerate(GRID_SIZES)}


def draw_size_selector(screen, rect, font, size):
    segments = size_rects(rect)
    whole = segments[GRID_SIZES[0]].union(segments[GRID_SIZES[-1]])
    label = render(font, "grilla", COLOR_DIM)
    screen.blit(label, (whole.x - label.get_width() - 8, whole.centery - label.get_height() // 2))
    pygame.draw.rect(screen, COLOR_GRID, whole, 1)
    for n, seg in segments.items():
        if n == size:
            pygame.draw.rect(screen, COLOR_GRID, seg)
        text = render(font, str(n), COLOR_BG if n == size else COLOR_GRID)
        screen.blit(text, text.get_rect(center=seg.center))


def draw_reading_box(screen, rect, fonts, row, bits, step, generation, size):
    """El cuadro de abajo de la matriz: fila, generación, el selector de tamaño y
    los bits. En las grillas grandes muestra el bloque de 8 pasos que suena."""
    font_big, font, font_small = fonts
    pygame.draw.rect(screen, COLOR_GRID, rect, 1)
    row_txt = f"fila {row + 1 if row is not None else '-'}/{size}"
    draw_text(screen, f"{row_txt}   gen {generation}", font_small, COLOR_DIM, (rect.x + 12, rect.y + 8))
    draw_size_selector(screen, rect, font_small, size)
    if bits is None:
        draw_text(screen, "- - - - - - - -", font_big, COLOR_DIM, (rect.x + 12, rect.y + 28))
        return
    first, last = step_block(step, size)
    binary = "".join(str(int(b)) for b in bits[first - 1:last])
    draw_text(screen, " ".join(binary), font_big, COLOR_READ, (rect.x + 12, rect.y + 28))
    if size == GRID_SIZE:
        draw_text(screen, f"= {int(binary, 2)}", font, COLOR_TEXT, (rect.right - 90, rect.y + 36))
        return
    draw_text(screen, f"{first}-{last}", font, COLOR_TEXT, (rect.right - 96, rect.y + 30))
    draw_text(screen, f"de {size}", font_small, COLOR_DIM, (rect.right - 96, rect.y + 52))
    if step is not None:        # el paso que suena, subrayado en rojo
        char_w = font_big.size("0 ")[0]
        ux = rect.x + 12 + (step - first) * char_w
        pygame.draw.line(screen, COLOR_STEP, (ux, rect.y + 70), (ux + font_big.size("0")[0], rect.y + 70), 3)


# ---------------------------------------------------------------- costado
def laws_rect(x):
    return pygame.Rect(x, MARGIN, SIDE_W, LAWS_H)


def laws_dropdown_rect(x):
    box = laws_rect(x)
    return pygame.Rect(box.x + 12, box.y + TITLE_H + 10, box.w - 24, 30)


def instrument_rects(x):
    """Cuadros de instrumento, apilados debajo de "Leyes"."""
    rects, y = {}, MARGIN + LAWS_H + 8
    for name in INSTRUMENTS:
        rects[name] = pygame.Rect(x, y, SIDE_W, READING_BOX_H[name])
        y += READING_BOX_H[name] + 8
    return rects


def draw_laws(screen, x, fonts, rule):
    """Cuadro "Leyes": la tabla de la ley elegida debajo del selector."""
    title_font, _, small_font = fonts
    box = laws_rect(x)
    draw_titled_box(screen, box, title_font, "Leyes")
    rows = [("Estado", "Vecinas", "Resultado")] + RULES[rule]["table"]
    table = pygame.Rect(box.x + 12, laws_dropdown_rect(x).bottom + 10, box.w - 24, LAWS_ROW_H * len(rows))
    widths = [max(small_font.size(row[i])[0] for row in rows) + 16 for i in range(2)]
    col_x = [table.x, table.x + widths[0], table.x + widths[0] + widths[1]]
    pygame.draw.rect(screen, COLOR_GRID, table, 1)
    pygame.draw.line(screen, COLOR_GRID, (table.x, table.y + LAWS_ROW_H), (table.right - 1, table.y + LAWS_ROW_H))
    for cx in col_x[1:]:
        pygame.draw.line(screen, COLOR_GRID, (cx, table.y), (cx, table.bottom - 1))
    for r, row in enumerate(rows):
        color = COLOR_DIM if r == 0 else COLOR_TEXT
        cell_rect = pygame.Rect(0, table.y + r * LAWS_ROW_H, 0, LAWS_ROW_H)
        for cx, cell in zip(col_x, row):
            blit_centered_y(screen, render(small_font, cell, color), cx + 8, cell_rect)


def draw_instruments(screen, x, fonts, bits, neighbors, step, hits, enabled):
    """Un cuadro por instrumento con lo que está mirando. Se apaga cuando el
    instrumento no actúa en este paso o cuando está apagado con su interruptor."""
    title_font, line_font = fonts
    reading = bits is not None and step is not None
    alive = reading and bool(bits[step - 1])
    dead = reading and not alive
    state_txt = ("viva" if alive else "muerta") if reading else "-"
    count_txt = int(neighbors[step - 1]) if reading else "-"
    gap_txt = longest_gap(bits)[0] if bits is not None else "-"
    center = snare_step(bits) if bits is not None else 0
    boxes = {
        "Kick": ([f"Estado de casilla: {state_txt}"], alive),
        "Snare": ([f"Hueco más largo: {gap_txt}", f"Paso central: {center or '-'}"], center != 0),
        "Hihat": ([f"Estado de casilla: {state_txt}", f"Cantidad de vecinas vivas: {count_txt}",
                   f"Golpes en el paso: {hits if dead and hits is not None else '-'}"], dead),
    }
    for name, rect in instrument_rects(x).items():
        lines, active = boxes[name]
        color = COLOR_TEXT if active and enabled[name] else COLOR_DIM
        pygame.draw.rect(screen, color, rect, 1)
        draw_text(screen, name, title_font, color, (rect.x + 12, rect.y + 8))
        for i, line in enumerate(lines):
            draw_text(screen, line, line_font, color, (rect.x + 12, rect.y + 36 + i * 24))


def draw_window_box(screen, rect, fonts, title, subtitle=None, levels=None, colors=None):
    """Cuadro del costado que abre una ventana. Con levels dibuja, a la derecha,
    una barrita por canal del mixer."""
    title_font, small_font = fonts
    pygame.draw.rect(screen, COLOR_GRID, rect, 1)
    t = render(title_font, title, COLOR_TEXT)
    blit_centered_y(screen, t, rect.x + 12, rect)
    if subtitle:
        blit_centered_y(screen, render(small_font, subtitle, COLOR_DIM), rect.x + 24 + t.get_width(), rect.move(0, 1))
    draw_open_icon(screen, rect.right - 24, rect.centery)
    if levels:
        h = rect.h - 16
        x0 = rect.right - 50 - 14 * len(levels)
        for i, (name, level) in enumerate(levels.items()):
            bx = x0 + i * 14
            pygame.draw.rect(screen, COLOR_DIM, (bx, rect.y + 8, 6, h), 1)
            lh = int(h * level / 100)
            pygame.draw.rect(screen, colors[name], (bx, rect.y + 8 + h - lh, 6, lh))


def rec_mode_halves(rect):
    """Las dos mitades del selector de grabación: (Mezcla, Pistas)."""
    half = rect.w // 2
    return pygame.Rect(rect.x, rect.y, half, rect.h), pygame.Rect(rect.x + half, rect.y, rect.w - half, rect.h)


def draw_rec_mode(screen, rect, font, multitrack, enabled):
    """Selector Mezcla / Pistas al lado de Grabar. Mientras se graba queda
    apagado (gris): el modo no se cambia en medio de una toma."""
    color = COLOR_GRID if enabled else COLOR_DIM
    pygame.draw.rect(screen, color, rect, 1)
    for chosen, half, label in zip((not multitrack, multitrack), rec_mode_halves(rect), ("Mezcla", "Pistas")):
        if chosen:
            pygame.draw.rect(screen, color, half)
        text = render(font, label, COLOR_BG if chosen else color)
        screen.blit(text, text.get_rect(center=half.center))


def draw_rec_button(screen, rect, font, state, seconds):
    """state: "idle" (círculo rojo y "Grabar"), "recording" (stop y tiempo, en
    rojo) o "saving" (mientras está abierto el diálogo de guardado)."""
    if state == "recording":
        pygame.draw.rect(screen, COLOR_STEP, rect, 2)
        pygame.draw.rect(screen, COLOR_STEP, (rect.x + 14, rect.centery - 6, 12, 12))
        label, color = f"{seconds // 60:02d}:{seconds % 60:02d}", COLOR_TEXT
        if (pygame.time.get_ticks() // 500) % 2 == 0:          # punto que titila
            pygame.draw.circle(screen, COLOR_STEP, (rect.right - 14, rect.centery), 4)
    elif state == "saving":
        pygame.draw.rect(screen, COLOR_DIM, rect, 1)
        label, color = "Guardando", COLOR_DIM
    else:
        pygame.draw.rect(screen, COLOR_GRID, rect, 1)
        pygame.draw.circle(screen, COLOR_STEP, (rect.x + 20, rect.centery), 7)
        label, color = "Grabar", COLOR_TEXT
    blit_centered_y(screen, render(font, label, color), rect.x + 36, rect)


def draw_background(screen):
    screen.fill(COLOR_BG)
