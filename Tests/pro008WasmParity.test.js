import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { parsePro008Syx } from '../WebUI/src/bank/pro008SyxCodec.js';

const WASM_PATH = path.resolve(__dirname, '..', 'WebUI', 'public', 'wasm', 'abdpro008_dsp.wasm');

async function loadWasmEngine() {
  const bytes = fs.readFileSync(WASM_PATH);
  let memory = null;
  const base = {
    emscripten_notify_memory_growth: () => {},
    emscripten_resize_heap: (r) => {
      const o = memory ? memory.buffer.byteLength : 0;
      const pages = Math.max(1, Math.ceil((r - o) / 65536));
      try { memory.grow(pages); return 1; } catch { return 0; }
    },
    clock_time_get: (_c, _p, pt) => {
      if (memory && pt) new DataView(memory.buffer).setBigUint64(pt, 0n, true);
      return 0;
    },
  };
  const proxy = new Proxy(base, { get: (t, p) => (p in t ? t[p] : () => 0) });
  const mod = await WebAssembly.compile(bytes);
  const imports = { env: proxy, wasi_snapshot_preview1: proxy, a: proxy };
  for (const imp of WebAssembly.Module.imports(mod)) {
    if (!(imp.module in imports)) imports[imp.module] = proxy;
  }
  const inst = await WebAssembly.instantiate(mod, imports);
  const w = inst.exports;
  memory = w.memory;
  if (w.__wasm_call_ctors) w.__wasm_call_ctors();
  else w._initialize?.();
  return w;
}

function writeCStr(w, str) {
  const ptr = w.malloc(str.length + 1);
  const u8 = new Uint8Array(w.memory.buffer);
  for (let i = 0; i < str.length; ++i) u8[ptr + i] = str.charCodeAt(i) & 0xff;
  u8[ptr + str.length] = 0;
  return ptr;
}

function readCStr(w, ptr) {
  const u8 = new Uint8Array(w.memory.buffer);
  let end = ptr;
  while (end < u8.length && u8[end] !== 0) ++end;
  return Buffer.from(u8.subarray(ptr, end)).toString('utf8');
}

function goertzelMag2(samples, freq, sr) {
  const coeff = 2 * Math.cos(2 * Math.PI * freq / sr);
  let s1 = 0, s2 = 0;
  for (let i = 0; i < samples.length; ++i) {
    const s0 = samples[i] + coeff * s1 - s2;
    s2 = s1; s1 = s0;
  }
  return s1 * s1 + s2 * s2 - coeff * s1 * s2;
}

function peakHz(samples, sr, lo, hi, step) {
  let best = lo, power = -1;
  for (let f = lo; f <= hi; f += step) {
    const p = goertzelMag2(samples, f, sr);
    if (p > power) { power = p; best = f; }
  }
  return best;
}

function measureFundamentalHz(w, tunePerNoteCents) {
  const h = w.abd_wasm_create(48000, 128);
  const state = {
    params: {
      oscAFreq: 63.5, oscAFreqMode: 1, oscASaw: 1, oscATri: 0, oscARect: 0, oscALevel: 127, oscBLevel: 0, noiseAmount: 0,
      filterCutoff: 80, filterResonance: 0, filterEnvAmount: 63.5, filterKeyTrack: 0,
      ampAttack: 0, ampDecay: 32, ampSustain: 127, ampRelease: 0, masterTune: 63.5, transpose: 0,
      voiceSpread: 0, vintage: 0, vintageX: 0, unison: 0, lfoAmount: 0, glideAmount: 0, arpMode: 0,
    },
    tunePerNoteCents,
  };
  const ptr = writeCStr(w, JSON.stringify(state));
  expect(w.abd_wasm_set_state_json(h, ptr)).toBe(1);
  w.free(ptr);
  w.abd_wasm_note_on(h, 61, 0.9);
  const n = 128, outL = w.malloc(n * 4), outR = w.malloc(n * 4), samples = [];
  let smp = 0;
  for (let b = 0; b < 300; ++b) {
    w.abd_wasm_process(h, outL, outR, n);
    const f32 = new Float32Array(w.memory.buffer);
    for (let i = 0; i < n; ++i, ++smp) if (smp > 4800) samples.push(f32[(outL >> 2) + i]);
  }
  w.free(outL); w.free(outR); w.abd_wasm_destroy(h);
  const coarse = peakHz(samples, 48000, 180, 420, 1.5);
  return peakHz(samples, 48000, coarse - 1.5, coarse + 1.5, 0.04);
}

