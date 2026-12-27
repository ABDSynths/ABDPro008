import { describe, expect, it, vi, afterEach } from 'vitest';
import { createPro008Bridge } from './Pro008Bridge.js';

const hoisted = vi.hoisted(() => ({ posts: [] }));
vi.mock('@abdsynths/shared/utils/wasm/BaseWasmAudioBridge.js', () => ({
  BaseWasmAudioBridge: class {
    constructor() { this.post = (msg) => hoisted.posts.push(msg); }
    onTelemetry() {} onMessage() {} onReady() {} dispose() {}
  },
}));

function createMockNativeWin() {
  const listeners = new Map();
  const nativeBridge = {
    isNative: true,
    setParameter: vi.fn(),
    beginGesture: vi.fn(),
    endGesture: vi.fn(),
    post: vi.fn(),
    call: vi.fn(async () => JSON.stringify({ schemaVersion: 1, presetName: 'Init Saw', params: { filterCutoff: 112 } })),
    getAudioMidiDevices: vi.fn(async () => ({ isStandalone: true, audioDevices: [{ index: 0, name: 'Speakers' }], midiInputPorts: [] })),
    setAudioMidiSettings: vi.fn(async () => ({ ok: true })),
    on: vi.fn((ev, fn) => {
      if (!listeners.has(ev)) listeners.set(ev, new Set());
      listeners.get(ev).add(fn);
      return () => listeners.get(ev)?.delete(fn);
    }),
  };
  return { win: { __ABD_BRIDGE__: nativeBridge }, nativeBridge, listeners };
}

describe('Pro008Bridge (native CHOC host)', () => {
  it('routes setParam, noteOn, noteOff, audio/midi RPCs, and destroy to __ABD_BRIDGE__', async () => {
    const { win, nativeBridge } = createMockNativeWin();
    const bridge = createPro008Bridge({ win });
    expect(bridge.isNative).toBe(true);

    bridge.setParam('filterCutoff', 74);
    expect(nativeBridge.setParameter).toHaveBeenCalledWith('filterCutoff', 74);

    bridge.noteOn(60, 0.9);
    expect(nativeBridge.post).toHaveBeenCalledWith({ type: 'NOTE_ON', note: 60, velocity: 0.9 });

    bridge.noteOn(64, 100);
    expect(nativeBridge.post).toHaveBeenCalledWith({ type: 'NOTE_ON', note: 64, velocity: 100 / 127 });

    bridge.noteOff(60);
    expect(nativeBridge.post).toHaveBeenCalledWith({ type: 'NOTE_OFF', note: 60 });

    const devs = await bridge.getAudioMidiDevices();
    expect(devs.audioDevices[0].name).toBe('Speakers');
    expect(nativeBridge.getAudioMidiDevices).toHaveBeenCalledTimes(1);

    const res = await bridge.setAudioMidiSettings({ sampleRate: 48000 });
    expect(res.ok).toBe(true);
    expect(nativeBridge.setAudioMidiSettings).toHaveBeenCalledWith({ sampleRate: 48000 });

    bridge.destroy();
  });

  it('keeps lfoDest bits authoritative and legacy lfoOscTarget aligned', () => {
    const { win } = createMockNativeWin();
    const bridge = createPro008Bridge({ win });
    bridge.setParam('lfoDest', 1); // Freq only: no oscillator routing.
    expect(bridge.getParam('lfoDest')).toBe(1);
    expect(bridge.getParam('lfoOscTarget')).toBe(0);
    bridge.setParam('lfoDest', 9); // Freq + Osc A only.
    expect(bridge.getParam('lfoOscTarget')).toBe(1);
    bridge.setParam('lfoDest', 1); // Turn Osc A off: must not restore A+B.
    expect(bridge.getParam('lfoDest')).toBe(1);
    expect(bridge.getParam('lfoOscTarget')).toBe(0);
    bridge.setParam('lfoDest', 25); // A+B.
    expect(bridge.getParam('lfoOscTarget')).toBe(0);
    bridge.setParam('lfoOscTarget', 2); // Legacy B-only writes bit 16.
    expect(bridge.getParam('lfoDest')).toBe(17);
    expect(bridge.getParam('lfoOscTarget')).toBe(2);
    bridge.setParam('lfoDest', 65); // bit 64 (VCA): dato conservado, sin ruta audible.
    expect(bridge.getParam('lfoDest')).toBe(65);
    expect(bridge.getParam('lfoOscTarget')).toBe(0);
    bridge.setParam('lfoOscTarget', 1); // conserva bit 64 al fijar Osc A.
    expect(bridge.getParam('lfoDest')).toBe(73);
    bridge.setParam('lfoDest', 65);
    expect(bridge.getParam('lfoDest')).toBe(65);
    bridge.setParam('lfoDest', 200); // rango 0..127.
    expect(bridge.getParam('lfoDest')).toBe(127);
    bridge.destroy();
  });
});

describe('Pro008Bridge (WebMIDI clock forwarding)', () => {
  afterEach(() => { vi.unstubAllGlobals(); hoisted.posts.length = 0; });

  it('forwards 0xF8, 0xFA, 0xFB and 0xFC from WebMIDI to the WASM engine as RAW_MIDI', async () => {
    let inputPort = null;
    const access = { inputs: new Map([['in1', (inputPort = { id: 'in1', name: 'Clock In', onmidimessage: null })]]), outputs: new Map() };
    vi.stubGlobal('navigator', { requestMIDIAccess: async () => access });
    const bridge = createPro008Bridge({ win: { AudioContext: function AudioContext() {} } });
    await new Promise((r) => setTimeout(r, 0));
    expect(typeof inputPort.onmidimessage).toBe('function');
    for (const status of [0xF8, 0xFA, 0xFB, 0xFC]) inputPort.onmidimessage({ data: new Uint8Array([status]) });
    expect(hoisted.posts).toEqual([
      { type: 'RAW_MIDI', bytes: [0xF8] },
      { type: 'RAW_MIDI', bytes: [0xFA] },
      { type: 'RAW_MIDI', bytes: [0xFB] },
      { type: 'RAW_MIDI', bytes: [0xFC] },
    ]);
    bridge.destroy();
  });
});
