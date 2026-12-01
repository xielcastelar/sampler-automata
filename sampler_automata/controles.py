"""Controles y texto: slider, interruptor, selector desplegable y botones.

Optimización: render() guarda los textos ya dibujados (la mayoría se repiten
cuadro a cuadro), así pygame no rasteriza la misma frase 60 veces por segundo.
"""
import sys

import pygame

from .constantes import COLOR_BG, COLOR_DIM, COLOR_GRID, COLOR_TEXT, MARGIN, TITLE_H

_text_cache = {}


# ---- Ventanas: el logo de la web y la barra de título negra con letras blancas ----
def logo(size=32):
    """El logo: un cuadro con borde blanco y una grilla de 3x3 con las esquinas y el centro vivos."""
    surface = pygame.Surface((size, size))
    surface.fill(COLOR_BG)
    border = max(1, size // 16)
    pygame.draw.rect(surface, COLOR_GRID, surface.get_rect(), border)
    cell = (size - 2 * border) / 3
    gap = max(1, round(cell * 0.2))
    for r in range(3):
        for c in range(3):
            if (r + c) % 2 == 0:
                x, y = border + c * cell, border + r * cell
                pygame.draw.rect(surface, COLOR_GRID, (round(x + gap), round(y + gap), round(cell - 2 * gap), round(cell - 2 * gap)))
    return surface


def dark_title_bar():
    """Windows: barra de título negra con letras blancas (en Windows 10, al menos en modo oscuro)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        hwnd = pygame.display.get_wm_info()["window"]
        dwm = ctypes.windll.dwmapi
        for attribute, value in ((20, 1),            # DWMWA_USE_IMMERSIVE_DARK_MODE
                                 (35, 0x000000),     # DWMWA_CAPTION_COLOR (Windows 11): negro
                                 (36, 0xFFFFFF)):    # DWMWA_TEXT_COLOR (Windows 11): blanco
            v = ctypes.c_int(value)
            dwm.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(v), ctypes.sizeof(v))
    except (AttributeError, OSError, KeyError):
        pass


def open_window(size, title):
    """Abre (o cambia de tamaño) la ventana con el título, el logo y la barra negra."""
    pygame.display.set_caption(title)
    pygame.display.set_icon(logo())
    screen = pygame.display.set_mode(size)
    dark_title_bar()
    return screen


def render(font, text, color):
    """Superficie del texto, desde la caché si ya se dibujó."""
    key = (id(font), text, color)
    surface = _text_cache.get(key)
    if surface is None:
        if len(_text_cache) > 3000:          # p. ej. el reloj de la grabación: no crece sin fin
            _text_cache.clear()
        surface = _text_cache[key] = font.render(text, True, color)
    return surface


def draw_text(screen, text, font, color, pos):
    screen.blit(render(font, text, color), pos)


def blit_centered_y(screen, surface, x, rect):
    screen.blit(surface, (x, rect.centery - surface.get_height() // 2))


def fit_text(font, text, width):
    """Acorta text con "…" hasta que entre en width píxeles."""
    while font.size(text)[0] > width and len(text) > 1:
        text = text[:-2] + "…"
    return text


def draw_button(screen, rect, font, label, pressed):
    pygame.draw.rect(screen, COLOR_GRID, rect, 0 if pressed else 1)
    text = render(font, label, COLOR_BG if pressed else COLOR_TEXT)
    screen.blit(text, text.get_rect(center=rect.center))


def draw_titled_box(screen, rect, font, title):
    """Cuadro con el título en una franja blanca (como "Leyes")."""
    pygame.draw.rect(screen, COLOR_GRID, rect, 1)
    pygame.draw.rect(screen, COLOR_GRID, (rect.x, rect.y, rect.w, TITLE_H))
    draw_text(screen, title, font, COLOR_BG, (rect.x + 12, rect.y + 5))


def draw_window_frame(screen, title, font):
    """Marco de las ventanas aparte. El cierre lo da la ventana de Windows."""
    box = screen.get_rect().inflate(-2 * MARGIN, -2 * MARGIN)
    draw_titled_box(screen, box, font, title)
    return box


def draw_arrow(screen, cx, cy, up, color=COLOR_TEXT):
    points = [(cx - 5, cy + 3), (cx + 5, cy + 3), (cx, cy - 3)] if up else \
             [(cx - 5, cy - 3), (cx + 5, cy - 3), (cx, cy + 3)]
    pygame.draw.polygon(screen, color, points)


def draw_open_icon(screen, x, y, color=COLOR_TEXT):
    """Ícono "abre una ventana": un cuadradito con una flecha que sale."""
    pygame.draw.rect(screen, color, (x - 6, y - 4, 12, 10), 1)
    pygame.draw.line(screen, color, (x - 1, y + 1), (x + 8, y - 8), 2)
    pygame.draw.line(screen, color, (x + 3, y - 8), (x + 8, y - 8), 2)
    pygame.draw.line(screen, color, (x + 8, y - 8), (x + 8, y - 3), 2)


def clicked(event, rect):
    return event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and rect.collidepoint(event.pos)


class Slider:
    """Slider horizontal de enteros entre vmin y vmax."""

    def __init__(self, x, y, width, vmin, vmax, value):
        self.track = pygame.Rect(x, y, width, 4)
        self.vmin, self.vmax = vmin, vmax
        self.value = max(vmin, min(vmax, value))
        self.dragging = False

    def _handle_x(self):
        return self.track.x + int((self.value - self.vmin) / (self.vmax - self.vmin) * self.track.w)

    def _set_from_x(self, x):
        ratio = min(max((x - self.track.x) / self.track.w, 0.0), 1.0)
        self.value = int(round(self.vmin + ratio * (self.vmax - self.vmin)))

    def handle_event(self, event):
        """Devuelve True si el evento fue suyo."""
        if clicked(event, self.track.inflate(24, 28)):
            self.dragging = True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging:
            self.dragging = False
            return True
        elif not (event.type == pygame.MOUSEMOTION and self.dragging):
            return False
        self._set_from_x(event.pos[0])
        return True

    def draw(self, screen):
        hx = self._handle_x()
        pygame.draw.rect(screen, COLOR_DIM, self.track)
        pygame.draw.rect(screen, COLOR_GRID, (self.track.x, self.track.y, hx - self.track.x, self.track.h))
        pygame.draw.circle(screen, COLOR_GRID, (hx, self.track.centery), 9)


class Switch:
    """Interruptor deslizante."""

    def __init__(self, x, y, color, on=True):
        self.rect = pygame.Rect(x, y, 36, 18)
        self.color = color
        self.on = on

    def handle_event(self, event):
        if clicked(event, self.rect.inflate(10, 10)):
            self.on = not self.on
            return True
        return False

    def draw(self, screen):
        radius = self.rect.h // 2
        if self.on:
            pygame.draw.rect(screen, self.color, self.rect, border_radius=radius)
            knob_x, knob_color = self.rect.right - radius, COLOR_BG
        else:
            pygame.draw.rect(screen, COLOR_DIM, self.rect, 1, border_radius=radius)
            knob_x, knob_color = self.rect.x + radius, COLOR_DIM
        pygame.draw.circle(screen, knob_color, (knob_x, self.rect.centery), radius - 3)


class Dropdown:
    """Selector desplegable.

    options: lista, o función que la devuelve (se relee al abrirse, por ejemplo
    una carpeta). marker: color del punto que marca la opción elegida. action:
    opción extra al final que no se elige sino que pide algo ("+ Cargar
    sample..."); al tocarla, handle_event deja action_chosen en True."""

    def __init__(self, rect, options, value, font, marker=None, action=None):
        self.rect = pygame.Rect(rect)
        self._source = options
        self.action = action
        self.value = value
        self.font = font
        self.marker = marker
        self.open = False
        self.changed = self.action_chosen = False
        self.options = self._read_options()

    def _read_options(self):
        options = list(self._source() if callable(self._source) else self._source)
        return options + ([self.action] if self.action else [])

    def _option_rects(self):
        """Hacia abajo, o hacia arriba si no entra. Más ancha que el selector si
        hace falta para los nombres largos, pero nunca más que la ventana."""
        h, n = self.rect.h, len(self.options)
        surface = pygame.display.get_surface()
        width = max([self.rect.w] + [self.font.size(o)[0] + 40 for o in self.options])
        width = max(self.rect.w, min(width, surface.get_width() - self.rect.x - 8))
        top = self.rect.bottom if self.rect.bottom + h * n <= surface.get_height() else max(0, self.rect.y - h * n)
        return [pygame.Rect(self.rect.x, top + i * h, width, h) for i in range(n)]

    def handle_event(self, event):
        """True si el evento fue suyo. Abierto, se queda con cualquier click:
        elige una opción o se cierra. changed: se eligió una opción distinta."""
        self.changed = self.action_chosen = False
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return False
        if self.open:
            for option, rect in zip(self.options, self._option_rects()):
                if rect.collidepoint(event.pos):
                    if self.action and option == self.action:
                        self.action_chosen = True
                    else:
                        self.changed = option != self.value
                        self.value = option
            self.open = False
            return True
        if self.rect.collidepoint(event.pos):
            self.options = self._read_options()
            self.open = True
            return True
        return False

    def draw(self, screen):
        pygame.draw.rect(screen, COLOR_BG, self.rect)
        pygame.draw.rect(screen, COLOR_GRID, self.rect, 1)
        big = self.rect.h >= 30
        label = render(self.font, fit_text(self.font, self.value, self.rect.w - 40), COLOR_TEXT)
        blit_centered_y(screen, label, self.rect.x + (10 if big else 8), self.rect)
        draw_arrow(screen, self.rect.right - (16 if big else 13), self.rect.centery, self.open)

    def draw_options(self, screen):
        """La lista desplegada. Va al final, por encima de todo."""
        if not self.open:
            return
        mouse = pygame.mouse.get_pos()
        for option, rect in zip(self.options, self._option_rects()):
            lit = rect.collidepoint(mouse)
            is_action = self.action and option == self.action
            pygame.draw.rect(screen, COLOR_GRID if lit else COLOR_BG, rect)
            pygame.draw.rect(screen, COLOR_GRID, rect, 1)
            if is_action and not lit:              # línea gruesa: separa la acción de la lista
                pygame.draw.line(screen, COLOR_GRID, rect.topleft, (rect.right - 1, rect.y), 2)
            color = COLOR_BG if lit else (COLOR_TEXT if option == self.value or is_action else COLOR_DIM)
            blit_centered_y(screen, render(self.font, fit_text(self.font, option, rect.w - 34), color),
                            rect.x + 10, rect)
            if self.marker and option == self.value and not lit:
                pygame.draw.circle(screen, self.marker, (rect.right - 14, rect.centery), 4)
