/**
 * ABDPro008 — ui/pro008FxRackModal.js
 * Shared 4-bay Polymorphic FX chassis panel + topology modal + faceplate wiring (< 200 lines).
 */

import {
  FxFaceplateModal,
  FxRackChassisPanel,
  MultiBusFxRackModal,
  findAlgorithmById,
} from '@abdsynths/shared/components';
import { normalizeFxSlots } from '../bridge/pro008ToolsBridge.js';
import { createPro008FxSlotBridge } from './pro008FxSlotBridge.js';

const CAT_BY_ALGO = {
  zita: 'reverb', akai_reverb: 'reverb',
  stereo_chorus: 'modulation', flanger: 'modulation', akai_chorus: 'modulation',
  stereo_delay: 'delay', akai_delay: 'delay',
  saturation: 'distortion', bypass: 'utility',
};

export function createPro008FxRackController(bridge, getLocale) {
  let modal = null;
  let panel = null;
  let faceplate = null;

  const currentSlots = () => (panel ? panel.getSlots() : normalizeFxSlots(bridge.fxRackState || {}));
  const serializeSlots = (slots) => slots.map((s, i) => ({
    slot: i, engine: s.engine ? Number(s.engine) || 1 : 0,
    algoId: s.engine ? String(s.algoId || '') : '', name: s.engine ? String(s.name || '') : '',
    bypass: Boolean(s.bypass), duck: Boolean(s.duck), duckAmount: Number(s.duckAmount ?? 0.6),
    p1: Number(s.p1 ?? 0.5), p2: Number(s.p2 ?? 0.5), mix: Number(s.mix ?? 1),
    chainTarget: Number(s.chainTarget ?? -1), presetIdx: Number(s.presetIdx) || 0,
    params: { ...(s.params || {}) },
  }));

  const syncModalSlots = (slots, fx) => {
    if (!modal) return;
    modal.slots = slots.map((s) => ({ catId: CAT_BY_ALGO[s.algoId] || 'reverb', algoId: s.algoId || 'bypass', presetIdx: Number(s.presetIdx) || 0 }));
    hydrateModal(fx);
  };

  const commitSlots = (slots, extra = {}) => {
    const clean = serializeSlots(slots || currentSlots());
    const next = {
      ...(bridge.fxRackState || {}), ...extra, slotCount: 4, slots: clean,
      algoIds: clean.map((s) => (s.engine ? s.algoId : 'bypass')),
      busMutes: clean.map((s) => Boolean(s.bypass)),
      presetIdxs: clean.map((s) => s.presetIdx),
    };
    panel?.setSlots(clean);
    const res = bridge.setFxRackConfig?.(next);
    syncModalSlots(clean, bridge.fxRackState || next);
    return res;
  };

  function hydrateModal(fx) {
    if (!modal || !fx) return;
    modal.hydrateFromHost({
      fxTopology: fx.topology, busMutes: fx.busMutes,
      limiterEnabled: fx.limiterEnabled, limiterCeilingDb: fx.limiterCeilingDb,
      sendTargets: fx.sendTargets,
      gates: fx.gates,
    });
  }

  const rackBridge = {
    setTopology: (t) => {
      if (modal) modal.topology = Number(t) || 0;
      bridge.setFxRackConfig?.({ ...(bridge.fxRackState || {}), topology: Number(t) || 0, slots: serializeSlots(currentSlots()) });
    },
    setSlotParam: (slot, key, value) => {
      const slots = currentSlots();
      if (!slots[slot]) return;
      const k = String(key), v = Number(value);
      slots[slot] = k === 'mix' ? { ...slots[slot], mix: Math.max(0, Math.min(1, v)) }
        : { ...slots[slot], params: { ...(slots[slot].params || {}), [k]: v } };
      commitSlots(slots);
    },
    muteSendBus: (slot, muted) => {
      const slots = currentSlots().map((s, i) => (i === slot ? { ...s, bypass: Boolean(muted) } : s));
      commitSlots(slots);
      if (modal) { modal.busMutes[slot] = Boolean(muted); modal.syncLcd?.(); }
    },
    setSlotEngine: (slot, algoId) => {
      const slots = currentSlots();
      const id = String(algoId || 'bypass');
      if (!slots[slot]) return;
      slots[slot] = id === 'bypass'
        ? { ...slots[slot], engine: 0, algoId: '', name: '', bypass: false }
        : { ...slots[slot], engine: Number(slots[slot].engine) || 1, algoId: id, name: findAlgorithmById(id)?.name || id, bypass: false };
      commitSlots(slots);
    },
    applyFxPreset: (slot, presetIdx) => {
      const slots = currentSlots();
      if (!slots[slot]) return;
      slots[slot] = { ...slots[slot], presetIdx: Math.max(0, Number(presetIdx) || 0) };
      commitSlots(slots);
      if (modal) { modal.slots[slot].presetIdx = Number(presetIdx) || 0; modal.slots[slot].algoId = slots[slot].algoId; }
    },
    setTempoSync: (on) => bridge.setFxRackConfig?.({ ...(bridge.fxRackState || {}), tempoSync: Boolean(on), slots: serializeSlots(currentSlots()) }),
    setGate: (g, val) => {
      const gates = [...(bridge.fxRackState?.gates || [0, 0, 0, 0])];
      gates[g] = Number(val) ? 1 : 0;
      bridge.setFxRackConfig?.({ ...(bridge.fxRackState || {}), gates, slots: serializeSlots(currentSlots()) });
    },
    setLimiterEnabled: (on) => bridge.setFxRackConfig?.({ ...(bridge.fxRackState || {}), limiterEnabled: Boolean(on), slots: serializeSlots(currentSlots()) }),
    setLimiterCeilingDb: (db) => bridge.setFxRackConfig?.({ ...(bridge.fxRackState || {}), limiterCeilingDb: Number(db), slots: serializeSlots(currentSlots()) }),
    setParam: () => {},
  };

  function ensureModal() {
    if (modal) return modal;
    const fx = bridge.fxRackState || {};
    const slots = currentSlots();
    modal = new MultiBusFxRackModal({
      bridge: rackBridge,
      locale: getLocale(),
      initialTopology: fx.topology ?? 1,
      initialSendTargets: bridge.getSendTargets?.() || [0, 1, 2, 3],
      enableSidechainConfig: false, inputMode: 'single',
      getRackSlots: () => currentSlots(),
      getSendTargets: () => bridge.getSendTargets?.() || [0, 1, 2, 3],
      onSendSlotTargetChange: (sendIdx, bayIdx) => {
        const sendTargets = [...(bridge.fxRackState?.sendTargets || [0, 1, 2, 3])];
        sendTargets[sendIdx] = Number(bayIdx);
        bridge.setFxRackConfig?.({ ...(bridge.fxRackState || {}), sendTargets, slots: serializeSlots(currentSlots()) });
      },
      onOpenFaceplate: (bayIdx) => openFaceplate(bayIdx),
    });
    syncModalSlots(slots, fx);
    return modal;
  }

  function openFaceplate(bayIdx) {
    const slots = currentSlots();
    const slot = slots[bayIdx];
    if (!slot || !slot.engine || !slot.algoId) return;
    if (!faceplate) faceplate = new FxFaceplateModal({ onNameChange: (idx, name) => {
      bridge.updateFxRackSlot?.(idx, { name });
      const updated = normalizeFxSlots(bridge.fxRackState || {});
      panel?.setSlots(updated);
      syncModalSlots(updated, bridge.fxRackState || {});
    } });
    const slotBridge = createPro008FxSlotBridge(bridge, { ...slot, slotIdx: bayIdx });
    faceplate.open(bayIdx, slot.algoId, slot.name, slotBridge);
  }

  function hydrate(fx) {
    if (fx && typeof fx === 'object' && bridge.fxRackState) {
      // Keep bridge state in sync when restored from host JSON.
      if (Array.isArray(fx.slots) || Array.isArray(fx.algoIds)) bridge.fxRackState = { ...bridge.fxRackState, ...fx };
    }
    const slots = normalizeFxSlots(bridge.fxRackState || {});
    panel?.setSlots(slots);
    syncModalSlots(slots, bridge.fxRackState || {});
  }

  const openTopology = () => ensureModal().toggle();

  function mountPanel(hostEl) {
    if (panel || !hostEl) return panel;
    panel = new FxRackChassisPanel(hostEl, {
      orientation: 'horizontal', slotCount: 4, collapsible: true, initialCollapsed: true, inputMode: 'single',
      collapsedLabel: 'EFFECTS RACK', locale: getLocale(), fxState: bridge.fxRackState,
      getSlots: () => normalizeFxSlots(bridge.fxRackState || {}),
      onOpenTopology: openTopology,
      onOpenFaceplate: (bayIdx) => openFaceplate(bayIdx),
      onChangeSlotMix: (bayIdx, mix) => {
        const slots = currentSlots();
        if (!slots[bayIdx]) return;
        slots[bayIdx] = { ...slots[bayIdx], mix: Math.max(0, Math.min(1, Number(mix) || 0)) };
        commitSlots(slots);
      },
      onPickEffect: () => { commitSlots(panel.getSlots()); },
      onRemoveEffect: () => { commitSlots(panel.getSlots()); },
      onToggleBypass: () => { commitSlots(panel.getSlots()); },
      onChangeSendTarget: () => { commitSlots(panel.getSlots()); },
    });
    return panel;
  }

  function togglePanel() { return panel?.toggle?.(); }

  return {
    open: openTopology,
    togglePanel,
    mountPanel,
    hydrate,
    updateTelemetry: (tel) => modal?.updateTelemetry?.(tel),
    setLocale: (loc) => { panel?.setLocale?.(loc); modal?.setLocale?.(loc); },
    destroy: () => { panel?.destroy?.(); panel = null; modal?.destroy?.(); modal = null; faceplate?.destroy?.(); faceplate = null; },
  };
}
