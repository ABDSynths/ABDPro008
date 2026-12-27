/**
 * ABDPro008 — bridge/pro008WasmTransport.js
 * Browser AudioWorklet + WASM transport wrapper (< 100 lines).
 */

import { BaseWasmAudioBridge } from '@abdsynths/shared/utils/wasm/BaseWasmAudioBridge.js';

export function createPro008WasmTransport({ win, onTelemetry, onScopeFrame, onStateJson, onReady } = {}) {
  const hasAudioCtx = Boolean(win?.AudioContext || win?.webkitAudioContext);
  const wasmBridge = hasAudioCtx
    ? new BaseWasmAudioBridge({
        win,
        processorName: 'pro008-wasm-processor',
        workletUrls: ['/wasm/pro008Worklet.js', './wasm/pro008Worklet.js'],
        wasmUrls: ['/wasm/abdpro008_dsp.wasm', './wasm/abdpro008_dsp.wasm'],
        autoUnlock: true,
      })
    : null;

  if (wasmBridge) {
    wasmBridge.onTelemetry((tel) => onTelemetry?.(tel));
    wasmBridge.onMessage((m) => {
      if (m?.type === 'STATE_JSON' && m.stateJson) onStateJson?.(m.stateJson);
      else if (m?.type === 'SCOPE_FRAME') onScopeFrame?.(m);
    });
    wasmBridge.onReady(() => {
      wasmBridge.post({ type: 'GET_STATE_JSON' });
      onReady?.();
    });
  }

  return {
    get isSupported() { return Boolean(wasmBridge); },
    async initAudio() {
      if (!wasmBridge) return false;
      return Boolean(await wasmBridge.initAudio());
    },
    setParam(key, value) {
      wasmBridge?.post({ type: 'SET_STATE_JSON', stateJson: JSON.stringify({ params: { [key]: value } }) });
    },
    setStateJson(stateJson) { wasmBridge?.post({ type: 'SET_STATE_JSON', stateJson }); },
    loadFactoryPreset(idx) {
      wasmBridge?.post({ type: 'RAW_MIDI', bytes: [0xc0, idx & 0x7f] });
      wasmBridge?.post({ type: 'GET_STATE_JSON' });
    },
    noteOn(note, vel) { wasmBridge?.post({ type: 'NOTE_ON', note, velocity: vel }); },
    noteOff(note) { wasmBridge?.post({ type: 'NOTE_OFF', note }); },
    allNotesOff() { wasmBridge?.post({ type: 'ALL_NOTES_OFF' }); },
    setPitchBend(v) {
      const v14 = Math.max(0, Math.min(16383, Math.round((Number(v) || 0) * 8191 + 8192)));
      wasmBridge?.post({ type: 'RAW_MIDI', bytes: [0xe0, v14 & 0x7f, (v14 >> 7) & 0x7f] });
    },
    setModWheel(v) {
      const val = Math.max(0, Math.min(127, Math.round((Number(v) || 0) * 127)));
      wasmBridge?.post({ type: 'RAW_MIDI', bytes: [0xb0, 1, val] });
    },
    setSustainPedal(d) {
      wasmBridge?.post({ type: 'RAW_MIDI', bytes: [0xb0, 64, d ? 127 : 0] });
    },
    forwardMidiClock(data) {
      const b = Array.from(data || []);
      if (b.length === 1 && (b[0] === 0xf8 || (b[0] >= 0xfa && b[0] <= 0xfc))) wasmBridge?.post({ type: 'RAW_MIDI', bytes: b });
    },
    setDiagnosticProbe(opts = {}) {
      if (!wasmBridge) return false;
      if (opts.enabled) void wasmBridge.initAudio();
      wasmBridge.post({ type: 'SET_PROBE', ...opts });
      return true;
    },
    setScopeActive(active) { wasmBridge?.post({ type: 'SET_SCOPE_ACTIVE', active: Boolean(active) }); },
    destroy() { wasmBridge?.dispose?.(); },
  };
}
