import numpy as np

from .constantes import GRID_SIZE

_OFFSETS = [(dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0)]

RULES = {
    "Conway": {
        "born": {3}, "survive": {2, 3},
        "table": [("Muerta", "3", "Nace"),
                  ("Viva", "2 o 3", "Sobrevive"),
                  ("Viva", "0 o 1", "Muere"),
                  ("Viva", "4 o más", "Muere"),
                  ("Muerta", "otro", "Sigue muerta")],
    },
    "Supervivencia": {
        "born": {3, 6}, "survive": {2, 3},
        "table": [("Muerta", "3 o 6", "Nace"),
                  ("Viva", "2 o 3", "Sobrevive"),
                  ("Viva", "otro", "Muere")],
    },
    "Epidemia": {
        "born": {2}, "survive": set(),
        "density": 0.2,
        "table": [("Muerta", "2", "Nace"),
                  ("Viva", "cualquiera", "Muere")],
    },
    "Día y noche": {
        "born": {3, 6, 7, 8}, "survive": {3, 4, 6, 7, 8},
        "table": [("Muerta", "3,6,7,8", "Nace"),
                  ("Viva", "3,4,6,7,8", "Sobrevive"),
                  ("Viva", "0,1,2,5", "Muere")],
    },
}
RULE_DEFAULT = "Conway"

_BORN = {name: np.array([n in law["born"] for n in range(9)]) for name, law in RULES.items()}
_SURVIVE = {name: np.array([n in law["survive"] for n in range(9)]) for name, law in RULES.items()}


def count_neighbors(cells, wrap=True):
    if wrap:
        return sum(np.roll(cells, (dr, dc), axis=(0, 1)) for dr, dc in _OFFSETS)
    h, w = cells.shape
    padded = np.pad(cells, 1)
    return sum(padded[1 + dr:1 + dr + h, 1 + dc:1 + dc + w] for dr, dc in _OFFSETS)


def next_generation(cells, wrap=True, rule=RULE_DEFAULT):
    n = count_neighbors(cells, wrap)
    alive = cells == 1
    return np.where(alive, _SURVIVE[rule][n], _BORN[rule][n]).astype(int)


def random_board(rule=None, size=GRID_SIZE):
    density = RULES.get(rule, {}).get("density", 0.5)
    return (np.random.random((size, size)) < density).astype(int)


def longest_gap(bits):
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
    gap_length, gap_start = longest_gap(bits)
    if gap_length in (0, len(bits)):
        return 0
    return (gap_start + (gap_length - 1) // 2) % len(bits) + 1
