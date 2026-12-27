/**
 * ABDPro008 — ui/toolsModals.js
 * Floating ABDScope, GrooveArpeggiatorModal, 6-tab MIDI FX Rack, and SEQ 1/2 (< 185 lines).
 */

import '@abdsynths/shared/scope/scope.css';
import '@abdsynths/shared/components/Arpeggiator/styles/groove-arpeggiator-modal.css';
import '@abdsynths/shared/components/MidiFaceplates/styles/midi-faceplates.css';

import { createScope } from '@abdsynths/shared/scope';
import {
  GrooveArpeggiatorModal, MidiFaceplateModal, MidiMonitorModal, createStandaloneMidiFxChain,
} from '@abdsynths/shared/components';
import { createPro008SequencerController } from './pro008SequencerModal.js';
import { createPro008ModMatrixController } from './pro008ModMatrixModal.js';
import { createPro008FxRackController } from './pro008FxRackModal.js';
import { createPro008ChordController } from './pro008ChordModal.js';
import { createPro008TuningController } from './pro008TuningModal.js';

const PRO008_ARP_MODE_TO_MOTIF = [0, 0, 1, 3, 2, 4, 6];
const PRO008_ARP_RATES = ['1/2', '1/4', '1/8 D', '1/8', '1/8 S', '1/8 T', '1/16', '1/16 S', '1/16 T', '1/32']
  .map((id) => ({ id, label: id, stepsPerBeat: 1 }));
const arpStateFromMode = (mode, prev = null) => ({
  ...(prev || {}), enabled: mode > 0, motif: PRO008_ARP_MODE_TO_MOTIF[mode] ?? 0,
  octaves: prev?.octaves ?? 1, rate: prev?.rate ?? '1/16', gate: prev?.gate ?? 50, swing: prev?.swing ?? 50,
});

