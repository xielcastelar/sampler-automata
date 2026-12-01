// El lector de la voz: lo que en el patch hacen los vline~, phasor~ y tabread4~ de [pd voz].
// Corre en el hilo de audio. Recibe eventos con su instante (en segundos del AudioContext) y
// los aplica en la muestra exacta:
//   leer   {pos, k}: corte de 2 ms (baja a 0), salta a pos, y vuelve a 1 en otros 2 ms.
//   seguir {pos}:    sigue leyendo desde pos sin corte (la línea de tiempo no cambió).
//   puerta {value}:  prende o apaga la voz en 30 ms.
// La posición avanza una muestra por muestra. Con k != 0 (kick → pitch) suena transpuesta:
// dos lecturas con ventana de Hann de 50 ms (phasor a 20 Hz) desplazadas φ·k.
class VozProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.data = null; this.len = 1;
    this.pos = 0; this.k = 0; this.phase = 0;
    this.env = 1; this.envTarget = 1; this.envStep = 0;
    this.gate = 0; this.gateTarget = 0; this.gateStep = 0;
    this.events = [];
    this.port.onmessage = e => this.message(e.data);
  }

  message(m) {
    if (m.type === "buffer") { this.data = m.data; this.len = Math.max(1, m.data.length); this.pos = 0; return; }
    if (m.type === "discard") { this.events = this.events.filter(ev => ev.time < m.from - 1e-9); return; }
    // lo que se aplica en un instante: un "leer" son dos pasos (el corte y, 2 ms después, el salto)
    if (m.type === "leer") {
      this.add({ time: m.time, op: "fade", to: 0, ms: 2 });
      this.add({ time: m.time + 0.002, op: "jump", pos: m.pos, k: m.k });
      this.add({ time: m.time + 0.002, op: "fade", to: 1, ms: 2 });
    } else if (m.type === "seguir") this.add({ time: m.time, op: "jump", pos: m.pos });     // k no cambia
    else if (m.type === "puerta") this.add({ time: m.time, op: "gate", to: m.value, ms: 30 });
  }

  add(ev) {
    let i = this.events.length;
    while (i > 0 && this.events[i - 1].time > ev.time) i--;
    this.events.splice(i, 0, ev);
  }

  apply(ev) {
    if (ev.op === "jump") { this.pos = ev.pos; if (ev.k !== undefined) this.k = ev.k; }
    else if (ev.op === "fade") {
      const n = Math.max(1, ev.ms * sampleRate / 1000);
      this.envTarget = ev.to; this.envStep = (ev.to - this.env) / n;
    } else if (ev.op === "gate") {
      const n = Math.max(1, ev.ms * sampleRate / 1000);
      this.gateTarget = ev.to; this.gateStep = (ev.to - this.gate) / n;
    }
  }

  // tabread4~: interpolación de 4 puntos, con la tabla en bucle
  read(x) {
    const d = this.data, len = this.len;
    x = x - len * Math.floor(x / len);
    const i = Math.floor(x), f = x - i;
    const a = d[(i - 1 + len) % len], b = d[i % len], c = d[(i + 1) % len], e = d[(i + 2) % len];
    const cminusb = c - b;
    return b + f * (cminusb - 0.1666667 * (1 - f) * ((e - a - 3 * cminusb) * f + (e + 2 * a - 3 * b)));
  }

  process(inputs, outputs) {
    const out = outputs[0][0];
    if (!out) return true;
    const t0 = currentTime, dt = 1 / sampleRate, inc = 20 / sampleRate;
    for (let n = 0; n < out.length; n++) {
      const now = t0 + n * dt;
      while (this.events.length && this.events[0].time <= now + dt / 2) this.apply(this.events.shift());
      if (this.envStep) {
        this.env += this.envStep;
        if ((this.envStep > 0 && this.env >= this.envTarget) || (this.envStep < 0 && this.env <= this.envTarget)) { this.env = this.envTarget; this.envStep = 0; }
      }
      if (this.gateStep) {
        this.gate += this.gateStep;
        if ((this.gateStep > 0 && this.gate >= this.gateTarget) || (this.gateStep < 0 && this.gate <= this.gateTarget)) { this.gate = this.gateTarget; this.gateStep = 0; }
      }
      let y = 0;
      if (this.data && this.gate > 0) {
        if (this.k === 0) y = this.read(this.pos);
        else {
          const p1 = this.phase, p2 = (this.phase + 0.5) % 1;
          y = this.read(this.pos + p1 * this.k) * (0.5 - 0.5 * Math.cos(2 * Math.PI * p1)) +
              this.read(this.pos + p2 * this.k) * (0.5 - 0.5 * Math.cos(2 * Math.PI * p2));
        }
        y *= this.env * this.gate;
      }
      out[n] = y;
      this.pos += 1;
      if (this.pos >= this.len) this.pos -= this.len;
      this.phase += inc; if (this.phase >= 1) this.phase -= 1;
    }
    return true;
  }
}
registerProcessor("voz", VozProcessor);
