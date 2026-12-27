/**
 * ABDPro008 — ui/pro008SequencerModal.js
 * 2-slot polyphonic Sequencer (SEQ 1 / SEQ 2) powered by ABDShared PianoRollModal (< 130 lines).
 */

import {
  PianoRollModal,
  encodeNotesToMidiBytes,
  openMidiTrackPicker,
  parseMidiFileToTracks,
} from '@abdsynths/shared/components';
import { computeTransposeFromNote } from '@abdsynths/midi-keyb';

export function createPro008SequencerController(bridge, getLocale) {
  let pr = null;
  let timer = null;
  let bpm = 120;
  let activeSlot = 0;
  let transposeMode = false;
  let transposeOffset = 0;
  let trBtn = null;
  const rootNote = 60;
  const slots = [
    { bars: 1, ppq: 96, notes: [] },
    { bars: 1, ppq: 96, notes: [] },
  ];

  function applyTranspose() {
    if (trBtn) trBtn.textContent = `TRANSPOSE ${transposeOffset >= 0 ? '+' : ''}${transposeOffset}`;
    if (!timer) return;
    bridge.allNotesOff?.();
    activeOff.clear();
  }

  function stopPlayback() {
    if (timer) { clearInterval(timer); timer = null; }
    pr?.setPlaying?.(false);
    bridge.allNotesOff?.();
  }

  function startPlayback(seq) {
    stopPlayback();
    const notes = Array.isArray(seq?.notes) ? seq.notes : [];
    if (!notes.length) return;
    const ppq = seq.ppq || 96;
    const totalTicks = Math.max(ppq * 4, (seq.bars || 1) * ppq * 4);
    const msPerTick = 60000 / (bpm * ppq);
    let tick = 0;
    const activeOff = new Map();
    pr?.setPlaying?.(true);
    timer = setInterval(() => {
      const next = tick + 4;
      for (const [n, offTick] of activeOff.entries()) {
        if (tick >= offTick) { bridge.noteOff?.(n); activeOff.delete(n); }
      }
      for (const n of notes) {
        if (n.startTick >= tick && n.startTick < next) {
          const nn = Math.max(0, Math.min(127, n.midiNote + transposeOffset));
          bridge.noteOn?.(nn, (n.velocity || 100) / 127);
          activeOff.set(nn, n.startTick + n.durationTicks);
        }
      }
      tick = next >= totalTicks ? 0 : next;
      pr?.setPlayhead?.(tick);
    }, Math.max(8, Math.round(msPerTick * 4)));
  }

  function attachImportBar() {
    if (!pr?.el) return;
    const host = pr.el.querySelector?.('.abd-pianoroll-mode-bar') ?? pr.el;
    if (!host || host.querySelector('.abd-seq-lib-bar')) return;
    const bar = document.createElement('div');
    bar.className = 'abd-seq-lib-bar';
    const inp = document.createElement('input');
    inp.type = 'file'; inp.accept = '.mid,.midi,.abdseq'; inp.hidden = true;
    const mkBtn = (txt, fn) => {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'abd-pr-btn'; b.textContent = txt;
      b.addEventListener('click', fn);
      return b;
    };
    const impBtn = mkBtn(getLocale() === 'es' ? 'Importar MIDI' : 'Import MIDI', () => inp.click());
    const playBtn = mkBtn('Play', () => startPlayback(pr.getSequence?.()));
    const stopBtn = mkBtn('Stop', () => stopPlayback());
    trBtn = mkBtn(`TRANSPOSE ${transposeOffset >= 0 ? '+' : ''}${transposeOffset}`, () => {
      transposeMode = !transposeMode;
      trBtn.setAttribute('aria-pressed', String(transposeMode));
      if (!transposeMode) { transposeOffset = 0; applyTranspose(); }
    });
    trBtn.setAttribute('aria-pressed', 'false');
    const tr0Btn = mkBtn('0', () => { transposeOffset = 0; applyTranspose(); });
    inp.addEventListener('change', async () => {
      const f = inp.files?.[0]; inp.value = '';
      if (!f) return;
      const parsed = parseMidiFileToTracks(new Uint8Array(await f.arrayBuffer()));
      if (parsed.bpm) bpm = parsed.bpm;
      openMidiTrackPicker(host, parsed, getLocale(), (tr) => {
        pr.loadSequence({ bars: tr.bars, ppq: 96, mode: 'chromatic', notes: tr.notes });
        attachImportBar();
      });
    });
    bar.append(impBtn, inp, playBtn, stopBtn, trBtn, tr0Btn);
    host.appendChild(bar);
  }

  function ensureModal() {
    if (pr) return pr;
    const seqBridge = {
      ...bridge,
      togglePlay: () => (timer ? stopPlayback() : startPlayback(pr?.getSequence?.())),
      stop: () => stopPlayback(),
    };
    pr = new PianoRollModal({
      bridge: seqBridge,
      partIndex: activeSlot,
      locale: getLocale(),
      mode: 'chromatic',
      onNotePreview: (n, on) => (on ? bridge.noteOn?.(n, 0.85) : bridge.noteOff?.(n)),
      onPatternChange: (seq) => { if (seq) slots[activeSlot] = seq; },
      onExportMidi: (seq) => {
        const bytes = encodeNotesToMidiBytes(seq?.notes || [], `Pro800_Seq${activeSlot + 1}`, bpm, seq?.ppq || 96);
        bridge.saveBankSequenceMidi?.({ name: `Pro800_Seq${activeSlot + 1}`, bpm, ppq: seq?.ppq || 96, notes: seq?.notes || [], midiBytes: bytes });
      },
      onClose: () => stopPlayback(),
    });
    attachImportBar();
    return pr;
  }

  function open(slotIdx = 0) {
    const nextSlot = slotIdx === 1 ? 1 : 0;
    if (pr && nextSlot !== activeSlot) {
      slots[activeSlot] = pr.getSequence?.() || slots[activeSlot];
      stopPlayback();
    }
    activeSlot = nextSlot;
    const modal = ensureModal();
    modal.setPartIndex?.(activeSlot);
    modal.loadSequence?.({ ...slots[activeSlot], mode: 'chromatic' });
    modal.shell?.setTitle?.(`PRO-800 — SEQ ${activeSlot + 1}`);
    attachImportBar();
    modal.open(activeSlot);
  }

  return {
    open,
    recordNote(note, vel, on) {
      if (!pr?.isRecording?.()) return;
      if (on) pr.recordNoteOn?.(note, Math.round((vel ?? 0.85) * 127));
      else pr.recordNoteOff?.(note);
    },
    setTransposeMode(on) { transposeMode = !!on; trBtn?.setAttribute?.('aria-pressed', String(transposeMode)); if (!transposeMode) { transposeOffset = 0; applyTranspose(); } },
    setTransposeOffset(st) { transposeOffset = Math.max(-60, Math.min(60, st)); applyTranspose(); },
    transposeFromNote(note) { if (transposeMode) { transposeOffset = computeTransposeFromNote(note, rootNote).semitones; applyTranspose(); } },
    getTransposeState() { return { mode: transposeMode, offset: transposeOffset }; },
    setLocale(loc) { pr?.setLocale?.(loc); attachImportBar(); },
    destroy() { stopPlayback(); pr?.destroy?.(); pr = null; },
  };
}
