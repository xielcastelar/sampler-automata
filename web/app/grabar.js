// Lo que en el programa hace archivos.py con una toma: armar los .wav y la carpeta de pistas
// (acá, un .zip).
const Grabar = (() => {

  // .wav de 24 bits. pcm: las muestras de un canal, 3 bytes cada una; channels 2 = las repite
  // en los dos canales (la mezcla del patch va igual a izquierda y derecha).
  function wav(pcm, sampleRate, channels = 1) {
    const frames = pcm.length / 3, size = frames * 3 * channels;
    const out = new Uint8Array(44 + size), v = new DataView(out.buffer);
    const text = (o, s) => [...s].forEach((ch, i) => { out[o + i] = ch.charCodeAt(0); });
    text(0, "RIFF"); v.setUint32(4, 36 + size, true); text(8, "WAVE");
    text(12, "fmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, channels, true);
    v.setUint32(24, sampleRate, true); v.setUint32(28, sampleRate * 3 * channels, true);
    v.setUint16(32, 3 * channels, true); v.setUint16(34, 24, true);
    text(36, "data"); v.setUint32(40, size, true);
    if (channels === 1) out.set(pcm, 44);
    else for (let i = 0, o = 44; i < pcm.length; i += 3) for (let c = 0; c < channels; c++, o += 3) {
      out[o] = pcm[i]; out[o + 1] = pcm[i + 1]; out[o + 2] = pcm[i + 2];
    }
    return out;
  }

  // .zip sin comprimir (los .wav casi no se achican): [{name, data: Uint8Array}].
  const CRC = (() => {
    const t = new Uint32Array(256);
    for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; }
    return t;
  })();
  const crc32 = d => { let c = 0xFFFFFFFF; for (let i = 0; i < d.length; i++) c = CRC[(c ^ d[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; };
  function zip(files) {
    const enc = new TextEncoder(), parts = [], central = [];
    let offset = 0;
    const now = new Date();
    const time = (now.getHours() << 11) | (now.getMinutes() << 5) | (now.getSeconds() >> 1);
    const date = ((now.getFullYear() - 1980) << 9) | ((now.getMonth() + 1) << 5) | now.getDate();
    files.forEach(({ name, data }) => {
      const nm = enc.encode(name), crc = crc32(data);
      const h = new Uint8Array(30 + nm.length), v = new DataView(h.buffer);
      v.setUint32(0, 0x04034b50, true); v.setUint16(4, 20, true); v.setUint16(6, 0x0800, true);   // nombre en UTF-8
      v.setUint16(10, time, true); v.setUint16(12, date, true);
      v.setUint32(14, crc, true); v.setUint32(18, data.length, true); v.setUint32(22, data.length, true);
      v.setUint16(26, nm.length, true); h.set(nm, 30);
      const c = new Uint8Array(46 + nm.length), w = new DataView(c.buffer);
      w.setUint32(0, 0x02014b50, true); w.setUint16(4, 20, true); w.setUint16(6, 20, true); w.setUint16(8, 0x0800, true);
      w.setUint16(12, time, true); w.setUint16(14, date, true);
      w.setUint32(16, crc, true); w.setUint32(20, data.length, true); w.setUint32(24, data.length, true);
      w.setUint16(28, nm.length, true); w.setUint32(42, offset, true); c.set(nm, 46);
      parts.push(h, data); central.push(c);
      offset += h.length + data.length;
    });
    const size = central.reduce((s, c) => s + c.length, 0);
    const end = new Uint8Array(22), e = new DataView(end.buffer);
    e.setUint32(0, 0x06054b50, true); e.setUint16(8, files.length, true); e.setUint16(10, files.length, true);
    e.setUint32(12, size, true); e.setUint32(16, offset, true);
    return new Blob([...parts, ...central, end], { type: "application/zip" });
  }

  // grabacion_2026-12-01_15-42-05, como archivos.default_recording_name
  function defaultName(d = new Date()) {
    const p = n => String(n).padStart(2, "0");
    return `grabacion_${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}_${p(d.getHours())}-${p(d.getMinutes())}-${p(d.getSeconds())}`;
  }

  // Arma lo que se descarga de una toma. take: {multitrack, sampleRate, tracks: {mezcla, kick, ...}}.
  // Mezcla: un .wav estéreo. Pistas: un .zip con una carpeta. Devuelve {blob, filename}.
  function build(take, name = defaultName()) {
    const sr = take.sampleRate;
    if (!take.multitrack)
      return { blob: new Blob([wav(take.tracks.mezcla, sr, 2)], { type: "audio/wav" }), filename: `${name}.wav` };
    const files = [{ name: `${name} - mezcla.wav`, data: wav(take.tracks.mezcla, sr, 2) }];
    ["kick", "snare", "hihat", "voz"].forEach(k => {
      if (take.tracks[k]) files.push({ name: `${name} - ${k}.wav`, data: wav(take.tracks[k], sr, 1) });
    });
    return { blob: zip(files.map(f => ({ ...f, name: `${name}/${f.name}` }))), filename: `${name}.zip` };
  }

  return { wav, zip, defaultName, build };
})();
