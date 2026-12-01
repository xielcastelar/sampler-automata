"""El autómata celular y la lectura de una fila."""
import numpy as np

from .constantes import GRID_SIZE

_OFFSETS = [(dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0)]

# Leyes. born: vecinas con las que nace una casilla muerta. survive: vecinas
# con las que sobrevive una viva. table: el cuadro que se muestra en "Leyes".
RULES = {
    "Conway": {                                  # B3/S23
        "born": {3}, "survive": {2, 3},
        "table": [("Muerta", "3", "Nace"),
                  ("Viva", "2 o 3", "Sobrevive"),
                  ("Viva", "0 o 1", "Muere"),
                  ("Viva", "4 o más", "Muere"),
                  ("Muerta", "otro", "Sigue muerta")],
    },
    "Supervivencia": {                           # HighLife B36/S23
        "born": {3, 6}, "survive": {2, 3},
        "table": [("Muerta", "3 o 6", "Nace"),
                  ("Viva", "2 o 3", "Sobrevive"),
                  ("Viva", "otro", "Muere")],
    },
    "Epidemia": {                                # Seeds B2/S
        "born": {2}, "survive": set(),
        # Desde un tablero al 50 % quedan ~4 vivas y el 41 % se vacía antes de
        # la generación 16; al 20 % se vacía solo el 1,7 %.
        "density": 0.2,
        "table": [("Muerta", "2", "Nace"),
                  ("Viva", "cualquiera", "Muere")],
    },
    "Día y noche": {                             # B3678/S34678
        "born": {3, 6, 7, 8}, "survive": {3, 4, 6, 7, 8},
        "table": [("Muerta", "3,6,7,8", "Nace"),
                  ("Viva", "3,4,6,7,8", "Sobrevive"),
                  ("Viva", "0,1,2,5", "Muere")],
    },
}
RULE_DEFAULT = "Conway"

# Tablas de búsqueda (vecinas 0..8 -> nace / sobrevive), así cada generación es
# una sola indexación en vez de comparar contra cada número.
_BORN = {name: np.array([n in law["born"] for n in range(9)]) for name, law in RULES.items()}
_SURVIVE = {name: np.array([n in law["survive"] for n in range(9)]) for name, law in RULES.items()}


def count_neighbors(cells, wrap=True):
    """Cantidad de vecinas vivas de cada casilla."""
    if wrap:
        return sum(np.roll(cells, (dr, dc), axis=(0, 1)) for dr, dc in _OFFSETS)
    h, w = cells.shape
    padded = np.pad(cells, 1)
    return sum(padded[1 + dr:1 + dr + h, 1 + dc:1 + dc + w] for dr, dc in _OFFSETS)


def next_generation(cells, wrap=True, rule=RULE_DEFAULT):
    """Aplica la ley a todas las casillas a la vez."""
    n = count_neighbors(cells, wrap)
    alive = cells == 1
    return np.where(alive, _SURVIVE[rule][n], _BORN[rule][n]).astype(int)


def random_board(rule=None, size=GRID_SIZE):
    """Tablero al azar de size x size con la densidad que le sirve a la ley (50 %
    si no dice otra)."""
    density = RULES.get(rule, {}).get("density", 0.5)
    return (np.random.random((size, size)) < density).astype(int)


def longest_gap(bits):
    """Hueco más largo de casillas muertas, con la fila tratada como un círculo.
    Devuelve (largo, índice de su primera casilla). Si hay empate gana el
    primero desde la izquierda."""
    n = len(bits)
    alive = [i for i, b in enumerate(bits) if b]
    if not alive:
        return n, 0
    gap_length, gap_start = 0, 0
    for here, following in zip(alive, alive[1:] + [alive[0] + n]):
        length = following - here - 1
        if length > gap_length:
            gap_length, gap_start = length, here + 1
    return gap_length, gap_start


def snare_step(bits):
    """Paso del snare (1..largo de la fila): el medio del hueco más largo; 0 si
    la fila está vacía o llena."""
    gap_length, gap_start = longest_gap(bits)
    if gap_length in (0, len(bits)):
        return 0
    return (gap_start + (gap_length - 1) // 2) % len(bits) + 1
