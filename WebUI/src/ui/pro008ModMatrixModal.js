/**
 * ABDPro008 — ui/pro008ModMatrixModal.js
 * Canonical ABDShared ModMatrix overview modal mapping Pro-800 analog routings (< 140 lines).
 */

import '@abdsynths/shared/styles/components/mod-matrix.css';

import { ModMatrix } from '@abdsynths/shared/components';
import { createModalDialog } from '@abdsynths/shared/components/WebFrame/ModalDialog.js';

const SOURCES = [
  { id: 'off', label: 'Off', labelEs: 'Off', category: 'none' },
  { id: 'fenv', label: 'Filter Env', labelEs: 'Env Filtro', category: 'envelope' },
  { id: 'oscb', label: 'Osc B', labelEs: 'Osc B', category: 'osc' },
  { id: 'lfo', label: 'LFO', labelEs: 'LFO', category: 'lfo' },
  { id: 'vib', label: 'Vibrato', labelEs: 'Vibrato', category: 'lfo' },
  { id: 'bend', label: 'Pitch Bend', labelEs: 'Bend de Tono', category: 'performance' },
  { id: 'mw', label: 'Mod Wheel', labelEs: 'Rueda Mod', category: 'performance' },
  { id: 'at', label: 'Aftertouch', labelEs: 'Aftertouch', category: 'performance' },
  { id: 'vel', label: 'Velocity', labelEs: 'Velocidad', category: 'performance' },
  { id: 'kbd', label: 'Key Track', labelEs: 'Seguimiento', category: 'performance' },
];

const DESTINATIONS = [
  { id: 'off', label: 'Off', labelEs: 'Off', category: 'none' },
  { id: 'osca', label: 'Osc A Freq', labelEs: 'Freq Osc A', category: 'osc' },
  { id: 'oscab', label: 'Osc A/B Freq', labelEs: 'Freq Osc A/B', category: 'osc' },
  { id: 'pw', label: 'Pulse Width', labelEs: 'Ancho Pulso', category: 'osc' },
  { id: 'cutoff', label: 'VCF Cutoff', labelEs: 'Corte VCF', category: 'filter' },
  { id: 'vca', label: 'VCA Level', labelEs: 'Nivel VCA', category: 'envelope' },
  { id: 'lfoamt', label: 'LFO Depth', labelEs: 'Prof. LFO', category: 'lfo' },
  { id: 'vibamt', label: 'Vib Depth', labelEs: 'Prof. Vibrato', category: 'lfo' },
];
const localize = (list, es) => list.map((e) => ({ ...e, label: es ? e.labelEs : e.label }));

const SLOT_BLOCKS = ['polyMod', 'polyMod', 'polyMod', 'polyMod', 'lfo', 'lfo', 'voiceMaster', 'voiceMaster', 'filter', 'ampEnv', 'filter'];

const b127 = (v) => ((Number(v) || 0) - 64) / 63.5;
const u127 = (v) => Math.max(0, Math.min(1, (Number(v) || 0) / 127));

