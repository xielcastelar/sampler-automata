// El autómata celular y la lectura de una fila: lo mismo que sampler_automata/automata.py.
const Automata = (() => {
  // born: vecinas con las que nace una casilla muerta; survive: con las que sobrevive una viva.
  const LAWS = {
    "Conway":        { born: [3], survive: [2, 3], code: "B3/S23",
                       table: [["Muerta", "3", "Nace"], ["Viva", "2 o 3", "Sobrevive"], ["Viva", "0 o 1", "Muere"],
                               ["Viva", "4 o más", "Muere"], ["Muerta", "otro", "Sigue muerta"]] },
    "Supervivencia": { born: [3, 6], survive: [2, 3], code: "B36/S23",
                       table: [["Muerta", "3 o 6", "Nace"], ["Viva", "2 o 3", "Sobrevive"], ["Viva", "otro", "Muere"]] },
    // Desde un tablero al 50 % quedan ~4 vivas y el 41 % se vacía antes de la generación 16;
    // al 20 % se vacía solo el 1,7 %.
    "Epidemia":      { born: [2], survive: [], density: 0.2, code: "B2/S",
                       table: [["Muerta", "2", "Nace"], ["Viva", "cualquiera", "Muere"]] },
    "Día y noche":   { born: [3, 6, 7, 8], survive: [3, 4, 6, 7, 8], code: "B3678/S34678",
                       table: [["Muerta", "3,6,7,8", "Nace"], ["Viva", "3,4,6,7,8", "Sobrevive"], ["Viva", "0,1,2,5", "Muere"]] },
  };
  const LAW_DEFAULT = "Conway";

  // El tablero es un Uint8Array de n*n (fila r, columna c en r*n + c), con los bordes conectados.
  const empty = n => new Uint8Array(n * n);

  function random(n, law) {
    const density = (LAWS[law] || {}).density ?? 0.5, b = empty(n);
    for (let i = 0; i < b.length; i++) b[i] = Math.random() < density ? 1 : 0;
    return b;
  }

  function neighbors(b, n, r, c) {
    let count = 0;
    for (let dr = -1; dr <= 1; dr++) for (let dc = -1; dc <= 1; dc++)
      if (dr || dc) count += b[((r + dr + n) % n) * n + (c + dc + n) % n];
    return count;
  }

  function next(b, n, law) {
    const { born, survive } = LAWS[law], out = empty(n);
    const B = Array.from({ length: 9 }, (_, k) => born.includes(k)), S = Array.from({ length: 9 }, (_, k) => survive.includes(k));
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) {
      const k = neighbors(b, n, r, c);
      out[r * n + c] = (b[r * n + c] ? S[k] : B[k]) ? 1 : 0;
    }
    return out;
  }

  const row = (b, n, r) => Array.from(b.subarray(r * n, r * n + n));
  const rowNeighbors = (b, n, r) => Array.from({ length: n }, (_, c) => neighbors(b, n, r, c));

  // Hueco más largo de casillas muertas, con la fila como un círculo: [largo, primera casilla].
  // Si hay empate gana el primero desde la izquierda.
  function longestGap(bits) {
    const n = bits.length, alive = [];
    bits.forEach((v, i) => { if (v) alive.push(i); });
    if (!alive.length) return [n, 0];
    let length = 0, start = 0;
    alive.forEach((here, k) => {
      const following = k + 1 < alive.length ? alive[k + 1] : alive[0] + n, len = following - here - 1;
      if (len > length) { length = len; start = here + 1; }
    });
    return [length, start];
  }

  // Paso del snare (1..n): el medio del hueco más largo; 0 si la fila está vacía o llena.
  function snareStep(bits) {
    const [length, start] = longestGap(bits), n = bits.length;
    if (length === 0 || length === n) return 0;
    return (start + Math.floor((length - 1) / 2)) % n + 1;
  }

  // Todo lo que dice una fila: los golpes de cada instrumento en cada paso.
  function reading(b, n, r) {
    const bits = row(b, n, r), nb = rowNeighbors(b, n, r), [gap, gapStart] = longestGap(bits);
    return { bits, neighbors: nb, gap, gapStart, snare: snareStep(bits),
             hihat: bits.map((v, i) => v ? 0 : Math.min(nb[i], 4)) };
  }

  return { LAWS, LAW_DEFAULT, empty, random, neighbors, next, row, longestGap, snareStep, reading };
})();
