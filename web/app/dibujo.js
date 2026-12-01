// La matriz, como la dibuja sampler_automata/dibujo.py: casillas blancas, el hueco
// en azul, las nueve casillas que mira el hihat en verde, el paso en rojo y la fila en naranja.
const Dibujo = (() => {
  const COLOR = { bg: "#000", grid: "#fff", alive: "#fff", read: "rgb(255,170,0)", step: "rgb(255,60,60)" };
  const GAP = "60,150,255", SCAN = "150,255,170";
  const GAP_ALPHA = 110 / 255, SCAN_FILL = 45 / 255, SCAN_LINE = 190 / 255, STEP_ALPHA = 130 / 255;
  const MARGIN = 12;              // lugar alrededor, para las marcas rojas de la grilla grande

  // Medidas de la grilla dentro del canvas (sirven también para saber qué casilla se tocó).
  function layout(canvas, n) {
    const box = canvas.getBoundingClientRect();
    const size = Math.floor(Math.min(box.width, box.height) - 2 * MARGIN);
    const cell = size / n;
    return { box, size, cell, ox: (box.width - size) / 2, oy: (box.height - size) / 2 };
  }

  function cellAt(canvas, n, x, y) {
    const { box, cell, ox, oy } = layout(canvas, n);
    const c = Math.floor((x - box.left - ox) / cell), r = Math.floor((y - box.top - oy) / cell);
    return r >= 0 && r < n && c >= 0 && c < n ? [r, c] : null;
  }

  // state: { board, n, row, step, reading } (row null: sin lectura, como después de ENTER).
  // visible: qué instrumentos están prendidos (un instrumento apagado no se marca).
  function grid(canvas, state, visible) {
    const { board, n, row, step, reading } = state;
    const { box, size, cell, ox, oy } = layout(canvas, n), dpr = window.devicePixelRatio || 1;
    if (!box.width) return;
    canvas.width = Math.round(box.width * dpr); canvas.height = Math.round(box.height * dpr);
    const g = canvas.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = COLOR.bg; g.fillRect(0, 0, box.width, box.height);
    const big = n > 8;
    const at = (r, c) => [ox + c * cell, oy + r * cell];

    // casillas vivas (en 8x8, con un margen como en el programa)
    const inset = big ? 0 : Math.max(1, cell * 4 / 52);
    g.fillStyle = COLOR.alive;
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) if (board[r * n + c]) {
      const [x, y] = at(r, c);
      big ? g.fillRect(x, y, cell, cell) : g.fillRect(x + inset, y + inset, cell - 2 * inset + 1, cell - 2 * inset + 1);
    }

    if (row != null && reading) {
      // snare: el hueco más largo y, en su medio, el paso del snare
      if (visible.snare && reading.gap > 0 && reading.gap < n) {
        g.fillStyle = `rgba(${GAP},${GAP_ALPHA})`;
        for (let i = 0; i < reading.gap; i++) {
          const [x, y] = at(row, (reading.gapStart + i) % n); g.fillRect(x, y, cell, cell);
        }
        const [x, y] = at(row, reading.snare - 1), k = big ? 0 : cell * 15 / 52;
        g.fillStyle = `rgb(${GAP})`; g.fillRect(x + k, y + k, cell - 2 * k, cell - 2 * k);
      }
      // hihat: las nueve casillas que mira (con los bordes conectados)
      if (visible.hihat && step >= 0) {
        const set = new Set();
        for (let dr = -1; dr <= 1; dr++) for (let dc = -1; dc <= 1; dc++)
          set.add(((row + dr + n) % n) * n + (step + dc + n) % n);
        g.lineWidth = big ? 1.5 : 2;
        set.forEach(key => {
          const r = Math.floor(key / n), c = key % n, [x, y] = at(r, c);
          g.fillStyle = `rgba(${SCAN},${SCAN_FILL})`; g.fillRect(x, y, cell, cell);
          g.strokeStyle = `rgba(${SCAN},${SCAN_LINE})`;
          [[-1, 0, x, y, x + cell, y], [1, 0, x, y + cell, x + cell, y + cell],
           [0, -1, x, y, x, y + cell], [0, 1, x + cell, y, x + cell, y + cell]].forEach(([dr, dc, x1, y1, x2, y2]) => {
            if (set.has(((r + dr + n) % n) * n + (c + dc + n) % n)) return;
            g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke();
          });
        });
      }
    }

    // líneas: en 8x8 la grilla entera; en las grandes, solo el borde
    g.strokeStyle = COLOR.grid; g.lineWidth = 1;
    if (!big) for (let i = 0; i <= n; i++) {
      const p = Math.round(i * cell) + 0.5;
      g.beginPath(); g.moveTo(ox + p, oy); g.lineTo(ox + p, oy + size); g.stroke();
      g.beginPath(); g.moveTo(ox, oy + p); g.lineTo(ox + size, oy + p); g.stroke();
    } else g.strokeRect(ox - 0.5, oy - 0.5, size + 1, size + 1);

    if (row != null && visible.kick) {
      if (step >= 0) {
        const [x, y] = at(row, step);
        if (big) {               // casilla roja y marcas arriba y abajo, para encontrarla
          g.fillStyle = COLOR.step;
          g.fillRect(x, y, cell, cell); g.fillRect(x, oy - 10, cell, 6); g.fillRect(x, oy + size + 4, cell, 6);
        } else {
          const k = cell * 6 / 52;
          g.fillStyle = `rgba(255,60,60,${STEP_ALPHA})`; g.fillRect(x + k, y + k, cell - 2 * k, cell - 2 * k);
        }
      }
      g.strokeStyle = COLOR.read; g.lineWidth = big ? 2 : 3;
      g.strokeRect(ox - 1, oy + row * cell - 1, size + 2, cell + 2);
    }
  }

  return { grid, cellAt };
})();
