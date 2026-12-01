// El grabador: lo que en el patch hacen los writesf~ de [pd grabar]. Tiene cinco entradas
// (la mezcla y las pistas de kick, snare, hihat y voz) y las graba en el mismo instante, así
// quedan alineadas a la muestra. Guarda cada muestra ya en 24 bits (3 bytes), para que una
// toma larga ocupe menos memoria.
//   start {time, inputs}: empieza a grabar las entradas pedidas en ese instante.
//   stop  {time}:          termina en ese instante y devuelve un Uint8Array por entrada.
class GrabadorProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.rec = null;
    this.port.onmessage = e => {
      const m = e.data;
      if (m.type === "start") this.rec = { start: m.time, stop: Infinity, inputs: m.inputs, chunks: m.inputs.map(() => []), frames: 0 };
      else if (m.type === "stop" && this.rec) this.rec.stop = m.time;
    };
  }

  process(inputs) {
    const rec = this.rec;
    if (!rec) return true;
    const n = 128, t0 = currentTime, dt = 1 / sampleRate;
    const from = Math.max(0, Math.ceil((rec.start - t0) / dt - 1e-6));
    const to = Math.min(n, Math.ceil((rec.stop - t0) / dt - 1e-6));
    if (to > from) {
      rec.inputs.forEach((k, j) => {
        const x = inputs[k] && inputs[k][0], out = new Uint8Array((to - from) * 3);
        for (let i = from, o = 0; i < to; i++, o += 3) {
          let v = x ? x[i] * 0.5 : 0;                       // *~ 0.5, como el patch: que la suma no sature
          v = Math.max(-1, Math.min(1, v));
          let s = Math.round(v * 8388607);
          if (s < 0) s += 16777216;
          out[o] = s & 255; out[o + 1] = (s >> 8) & 255; out[o + 2] = (s >> 16) & 255;
        }
        rec.chunks[j].push(out);
      });
      rec.frames += to - from;
    }
    if (t0 + n * dt >= rec.stop) {                          // terminó: se juntan los pedazos y se devuelven
      const tracks = rec.chunks.map(list => {
        const all = new Uint8Array(list.reduce((s, c) => s + c.length, 0));
        let o = 0; list.forEach(c => { all.set(c, o); o += c.length; });
        return all;
      });
      this.port.postMessage({ type: "done", frames: rec.frames, sampleRate, tracks }, tracks.map(t => t.buffer));
      this.rec = null;
    }
    return true;
  }
}
registerProcessor("grabador", GrabadorProcessor);