function buildPro008Routes(s = {}) {
  const pmEnv = b127(s.polyModFilterEnv ?? 64);
  const pmB = u127(s.polyModOscB ?? 0);
  const lfoAmt = u127(s.lfoAmount ?? 0);
  const lfoMask = Math.round(Number(s.lfoDest ?? 0));
  const lfoDst = (lfoMask & 1) ? 2 : ((lfoMask & 2) ? 4 : ((lfoMask & 4) ? 3 : 0));
  const bt = Math.round(Number(s.bendTarget ?? 1));
  const btDst = bt === 1 ? 2 : (bt === 2 ? 4 : (bt === 3 ? 5 : 0));
  const mwA = [0.03, 0.125, 0.5, 1.0][Math.round(Number(s.modWheelAmount ?? 0))] ?? 0.03;
  const mwDst = Math.round(Number(s.modWheelTarget ?? 0)) === 1 ? 7 : 6;
  const kt = [0, 0.47, 0.945][Math.round(Number(s.filterKeyTrack ?? 1))] ?? 0.47;
  const atMax = Math.max(u127(s.vcfAftertouch), u127(s.vcaAftertouch), u127(s.lfoAftertouch));
  const atDst = u127(s.vcfAftertouch) >= u127(s.vcaAftertouch) ? 4 : 5;
  const atLow = Number(atDst === 4 ? (s.vcfAftertouchPolarity ?? 0) : (s.vcaAftertouchPolarity ?? 0)) >= 0.5;
  const velF = u127(s.filterVelocity);
  const velA = u127(s.ampVelocity);
  return [
    { source: 1, destination: 1, amount: (s.polyModDestFreqA >= 0.5) ? pmEnv : 0 },
    { source: 1, destination: 4, amount: (s.polyModDestFilter >= 0.5) ? pmEnv : 0 },
    { source: 2, destination: 1, amount: (s.polyModDestFreqA >= 0.5) ? pmB : 0 },
    { source: 2, destination: 4, amount: (s.polyModDestFilter >= 0.5) ? pmB : 0 },
    { source: 3, destination: lfoDst, amount: lfoDst ? lfoAmt : 0 },
    { source: 4, destination: 2, amount: u127(s.vibratoAmount) },
    { source: 5, destination: btDst, amount: btDst ? u127(s.pitchbendRange ?? 24) : 0 },
    { source: 6, destination: mwDst, amount: mwA },
    { source: 7, destination: atDst, amount: atLow ? -atMax : atMax },
    { source: 8, destination: velF >= velA ? 4 : 5, amount: Math.max(velF, velA) },
    { source: 9, destination: 4, amount: kt },
  ];
}

export function createPro008ModMatrixController(bridge, getLocale, onSelectBlock) {
  let shell = null;
  let matrix = null;
  let unsub = null;

  const sync = () => {
    if (!matrix || !shell?.isOpen?.()) return;
    matrix.setRoutes(buildPro008Routes(bridge.getState?.() || {}));
  };

  function ensure() {
    if (shell) return shell;
    const loc = getLocale() === 'es' ? 'es' : 'en';
    shell = createModalDialog({
      className: 'pro008-modmatrix-dialog',
      badge: 'PRO-800',
      title: loc === 'es' ? 'MATRIZ DE MODULACIÓN (RUTEO ANALÓGICO)' : 'MODULATION MATRIX (ANALOG ROUTING)',
      size: 'lg',
      mode: 'modeless',
      closeLabel: loc === 'es' ? 'Cerrar' : 'Close',
      onClose: () => { unsub?.(); unsub = null; },
    });
    const host = document.createElement('div');
    shell.body.appendChild(host);
    matrix = new ModMatrix(host, {
      contract: { slots: 11, sources: localize(SOURCES, loc === 'es'), destinations: localize(DESTINATIONS, loc === 'es') },
      slots: 11,
      visibleSlots: 11,
      editable: false,
      showGraphToggle: true,
      locale: loc,
      onSelectSlot: (slotNum) => {
        const blk = SLOT_BLOCKS[Math.max(0, (slotNum | 0) - 1)];
        if (blk) onSelectBlock?.(blk);
      },
    });
    return shell;
  }

  function open() {
    const dlg = ensure();
    if (dlg.isOpen?.()) { dlg.close(); return; }
    dlg.open();
    sync();
    unsub?.();
    unsub = bridge.onStateChange?.(() => sync());
  }

  return {
    open,
    setLocale: (loc) => {
      if (!shell) return;
      shell.setTitle(loc === 'es' ? 'MATRIZ DE MODULACIÓN (RUTEO ANALÓGICO)' : 'MODULATION MATRIX (ANALOG ROUTING)');
      matrix?.setLocale?.(loc);
      const es = loc === 'es';
      matrix?.sources?.forEach((s, i) => { s.label = es ? SOURCES[i].labelEs : SOURCES[i].label; });
      matrix?.destinations?.forEach((d, i) => { d.label = es ? DESTINATIONS[i].labelEs : DESTINATIONS[i].label; });
      if (matrix) matrix.paint?.(matrix.routes || []);
    },
    destroy: () => { unsub?.(); unsub = null; matrix?.destroy?.(); shell?.destroy?.(); shell = null; matrix = null; },
  };
}
