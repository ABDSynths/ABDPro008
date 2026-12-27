import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';

const WASM_PATH = path.resolve(__dirname, '..', 'WebUI', 'public', 'wasm', 'abdpro008_dsp.wasm');
const WORKLET_PATH = path.resolve(__dirname, '..', 'WebUI', 'src', 'wasm', 'pro008Worklet.js');

class FakePort {
  constructor() { this.messages = []; this.onmessage = null; }
  postMessage(message) { this.messages.push(message); }
}

class FakeAudioWorkletProcessor {
  constructor() { this.port = new FakePort(); }
}

function loadProcessorClass() {
  let registered = null;
  const source = fs.readFileSync(WORKLET_PATH, 'utf8');
  const factory = new Function('AudioWorkletProcessor', 'registerProcessor', 'currentTime', `${source}\nreturn Pro008WorkletProcessor;`);
  factory(FakeAudioWorkletProcessor, (name, cls) => { registered = { name, cls }; }, 0);
  expect(registered?.name).toBe('pro008-wasm-processor');
  return registered.cls;
}

async function createProcessor() {
  const Processor = loadProcessorClass();
  const proc = new Processor();
  await proc.initWasm(fs.readFileSync(WASM_PATH), 48000);
  expect(proc.port.messages.some((m) => m.type === 'WASM_READY')).toBe(true);
  return proc;
}

const outL = new Float32Array(128);
const outR = new Float32Array(128);
const runBlocks = (proc, count = 10) => {
  for (let i = 0; i < count; ++i) proc.process([], [[outL, outR]]);
};
const lastTelemetry = (proc) => [...proc.port.messages].reverse().find((m) => m.type === 'TELEMETRY');
const setParams = (proc, params) => proc.handleMessage({ type: 'SET_STATE_JSON', stateJson: JSON.stringify({ params }) });

describe('ABDPro008 WASM worklet sync telemetry', () => {
  it('reads abd_wasm_get_telemetry_json and posts syncSource and MIDI clock state', async () => {
    const proc = await createProcessor();

    runBlocks(proc);
    expect(lastTelemetry(proc)).toMatchObject({
      type: 'TELEMETRY', syncSource: 1, bpmLocked: false, midiClockRunning: false,
    });
    expect(typeof lastTelemetry(proc).bpm).toBe('number');

    setParams(proc, { syncSource: 0 });
    runBlocks(proc);
    expect(lastTelemetry(proc)).toMatchObject({
      syncSource: 0, bpmLocked: true, midiClockRunning: false,
    });

    setParams(proc, { syncSource: 2 });
    runBlocks(proc);
    expect(lastTelemetry(proc)).toMatchObject({
      syncSource: 2, bpmLocked: false, midiClockRunning: false,
    });

    proc.handleMessage({ type: 'RAW_MIDI', bytes: [0xfa] });
    runBlocks(proc);
    expect(lastTelemetry(proc)).toMatchObject({
      syncSource: 2, midiClockRunning: true,
    });

    for (let i = 0; i < 8; ++i) {
      proc.handleMessage({ type: 'RAW_MIDI', bytes: [0xf8] });
      runBlocks(proc, 8);
    }
    runBlocks(proc);
    expect(lastTelemetry(proc)).toMatchObject({
      syncSource: 2, midiClockRunning: true, bpmLocked: true,
    });
    expect(lastTelemetry(proc).bpm).toBeGreaterThan(100);
    expect(lastTelemetry(proc).bpm).toBeLessThan(130);

    proc.handleMessage({ type: 'RAW_MIDI', bytes: [0xfc] });
    runBlocks(proc);
    expect(lastTelemetry(proc)).toMatchObject({
      syncSource: 2, midiClockRunning: false,
    });
  });
});
