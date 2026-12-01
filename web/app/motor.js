// El motor de sonido: hace lo que en el programa de escritorio hace Pure Data.
// El reloj es el del audio (AudioContext.currentTime): los golpes se programan con
// un poco de anticipación (LOOKAHEAD) y la pantalla muestra cada paso recién cuando
// empieza a sonar, como con /step en el original.
const Motor = (() => {
  const LOOKAHEAD = 0.12;           // segundos que se programan por adelantado
  const TICK_MS = 25;               // cada cuánto se revisa si hay que programar más
  const FADE = 0.003;               // un golpe nuevo corta el anterior del mismo instrumento con este fundido
  const INSTRUMENTS = ["kick", "snare", "hihat"];
  const CHANNELS = ["kick", "snare", "hihat", "voz", "master"];
  const BPM_MIN = 20, BPM_MAX = 500;
  const HISTORY_MAX = 256;          // generaciones anteriores que se recuerdan (para ←)

  class Motor {
    constructor() {
      this.n = 8;
      this.law = Automata.LAW_DEFAULT;
      this.board = Automata.random(this.n, this.law);
      this.gen = 0;
      this.past = [];                     // generaciones anteriores: {gen, board}
      this.next = { row: 0, step: 0 };   // el próximo paso que se programa
      this.bpm = 120;
      this.playing = false;
      this.enabled = { kick: true, snare: true, hihat: true };
      this.levels = { kick: 100, snare: 100, hihat: 100, voz: 100, master: 100 };
      this.buffers = {};                  // instrumento -> AudioBuffer
      this.voices = {};                   // instrumento -> el último golpe programado {src, env, end}
      this.scheduled = [];                // golpes programados que todavía no sonaron
      this.queue = [];                    // pasos programados que todavía no se mostraron
      this.shown = null;                  // el paso que está sonando (o el último, en pausa); null tras ENTER
      this.listeners = [];                // funciones que reciben el paso que empieza a sonar
      this.voz = new Voz.Voz();           // la voz (voz.js)
    }

    // ---------------------------------------------------------------- audio
    // El navegador deja crear el audio recién después de un clic o una tecla.
    audio() {
      if (!this.ctx) {
        const ctx = this.ctx = new AudioContext({ latencyHint: "interactive" });
        this.gains = {};
        CHANNELS.forEach(ch => { this.gains[ch] = ctx.createGain(); });
        INSTRUMENTS.concat("voz").forEach(ch => this.gains[ch].connect(this.gains.master));
        this.gains.master.connect(ctx.destination);
        // Las pistas para grabar: cada canal después de su fader y del Master (s~ pista-<x> del patch).
        this.trackGains = {};
        ["kick", "snare", "hihat", "voz"].forEach(ch => {
          this.trackGains[ch] = ctx.createGain();
          this.gains[ch].connect(this.trackGains[ch]);
        });
        CHANNELS.forEach(ch => this.setLevel(ch, this.levels[ch]));
        this._pending?.forEach(([inst, data]) => this._decode(inst, data));
        this._pending = null;
        this.vozMeter = ctx.createAnalyser(); this.vozMeter.fftSize = 1024;
        this.gains.voz.connect(this.vozMeter);
        this.voz.attach(ctx, this.gains.voz).catch(e => console.warn("la voz no pudo arrancar", e));
        if (this._pendingVoz) { this.voz.load(ctx, this._pendingVoz); this._pendingVoz = null; }
      }
      if (this.ctx.state === "suspended") this.ctx.resume();
      return this.ctx;
    }

    // Carga un sample (lo que devuelve fetch o un archivo elegido por quien usa la página).
    async loadSample(inst, arrayBuffer) {
      if (!this.ctx) { (this._pending ||= []).push([inst, arrayBuffer]); return; }
      await this._decode(inst, arrayBuffer);
    }
    async _decode(inst, data) {
      // decodeAudioData lleva el archivo a la frecuencia del audio: un .wav a 44,1 kHz suena a su altura.
      // Como el reproductor de Pd, de un estéreo se usa solo el canal izquierdo.
      const decoded = await this.ctx.decodeAudioData(data.slice(0));
      const mono = this.ctx.createBuffer(1, decoded.length, decoded.sampleRate);
      mono.copyToChannel(decoded.getChannelData(0), 0);
      this.buffers[inst] = mono;
    }

    // La voz: el archivo y sus opciones. Al cargar otro archivo, la voz arranca de 0.
    async loadVoz(arrayBuffer) {
      if (!this.ctx) { this._pendingVoz = arrayBuffer; return; }
      await this.voz.load(this.ctx, arrayBuffer);
      this._resync(at => { if (at !== null) { this.voz.reset(at); this.voz.discardFrom(at); this.voz._seguir(at, 0); } });
    }
    setVoz(conf) {
      const on = conf.on !== undefined && conf.on !== this.voz.conf.on;
      Object.assign(this.voz.conf, conf);
      if (on && this.ctx) this.voz.setOn(this.voz.conf.on, this.ctx.currentTime);
      this._resync();
    }
    // Nivel de la voz (0..1) en este momento, para el vúmetro.
    vozLevel() {
      if (!this.vozMeter) return 0;
      const a = this._meterBuf ||= new Float32Array(this.vozMeter.fftSize);
      this.vozMeter.getFloatTimeDomainData(a);
      let s = 0; for (const v of a) s += v * v;
      return Math.min(1, Math.sqrt(s / a.length) * 4);
    }

    // Nivel 0..100; como en el patch, la ganancia es (nivel/100)^2, suavizada.
    setLevel(ch, level) {
      this.levels[ch] = level;
      if (!this.ctx) return;
      const g = (level / 100) ** 2, now = this.ctx.currentTime;
      this.gains[ch].gain.setTargetAtTime(g, now, 0.01);
      if (ch === "master") Object.values(this.trackGains).forEach(t => t.gain.setTargetAtTime(g, now, 0.01));
    }

    // ---------------------------------------------------------------- grabar
    // Como [pd grabar]: Mezcla graba la suma; Pistas, además, cada instrumento y la voz por separado,
    // todo desde el mismo instante (alineado a la muestra).
    async startRecording(multitrack) {
      const ctx = this.audio();
      if (!this.recorder) {
        await ctx.audioWorklet.addModule("grabador-worklet.js?v=1");
        this.recorder = new AudioWorkletNode(ctx, "grabador", { numberOfInputs: 5, numberOfOutputs: 1, outputChannelCount: [1],
          channelCount: 1, channelCountMode: "explicit", channelInterpretation: "speakers" });
        this.gains.master.connect(this.recorder, 0, 0);
        ["kick", "snare", "hihat", "voz"].forEach((ch, i) => this.trackGains[ch].connect(this.recorder, 0, i + 1));
        this.recorder.connect(ctx.destination);          // no suena (sale en silencio), pero así siempre corre
      }
      const time = ctx.currentTime + 0.02;
      this.recorder.port.postMessage({ type: "start", time, inputs: multitrack ? [0, 1, 2, 3, 4] : [0] });
      // la pista de la voz se guarda solo si la voz sonó en la toma
      this.rec = { multitrack, time, voice: this.voz.conf.on && !!this.voz.data };
    }

    stopRecording() {
      const rec = this.rec;
      if (!rec) return Promise.resolve(null);
      this.rec = null;
      const time = Math.max(this.ctx.currentTime, rec.time);
      return new Promise(resolve => {
        this.recorder.port.onmessage = e => {
          if (e.data.type !== "done") return;
          const [mezcla, kick, snare, hihat, voz] = e.data.tracks;
          const tracks = rec.multitrack ? { mezcla, kick, snare, hihat, ...(rec.voice ? { voz } : {}) } : { mezcla };
          resolve({ multitrack: rec.multitrack, sampleRate: e.data.sampleRate, frames: e.data.frames, tracks });
        };
        this.recorder.port.postMessage({ type: "stop", time });
      });
    }
    get recording() { return !!this.rec; }

    _hit(inst, time) {
      const buffer = this.buffers[inst];
      if (!buffer) return;
      const ctx = this.ctx, prev = this.voices[inst];
      if (prev && prev.end > time) {                  // un golpe corta al anterior, como el reproductor de Pd
        prev.env.gain.setValueAtTime(1, time);
        prev.env.gain.linearRampToValueAtTime(0, time + FADE);
        prev.src.stop(time + FADE + 0.001);
      }
      const src = ctx.createBufferSource(), env = ctx.createGain();
      src.buffer = buffer;
      src.connect(env).connect(this.gains[inst]);
      src.start(time);
      const voice = { inst, src, env, time, end: time + buffer.duration };
      this.voices[inst] = voice;
      this.scheduled.push(voice);
    }

    // ---------------------------------------------------------------- reloj
    get stepDuration() { return 60 / this.bpm; }

    start() {
      if (this.playing) return;
      this.audio();
      this.playing = true;
      this.nextTime = this.ctx.currentTime + 0.05;
      this.voz.start(this.nextTime);          // como en el patch: con cada play la voz arranca de 0
      this.timer = setInterval(() => this._tick(), TICK_MS);
      this._tick();
      this._frame();
    }

    // ESPACIO: pausa. Lo programado que todavía no sonó se descarta y la próxima vez
    // sigue en el paso siguiente al último que sonó.
    pause() {
      if (!this.playing) return;
      this.playing = false;
      clearInterval(this.timer);
      cancelAnimationFrame(this.raf);
      this._showDue();
      this._discardFrom(this.ctx.currentTime);
      this.voz.stop(this.ctx.currentTime);
      if (this.shown) {                                // vuelve a donde estaba lo que se escuchó
        this.board = this.shown.board; this.gen = this.shown.gen;
        this.next = this._after(this.shown.row, this.shown.step);
        if (this.next.newGen) this._advanceGen();
      }
    }

    // ENTER: la próxima vez arranca desde el paso 1 de la fila 1.
    rewind() {
      this.next = { row: 0, step: 0 };
      this.shown = null;
      this._emit();
    }

    // El paso que viene después de (row, step); newGen: hay que pasar a la generación siguiente.
    _after(row, step) {
      step++;
      if (step < this.n) return { row, step };
      row++;
      if (row < this.n) return { row, step: 0 };
      return { row: 0, step: 0, newGen: true };
    }

    _tick() {
      const ctx = this.ctx;
      while (this.nextTime < ctx.currentTime + LOOKAHEAD) this._scheduleStep();
      this._showDue();                     // por si la pestaña está en segundo plano (sin cuadros de animación)
      const now = ctx.currentTime;
      this.scheduled = this.scheduled.filter(v => v.time > now - 1);
    }

    _scheduleStep() {
      const { row, step } = this.next, t = this.nextTime, dur = this.stepDuration;
      const rd = Automata.reading(this.board, this.n, row);
      const kick = rd.bits[step] === 1 && this.enabled.kick;
      const snare = rd.snare === step + 1 && this.enabled.snare;
      const hits = this.enabled.hihat ? rd.hihat[step] : 0;
      if (kick) this._hit("kick", t);
      if (snare) this._hit("snare", t);
      for (let k = 0; k < hits; k++) this._hit("hihat", t + k * dur / hits);   // repartidos dentro del paso
      const vozState = this.voz.snapshot();
      this.voz.step({ time: t, dur, kick, snare, gap: rd.gap, hits });
      this.queue.push({ time: t, row, step, gen: this.gen, board: this.board, n: this.n, reading: rd, kick, snare, hits, vozState });
      const after = this._after(row, step);
      if (after.newGen) this._advanceGen();
      this.next = { row: after.row, step: after.step };
      this.nextTime += dur;
    }

    // La pantalla avanza recién cuando el paso empieza a sonar.
    _frame() {
      this._showDue();
      if (this.playing) this.raf = requestAnimationFrame(() => this._frame());
    }
    _showDue() {
      if (!this.ctx) return;
      const now = this.ctx.currentTime - (this.ctx.outputLatency || 0);
      let changed = false;
      while (this.queue.length && this.queue[0].time <= now) { this.shown = this.queue.shift(); changed = true; }
      if (changed) this._emit(true);
    }
    _emit(stepped = false) { this.listeners.forEach(f => f(this.shown, stepped)); }

    // ---------------------------------------------------------------- cambios en vivo
    // Descarta lo programado desde el instante t (lo que ya empezó a sonar sigue).
    _discardFrom(t) {
      const now = this.ctx ? this.ctx.currentTime : 0;
      const keep = [];
      this.scheduled.forEach(v => {
        if (v.time >= t - 1e-6 && v.time > now) v.src.stop(); else keep.push(v);
      });
      this.scheduled = keep;
      this.voices = {};
      keep.forEach(v => { if (!this.voices[v.inst] || this.voices[v.inst].time < v.time) this.voices[v.inst] = v; });
      const first = this.queue.find(e => e.time >= t - 1e-6);
      if (first) this.voz.restore(first.vozState);       // la voz vuelve a como estaba antes de ese paso
      this.voz.discardFrom(t);
      this.queue = this.queue.filter(e => e.time < t - 1e-6);
    }

    // Lo ya programado (hasta LOOKAHEAD) se vuelve a programar con el estado nuevo.
    _reschedule() { this._resync(); }

    // Vuelve a programar desde el primer paso que todavía no sonó; mutate(t) cambia el estado
    // justo antes (t: el instante de ese paso).
    _resync(mutate) {
      if (!this.playing) { if (mutate) mutate(null); return; }
      // El primer paso que todavía no empezó a sonar: la pantalla va un poco atrasada (outputLatency),
      // así que el primero de la cola puede estar sonando ya, y volver a programarlo lo duplicaría.
      const now = this.ctx.currentTime;
      const first = this.queue.find(e => e.time > now + 0.005);
      if (first) {
        this._discardFrom(first.time);
        this.next = { row: first.row, step: first.step };
        this.board = first.board; this.gen = first.gen;
        this.nextTime = first.time;
      }
      if (mutate) mutate(this.nextTime);
      this._tick();
    }

    // La matriz que se ve (la del paso que suena), que es la que se pinta.
    get visibleBoard() { return this.shown ? this.shown.board : this.board; }

    paint(r, c, value) {
      this.visibleBoard[r * this.n + c] = value;
      this._reschedule();
      if (this.shown) this.shown.reading = Automata.reading(this.shown.board, this.n, this.shown.row);
      this._emit();
    }

    // R y L. Detenido con ENTER, la lectura vuelve a la fila 1; sonando o en pausa,
    // sigue en la misma fila y el mismo paso, con la fila de la matriz nueva.
    replaceBoard(board) {
      this.board = board; this.gen = 0; this.past = [];
      if (this.shown) {
        this.shown = { ...this.shown, board, gen: 0, reading: Automata.reading(board, this.n, this.shown.row) };
        this.queue.forEach(e => { e.board = board; e.gen = 0; });
        if (!this.playing) this.next = { row: this.next.row, step: this.next.step };
      } else this.next = { row: 0, step: 0 };
      this._reschedule();
      this._emit();
    }
    randomize() { this.replaceBoard(Automata.random(this.n, this.law)); }
    clear() { this.replaceBoard(Automata.empty(this.n)); }

    // Flechas: la fila de arriba (-1) o de abajo (+1), en el mismo paso y la misma generación.
    // Sonando, se escucha desde el paso siguiente; en pausa, desde donde se retome.
    jumpRow(delta) {
      const n = this.n, base = this.shown;
      const row = base ? (base.row + delta + n) % n : (delta > 0 ? 0 : n - 1);
      const board = base ? base.board : this.board, gen = base ? base.gen : this.gen;
      const step = base ? base.step : -1;                 // sin lectura: arranca en el paso 1 de esa fila
      const resumeAt = this.queue.length ? this.queue[0].time : null;
      if (this.playing) this._discardFrom(this.ctx.currentTime);
      this.board = board; this.gen = gen;
      const after = this._after(row, step);
      if (after.newGen) this._advanceGen();
      this.next = { row: after.row, step: after.step };
      this.shown = { time: base ? base.time : 0, kick: false, snare: false, hits: 0, n,
                     row, step, board, gen, reading: Automata.reading(board, n, row) };
      if (this.playing) {
        this.nextTime = Math.max(resumeAt ?? 0, this.ctx.currentTime + 0.01);
        this._tick();
      }
      this._emit();
    }

    // Grilla 8 | 64: sonando, la lectura vuelve a arrancar desde la fila 1.
    setSize(n, board) {
      if (n === this.n) return;
      const playing = this.playing;
      if (playing) this.pause();
      this.n = n; this.board = board || Automata.random(n, this.law); this.gen = 0; this.past = [];
      this.rewind();
      if (playing) this.start();
    }

    // Pasa a la generación siguiente y recuerda la anterior.
    _advanceGen() {
      this.past.push({ gen: this.gen, board: this.board });
      if (this.past.length > HISTORY_MAX) this.past.shift();
      this.board = Automata.next(this.board, this.n, this.law);
      this.gen++;
    }

    // Flechas ←/→: la generación anterior (-1) o la siguiente (+1), en la misma fila y el mismo
    // paso. La anterior sale del historial (el autómata no se calcula hacia atrás): se puede volver
    // hasta la generación con la que se empezó (al abrir, con R o con L). Devuelve false si no hay.
    jumpGeneration(delta) {
      const n = this.n, base = this.shown;
      const gen = base ? base.gen : this.gen, board = base ? base.board : this.board;
      while (this.past.length && this.past.at(-1).gen >= gen) this.past.pop();   // lo programado por adelantado
      let nb, ng;
      if (delta < 0) {
        const prev = this.past.pop();
        if (!prev) return false;
        nb = prev.board; ng = prev.gen;
      } else {
        this.past.push({ gen, board });
        if (this.past.length > HISTORY_MAX) this.past.shift();
        nb = Automata.next(board, n, this.law); ng = gen + 1;
      }
      // Lo que ya estaba programado de la generación que venía pasa a ser la que sigue a la nueva.
      const ahead = this.queue.some(e => e.gen > gen);
      const following = ahead ? Automata.next(nb, n, this.law) : null;
      this.queue.forEach(e => {
        if (e.gen > gen) { e.board = following; e.gen = ng + 1; } else { e.board = nb; e.gen = ng; }
      });
      if (ahead) this.past.push({ gen: ng, board: nb });
      if (base) this.shown = { ...base, board: nb, gen: ng, reading: Automata.reading(nb, n, base.row) };
      if (this.playing && this.queue.length) this._reschedule();
      else {
        this.board = nb; this.gen = ng;
        if (base && !this.playing && this._after(base.row, base.step).newGen) this._advanceGen();
      }
      this._emit();
      return true;
    }

    setLaw(law) { this.law = law; this._reschedule(); this._emit(); }

    setBpm(bpm) {
      this.bpm = Math.max(BPM_MIN, Math.min(BPM_MAX, Math.round(bpm)));
      this._reschedule();
    }

    setEnabled(inst, on) { this.enabled[inst] = on; this._reschedule(); this._emit(); }
  }

  return { Motor, INSTRUMENTS, CHANNELS, BPM_MIN, BPM_MAX };
})();
