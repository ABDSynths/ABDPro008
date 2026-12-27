/**
 * ABDPro008 — bridge/Pro008Bridge.js
 * Dual-host bridge (PluginWrapper native CHOC/WebView2 + dev/browser fallback + WebMIDI).
 * Strictly < 200 lines.
 */

import { createWebMidiService, createWebViewBridgeClient, detectHostKind } from '@abdsynths/shared/utils';
import { bytesToBase64, base64ToBytes } from '@abdsynths/bank-manager-workspace';
import { PRO008_FACTORY_PRESETS, PRO008_PARAM_SPECS } from '../panel/pro008ParamSpecs.js';
import { buildPro008Syx, parsePro008Syx } from '../bank/pro008SyxCodec.js';
import { attachPro008BrowserMethods } from '../bank/pro008SyxBankStore.js';
import { attachPro008ToolsMethods } from './pro008ToolsBridge.js';
import { createPro008WasmTransport } from './pro008WasmTransport.js';

export class Pro008Bridge {
  constructor(options = {}) {
    this.win = options.win !== undefined ? options.win : (typeof window !== 'undefined' ? window : null);
    this.hostKind = detectHostKind(this.win);
    this.isNative = this.hostKind !== 'wasm';
    this.ready = this.isNative;
    this.state = {};
    this.presetName = PRO008_FACTORY_PRESETS[0];
    this.listeners = new Set(); this.statusListeners = new Set();
    this.telemetryListeners = new Set(); this.midiActivityListeners = new Set();
    this.lastStatus = this.isNative ? ['ready', 'Native'] : ['ready', 'UI Dev']; this.destroyed = false;

    for (const sp of PRO008_PARAM_SPECS) this.state[sp.key] = sp.defaultValue ?? 0;
    this.nativeClient = this.isNative ? createWebViewBridgeClient({ win: this.win, guardOrphanGestures: true }) : null;
    this.wasmTransport = !this.isNative ? createPro008WasmTransport({
      win: this.win,
      onTelemetry: (tel) => this.telemetryListeners.forEach((cb) => cb(tel)),
      onScopeFrame: (frame) => this.scopeListeners?.forEach((cb) => cb(frame)),
      onStateJson: (sj) => this._applyStateJson(sj),
      onReady: () => { this.lastStatus = ['ready', 'WASM']; this.statusListeners.forEach((cb) => cb('ready', 'WASM')); },
    }) : null;
    this.webMidi = this.isNative ? null : createWebMidiService({ sysex: true });
    this._unsubs = [];
    attachPro008BrowserMethods(this);
    attachPro008ToolsMethods(this);
    this._wireTransports();
    if (this.isNative) void this._pullHostState();
  }

  _wireTransports() {
    if (this.nativeClient) {
      this._unsubs.push(this.nativeClient.onMessage((msg) => this._onHostMessage(msg)));
      const u = this.win?.__ABD_BRIDGE__?.on?.('onMidiIn', (p) => this.midiActivityListeners.forEach((cb) => cb({ kind: 'midi', data: p?.data || p })));
      if (typeof u === 'function') this._unsubs.push(u);
      return;
    }
    if (this.webMidi?.isSupported) {
      this._unsubs.push(this.webMidi.onMidiInput((_port, data) => {
        this.wasmTransport?.forwardMidiClock?.(data); this.midiActivityListeners.forEach((cb) => cb({ kind: 'midi', data }));
      }));
      void this.webMidi.init();
    }
  }

  async _pullHostState() {
    try {
      const raw = await this.nativeClient?.call?.('getStateJson', {});
      if (raw && !this.destroyed) this._applyStateJson(typeof raw === 'string' ? raw : JSON.stringify(raw));
    } catch { /* keep defaults */ }
  }

  _onHostMessage(msg) {
    const type = msg?.type || '';
    const p = msg?.payload ?? msg;
    if ((type === 'onParamChanged' || type === 'onParameterChanged') && p) {
      const k = p.key || p.id;
      const v = Number(p.value);
      if (k && Number.isFinite(v)) { this.state[k] = v; this._emitState({ key: k, value: v }); }
    } else if (type === 'onStateRestored' && p) {
      this._applyStateJson(typeof p === 'string' ? p : JSON.stringify(p));
    } else if (type === 'onTelemetry' && p) {
      this.telemetryListeners.forEach((cb) => cb(p));
    }
  }