export function createPro008ToolsModals(bridge, getLocale, onSelectBlock = null) {
  let scope = null, scopeTimer = null, scopeUnsub = null, arpModal = null, midiModal = null, midiMon = null;
  let lastSyncedArpMode = -1;
  const midiFx = createStandaloneMidiFxChain({
    partCount: 1, bpm: 120, isNativeChasePart: () => false,
    emitNoteOn: (_p, n, v) => bridge.noteOn?.(n, v), emitNoteOff: (_p, n) => bridge.noteOff?.(n),
  });
  const midiModalBridge = midiFx.createModalBridge(0);
  const fxBridge = Object.assign(Object.create(bridge), {
    noteOn: (n, v) => midiFx.noteOn(0, n, v), noteOff: (n) => midiFx.noteOff(0, n),
  });
  const seqCtrl = createPro008SequencerController(fxBridge, getLocale);
  const modMatrixCtrl = createPro008ModMatrixController(bridge, getLocale, onSelectBlock);
  const fxRackCtrl = createPro008FxRackController(bridge, getLocale);
  const chordCtrl = createPro008ChordController(bridge, getLocale);
  const tuningCtrl = createPro008TuningController(bridge, getLocale);

  function stopScopeFeed() {
    if (scopeTimer) { clearInterval(scopeTimer); scopeTimer = null; }
    scopeUnsub?.(); scopeUnsub = null;
    void bridge.setScopeActive?.(false);
  }
  function startScopeFeed() {
    stopScopeFeed();
    void bridge.setScopeActive?.(true);
    if (bridge.isNative) {
      scopeTimer = setInterval(async () => {
        if (!scope?.isOpen) return;
        const raw = await bridge.getScopeFrame?.();
        const pkt = typeof raw === 'string' ? (() => { try { return JSON.parse(raw); } catch { return null; } })() : raw;
        if (pkt?.numSamples > 0) scope.pushFrame(pkt);
      }, 33);
    } else {
      scopeUnsub = bridge.onScopeFrame?.((pkt) => { if (scope?.isOpen && pkt?.numSamples > 0) scope.pushFrame(pkt); });
    }
  }
  function openScope() {
    if (!scope) {
      scope = createScope({
        mountMode: 'floating', title: 'ABDPro008 — Scope', defaultMode: 'oscilloscope',
        enabledModes: ['oscilloscope', 'spectrum', 'lissajous', 'phase', 'spectrogram'],
        maxLanes: 2, showVuMeters: true, taps: [{ id: 'master_out', name: 'Master Out' }],
        activeTapId: 'master_out', onClose: () => stopScopeFeed(),
      });
    }
    if (scope.isOpen) { scope.close(); stopScopeFeed(); } else { scope.open(); startScopeFeed(); }
  }
  function ensureArpModal() {
    if (arpModal) return arpModal;
    arpModal = new GrooveArpeggiatorModal({
      partIndex: 0, locale: getLocale(), stepCount: 32, maxOctaves: 3, swingMin: 50, swingMax: 100, rates: PRO008_ARP_RATES,
      initialState: arpStateFromMode(Math.max(0, lastSyncedArpMode)),
      onParamChange: () => { if (arpModal?.state) void bridge.setArpConfig?.(arpModal.state); },
      onStepChange: () => { if (arpModal?.state) void bridge.setArpConfig?.(arpModal.state); },
    });
    return arpModal;
  }
  function openMidiEffects(algoId = 'chase') {
    if (!midiModal) {
      midiModal = new MidiFaceplateModal({
        partIndex: 0, partCount: 1, mode: 'fx_rack', algoId, locale: getLocale(), bridge: midiModalBridge,
      });
    }
    midiModal.toggle(0, algoId, midiModalBridge);
  }
  function openMidiMonitor() {
    if (!midiMon) {
      midiMon = new MidiMonitorModal({ id: 'pro008-midi-monitor', title: 'ABDPro008 — MIDI Monitor', locale: getLocale() });
      midiMon.wrapBridge(bridge, { dir: 'int', source: 'ABDPro008' });
    }
    midiMon.toggle();
  }
  function syncArpFromPatch(arpModeRaw) {
    const mode = Math.max(0, Math.min(6, Math.round(Number(arpModeRaw) || 0)));
    if (mode === lastSyncedArpMode) return;
    lastSyncedArpMode = mode;
    arpModal?.syncPart?.(0, arpStateFromMode(mode, arpModal.state));
  }

  return {
    openScope, openArpeggiator: () => ensureArpModal().toggle(), openMidiEffects, openMidiMonitor,
    openSequencer: (slotIdx = 0) => seqCtrl.open(slotIdx), openModMatrix: () => modMatrixCtrl.open(),
    openFxRack: () => fxRackCtrl.open(), toggleFxRackPanel: () => fxRackCtrl.togglePanel(),
    mountFxRackPanel: (host) => fxRackCtrl.mountPanel(host),
    openChordMemory: () => chordCtrl.open(), openMicroTuning: () => tuningCtrl.open(),
    recordChordNote: (n, on) => chordCtrl.recordNote(n, on),
    hydrateFxRack: (fx) => fxRackCtrl.hydrate(fx), updateFxTelemetry: (tel) => fxRackCtrl.updateTelemetry(tel),
    syncArpFromPatch, recordNote: (n, vel, on) => seqCtrl.recordNote(n, vel, on),
    transposeFromNote: (n) => seqCtrl.transposeFromNote?.(n),
    handleKeyboardNote: (n, on, vel = 0.85) => {
      chordCtrl.recordNote(n, on);
      if (on) seqCtrl.transposeFromNote?.(n);
      seqCtrl.recordNote(n, vel, on);
      if (on) midiFx.noteOn(0, n, vel); else midiFx.noteOff(0, n);
      return true;
    },
    setLocale: (loc) => {
      arpModal?.setLocale?.(loc); seqCtrl.setLocale(loc); modMatrixCtrl.setLocale(loc);
      fxRackCtrl.setLocale(loc); chordCtrl.setLocale(loc); tuningCtrl.setLocale(loc); midiMon?.setLocale?.(loc);
      if (midiModal) { midiModal.options.locale = loc; if (midiModal.isOpen()) midiModal.open(0, midiModal.activeAlgoId, midiModalBridge); }
    },
    destroy: () => {
      stopScopeFeed(); scope?.destroy?.(); scope = null;
      arpModal?.destroy?.(); arpModal = null;
      midiModal?.destroy?.(); midiModal = null; midiMon?.destroy?.(); midiMon = null; midiFx.destroy();
      seqCtrl.destroy(); modMatrixCtrl.destroy(); fxRackCtrl.destroy(); chordCtrl.destroy(); tuningCtrl.destroy();
    },
  };
}
