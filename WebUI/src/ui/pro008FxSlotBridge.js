/**
 * ABDPro008 — ui/pro008FxSlotBridge.js
 * FxFaceplateBridge adapter for a single bay of the 4-bay shared FX chassis (< 200 lines).
 */

import { getFxDescriptor } from '@abdsynths/shared/components';

export class Pro008FxSlotBridge {
  constructor(host, init = {}) {
    this.host = host;
    this.slotIdx = Number(init.slotIdx ?? init.slot ?? 0) || 0;
    this.algoId = String(init.algoId || 'zita');
    this.desc = getFxDescriptor(this.algoId);
    this.state = {};
    for (const p of this.desc.params || []) this.state[p.key] = p.defaultValue ?? 0.5;
    this.state.p1 = init.p1 ?? 0.5;
    this.state.p2 = init.p2 ?? 0.5;
    this.state.mix = init.mix ?? 1.0;
    if (init.p1 !== undefined) { this.state.rate = init.p1; this.state.decay = init.p1; this.state.time = init.p1; this.state.drive = init.p1; }
    if (init.p2 !== undefined) {
      this.state.intensity = init.p2; this.state.fb = init.p2; this.state.tone = init.p2;
      if (this.algoId !== 'stereo_delay') this.state.damp = init.p2;
      if (this.algoId !== 'mood_filter') this.state.depth = init.p2;
    }
    if (init.params && typeof init.params === 'object') Object.assign(this.state, init.params);
    this.bypassed = Boolean(init.bypass);
    this.ducking = { enabled: Boolean(init.duck ?? this.desc.canDuck), amount: Number(init.duckAmount ?? 0.6) };
    this.presetIdx = Number(init.presetIdx ?? 0) || 0;
    this.curPresetName = this.desc.presets?.[this.presetIdx] || this.desc.presets?.[0] || '';
    this.listeners = new Set();
  }

  getDescriptor() { return this.desc; }
  getSampleRate() { return 48000; }

  setParam(key, value) {
    const v = Number(value);
    if (!Number.isFinite(v)) return;
    this.state[key] = v;
    if (['rate', 'decay', 'time', 'drive', 'p1'].includes(key)) this.state.p1 = v;
    if (['intensity', 'fb', 'tone', 'p2'].includes(key) || (key === 'damp' && this.algoId !== 'stereo_delay') || (key === 'depth' && this.algoId !== 'mood_filter')) this.state.p2 = v;
    if (key === 'mix') this.state.mix = v;
    this.host.setFxSlotParam?.(this.slotIdx, key, v);
    this.listeners.forEach((fn) => fn({ ...this.state }));
  }

  getParam(key) { return this.state[key] ?? 0.5; }
  getState() { return { ...this.state }; }

  onStateChange(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  getPresetName() { return this.curPresetName; }
  getPresetIndex() { return this.presetIdx; }
  listFactoryPresets() { return this.desc.presets || []; }

  loadFactoryPreset(index) {
    const list = this.desc.presets || [];
    if (index < 0 || index >= list.length) return false;
    this.presetIdx = index;
    this.curPresetName = list[index];
    this.host.setFxSlotPreset?.(this.slotIdx, index);
    this.listeners.forEach((fn) => fn({ ...this.state }));
    return true;
  }

  setDucking(enabled, amount = 0.6) {
    this.ducking = { enabled: Boolean(enabled), amount: Number(amount) };
    this.host.updateFxRackSlot?.(this.slotIdx, { duck: this.ducking.enabled, duckAmount: this.ducking.amount });
  }

  getDucking() { return { ...this.ducking }; }

  setBypass(bypassed) {
    this.bypassed = Boolean(bypassed);
    this.host.setFxSlotBypass?.(this.slotIdx, this.bypassed);
  }

  isBypassed() { return this.bypassed; }

  setCustomName(name) {
    this.host.updateFxRackSlot?.(this.slotIdx, { name: String(name || '') });
  }
}

export function createPro008FxSlotBridge(host, init) {
  return new Pro008FxSlotBridge(host, init);
}
