const Voz = (() => {
  const DEFAULTS = { archivo: "", on: false, kick: true, snare: true, hihat: true, semitonos: -5, sigue: false };
  const CUT = 0.002;

  class Voz {
    constructor() {
      this.conf = { ...DEFAULTS };
      this.data = null;
      this.node = null;
      this.readings = [];
      this.reset(0);
    }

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

    reset(time) {
      this.t0 = 0;
      this.clock0 = time;
      this.o = 0;
      this.part = 0;
      this.stutter = false;
      this.k = 0;
      this.clean = true;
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


    step({ time, dur, kick, snare, gap, hits }) {
      const c = this.conf, sr = this.sr;
      const knew = c.kick && kick ? 0.05 * sr * (2 ** (c.semitonos / 12) - 1) : 0;
      const mode = c.snare && snare ? 2 : (!this.clean || knew !== this.k) ? 1 : 0;
      if (mode === 0) {
        this._seguir(time, this.timeline(time));
        this.stutter = false;
      } else if (mode === 1) {
        this.k = knew;
        this._leer(time, this.timeline(time + CUT), this.k, 0, 0);
        this.clean = true; this.stutter = false;
      } else {
        this.k = knew;
        this.o = this.timeline(time + CUT);
        this.part = dur / Math.max(gap, 1);
        this.stutter = true; this.clean = false;
      }
      const events = [];
      if (mode === 2) for (let i = 0; i < Math.max(gap, 1); i++) events.push({ t: time + i * this.part, kind: "parte", order: 0 });
      if (c.hihat && hits > 0) for (let i = 0; i < hits; i++) events.push({ t: time + i * dur / hits, kind: "golpe", order: 1 });
      events.sort((a, b) => a.t - b.t || a.order - b.order);
      events.forEach(ev => {
        if (ev.kind === "parte") { this._leer(ev.t, this.o, this.k, this.part, 1); return; }
        const s = Math.random() * Math.max(this.len - dur / hits * sr, 0);
        if (this.stutter) this.o = s;
        this._leer(ev.t, s, this.k, this.stutter ? this.part : 0, this.stutter ? 1 : 2);
        if (c.sigue) {
          this.t0 = s - CUT * sr; this.clock0 = ev.t;
          this.clean = !this.stutter;
        } else this.clean = false;
      });
    }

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
