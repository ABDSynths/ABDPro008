/**
 * ABDPro008 — ui/patchHistory.js
 * Undo/Redo history adapter for ABDPro008 patch state (< 90 lines).
 * Built on the shared createHistoryManager (@abdsynths/shared/components),
 * which is the same engine used by createPatchHistory in
 * ABDShared/Utils/patchHistory.js (@abdsynths/shared/utils).
 */

import { createHistoryManager } from '@abdsynths/shared/components';
import { safeSetBridgeParam } from '@abdsynths/shared/components/unit-kit';

export function createPro008PatchHistory(bridge, { onRestored, onStatus } = {}) {
  const history = createHistoryManager({ maxSteps: 50, coalesceMs: 350 });
  const capture = () => ({
    presetName: bridge.getPresetName?.() || '',
    stateJson: bridge.getStateJson?.() ?? '',
  });
  let applying = false;
  let lastSnap = capture();
  history.init(lastSnap);

  const unsubStatus = history.onChange?.((st) => onStatus?.(st));

  const unsubBridge = bridge.onStateChange?.(() => {
    if (applying) return;
    const next = capture();
    const changed = next.stateJson !== lastSnap.stateJson ||
      next.presetName !== lastSnap.presetName;
    if (!changed) return;
    const label = next.presetName || 'patch';
    history.push(next, label);
    lastSnap = next;
  });

  const applySnapshot = (snap) => {
    if (!snap) return false;
    applying = true;
    try {
      if (snap.presetName && snap.presetName !== bridge.getPresetName?.()) {
        bridge.setPresetName?.(snap.presetName);
      }
      if (bridge.setEngineStateJson && snap.stateJson) {
        bridge.setEngineStateJson(snap.stateJson);
      }
      lastSnap = capture();
    } finally {
      applying = false;
    }
    onRestored?.();
    return true;
  };

  const undo = () => {
    const res = history.undo();
    return res ? applySnapshot(res.state) : false;
  };
  const redo = () => {
    const res = history.redo();
    return res ? applySnapshot(res.state) : false;
  };

  const onKeyDown = (e) => {
    const tag = e.target?.tagName?.toUpperCase();
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || e.target?.isContentEditable) return;
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toUpperCase() === 'Z') {
      e.preventDefault();
      redo();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toUpperCase() === 'Z') {
      e.preventDefault();
      undo();
    }
  };
  if (typeof document !== 'undefined') document.addEventListener('keydown', onKeyDown);

  return {
    undo,
    redo,
    getStatus: () => history.getStatus(),
    destroy: () => {
      unsubStatus?.();
      if (typeof unsubBridge === 'function') unsubBridge();
      if (typeof document !== 'undefined') document.removeEventListener('keydown', onKeyDown);
    },
  };
}
