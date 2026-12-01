// La voz: un sample largo que suena en bucle mientras suena el ritmo y que los instrumentos
// modifican. Las decisiones son las de [pd voz] (en Sampler_Automata.pd); el sonido lo hace
// voz-worklet.js. Todas las posiciones van en muestras del AudioContext.
//
// - La voz tiene su propia línea de tiempo, que avanza a velocidad normal desde el play.
// - Kick → pitch: en cada paso con kick, la voz se transpone N semitonos sin cambiar el tempo.
// - Snare → stutter: el paso del snare se parte en tantas partes como casillas tiene el hueco
//   más largo y cada parte repite el fragmento desde donde estaba la voz al empezar el paso.
// - Hihat → salto: cada golpe lee desde un lugar al azar. Al terminar el paso, Vuelve retoma la
//   línea de tiempo y Sigue la muda al salto.
const Voz = (() => {
  const DEFAULTS = { archivo: "", on: false, kick: true, snare: true, hihat: true, semitonos: -5, sigue: false };
  const CUT = 0.002;                       // el salto ocurre 2 ms después del corte

  class Voz {
    constructor() {
      this.conf = { ...DEFAULTS };
      this.data = null;                    // la voz, mono (canal izquierdo)
      this.node = null;
      this.readings = [];                  // lecturas programadas, para dibujar el puntero: {time, pos, loop, type}
      this.reset(0);
    }

    // El AudioWorklet se carga una vez; hasta entonces la voz no suena.
    async attach(ctx, destination) {
      this.ctx = ctx;
      await ctx.audioWorklet.addModule("voz-worklet.js?v=3");
      this.node = new AudioWorkletNode(ctx, "voz", { numberOfInputs: 0, outputChannelCount: [1] });
      this.node.connect(destination);
      if (this.data) this.node.port.postMessage({ type: "buffer", data: this.data });
    }

    get sr() { return this.ctx ? this.ctx.sampleRate : 48000; }
    get len() { return this.data ? this.data.length : 1; }
    get duration() { return this.len / this.sr; }

    async load(ctx, arrayBuffer) {
      const buffer = await ctx.decodeAudioData(arrayBuffer.slice(0));
      this.data = buffer.getChannelData(0).slice();
      if (this.node) this.node.port.postMessage({ type: "buffer", data: this.data });
    }

    // Estado de la lectura (lo que en el patch son las variables voz_*).
    reset(time) {
      this.t0 = 0;           // muestra de la voz en el instante clock0 (voz_t0)
      this.clock0 = time;    // desde cuándo se cuenta la línea de tiempo (voz-reloj0)
      this.o = 0;            // de dónde repite el stutter (voz_o)
      this.part = 0;         // duración de cada parte del stutter, en segundos (voz_parte)
      this.stutter = false;  // este paso es de stutter (voz_tart)
      this.k = 0;            // desplazamiento del pitch (voz_k)
      this.clean = true;     // la lectura va por la línea de tiempo (voz_limpio)
    }
    snapshot() { return { t0: this.t0, clock0: this.clock0, o: this.o, part: this.part, stutter: this.stutter, k: this.k, clean: this.clean }; }
    restore(s) { Object.assign(this, s); }

    timeline(time) {
      const p = this.t0 + (time - this.clock0) * this.sr;
      return p - this.len * Math.floor(p / this.len);
    }

    _send(m) { if (this.node) this.node.port.postMessage(m); }
    _leer(time, pos, k, loop, type) {
      this._send({ type: "leer", time, pos, k });
      this.readings.push({ time: time + CUT, pos, loop, type });
    }
    _seguir(time, pos) {
      this._send({ type: "seguir", time, pos });
      this.readings.push({ time, pos, loop: 0, type: 0 });
    }

    // Play: la voz arranca de 0. Pausa: se apaga en 30 ms.
    start(time) {
      this.reset(time);
      this.readings = [];
      this._seguir(time, 0);
      this._send({ type: "puerta", time, value: this.conf.on ? 1 : 0 });
      this.playing = true;
    }
    stop(time) {
      this.discardFrom(time);
      this._send({ type: "puerta", time, value: 0 });
      this.playing = false;
    }
    setOn(on, time) {
      this.conf.on = on;
      if (this.playing) this._send({ type: "puerta", time, value: on ? 1 : 0 });
    }
    discardFrom(time) {
      this._send({ type: "discard", from: time });
      this.readings = this.readings.filter(r => r.time < time);
    }


    // Un paso del ritmo. s: {time, dur, kick, snare, gap, hits} (kick/snare/hits ya con los
    // interruptores de los instrumentos aplicados).
    step({ time, dur, kick, snare, gap, hits }) {
      const c = this.conf, sr = this.sr;
      const knew = c.kick && kick ? 0.05 * sr * (2 ** (c.semitonos / 12) - 1) : 0;
      const mode = c.snare && snare ? 2 : (!this.clean || knew !== this.k) ? 1 : 0;
      if (mode === 0) {                    // nada cambió: sigue la línea de tiempo, sin corte
        this._seguir(time, this.timeline(time));
        this.stutter = false;
      } else if (mode === 1) {             // vuelve a la línea de tiempo (o cambia el pitch), con corte
        this.k = knew;
        this._leer(time, this.timeline(time + CUT), this.k, 0, 0);
        this.clean = true; this.stutter = false;
      } else {                             // stutter
        this.k = knew;
        this.o = this.timeline(time + CUT);
        this.part = dur / Math.max(gap, 1);
        this.stutter = true; this.clean = false;
      }
      // Lo que pasa dentro del paso, en orden: las partes del stutter y los golpes del hihat.
      const events = [];
      if (mode === 2) for (let i = 0; i < Math.max(gap, 1); i++) events.push({ t: time + i * this.part, kind: "parte", order: 0 });
      if (c.hihat && hits > 0) for (let i = 0; i < hits; i++) events.push({ t: time + i * dur / hits, kind: "golpe", order: 1 });
      events.sort((a, b) => a.t - b.t || a.order - b.order);
      events.forEach(ev => {
        if (ev.kind === "parte") { this._leer(ev.t, this.o, this.k, this.part, 1); return; }
        const s = Math.random() * Math.max(this.len - dur / hits * sr, 0);
        if (this.stutter) this.o = s;
        this._leer(ev.t, s, this.k, this.stutter ? this.part : 0, this.stutter ? 1 : 2);
        if (c.sigue) {                      // la línea de tiempo se muda al salto
          this.t0 = s - CUT * sr; this.clock0 = ev.t;
          this.clean = !this.stutter;
        } else this.clean = false;          // Vuelve: el paso siguiente regresa a la línea de tiempo
      });
    }

    // Dónde está leyendo la voz en el instante time (para el puntero), en muestras.
    pointer(time) {
      while (this.readings.length > 1 && this.readings[1].time <= time) this.readings.shift();
      const r = this.readings[0];
      if (!r || r.time > time) return null;
      let dt = time - r.time;
      if (r.loop > 0) dt = dt % r.loop;
      const p = r.pos + dt * this.sr;
      return p - this.len * Math.floor(p / this.len);
    }
  }

  return { Voz, DEFAULTS };
})();
