/**
 * ABDPro008 — bridge/pro008ToolsBridge.js
 * Scope telemetry, GrooveArpeggiator & 4-bay Polymorphic FX Chassis bridge helpers (< 200 lines).
 */

export const DEFAULT_CHORD_NOTES = [0, 255, 255, 255, 255, 255, 255, 255];
export const DEFAULT_TUNE_CENTS = new Array(12).fill(0);
export const PRO008_FX_SLOT_COUNT = 4;
export function normalizeTuneCents(input) {
  const src = Array.isArray(input) ? input : (Array.isArray(input?.tunePerNoteCents) ? input.tunePerNoteCents : []);
  const out = DEFAULT_TUNE_CENTS.slice();
  for (let i = 0; i < 12 && i < src.length; i += 1) {
    const n = Number(src[i]);
    if (Number.isFinite(n)) out[i] = Math.round(Math.max(-100, Math.min(100, n)) * 100) / 100;
  }
  return out;
}
export function normalizeChordNotes(input) {
  const src = Array.isArray(input) ? input : (Array.isArray(input?.chordNotes) ? input.chordNotes : []);
  const out = [255, 255, 255, 255, 255, 255, 255, 255];
  for (let i = 0; i < 8 && i < src.length; i += 1) {
    const n = Number(src[i]);
    out[i] = Number.isFinite(n) && n >= 0 && n <= 127 ? Math.round(n) : 255;
  }
  return out;
}
export function createEmptyFxSlot(i = 0) {
  return {
    slot: i, engine: 0, algoId: '', name: '', bypass: false, duck: false, duckAmount: 0.6,
    p1: 0.5, p2: 0.5, mix: 1, chainTarget: -1, presetIdx: 0, params: {},
  };
}

export function createDefaultFxSlots(count = PRO008_FX_SLOT_COUNT) {
  return Array.from({ length: count }, (_, i) => createEmptyFxSlot(i));
}

export function createDefaultFxRackState() {
  return {
    topology: 1,
    slotCount: PRO008_FX_SLOT_COUNT,
    slots: createDefaultFxSlots(),
    busMutes: [false, false, false, false],
    algoIds: ['bypass', 'bypass', 'bypass', 'bypass'],
    presetIdxs: [0, 0, 0, 0],
    returns: [0.35, 0.35, 0.30, 0.20],
    gates: [0, 0, 0, 0],
    sendTargets: [0, 1, 2, 3],
    tempoSync: true,
    limiterEnabled: true,
    limiterCeilingDb: -0.3,
  };
}

export function normalizeFxSlots(fx = {}) {
  const src = Array.isArray(fx.slots) ? fx.slots : [];
  const ids = Array.isArray(fx.algoIds) ? fx.algoIds : [];
  const mutes = Array.isArray(fx.busMutes) ? fx.busMutes : [];
  const presets = Array.isArray(fx.presetIdxs) ? fx.presetIdxs : [];
  return Array.from({ length: PRO008_FX_SLOT_COUNT }, (_, i) => {
    const base = createEmptyFxSlot(i);
    const raw = (src[i] && typeof src[i] === 'object') ? src[i] : {};
    const algoId = String(raw.algoId || ids[i] || '');
    const engine = Number(raw.engine ?? 0) || 0;
    if (!algoId || algoId === 'bypass' || (!engine && !raw.algoId)) return base;
    return {
      ...base, ...raw, slot: i, engine: engine || 1, algoId,
      name: String(raw.name || algoId), bypass: Boolean(raw.bypass ?? mutes[i] ?? false),
      chainTarget: Number(raw.chainTarget ?? raw.chain ?? -1),
      presetIdx: Number(raw.presetIdx ?? presets[i] ?? 0) || 0,
      params: raw.params && typeof raw.params === 'object' ? { ...raw.params } : {},
    };
  });
}
function fxStateWithSlots(fx, slots, extra = {}) {
  const clean = slots.map((s, i) => ({
    ...createEmptyFxSlot(i), ...s, slot: i,
    engine: s.engine ? Number(s.engine) || 1 : 0,
    algoId: s.engine ? String(s.algoId || '') : '',
    name: s.engine ? String(s.name || s.algoId || '') : '',
    bypass: Boolean(s.bypass), params: { ...(s.params || {}) },
  }));
  return {
    ...fx, ...extra, slotCount: PRO008_FX_SLOT_COUNT, slots: clean,
    algoIds: clean.map((s) => (s.engine ? s.algoId : 'bypass')),
    busMutes: clean.map((s) => Boolean(s.bypass)),
    presetIdxs: clean.map((s) => Number(s.presetIdx) || 0),
  };
}
function syncSlotDerived(slot, key, value) {
  slot.params = { ...(slot.params || {}), [key]: value };
  if (['rate', 'decay', 'time', 'drive', 'p1'].includes(key)) slot.p1 = value;
  if (['intensity', 'fb', 'tone', 'p2'].includes(key)) slot.p2 = value;
  if (key === 'mix') slot.mix = value;
}

