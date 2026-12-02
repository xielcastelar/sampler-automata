// La página: une la matriz, la partitura, los cajones y el transporte con el motor.
(() => {
  const SAMPLES = "../../samples/";        // carpeta de los .wav (al publicar, se copian junto a la página)
  const DEFAULTS = { kick: "sueños", snare: "vacío", hihat: "medio tiempo" };
  const NAMES = { kick: "Kick", snare: "Snare", hihat: "Hihat", voz: "Voz", master: "Master" };
  const PREFS_KEY = "sampler-automata";

  const $ = id => document.getElementById(id);
  const motor = new Motor.Motor();
  let list = { kick: [], snare: [], hihat: [], voz: [] };   // los .wav de cada carpeta
  const uploaded = { kick: {}, snare: {}, hihat: {} };      // samples cargados desde la compu (solo esta sesión)
  const current = { ...DEFAULTS };
  const boards = {};                                        // la matriz de cada tamaño
  let noticeUntil = 0;                                      // hasta cuándo se ve un aviso arriba

  // ---------------------------------------------------------------- preferencias (en este navegador)
  const prefs = (() => { try { return JSON.parse(localStorage.getItem(PREFS_KEY)) || {}; } catch { return {}; } })();
  let saveTimer = null;
  function save() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      boards[motor.n] = motor.visibleBoard;
      const data = { ley: motor.law, bpm: motor.bpm, grilla: motor.n, samples: current, encendidos: motor.enabled,
                     mixer: motor.levels, voz: motor.voz.conf, multipista: multitrack, partitura: !$("board").classList.contains("no-score"),
                     matrices: Object.fromEntries(Object.entries(boards).map(([n, b]) => [n, Array.from(b).join("")])) };
      try { localStorage.setItem(PREFS_KEY, JSON.stringify(data)); } catch { /* sin almacenamiento: no se recuerda */ }
    }, 1000);
  }
  function restore() {
    if (prefs.ley in Automata.LAWS) motor.law = prefs.ley;
    if (prefs.bpm) motor.setBpm(prefs.bpm);
    Object.entries(prefs.matrices || {}).forEach(([n, s]) => {
      n = +n;
      if ((n === 8 || n === 64) && s.length === n * n) boards[n] = Uint8Array.from(s, ch => ch === "1" ? 1 : 0);
    });
    const n = prefs.grilla === 64 ? 64 : 8;
    motor.n = n; motor.board = boards[n] || Automata.random(n, motor.law); boards[n] = motor.board;
    Object.assign(motor.enabled, prefs.encendidos || {});
    Object.entries(prefs.mixer || {}).forEach(([ch, v]) => { if (ch in motor.levels) motor.levels[ch] = v; });
    Object.entries(prefs.samples || {}).forEach(([inst, name]) => { if (inst in current) current[inst] = name; });
    if (prefs.voz) Object.keys(Voz.DEFAULTS).forEach(k => { if (k in prefs.voz) motor.voz.conf[k] = prefs.voz[k]; });
    if (prefs.partitura === false) { $("board").classList.add("no-score"); $("score-toggle").classList.remove("on"); }
  }

  // ---------------------------------------------------------------- samples
  async function fetchSample(inst, name) {
    if (uploaded[inst][name]) return uploaded[inst][name];
    const res = await fetch(`${SAMPLES}${inst}/${encodeURIComponent(name)}.wav`);
    if (!res.ok) throw new Error(`no se encontró ${inst}/${name}.wav`);
    return res.arrayBuffer();
  }
  async function useSample(inst, name) {
    try {
      await motor.loadSample(inst, await fetchSample(inst, name));
      current[inst] = name; save();
    } catch (e) { console.warn(e); if (name !== DEFAULTS[inst]) useSample(inst, DEFAULTS[inst]); }
    renderCards();
  }
  // "+ Cargar sample...": el archivo se lee en el navegador; no se sube a ningún lado.
  let uploadFor = null;
  $("file").onchange = async () => {
    const file = $("file").files[0], inst = uploadFor;
    $("file").value = "";
    if (!file || !inst) return renderCards();
    const name = file.name.replace(/\.[^.]+$/, "");
    uploaded[inst][name] = await file.arrayBuffer();
    if (!list[inst].includes(name)) list[inst].push(name);
    useSample(inst, name);
  };

  // ---------------------------------------------------------------- cajón Instrumentos
  function renderCards() {
    $("cards").innerHTML = Motor.INSTRUMENTS.map(inst => `
      <div class="card" id="c-${inst}" style="--c: var(--${inst})">
        <span class="nm">${NAMES[inst]}</span>
        <select class="smp" data-inst="${inst}">
          ${list[inst].map(n => `<option ${n === current[inst] ? "selected" : ""}>${n}</option>`).join("")}
          <option value="__cargar">+ Cargar sample...</option>
        </select>
        <span class="tg ${motor.enabled[inst] ? "" : "off"}" data-inst="${inst}"></span>
        <span class="rd" id="rd-${inst}"></span>
      </div>`).join("");
    $("cards").querySelectorAll("select").forEach(s => s.onchange = () => {
      const inst = s.dataset.inst;
      s.blur();
      if (s.value === "__cargar") { uploadFor = inst; s.value = current[inst]; $("file").click(); return; }
      useSample(inst, s.value);
    });
    $("cards").querySelectorAll(".tg").forEach(t => t.onclick = () => {
      motor.audio();
      motor.setEnabled(t.dataset.inst, !motor.enabled[t.dataset.inst]); save(); renderCards();
    });
    renderReadings();
  }
  function renderReadings() {
    const s = motor.shown, r = s && s.reading, i = s ? s.step : -1;
    const alive = r && i >= 0 ? r.bits[i] === 1 : null;
    const state = alive === null ? "-" : alive ? "viva" : "muerta";
    const lines = {
      kick: [`Estado de casilla: ${state}`],
      snare: [`Hueco más largo: ${r ? r.gap : "-"}`, `Paso central: ${r && r.snare ? r.snare : "-"}`],
      hihat: [`Estado de casilla: ${state}`, `Vecinas vivas: ${alive === false ? r.neighbors[i] : "-"}`,
              `Golpes en el paso: ${alive === false ? r.hihat[i] : "-"}`],
    };
    const active = { kick: alive === true, snare: !!(r && r.snare), hihat: alive === false };
    Motor.INSTRUMENTS.forEach(inst => {
      const el = $("rd-" + inst);
      if (!el) return;
      el.innerHTML = lines[inst].join("<br>");
      $("c-" + inst).classList.toggle("off", !(active[inst] && motor.enabled[inst]));
    });
  }

  // ---------------------------------------------------------------- cajón Voz
  const uploadedVoz = {};                                   // voces cargadas desde la compu (solo esta sesión)
  let peaks = null;                                         // la forma de onda, ya reducida a columnas
  async function useVoz(name) {
    try {
      const data = uploadedVoz[name] || await fetch(`${SAMPLES}voz/${encodeURIComponent(name)}.wav`).then(r => {
        if (!r.ok) throw new Error(`no se encontró voz/${name}.wav`);
        return r.arrayBuffer();
      });
      motor.voz.conf.archivo = name; save();
      peaks = null;
      await motor.loadVoz(data);
    } catch (e) { console.warn(e); }
    renderVoz();
  }
  $("vfile").onchange = async () => {
    const file = $("vfile").files[0];
    $("vfile").value = "";
    if (!file) return renderVoz();
    const name = file.name.replace(/\.[^.]+$/, "");
    uploadedVoz[name] = await file.arrayBuffer();
    if (!list.voz.includes(name)) list.voz.push(name);
    useVoz(name);
  };
  function setVoz(conf) { motor.audio(); motor.setVoz(conf); save(); renderVoz(); redraw(); }

  function renderVoz() {
    const c = motor.voz.conf;
    $("vsel").innerHTML = (c.archivo ? "" : '<option value="" selected>sin voz</option>') + list.voz.map(n => `<option ${n === c.archivo ? "selected" : ""}>${n}</option>`).join("") +
      '<option value="__cargar">+ Cargar voz desde tu compu...</option>';
    $("von").classList.toggle("off", !c.on);
    $("voz-ico").classList.toggle("vozon", c.on);
    document.querySelectorAll("[data-fx]").forEach(tg => {
      tg.classList.toggle("off", !c[tg.dataset.fx]);
      tg.closest(".fxc").classList.toggle("off", !c[tg.dataset.fx]);
    });
    $("vst").textContent = (c.semitonos > 0 ? "+" : "") + c.semitonos;
    $("vstslider").style.setProperty("--v", ((c.semitonos + 12) / 24 * 100) + "%");
    document.querySelectorAll("#vmode span").forEach(sp => sp.classList.toggle("on", (sp.dataset.sigue === "1") === c.sigue));
  }
  $("vsel").onchange = () => {
    const v = $("vsel").value;
    $("vsel").blur();
    if (v === "__cargar") { renderVoz(); $("vfile").click(); return; }
    if (v) useVoz(v);
  };
  $("von").onclick = () => setVoz({ on: !motor.voz.conf.on });
  document.querySelectorAll("[data-fx]").forEach(tg => tg.onclick = () => setVoz({ [tg.dataset.fx]: !motor.voz.conf[tg.dataset.fx] }));
  document.querySelectorAll("#vmode span").forEach(sp => sp.onclick = () => setVoz({ sigue: sp.dataset.sigue === "1" }));
  (() => {                                                  // semitonos: arrastrar en horizontal, de -12 a +12
    const el = $("vstslider");
    const set = e => {
      const b = el.getBoundingClientRect(), f = Math.max(0, Math.min(1, (e.clientX - b.left) / b.width));
      const st = Math.round(f * 24 - 12);
      if (st !== motor.voz.conf.semitonos) setVoz({ semitonos: st });
    };
    el.addEventListener("pointerdown", e => { el.setPointerCapture(e.pointerId); set(e); el.onpointermove = set; });
    el.addEventListener("pointerup", () => { el.onpointermove = null; });
  })();

  // La forma de onda con el puntero donde está leyendo la voz (y, en el stutter, el tramo que repite).
  function drawVoz() {
    const cv = $("vwave");
    if (!cv.offsetParent) return;
    const box = cv.getBoundingClientRect(), dpr = window.devicePixelRatio || 1, w = Math.round(box.width), h = Math.round(box.height);
    if (cv.width !== w * dpr) { cv.width = w * dpr; cv.height = h * dpr; }
    const g = cv.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = "#000"; g.fillRect(0, 0, w, h);
    const data = motor.voz.data;
    if (!data) { g.fillStyle = "rgb(130,130,130)"; g.font = '13px "Courier New", monospace'; g.textAlign = "center"; g.fillText("cargar sample", w / 2, h / 2 + 4); g.textAlign = "left"; return; }
    if (!peaks || peaks.length !== w) {
      peaks = Array.from({ length: w }, (_, x) => {
        const a = Math.floor(x * data.length / w), b = Math.max(a + 1, Math.floor((x + 1) * data.length / w));
        let m = 0; for (let i = a; i < b; i += 16) m = Math.max(m, Math.abs(data[i]));
        return m;
      });
    }
    const on = motor.voz.conf.on;
    g.fillStyle = on ? "rgb(138,92,8)" : "rgb(60,60,60)";
    peaks.forEach((m, x) => { const y = m * (h / 2 - 2); g.fillRect(x, h / 2 - y, 1, Math.max(1, 2 * y)); });
    if (!motor.ctx || !motor.playing || !on) return;
    const now = motor.ctx.currentTime - (motor.ctx.outputLatency || 0), p = motor.voz.pointer(now);
    if (p === null) return;
    const r = motor.voz.readings[0], x = p / data.length * w;
    if (r && r.loop > 0) {
      const x0 = r.pos / data.length * w, lw = Math.max(2, r.loop * motor.voz.sr / data.length * w);
      g.fillStyle = "rgba(60,150,255,.45)"; g.fillRect(x0, 0, lw, h);
    }
    g.fillStyle = "rgb(255,170,0)"; g.fillRect(Math.round(x) - 1, 0, 2, h);
  }
  $("vwave").onclick = () => { if (!motor.voz.data) $("vfile").click(); };     // sin voz: el recuadro la carga
  // Cada cuadro: el puntero de la voz y su vúmetro.
  (function frame() {
    drawVoz();
    if (motor.ctx) $("m-voz").style.height = Math.max(4, motor.vozLevel() * 100) + "%";
    requestAnimationFrame(frame);
  })();

  // ---------------------------------------------------------------- cajón Grabar
  let multitrack = !!prefs.multipista, recStarted = 0, recTimer = null;
  const takes = [];                                         // {name, url, filename, seconds, multitrack}
  function renderRec() {
    const rec = motor.recording;
    document.querySelectorAll("#recmode span").forEach(sp => sp.classList.toggle("on", (sp.dataset.multi === "1") === multitrack));
    $("recbtn").classList.toggle("on", rec);
    $("rec-ico").classList.toggle("recording", rec);
    const s = rec ? Math.floor((performance.now() - recStarted) / 1000) : 0;
    $("rectext").textContent = rec ? `Detener  ${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}` : "Grabar";
    $("takes").innerHTML = takes.length ? takes.slice().reverse().map(k =>
      `<div class="take"><span><b>${k.label}</b> · ${Math.floor(k.seconds / 60)}:${String(Math.round(k.seconds % 60)).padStart(2, "0")} · ${k.multitrack ? "pistas" : "mezcla"}</span><a href="${k.url}" download="${k.filename}">⤓ ${k.filename.endsWith(".zip") ? ".zip" : ".wav"}</a></div>`).join("")
      : "";
  }
  document.querySelectorAll("#recmode span").forEach(sp => sp.onclick = () => {
    if (motor.recording) return;                            // mientras se graba no se cambia
    multitrack = sp.dataset.multi === "1"; save(); renderRec();
  });
  async function toggleRecording() {
    if (!motor.recording) {
      await motor.startRecording(multitrack);
      recStarted = performance.now();
      recTimer = setInterval(renderRec, 500);
      renderRec();
      return;
    }
    clearInterval(recTimer);
    $("rectext").textContent = "Guardando...";
    const take = await motor.stopRecording();
    const name = Grabar.defaultName();
    const { blob, filename } = Grabar.build(take, name);
    takes.push({ label: `toma ${takes.length + 1}`, url: URL.createObjectURL(blob), filename,
                 seconds: take.frames / take.sampleRate, multitrack: take.multitrack });
    renderRec();
  }
  $("recbtn").onclick = () => { begin(); toggleRecording(); };
  window.addEventListener("beforeunload", e => { if (takes.length || motor.recording) { e.preventDefault(); e.returnValue = ""; } });

  function renderLaws() {
    $("laws").innerHTML = Object.keys(Automata.LAWS).map(law =>
      `<div class="opt ${law === motor.law ? "on" : ""}" data-law="${law}"><b>${law}</b></div>`).join("");
    $("laws").querySelectorAll(".opt").forEach(o => o.onclick = () => { motor.setLaw(o.dataset.law); save(); renderLaws(); });
    $("law-table").innerHTML = "<tr><th>Estado</th><th>Vecinas</th><th>Resultado</th></tr>" +
      Automata.LAWS[motor.law].table.map(row => `<tr>${row.map(c => `<td>${c}</td>`).join("")}</tr>`).join("");
  }

  // ---------------------------------------------------------------- deslizadores (BPM y faders)
  // Arrastrar en vertical: abajo el mínimo, arriba el máximo. Si el deslizador está acostado
  // (el del BPM en el celular), a la izquierda el mínimo.
  function dragVertical(el, onValue) {
    const set = e => {
      const b = el.getBoundingClientRect();
      const f = b.width > b.height ? (e.clientX - b.left) / b.width : (b.bottom - e.clientY) / b.height;
      onValue(Math.max(0, Math.min(1, f)));
    };
    el.addEventListener("pointerdown", e => { el.setPointerCapture(e.pointerId); set(e); el.onpointermove = set; });
    el.addEventListener("pointerup", () => { el.onpointermove = null; });
  }

  function renderBpm() {
    const f = (motor.bpm - Motor.BPM_MIN) / (Motor.BPM_MAX - Motor.BPM_MIN);
    $("bpm").textContent = motor.bpm;
    $("bpm-slider").style.setProperty("--v", (f * 100).toFixed(1) + "%");
  }
  dragVertical($("bpm-slider"), f => { motor.setBpm(Motor.BPM_MIN + f * (Motor.BPM_MAX - Motor.BPM_MIN)); renderBpm(); save(); });

  function renderFaders() {
    $("faders").innerHTML = Motor.CHANNELS.map(ch => `
      <div class="fd ${ch === "master" ? "master" : ""}" style="--c: ${ch === "master" ? "#fff" : `var(--${ch})`}">
        <span class="fv" id="fv-${ch}">${motor.levels[ch]}</span>
        <span class="ft" data-ch="${ch}" style="--v:${motor.levels[ch]}%"><i></i><b></b></span>
        <span class="nmf">${NAMES[ch]}</span>
      </div>`).join("");
    $("faders").querySelectorAll(".ft").forEach(ft => dragVertical(ft, f => {
      const ch = ft.dataset.ch, v = Math.round(f * 100);
      motor.audio(); motor.setLevel(ch, v);
      ft.style.setProperty("--v", v + "%"); $("fv-" + ch).textContent = v; save();
    }));
  }

  // ---------------------------------------------------------------- matriz, partitura y lectura
  const grid = $("grid"), score = $("score"), phone = window.matchMedia("(max-width: 700px)");

  function renderScore(s) {
    const n = motor.n, r = s && s.reading, step = s ? s.step : -1;
    const w0 = n > 8 ? Math.floor(Math.max(step, 0) / 8) * 8 : 0;      // en la grilla de 64, el tramo de 8 que suena
    const idx = Array.from({ length: 8 }, (_, k) => w0 + k);
    const bits = r ? r.bits : new Array(n).fill(0);
    const gapCells = new Set();
    if (r && r.gap > 0 && r.gap < n) for (let k = 0; k < r.gap; k++) gapCells.add((r.gapStart + k) % n);
    const on = motor.enabled, vc = motor.voz.conf;
    const lanes = [
      ["Kick", "var(--kick)", on.kick, idx.map(i => r && on.kick && bits[i] ? '<span class="dot"></span>' : "")],
      ["Snare", "var(--snare)", on.snare, idx.map(i => !r || !on.snare ? "" :
        (gapCells.has(i) ? '<span class="gapbar"></span>' : "") + (r.snare === i + 1 ? '<span class="diamond"></span>' : ""))],
      ["Hihat", "var(--hihat)", on.hihat, idx.map(i => r && on.hihat && r.hihat[i] ? `<span class="ticks">${"<span></span>".repeat(r.hihat[i])}</span>` : "")],
      ["Voz", "var(--voz)", vc.on, idx.map(i => {
        if (!r) return "";
        const fx = [];
        if (vc.kick && on.kick && bits[i]) fx.push((vc.semitonos > 0 ? "+" : "") + vc.semitonos);
        if (vc.snare && on.snare && r.snare === i + 1) fx.push(`x${r.gap}`);
        if (vc.hihat && on.hihat && r.hihat[i]) fx.push(`»${r.hihat[i]}`);
        return `<span class="vfx">${fx.join(" ")}</span>`;
      })],
    ];
    const cur = step - w0;
    let html = "";
    if (phone.matches) {
      lanes.forEach(([name, color, active, cells]) => {
        html += `<div class="ln ${active ? "" : "off"}" style="--c:${color}">${name}</div>` +
          cells.map(cell => `<div class="${name === "Voz" ? "vz" + (vc.on ? " on" : "") : ""}">${cell}</div>`).join("");
      });
      if (cur >= 0) html += `<span class="playhead" style="left:calc(46px + (100% - 46px) / 8 * ${cur}); width:calc((100% - 46px) / 8)"></span>`;
    } else {
      html += `<div class="hd"></div>` + lanes.map(([name, color, active]) =>
        `<div class="hd ${active ? "" : "off"}" style="--c:${color}">${name}</div>`).join("");
      idx.forEach((i, k) => {
        html += `<div class="num ${k === cur ? "cur" : ""}">${i + 1}</div>` + lanes.map(l => `<div class="${l[0] === "Voz" ? "vz" + (vc.on ? " on" : "") : ""}">${l[3][k]}</div>`).join("");
      });
      if (cur >= 0) html += `<span class="playhead" style="left:0; right:0; top:calc(30px + (100% - 30px) / 8 * ${cur}); height:calc((100% - 30px) / 8)"></span>`;
    }
    score.classList.toggle("h", phone.matches);
    score.innerHTML = html;
  }

  function renderCorner(s) {
    const n = motor.n;
    if (performance.now() < noticeUntil) return;
    $("corner").innerHTML = `fila <b>${s ? s.row + 1 : "-"}</b>/${n}   paso <b>${s && s.step >= 0 ? s.step + 1 : "-"}</b>/${n}   gen <b>${s ? s.gen : motor.gen}</b>   ${motor.law.toLowerCase()}`;
    const r = s && s.reading;
    if (!r) { $("bits").textContent = n > 8 ? "- - - - - - - -" : Array(n).fill("-").join(" "); return; }
    if (n > 8) {                 // la fila de 64 no entra: se muestra el tramo de 8 que suena
      const w0 = Math.floor(Math.max(s.step, 0) / 8) * 8;
      $("bits").innerHTML = r.bits.slice(w0, w0 + 8).map((b, k) => w0 + k === s.step ? `<span class="now">${b}</span>` : b).join(" ");
    } else {
      $("bits").innerHTML = r.bits.map((b, i) => i === s.step ? `<span class="now">${b}</span>` : b).join(" ") +
        ` <small>= ${parseInt(r.bits.join(""), 2)}</small>`;
    }
  }

  const flash = (id, height) => {
    const el = $(id);
    el.style.transition = "none"; el.style.height = height + "%";
    requestAnimationFrame(() => { el.style.transition = ""; el.style.height = "4%"; });
  };

  function render(s, stepped) {
    const state = s ? { board: s.board, n: motor.n, row: s.row, step: s.step, reading: s.reading }
                    : { board: motor.board, n: motor.n, row: null };
    Dibujo.grid(grid, state, motor.enabled);
    renderScore(s); renderCorner(s); renderReadings(); renderPlay();
    if (stepped && s) {
      if (s.kick) flash("m-kick", 95);
      if (s.snare) flash("m-snare", 95);
      if (s.hits) flash("m-hihat", 30 + s.hits * 16);
    }
  }
  motor.listeners.push(render);
  const redraw = () => render(motor.shown, false);

  // Pintar: clic para cambiar una casilla, arrastrar para seguir pintando con el mismo valor.
  let paintValue = null;
  grid.addEventListener("pointerdown", e => {
    const cell = Dibujo.cellAt(grid, motor.n, e.clientX, e.clientY);
    if (!cell) return;
    grid.setPointerCapture(e.pointerId);
    const [r, c] = cell;
    paintValue = motor.visibleBoard[r * motor.n + c] ? 0 : 1;
    motor.paint(r, c, paintValue); save();
  });
  grid.addEventListener("pointermove", e => {
    if (paintValue === null) return;
    const cell = Dibujo.cellAt(grid, motor.n, e.clientX, e.clientY);
    if (cell && motor.visibleBoard[cell[0] * motor.n + cell[1]] !== paintValue) { motor.paint(cell[0], cell[1], paintValue); save(); }
  });
  grid.addEventListener("pointerup", () => { paintValue = null; });

  // ---------------------------------------------------------------- transporte
  function renderPlay() { $("play").textContent = motor.playing ? "❚❚" : "▶"; }
  function playPause() { motor.playing ? motor.pause() : motor.start(); renderPlay(); }
  // ENTER: sonando, detiene y vuelve a la fila 1; detenido, arranca desde la fila 1.
  function stop() {
    if (motor.playing) { motor.pause(); motor.rewind(); }
    else { motor.rewind(); motor.start(); }
    renderPlay();
  }
  function setSize(n) {
    if (n === motor.n) return;
    boards[motor.n] = motor.visibleBoard;
    motor.setSize(n, boards[n]);
    boards[n] = motor.board;
    document.querySelectorAll("#sizes span").forEach(sp => sp.classList.toggle("on", +sp.dataset.n === n));
    renderPlay(); redraw(); save();
  }
  $("play").onclick = playPause;
  $("stop").onclick = stop;
  $("up").onclick = () => motor.jumpRow(-1);
  $("down").onclick = () => motor.jumpRow(1);
  // ←/→: generación anterior o siguiente. Si no hay anterior, se avisa arriba un momento.
  function jumpGeneration(delta) {
    if (motor.jumpGeneration(delta)) return;
    noticeUntil = performance.now() + 2000;
    $("corner").innerHTML = "no hay generación anterior";
    setTimeout(redraw, 2050);
  }
  $("prev").onclick = () => jumpGeneration(-1);
  $("next").onclick = () => jumpGeneration(1);
  $("rand").onclick = () => { motor.randomize(); save(); };
  $("clear").onclick = () => { motor.clear(); save(); };
  document.querySelectorAll("#sizes span").forEach(sp => sp.onclick = () => setSize(+sp.dataset.n));

  document.addEventListener("keydown", e => {
    if (e.target.tagName === "SELECT" || e.target.tagName === "INPUT" || e.ctrlKey || e.metaKey || e.altKey) return;
    const keys = {
      " ": playPause, Enter: stop, ArrowUp: () => motor.jumpRow(-1), ArrowDown: () => motor.jumpRow(1),
      ArrowLeft: () => jumpGeneration(-1), ArrowRight: () => jumpGeneration(1),
      r: () => { motor.randomize(); save(); }, l: () => { motor.clear(); save(); },
      Escape: () => { if ($("aboutwin").classList.contains("on")) showAbout(false); else closeDrawer(); },
    };
    const f = keys[e.key.length === 1 ? e.key.toLowerCase() : e.key];
    if (!f) return;
    e.preventDefault();                  // que ESPACIO y las flechas no muevan la página
    if (e.repeat && !e.key.startsWith("Arrow")) return;   // mantenida, solo se repite una flecha
    if ($("startup")) begin();
    f();
  });

  // ---------------------------------------------------------------- cajones y ventanas
  function closeDrawer() {
    $("drawer").style.display = "none"; $("center").classList.remove("open");
    document.querySelectorAll(".ico[data-p]").forEach(i => i.classList.remove("on"));
    setTimeout(redraw, 230);
  }
  function openPanel(name) {
    showAbout(false);
    document.querySelectorAll(".ico[data-p]").forEach(j => j.classList.toggle("on", j.dataset.p === name));
    document.querySelectorAll(".panel").forEach(p => p.classList.toggle("on", p.dataset.panel === name));
    $("dtitle").textContent = document.querySelector(`.panel[data-panel="${name}"]`).dataset.title;
    $("drawer").style.display = "flex"; $("center").classList.add("open");
    setTimeout(redraw, 230);
  }
  $("close").onclick = closeDrawer;
  document.querySelectorAll(".ico[data-p]").forEach(i => i.onclick = () =>
    i.classList.contains("on") ? closeDrawer() : openPanel(i.dataset.p));
  $("score-toggle").onclick = () => {
    $("score-toggle").classList.toggle("on"); $("board").classList.toggle("no-score"); save(); redraw();
  };
  let aboutBuilt = false;
  function showAbout(on) {
    $("aboutwin").classList.toggle("on", on); $("about-ico").classList.toggle("on", on);
    if (on && $("center").classList.contains("open")) closeDrawer();
    if (on && !aboutBuilt) { Acerca.build($("about")); aboutBuilt = true; }
  }
  $("about-ico").onclick = () => showAbout(!$("aboutwin").classList.contains("on"));
  $("aclose").onclick = () => showAbout(false);
  window.addEventListener("resize", redraw);
  // En el celular el selector de grilla va en la franja del BPM; en la computadora, en el transporte.
  function placeGridSelector() { (phone.matches ? $("meters") : document.querySelector(".dock")).appendChild($("gridsel")); redraw(); }
  phone.addEventListener("change", placeGridSelector);
  placeGridSelector();

  // ---------------------------------------------------------------- arranque
  // El audio se crea con el primer clic (el navegador no deja antes).
  function begin() {
    const box = $("startup");
    if (!box) return;
    box.remove();
    motor.audio();
  }
  $("go").onclick = () => { begin(); if (!motor.playing) playPause(); };

  restore();
  document.querySelectorAll("#sizes span").forEach(sp => sp.classList.toggle("on", +sp.dataset.n === motor.n));
  renderLaws(); renderFaders(); renderBpm(); renderPlay(); renderVoz(); renderRec();
  fetch("samples.json").then(r => r.json()).then(data => {
    list = data;
    Motor.INSTRUMENTS.forEach(inst => useSample(inst, list[inst].includes(current[inst]) ? current[inst] : DEFAULTS[inst]));
    const vname = motor.voz.conf.archivo;
    if (list.voz.includes(vname)) useVoz(vname); else { motor.voz.conf.archivo = ""; renderVoz(); }
  }).catch(e => console.warn("no se pudo leer samples.json", e));
  renderCards();
  redraw();
  const pedido = new URLSearchParams(location.search).get("cajon");
  if (pedido === "acerca") showAbout(true); else if (pedido) openPanel(pedido);
  window.sampler = motor;                // para probar desde la consola
})();