  _applyStateJson(jsonText) {
    try {
      const parsed = JSON.parse(jsonText);
      const src = parsed?.params && typeof parsed.params === 'object' ? parsed.params : parsed;
      for (const sp of PRO008_PARAM_SPECS) { if (src && Number.isFinite(Number(src[sp.key]))) this.state[sp.key] = Number(src[sp.key]); }
      if (parsed?.fxRack && typeof parsed.fxRack === 'object') Object.assign(this.fxRackState, parsed.fxRack);
      if (parsed?.presetName) this.presetName = String(parsed.presetName);
      this._applyStateExtrasFromJson?.(parsed);
      this._emitState();
    } catch { /* ignore malformed json */ }
  }
  _emitState(meta = null) { const snap = { ...this.state, presetName: this.presetName, fxRack: this.fxRackState, chordNotes: [...(this.chordNotes || [])], tunePerNoteCents: [...(this.tunePerNoteCents || [])] }; this.listeners.forEach((cb) => cb(snap, meta)); }

  beginGesture(key) { this.nativeClient?.beginGesture?.(key); }
  endGesture(key) { this.nativeClient?.endGesture?.(key); }
  getState() { return { ...this.state, chordNotes: [...(this.chordNotes || [])], tunePerNoteCents: [...(this.tunePerNoteCents || [])] }; }
  getPresetName() { return this.presetName; }
  setPresetName(name) { this.presetName = String(name || 'Init Saw'); this._emitState(); }
  listFactoryPresets() { return [...PRO008_FACTORY_PRESETS]; }
  getDescriptor() { return { typeId: 'pro800_synth', displayName: 'ABDPro008 (Behringer Pro-800)', name: 'ABDPro008', supportsDrumMode: false, supportsBankArchives: true, libraryMode: 'sysex', bankFormats: ['.syx'] }; }
  getCoverUrl() { return './assets/models/thumbs/abd-pro008.webp'; }
  getParam(key) { return this.state[key] ?? 0; }
  setParam(key, value) { let v = Number(value); if (!Number.isFinite(v)) return; if (key === 'lfoDest') { v = Math.max(0, Math.min(127, Math.round(v))); this.state.lfoDest = v; this.state.lfoOscTarget = ((v & 24) === 8) ? 1 : (((v & 24) === 16) ? 2 : 0); } else if (key === 'lfoOscTarget') { v = Math.max(0, Math.min(2, Math.round(v))); this.state.lfoOscTarget = v; this.state.lfoDest = ((Number(this.state.lfoDest) || 0) & ~24) | (v === 0 ? 24 : (v === 1 ? 8 : 16)); } else this.state[key] = v; this.nativeClient ? this.nativeClient.setParameter?.(key, v) : this.wasmTransport?.setParam(key, v); this._emitState({ key, value: v }); }

  loadFactoryPreset(index) {
    const idx = Math.max(0, Math.min(PRO008_FACTORY_PRESETS.length - 1, Number(index) || 0));
    this.presetName = PRO008_FACTORY_PRESETS[idx];
    if (this.nativeClient) {
      void this.nativeClient.call?.('loadFactoryPreset', { index: idx }).then((raw) => {
        if (raw && !this.destroyed) this._applyStateJson(typeof raw === 'string' ? raw : JSON.stringify(raw));
      });
    } else {
      this.wasmTransport?.loadFactoryPreset(idx);
      this._emitState();
    }
  }

  getStateJson() {
    return JSON.stringify({ schemaVersion: 1, typeId: 'pro800_synth', presetName: this.presetName, params: this.state, fxRack: this.fxRackState, chordNotes: this.chordNotes || [], tunePerNoteCents: this.tunePerNoteCents || [] });
  }
  setEngineStateJson(jsonText) {
    this._applyStateJson(jsonText);
    if (this.nativeClient) void this.nativeClient.call?.('setStateJson', { stateJson: jsonText });
    else this.wasmTransport?.setStateJson(jsonText);
  }

