/**
 * ABDPro008 — ui/pro008ChordModal.js
 * Floating ABDShared ChordModal wired to Pro008Bridge (unison + 8 chordNotes intervals) (< 140 lines).
 */

import { ChordModal, intervalsForChord } from '@abdsynths/shared/components';
import { DEFAULT_CHORD_NOTES, normalizeChordNotes } from '../bridge/pro008ToolsBridge.js';

const sameNotes = (a, b) => Array.isArray(a) && Array.isArray(b) && a.length === b.length && a.every((v, i) => v === b[i]);

export function createPro008ChordController(bridge, getLocale) {
  let modal = null;
  let chordType = 1;
  let chordRoot = 0;

  const readNotes = () => normalizeChordNotes(bridge.getChordNotes?.() || DEFAULT_CHORD_NOTES);

  const pushNotes = (intervals) => {
    const notes = normalizeChordNotes(intervals);
    void bridge.setChordMemory?.(notes);
  };

  const syncFromBridge = () => {
    if (!modal) return;
    const notes = readNotes();
    const enabled = Number(bridge.getParam?.('unison')) >= 0.5;
    if (sameNotes(modal.state.intervals, notes) && modal.state.chordEnabled === enabled) return;
    modal.syncState({ intervals: notes, chordEnabled: enabled });
  };

  function ensure() {
    if (modal) return modal;
    modal = new ChordModal({
      locale: getLocale(),
      showRootKey: false,
      showPolyTab: false,
      showHwButtons: false,
      showMemoryType: false,
      initialState: {
        chordEnabled: Number(bridge.getParam?.('unison')) >= 0.5,
        chordRoot,
        chordType,
        intervals: readNotes(),
      },
      onParamChange: (key, value) => {
        if (key === 'chordEnabled') bridge.setParam?.('unison', value ? 1 : 0);
        else if (key === 'chordRoot') chordRoot = Number(value) || 0;
        else if (key === 'chordType') {
          chordType = Number(value) || 0;
          const intervals = intervalsForChord(chordType);
          modal?.setIntervals(intervals);
          pushNotes(intervals);
        }
      },
      onIntervalsChange: (intervals) => pushNotes(intervals),
    });
    return modal;
  }

  const unsub = bridge.onStateChange?.((st) => {
    if (!modal || !st) return;
    const enabled = Number(st.unison) >= 0.5;
    const notes = normalizeChordNotes(st.chordNotes || []);
    if (sameNotes(modal.state.intervals, notes) && modal.state.chordEnabled === enabled) return;
    modal.syncState({ intervals: notes, chordEnabled: enabled });
  });

  return {
    open: () => {
      const m = ensure();
      syncFromBridge();
      if (m.isOpen()) m.close(); else m.open('chord');
    },
    recordNote: (note, on) => {
      if (!on || !modal?.state?.learnMode) return;
      modal.captureNote(note);
    },
    setLocale: (loc) => modal?.setLocale?.(loc),
    destroy: () => { unsub?.(); modal?.destroy?.(); modal = null; },
  };
}
