// Ventana "Acerca de": el mismo contenido y los mismos dibujos que
// sampler_automata/acerca.py. En los párrafos, **texto** va en negrita y *texto* en cursiva.
const Acerca = (() => {
  const C = {
    bg: "#000", grid: "#fff", text: "#fff", dim: "rgb(130,130,130)", read: "rgb(255,170,0)",
    scan: [150, 255, 170], step: "rgb(255,60,60)", gap: [60, 150, 255],
  };
  const INSTRUMENT_NAMES = { Bombo: "rgb(255,60,60)", Redoblante: "rgb(60,150,255)", Hihat: "rgb(150,255,170)" };
  const MONO = '"Courier New", Courier, monospace';

  const ABOUT = [
    ["h1", "Sampler Autómata"],
    ["lead", "Una caja de ritmos que no se programa paso a paso: se siembra."],

    ["h2", "Algoritmos"],
    ["p", "Los **algoritmos** son conjuntos ordenados de pasos que permiten resolver un problema, realizar un " +
          "cálculo o cumplir una tarea específica. Toman datos de entrada, les aplican una secuencia lógica de " +
          "operaciones y producen un resultado."],
    ["flow", ["Entrada", "Operación", "Salida"]],

    ["h2", "Autómatas celulares"],
    ["p", "Un **autómata celular** es una estructura computacional que suma el concepto de *espacio* a los " +
          "algoritmos. Es una matriz de celdas en la que cada una puede estar en uno de dos estados (viva o " +
          "muerta, blanco o negro, 1 o 0) y se comunica solamente con sus vecinas, es decir, con las celdas que " +
          "la rodean, incluidas las diagonales."],
    ["fig", "vecinas", "Cada celda tiene ocho vecinas."],
    ["p", "Un pequeño conjunto de reglas determina el estado siguiente de cada celda a partir de su propio estado " +
          "y del de sus vecinas. Ese conjunto se llama **regla de transición**. Aplicada a la vez a todas las " +
          "celdas, convierte una configuración de la matriz en la siguiente. Cada una de estas configuraciones " +
          "se conoce como **generación**."],
    ["p", "En Sampler Autómata, la grilla está conectada por los bordes: la columna derecha toca a la izquierda " +
          "y la fila de arriba a la de abajo, como si se enrollara en una dona (un toroide). Así, todas las " +
          "casillas tienen exactamente ocho vecinas, incluso las de los bordes."],
    ["fig", "toroide", "La casilla del borde izquierdo tiene vecinas en la columna de la derecha: la grilla de " +
                       "8x8 enrollada une derecha con izquierda y arriba con abajo."],

    ["h2", "El Juego de la Vida"],
    ["p", "La cantidad de reglas posibles es enorme: con dos estados y ocho vecinas existen 2^512 reglas " +
          "distintas, un número de más de 150 cifras. La más conocida es la que el matemático John Conway ideó " +
          "en 1970 para su \"juego de cero jugadorxs\", el autómata celular *Game of Life* (Juego de la Vida). " +
          "Se escribe **B3/S23** (B de *birth*, nacimiento, y S de *survival*, supervivencia) y funciona así:"],
    ["table", ["Estado actual", "Vecinas vivas", "Generación siguiente"],
     [["Muerta", "exactamente 3", "Nace (reproducción)"],
      ["Viva", "2 o 3", "Sobrevive"],
      ["Viva", "0 o 1", "Muere (aislamiento)"],
      ["Viva", "4 o más", "Muere (sobrepoblación)"],
      ["Muerta", "otro número", "Sigue muerta"]], null],
    ["p", "Su evolución queda determinada por el estado inicial, sin necesidad de ninguna intervención " +
          "adicional. Es interesante observar cómo pueden surgir patrones complejos a partir de reglas muy " +
          "sencillas: figuras que se quedan quietas, otras que oscilan y otras que se desplazan por la grilla, " +
          "sin que nadie las haya diseñado."],

    ["h2", "Sembrar un ritmo"],
    ["p", "En **Sampler Autómata** se presenta una matriz de 8x8. Se elige una regla y una disposición inicial " +
          "de casillas vivas y muertas, y así podemos decir que **sembramos un ritmo**. Los estados de las " +
          "casillas también pueden alterarse en tiempo real, mientras suena. La grilla también puede agrandarse " +
          "a 64x64: cada fila pasa a ser un compás de 64 pasos, y el ritmo cambia mucho más despacio."],
    ["p", "El corazón de este instrumento es su **forma de lectura**. Tres instrumentos (bombo, redoblante y " +
          "hihat, aunque pueden ser otros) leen cada generación fila por fila, de arriba hacia abajo y de " +
          "izquierda a derecha. Cada casilla es un paso de un secuenciador y cada fila es un compás de ocho " +
          "pasos. Cada instrumento interpreta los bits de una manera particular:"],
    ["table", ["Instrumento", "Cómo lee la fila"],
     [["Bombo", "Suena en cada paso cuya casilla está viva."],
      ["Redoblante", "Suena una sola vez por fila, en el medio del espacio vacío más largo (el grupo más largo " +
                     "de casillas muertas seguidas). La fila se lee como un círculo: el último paso toca al " +
                     "primero. Por eso nunca coincide con el bombo."],
      ["Hihat", "En cada casilla muerta, suena tantas veces como vecinas vivas tenga (hasta 4), con los golpes " +
                "repartidos dentro del paso. Sobre una casilla viva no suena."]], null],
    ["fig", "fila", "Ejemplo: la fila 1 1 0 0 0 0 1 1. Bombo en los pasos 1, 2, 7 y 8; redoblante en el paso 4, " +
                    "el medio del hueco que va del 3 al 6; hihat en los pasos 3 a 6, tantas veces como vecinas " +
                    "vivas tenga cada casilla."],
    ["p", "Cuando terminan de sonar las ocho filas, el autómata calcula la generación siguiente y el ritmo " +
          "cambia solo."],

    ["h2", "Los samples"],
    ["p", "Los samples de los instrumentos están en las carpetas *samples/kick*, *samples/snare* y *samples/hihat*, y se pueden sumar otros desde el selector de cada instrumento (**+ Cargar sample...**). Funcionan mejor así:"],
    ["table", ["Qué", "Cómo"],
     [["Formato", ".wav, de 8, 16, 24 o 32 bits, o float. Cualquier frecuencia de muestreo: se convierte sola."],
      ["Canales", "Mono o estéreo. De un estéreo se usa solo el canal izquierdo."],
      ["Duración", "Cortos. Cada golpe corta al anterior del mismo instrumento, así que lo que dure más que un paso no se escucha entero: a 120 BPM un paso dura medio segundo, y el hihat puede dar hasta cuatro golpes en ese medio segundo."],
      ["Comienzo", "Sin silencio al principio: el golpe tiene que empezar en la primera muestra para caer a tiempo."],
      ["Volumen", "No se normalizan. Conviene que estén parejos entre sí y sin saturar; después se ajustan con los faders del Mixer."]], null],
    ["p", "La **voz** es otra cosa: un .wav largo, de cualquier duración, que se repite en bucle. Conviene que sea algo reconocible (una voz hablada, un canto, una canción), porque los saltos del hihat caen en lugares al azar de todo el archivo y el stutter repite pedacitos. También se usa solo el canal izquierdo."],

    ["h2", "Las otras leyes"],
    ["p", "En este programa se puede elegir entre **cuatro reglas de transición**. La de Conway es la que se " +
          "aplica por defecto. Las otras tres funcionan así:"],
    ["table", ["Supervivencia (B36/S23)", "Vecinas vivas", "Resultado"],
     [["Muerta", "3 o 6", "Nace"], ["Viva", "2 o 3", "Sobrevive"], ["Viva", "otro número", "Muere"]],
     "Como la de Conway, pero una casilla muerta también nace con seis vecinas. Se reproduce un poco más y " +
     "tarda más en apagarse."],
    ["table", ["Epidemia (B2/S)", "Vecinas vivas", "Resultado"],
     [["Muerta", "exactamente 2", "Nace"], ["Viva", "cualquier número", "Muere"]],
     "Ninguna casilla sobrevive: cada célula vive una sola generación. Da ritmos escasos que cambian por " +
     "completo en cada generación."],
    ["table", ["Día y noche (B3678/S34678)", "Vecinas vivas", "Resultado"],
     [["Muerta", "3, 6, 7 u 8", "Nace"], ["Viva", "3, 4, 6, 7 u 8", "Sobrevive"],
      ["Viva", "0, 1, 2 o 5", "Muere"]],
     "Las zonas vivas se comportan igual que las muertas. Forma manchas grandes que crecen, se encogen y duran " +
     "mucho: bloques de golpes seguidos y silencios largos."],

    ["h2", "Sobre el proyecto"],
    ["p", "Este proyecto comenzó como trabajo final para la materia **Laboratorio de Creación Algorítmica** de la " +
          "Licenciatura en Artes Electrónicas (UNTREF), a cargo de **Damián Anache** y **Ezequiel Abregú**. " +
          "Ellos me introdujeron al concepto de autómata celular y a profundizar el algoritmo como medio " +
          "creativo. Durante la cursada también nos facilitaron patches de Pure Data y programas en Python; uno " +
          "de ellos fue la base del primer autómata sobre el que se construyó este instrumento."],
    ["p", "Usar Python y Pure Data responde a la naturaleza de código abierto con la que empecé el trabajo. Este " +
          "es un instrumento abierto: mi intención es presentar una versión descargable que funcione por sí sola " +
          "(*stand alone*), y también un repositorio en GitHub con los patches y el código, para quien quiera " +
          "adaptarlo a sus preferencias o ampliar sus posibilidades. En un futuro me gustaría hacer una versión " +
          "*plug-in* que se pueda integrar a distintos DAW."],
  ];

  // ---- texto: **negrita** y *cursiva* ----
  const esc = s => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");
  const inline = s => esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/\*(.+?)\*/g, "<i>$1</i>");

  // ---- dibujos (las mismas medidas que en acerca.py) ----
  const rgba = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${a / 255})`;
  const font = (size, bold) => `${bold ? "bold " : ""}${size}px ${MONO}`;

  function canvasFor(width, height) {
    const cv = document.createElement("canvas"), dpr = window.devicePixelRatio || 1;
    cv.width = width * dpr; cv.height = height * dpr;
    cv.style.width = width + "px"; cv.style.height = height + "px";
    const g = cv.getContext("2d"); g.scale(dpr, dpr);
    g.textBaseline = "top";
    return [cv, g];
  }
  const rect1 = (g, x, y, w, h, color, lw = 1) => { g.strokeStyle = color; g.lineWidth = lw; g.strokeRect(x + lw / 2, y + lw / 2, w - lw, h - lw); };

  function drawFlow(width, items) {
    const boxW = 170, boxH = 44, gap = 60, [cv, g] = canvasFor(width, boxH);
    const x0 = (width - items.length * boxW - (items.length - 1) * gap) / 2;
    items.forEach((item, i) => {
      const x = x0 + i * (boxW + gap), middle = i === Math.floor(items.length / 2);
      if (middle) { g.fillStyle = C.grid; g.fillRect(x, 0, boxW, boxH); } else rect1(g, x, 0, boxW, boxH, C.grid);
      g.font = font(15, true); g.fillStyle = middle ? C.bg : C.text; g.textAlign = "center"; g.textBaseline = "middle";
      g.fillText(item, x + boxW / 2, boxH / 2 + 1);
      if (i) {
        const tip = x - 4, cy = boxH / 2;
        g.strokeStyle = C.grid; g.lineWidth = 2; g.beginPath(); g.moveTo(x - gap + 8, cy); g.lineTo(tip - 6, cy); g.stroke();
        g.fillStyle = C.grid; g.beginPath(); g.moveTo(tip - 8, cy - 6); g.lineTo(tip, cy); g.lineTo(tip - 8, cy + 6); g.fill();
      }
    });
    return cv;
  }

  function drawNeighbours(width) {
    const c = 40, [cv, g] = canvasFor(width, 3 * c), x0 = Math.floor(width / 2 - c * 3 / 2);
    for (let r = 0; r < 3; r++) for (let k = 0; k < 3; k++) {
      const x = x0 + k * c, y = r * c;
      if (r === 1 && k === 1) { g.fillStyle = C.grid; g.fillRect(x + 4, y + 4, c - 8, c - 8); }
      else { g.fillStyle = rgba(C.scan, 60); g.fillRect(x, y, c, c); }
      rect1(g, x, y, c, c, C.grid);
    }
    rect1(g, x0, 0, 3 * c, 3 * c, `rgb(${C.scan})`, 3);
    return cv;
  }

  const CENTER_CELL = [2, 0];
  function neighbourhood(n = 8) {
    const [r, k] = CENTER_CELL, set = new Set();
    for (const dr of [-1, 0, 1]) for (const dk of [-1, 0, 1])
      if (dr || dk) set.add(((r + dr + n) % n) * n + (k + dk + n) % n);
    return set;
  }

  function drawFlatGrid(g, x, y, c = 22) {
    const near = neighbourhood();
    for (let r = 0; r < 8; r++) for (let k = 0; k < 8; k++) {
      const rx = x + k * c, ry = y + r * c;
      if (near.has(r * 8 + k)) { g.fillStyle = rgba(C.scan, 80); g.fillRect(rx, ry, c, c); }
      if (r === CENTER_CELL[0] && k === CENTER_CELL[1]) { g.fillStyle = C.grid; g.fillRect(rx + 3, ry + 3, c - 6, c - 6); }
      rect1(g, rx, ry, c, c, C.grid);
    }
    g.strokeStyle = C.read; g.lineWidth = 3;
    [x, x + 8 * c].forEach(lx => { g.beginPath(); g.moveTo(lx, y - 4); g.lineTo(lx, y + 8 * c + 4); g.stroke(); });
  }

  // Toroide en alambre con la grilla de 8x8 enrollada; las caras de atrás no se dibujan.
  function drawTorus(g, cx, cy, big = 112, small = 44, tilt = 1.0) {
    const cosT = Math.cos(tilt), sinT = Math.sin(tilt), turn = -Math.PI / 2 - Math.PI / 8;
    const point = (col, row) => {
      const u = turn + col * 2 * Math.PI / 8, v = (row - CENTER_CELL[0] - 0.5) * 2 * Math.PI / 8 + Math.PI / 3;
      const ring = big + small * Math.cos(v);
      const x = ring * Math.cos(u), y = ring * Math.sin(u), z = small * Math.sin(v);
      const ny = Math.cos(v) * Math.sin(u), nz = Math.sin(v);
      return [[cx + x, cy - (y * cosT + z * sinT)], -ny * sinT + nz * cosT];
    };
    const steps = 6, near = neighbourhood();
    for (let r = 0; r < 8; r++) for (let k = 0; k < 8; k++) {
      const corners = [];
      for (let a = 0; a <= steps; a++) corners.push(point(k + a / steps, r));
      for (let a = 0; a <= steps; a++) corners.push(point(k + 1, r + a / steps));
      for (let a = 0; a <= steps; a++) corners.push(point(k + 1 - a / steps, r + 1));
      for (let a = 0; a <= steps; a++) corners.push(point(k, r + 1 - a / steps));
      if (corners.reduce((s, c) => s + c[1], 0) / corners.length < 0.05) continue;
      const fill = near.has(r * 8 + k) ? "rgb(30,70,42)" : (r === CENTER_CELL[0] && k === CENTER_CELL[1] ? C.grid : null);
      if (!fill) continue;
      g.fillStyle = fill; g.beginPath(); corners.forEach(([p], i) => i ? g.lineTo(...p) : g.moveTo(...p)); g.closePath(); g.fill();
    }
    const strokeLine = (pts, color, lw) => {
      g.strokeStyle = color; g.lineWidth = lw;
      for (let i = 1; i < pts.length; i++) {
        const [p, f] = pts[i - 1], [q, h] = pts[i];
        if (f > 0 && h > 0) { g.beginPath(); g.moveTo(...p); g.lineTo(...q); g.stroke(); }
      }
    };
    for (let r = 0; r < 8; r++) strokeLine(Array.from({ length: 97 }, (_, a) => point(a / 12, r)), C.grid, 1);
    for (let k = 0; k < 8; k++) strokeLine(Array.from({ length: 97 }, (_, a) => point(k, a / 12)), k ? C.grid : C.read, k ? 1 : 3);
  }

  function drawTorusFigure(width) {
    const h = 230, [cv, g] = canvasFor(width, h), gridX = Math.floor(width / 2 - 330);
    drawFlatGrid(g, gridX, (h - 8 * 22) / 2);
    const ax = gridX + 8 * 22 + 30;
    g.font = font(13); g.fillStyle = C.dim; g.fillText("se enrolla", ax + 4, h / 2 - 26);
    g.strokeStyle = C.dim; g.lineWidth = 2; g.beginPath(); g.moveTo(ax, h / 2); g.lineTo(ax + 80, h / 2); g.stroke();
    g.fillStyle = C.dim; g.beginPath(); g.moveTo(ax + 80, h / 2 - 6); g.lineTo(ax + 90, h / 2); g.lineTo(ax + 80, h / 2 + 6); g.fill();
    drawTorus(g, width / 2 + 170, h / 2);
    return cv;
  }

  function drawRowExample(width) {
    const bits = [1, 1, 0, 0, 0, 0, 1, 1], neighbours = [5, 4, 4, 3, 4, 5, 5, 5], c = 46, gap = 8;
    const [cv, g] = canvasFor(width, 18 + 4 * (c + gap)), x0 = Math.floor((width - 8 * c) / 2) + 40, y = 18;
    g.font = font(13); g.fillStyle = C.dim; g.textAlign = "center";
    for (let i = 0; i < 8; i++) g.fillText(String(i + 1), x0 + i * c + c / 2, y - 18);
    const rows = [["fila", C.text], ["Bombo", C.step], ["Redoblante", `rgb(${C.gap})`], ["Hihat", `rgb(${C.scan})`]];
    rows.forEach(([name, color], j) => {
      const ry = y + j * (c + gap);
      g.font = font(13, true); g.fillStyle = color; g.textAlign = "right"; g.textBaseline = "middle";
      g.fillText(name, x0 - 14, ry + c / 2); g.textBaseline = "top";
      for (let i = 0; i < 8; i++) {
        const rx = x0 + i * c;
        if (name === "fila" && bits[i]) { g.fillStyle = C.grid; g.fillRect(rx + 3, ry + 3, c - 6, c - 6); }
        else if (name === "Bombo" && bits[i]) { g.fillStyle = color; g.beginPath(); g.arc(rx + c / 2, ry + c / 2, 9, 0, 7); g.fill(); }
        else if (name === "Redoblante") {
          if (i >= 2 && i <= 5) { g.fillStyle = rgba(C.gap, 90); g.fillRect(rx, ry, c, c); }
          if (i === 3) { g.fillStyle = color; g.fillRect(rx + 12, ry + 12, c - 24, c - 24); }
        } else if (name === "Hihat" && !bits[i]) {
          const hits = Math.min(neighbours[i], 4);
          g.fillStyle = color;
          for (let k = 0; k < hits; k++) g.fillRect(rx + 5 + k * (c - 10) / hits, ry + c - 14, (c - 10) / hits - 3, 8);
          g.font = font(13); g.fillStyle = C.text; g.textAlign = "center"; g.fillText(String(hits), rx + c / 2, ry + 8);
        }
        rect1(g, rx, ry, c, c, C.grid);
      }
    });
    rect1(g, x0 - 3, y - 3, 8 * c + 6, c + 6, C.read, 3);
    return cv;
  }

  const FIGURES = { vecinas: drawNeighbours, toroide: drawTorusFigure, fila: drawRowExample };

  function table(head, rows, note) {
    const shares = head.length === 2 ? [24, 76] : [36, 26, 38];
    let html = `<table class="ab-table"><colgroup>${shares.map(s => `<col style="width:${s}%">`).join("")}</colgroup>`;
    html += `<tr>${head.map(h => `<th>${esc(h)}</th>`).join("")}</tr>`;
    rows.forEach(row => {
      const color = INSTRUMENT_NAMES[row[0]];
      html += "<tr>" + row.map((t, k) => k === 0 && color ? `<td style="color:${color};font-weight:bold">${esc(t)}</td>` : `<td>${esc(t)}</td>`).join("") + "</tr>";
    });
    html += "</table>";
    if (note) html += `<p class="ab-note">${inline(note)}</p>`;
    return html;
  }

  // Arma el contenido dentro de `el` (el ancho de los dibujos es el de `el`).
  function build(el) {
    const width = Math.max(el.clientWidth, 760);   // en pantallas angostas, los dibujos se desplazan de costado
    el.innerHTML = "";
    ABOUT.forEach(([kind, ...rest]) => {
      if (kind === "h1") el.insertAdjacentHTML("beforeend", `<h1 class="ab-h1">${esc(rest[0])}</h1>`);
      else if (kind === "lead") el.insertAdjacentHTML("beforeend", `<p class="ab-lead">${esc(rest[0])}</p>`);
      else if (kind === "h2") el.insertAdjacentHTML("beforeend", `<h2 class="ab-h2">${esc(rest[0])}</h2>`);
      else if (kind === "p") el.insertAdjacentHTML("beforeend", `<p class="ab-p">${inline(rest[0])}</p>`);
      else if (kind === "table") el.insertAdjacentHTML("beforeend", table(...rest));
      else if (kind === "flow" || kind === "fig") {
        const fig = document.createElement("figure"); fig.className = "ab-fig";
        fig.appendChild(kind === "flow" ? drawFlow(width, rest[0]) : FIGURES[rest[0]](width));
        if (kind === "fig") fig.insertAdjacentHTML("beforeend", `<figcaption>${inline(rest[1])}</figcaption>`);
        el.appendChild(fig);
      }
    });
  }

  return { ABOUT, build };
})();