  async importSyxBytes(bytes, slotIndex = 0) {
    const raw = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes || []);
    if (this.nativeClient?.call) {
      const res = await this.nativeClient.call('importSyxBase64', { base64: bytesToBase64(raw), slotIndex }).catch(() => null);
      if (res?.ok && res?.state) {
        this._applyStateJson(typeof res.state === 'string' ? res.state : JSON.stringify(res.state));
        return { ok: true, count: res.count || 1, presetName: res.presetName || this.presetName };
      }
      return { ok: false };
    }
    const entries = parsePro008Syx(raw);
    if (!entries.length) return { ok: false };
    const chosen = entries[Math.max(0, Math.min(entries.length - 1, slotIndex))];
    this._applyStateExtrasFromJson?.(chosen.params);
    const { chordNotes: _chordNotes, tunePerNoteCents: _tunePerNoteCents, ...syxParams } = chosen.params;
    Object.assign(this.state, syxParams);
    this.presetName = chosen.name;
    this._emitState(); this.wasmTransport?.setStateJson?.(this.getStateJson());
    return { ok: true, count: entries.length, presetName: chosen.name };
  }

  async exportPatchSyxBytes(slot = 0) {
    if (this.nativeClient?.call) {
      const res = await this.nativeClient.call('exportPatchSyxBase64', { slot }).catch(() => null);
      if (res?.ok && res?.base64) return { ok: true, bytes: base64ToBytes(res.base64), presetName: res.presetName || this.presetName };
    }
    return { ok: true, bytes: buildPro008Syx(this.state, this.presetName, slot), presetName: this.presetName };
  }

  noteOn(note, vel = 0.8) {
    const n = Math.max(0, Math.min(127, Math.round(Number(note) || 0)));
    const rv = Number(vel ?? 0.8), v = rv > 1 ? Math.min(1, rv / 127) : Math.max(0, rv);
    this.nativeClient ? this.nativeClient.send?.({ type: 'NOTE_ON', note: n, velocity: v }) : this.wasmTransport?.noteOn(n, v);
    this.midiActivityListeners.forEach((cb) => cb({ kind: 'noteOn', note: n, velocity: v }));
  }
  noteOff(note) { const n = Math.max(0, Math.min(127, Math.round(Number(note) || 0))); this.nativeClient ? this.nativeClient.send?.({ type: 'NOTE_OFF', note: n }) : this.wasmTransport?.noteOff(n); }
  auditionNote(note = 60, vel = 0.85, durMs = 260) { this.noteOn(note, vel); setTimeout(() => this.noteOff(note), durMs); }
  allNotesOff() { this.nativeClient ? this.nativeClient.call?.('allNotesOff', {}) : this.wasmTransport?.allNotesOff(); }
  setPitchBend(v) { this.nativeClient ? this.nativeClient.call?.('setPitchBend', { value: Number(v) || 0 }) : this.wasmTransport?.setPitchBend(v); }
  setModWheel(v) { this.nativeClient ? this.nativeClient.call?.('setModWheel', { value: Number(v) || 0 }) : this.wasmTransport?.setModWheel(v); }
  setSustainPedal(down) { this.nativeClient ? this.nativeClient.call?.('setSustainPedal', { down: Boolean(down) }) : this.wasmTransport?.setSustainPedal(down); }
  setDiagnosticProbe(opts = {}) { return this.nativeClient ? this.nativeClient.call?.('setDiagnosticProbe', opts) : Promise.resolve({ ok: Boolean(this.wasmTransport?.setDiagnosticProbe(opts)) }); }

  async initAudio() {
    const ok = (!this.isNative && this.wasmTransport?.isSupported) ? await this.wasmTransport.initAudio() : true;
    const detail = this.isNative ? 'Native' : (this.wasmTransport?.isSupported ? (ok ? 'WASM' : 'UI Dev') : 'UI Dev');
    this.ready = ok;
    this.lastStatus = [ok ? 'ready' : 'error', detail];
    this.statusListeners.forEach((cb) => cb(this.lastStatus[0], detail));
    return ok;
  }

  async getAudioMidiDevices() {
    if (this.win?.__ABD_BRIDGE__?.getAudioMidiDevices) return this.win.__ABD_BRIDGE__.getAudioMidiDevices().catch(() => null);
    if (this.nativeClient?.call) return this.nativeClient.call('getAudioMidiDevices', {}).catch(() => null);
    return { isStandalone: true, audioDevices: [], currentAudioDevice: 0, sampleRates: [44100, 48000], currentSampleRate: 48000, bufferSizes: [128, 256, 512], currentBufferSize: 256, midiInputPorts: [] };
  }
  async setAudioMidiSettings(cfg) { return this.win?.__ABD_BRIDGE__?.setAudioMidiSettings ? this.win.__ABD_BRIDGE__.setAudioMidiSettings(cfg) : (this.nativeClient?.call ? this.nativeClient.call('setAudioMidiSettings', cfg) : { ok: true }); }

  onStateChange(cb) { this.listeners.add(cb); return () => this.listeners.delete(cb); }
  onAudioStatus(cb) { this.statusListeners.add(cb); cb(this.lastStatus[0], this.lastStatus[1]); return () => this.statusListeners.delete(cb); }
  onTelemetry(cb) { this.telemetryListeners.add(cb); return () => this.telemetryListeners.delete(cb); }
  onMidiActivity(cb) { this.midiActivityListeners.add(cb); return () => this.midiActivityListeners.delete(cb); }

  destroy() {
    this.destroyed = true;
    this._unsubs.forEach((u) => u?.());
    [this.listeners, this.statusListeners, this.telemetryListeners, this.midiActivityListeners, this.scopeListeners].forEach((s) => s?.clear());
    this.nativeClient?.dispose?.(); this.wasmTransport?.destroy?.(); this.webMidi?.destroy?.();
  }
}

export function createPro008Bridge(options = {}) { return new Pro008Bridge(options); }