export function attachPro008ToolsMethods(bridge) {
  bridge.scopeListeners = new Set();
  bridge.fxRackState = createDefaultFxRackState();
  bridge.chordNotes = DEFAULT_CHORD_NOTES.slice();
  bridge.getChordNotes = () => bridge.chordNotes.slice();
  bridge.tunePerNoteCents = DEFAULT_TUNE_CENTS.slice();
  bridge.getMicroTuning = () => bridge.tunePerNoteCents.slice();
  bridge._applyChordStateFromJson = (src) => {
    const arr = Array.isArray(src?.chordNotes) ? src.chordNotes : (Array.isArray(src?.params?.chordNotes) ? src.params.chordNotes : null);
    if (arr) bridge.chordNotes = normalizeChordNotes(arr);
  };
  bridge._applyStateExtrasFromJson = (src) => {
    bridge._applyChordStateFromJson(src);
    const arr = Array.isArray(src?.tunePerNoteCents) ? src.tunePerNoteCents : (Array.isArray(src?.params?.tunePerNoteCents) ? src.params.tunePerNoteCents : null);
    if (arr) bridge.tunePerNoteCents = normalizeTuneCents(arr);
  };
  bridge.setMicroTuning = (cents) => {
    const normalized = normalizeTuneCents(cents);
    bridge.tunePerNoteCents = normalized;
    if (bridge.nativeClient?.call) void bridge.nativeClient.call('setMicroTuning', { tunePerNoteCents: normalized }).catch(() => null);
    else bridge.wasmTransport?.setStateJson?.(JSON.stringify({ tunePerNoteCents: normalized }));
    bridge._emitState?.();
    return Promise.resolve({ ok: true, tunePerNoteCents: normalized.slice() });
  };
  bridge.setChordMemory = (notes) => {
    const normalized = normalizeChordNotes(notes);
    bridge.chordNotes = normalized;
    if (bridge.nativeClient?.call) void bridge.nativeClient.call('setChordMemory', { chordNotes: normalized }).catch(() => null);
    else bridge.wasmTransport?.setStateJson?.(JSON.stringify({ chordNotes: normalized }));
    bridge._emitState?.();
    return Promise.resolve({ ok: true, chordNotes: normalized.slice() });
  };
  bridge.setScopeActive = (active) => {
    const on = Boolean(active);
    if (bridge.nativeClient?.call) return bridge.nativeClient.call('setScopeActive', { active: on }).catch(() => ({ ok: false }));
    bridge.wasmTransport?.setScopeActive?.(on);
    return Promise.resolve({ ok: true });
  };
  bridge.getScopeFrame = () => {
    if (bridge.nativeClient?.call) return bridge.nativeClient.call('getScopeFrame', {}).catch(() => null);
    return Promise.resolve(null);
  };
  bridge.onScopeFrame = (cb) => {
    if (typeof cb !== 'function') return () => {};
    bridge.scopeListeners.add(cb);
    return () => bridge.scopeListeners.delete(cb);
  };
  bridge.setArpConfig = (cfg = {}) => {
    if (bridge.nativeClient?.call) return bridge.nativeClient.call('setArpConfig', cfg).catch(() => ({ ok: false }));
    bridge.wasmTransport?.setStateJson?.(JSON.stringify({ arp: cfg }));
    return Promise.resolve({ ok: true });
  };
  bridge.setFxRackConfig = (cfg = {}) => {
    bridge.fxRackState = { ...bridge.fxRackState, ...cfg };
    if (bridge.nativeClient?.call) return bridge.nativeClient.call('setFxRack', bridge.fxRackState).catch(() => ({ ok: false }));
    bridge.wasmTransport?.setStateJson?.(JSON.stringify({ fxRack: bridge.fxRackState }));
    return Promise.resolve({ ok: true });
  };
  bridge.getRackSlots = () => normalizeFxSlots(bridge.fxRackState);
  bridge.getSendTargets = () => {
    const t = bridge.fxRackState?.sendTargets;
    return Array.isArray(t) && t.length >= PRO008_FX_SLOT_COUNT ? t.slice(0, PRO008_FX_SLOT_COUNT) : [0, 1, 2, 3];
  };
  bridge.getFxRackState = () => {
    if (bridge.nativeClient?.call) return bridge.nativeClient.call('getFxRackState', {}).catch(() => bridge.fxRackState);
    return Promise.resolve(bridge.fxRackState);
  };
  bridge.updateFxRackSlot = (slotIdx, patch = {}) => {
    if (slotIdx < 0 || slotIdx >= PRO008_FX_SLOT_COUNT) return Promise.resolve({ ok: false });
    const slots = normalizeFxSlots(bridge.fxRackState);
    const cur = slots[slotIdx];
    slots[slotIdx] = {
      ...cur, ...patch,
      params: patch.params ? { ...(cur.params || {}), ...patch.params } : cur.params,
    };
    return bridge.setFxRackConfig(fxStateWithSlots(bridge.fxRackState || {}, slots));
  };
  bridge.setFxRackTopology = (topology) => bridge.setFxRackConfig({ topology: Math.max(0, Math.min(4, Number(topology) || 0)) });
  bridge.setFxSlotParam = (slotIdx, key, value) => {
    if (slotIdx < 0 || slotIdx >= PRO008_FX_SLOT_COUNT || !key) return Promise.resolve({ ok: false });
    const val = Number(value);
    if (!Number.isFinite(val)) return Promise.resolve({ ok: false });
    const slots = normalizeFxSlots(bridge.fxRackState);
    syncSlotDerived(slots[slotIdx], String(key), val);
    bridge.fxRackState = fxStateWithSlots(bridge.fxRackState || {}, slots);
    if (bridge.nativeClient?.call) return bridge.nativeClient.call('setFxSlotParam', { slot: slotIdx, key: String(key), value: val }).catch(() => ({ ok: false }));
    bridge.wasmTransport?.setStateJson?.(JSON.stringify({ fxRack: bridge.fxRackState }));
    return Promise.resolve({ ok: true });
  };
  bridge.setFxSlotPreset = (slotIdx, index) => {
    if (slotIdx < 0 || slotIdx >= PRO008_FX_SLOT_COUNT) return Promise.resolve({ ok: false });
    const slots = normalizeFxSlots(bridge.fxRackState);
    slots[slotIdx].presetIdx = Math.max(0, Number(index) || 0);
    bridge.fxRackState = fxStateWithSlots(bridge.fxRackState || {}, slots);
    if (bridge.nativeClient?.call) return bridge.nativeClient.call('setFxSlotPreset', { slot: slotIdx, preset: slots[slotIdx].presetIdx }).catch(() => ({ ok: false }));
    bridge.wasmTransport?.setStateJson?.(JSON.stringify({ fxRack: bridge.fxRackState }));
    return Promise.resolve({ ok: true });
  };
  bridge.setFxSlotBypass = (slotIdx, bypass) => bridge.updateFxRackSlot(slotIdx, { bypass: Boolean(bypass) });
}
