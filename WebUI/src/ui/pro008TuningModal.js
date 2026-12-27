/**
 * ABDPro008 — ui/pro008TuningModal.js
 * Floating ABDShared MicroTuningModal wired to Pro008Bridge (12 x tunePerNoteCents) (< 120 lines).
 */

import { MicroTuningModal } from '@abdsynths/shared/components';
import { normalizeTuneCents } from '../bridge/pro008ToolsBridge.js';

const sameCents = (a, b) => Array.isArray(a) && Array.isArray(b) && a.length === b.length && a.every((v, i) => Math.abs(v - b[i]) < 0.05);

export function createPro008TuningController(bridge, getLocale) {
  let modal = null;

  const readCents = () => normalizeTuneCents(bridge.getMicroTuning?.() || []);

  const pushCents = (cents) => {
    const normalized = normalizeTuneCents(cents);
    void bridge.setMicroTuning?.(normalized);
  };

  const syncFromBridge = () => {
    if (!modal) return;
    const cents = readCents();
    if (sameCents(modal.state.cents, cents)) return;
    modal.setTuning(cents);
  };

  function ensure() {
    if (modal) return modal;
    modal = new MicroTuningModal({
      locale: getLocale(),
      initialCents: readCents(),
      onChange: (cents) => pushCents(cents),
    });
    return modal;
  }

  const unsub = bridge.onStateChange?.((st) => {
    if (!modal || !st) return;
    const arr = Array.isArray(st.tunePerNoteCents) ? st.tunePerNoteCents : null;
    if (!arr) return;
    const cents = normalizeTuneCents(arr);
    if (sameCents(modal.state.cents, cents)) return;
    modal.setTuning(cents);
  });

  return {
    open: () => {
      const m = ensure();
      syncFromBridge();
      m.toggle();
    },
    setLocale: (loc) => modal?.setLocale?.(loc),
    destroy: () => { unsub?.(); modal?.destroy?.(); modal = null; },
  };
}