function measurePwDepth(w, shape) {
  const h = w.abd_wasm_create(48000, 512);
  const params = [[1,127],[4,0],[8,0],[9,0],[11,1],[17,127],[18,0],[19,64],[25,0],[36,0],[39,63.5],[40,44.45],[44,shape],[45,1],[46,4],[57,0]];
  for (const [id, value] of params) w.abd_wasm_set_param(h, id, value);
  w.abd_wasm_note_on(h, 60, 1.0);
  const n = 512, outL = w.malloc(n * 4), outR = w.malloc(n * 4);
  const rises = [], falls = [];
  let prev = 0, smp = 0;
  for (let b = 0; b < 150; ++b) {
    w.abd_wasm_process(h, outL, outR, n);
    const f32 = new Float32Array(w.memory.buffer);
    for (let i = 0; i < n; ++i, ++smp) {
      const v = f32[(outL >> 2) + i];
      if (v === 0) continue;
      if (prev < 0 && v > 0) rises.push(smp); else if (prev > 0 && v < 0) falls.push(smp);
      prev = v > 0 ? 1 : -1;
    }
  }
  w.free(outL); w.free(outR); w.abd_wasm_destroy(h);
  const ds = [];
  let j = 0;
  for (let i = 1; i < rises.length; ++i) {
    if (rises[i - 1] < 4800) continue;
    while (j < falls.length && falls[j] <= rises[i - 1]) ++j;
    if (j < falls.length && falls[j] < rises[i]) ds.push((falls[j] - rises[i - 1]) / (rises[i] - rises[i - 1]));
  }
  if (!ds.length) return NaN;
  const mean = ds.reduce((a, b) => a + b, 0) / ds.length;
  return Math.sqrt(ds.reduce((a, b) => a + (b - mean) ** 2, 0) / ds.length);
}

describe('ABDPro008 WASM DSP Parity', () => {
  it('loads abdpro008_dsp.wasm, renders finite audio, round-trips state JSON, and is deterministic', async () => {
    expect(fs.existsSync(WASM_PATH)).toBe(true);
    const w = await loadWasmEngine();
    const h1 = w.abd_wasm_create(48000, 128);
    const h2 = w.abd_wasm_create(48000, 128);
    expect(h1).toBeGreaterThan(0);
    expect(w.abd_wasm_param_count(h1)).toBe(83);

    // Program change to preset 1 (Prophet Brass)
    const midiPtr = w.malloc(4);
    new Uint8Array(w.memory.buffer).set([0xc0, 1], midiPtr);
    w.abd_wasm_handle_raw_midi(h1, midiPtr, 2);
    w.abd_wasm_handle_raw_midi(h2, midiPtr, 2);
    w.free(midiPtr);

    w.abd_wasm_note_on(h1, 60, 0.9);
    w.abd_wasm_note_on(h2, 60, 0.9);

    const n = 128;
    const outL1 = w.malloc(n * 4);
    const outR1 = w.malloc(n * 4);
    const outL2 = w.malloc(n * 4);
    const outR2 = w.malloc(n * 4);

    let sumSq = 0;
    let peak = 0;
    let maxAbsDiff = 0;
    for (let b = 0; b < 32; ++b) {
      w.abd_wasm_process(h1, outL1, outR1, n);
      w.abd_wasm_process(h2, outL2, outR2, n);
      const f32 = new Float32Array(w.memory.buffer);
      for (let i = 0; i < n; ++i) {
        const s1 = f32[(outL1 >> 2) + i];
        const s2 = f32[(outL2 >> 2) + i];
        expect(Number.isFinite(s1)).toBe(true);
        sumSq += s1 * s1;
        peak = Math.max(peak, Math.abs(s1));
        maxAbsDiff = Math.max(maxAbsDiff, Math.abs(s1 - s2));
      }
    }

    const rms = Math.sqrt(sumSq / (32 * n));
    expect(rms).toBeGreaterThan(0.01);
    expect(peak).toBeLessThanOrEqual(1.5);
    expect(maxAbsDiff).toBeLessThan(1e-6);

    // State JSON round-trip
    w.abd_wasm_set_param(h1, 17, 45.0);
    const stateJson = readCStr(w, w.abd_wasm_get_state_json(h1));
    const jsonPtr = writeCStr(w, stateJson);
    expect(w.abd_wasm_set_state_json(h2, jsonPtr)).toBe(1);
    w.free(jsonPtr);
    expect(w.abd_wasm_get_param(h2, 17)).toBeCloseTo(45.0, 3);

    w.free(outL1); w.free(outR1); w.free(outL2); w.free(outR2);
    w.abd_wasm_destroy(h1);
    w.abd_wasm_destroy(h2);
  });

  it('applies pro800-101-Meantone.syx micro-tuning deviations to WASM audio', async () => {
    const w = await loadWasmEngine();
    const syxPath = path.resolve(__dirname, '../DOCS/pro800-main/patches/pro800-101-Meantone.syx');
    const entries = parsePro008Syx(new Uint8Array(fs.readFileSync(syxPath)));
    expect(entries[0]?.name).toBe('Meantone');
    const tune = entries[0].params.tunePerNoteCents;
    const plainHz = measureFundamentalHz(w, new Array(12).fill(0));
    const meantoneHz = measureFundamentalHz(w, tune);
    const cents = 1200 * Math.log2(meantoneHz / plainHz);
    expect(plainHz).toBeGreaterThan(50);
    expect(cents).toBeGreaterThan(-26.5);
    expect(cents).toBeLessThan(-22.9);
  });

  it('applies LFO -> PW duty depth from lfoPwDepth LUT for triangle and noise', async () => {
    const w = await loadWasmEngine();
    const tri = measurePwDepth(w, 1);
    const noise = measurePwDepth(w, 4);
    expect(tri).toBeCloseTo(0.0727, 3);
    expect(noise).toBeCloseTo(0.0213, 3);
  });
});
