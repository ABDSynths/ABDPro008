/**
 * ABDPro008 — ui/navBarConfig.js
 * Bilingual SynthNavBar menus + right HUD (Audio pill, Voices 0/8, Stereo VU, MIDI LED, Undo/Redo, Settings, Theme, Lang).
 * Strictly < 200 lines.
 */

import {
  CompactStereoVu,
  NAV_REDO_SVG,
  NAV_UNDO_SVG,
  buildStandardHelpMenu,
  buildStandardViewMenu,
  createKitStatusPill,
  createMidiActivityLed,
} from '@abdsynths/shared/components';
import { t } from '../i18n/index.js';

export function buildPro008NavMenus() {
  return [
    {
      name: t('navbar.menuFile'),
      nameEs: t('navbar.menuFile'),
      items: [
        { label: t('navbar.initPreset'), labelEs: t('navbar.initPreset'), action: 'initPatch', shortcut: 'Ctrl+N' },
        { label: t('navbar.unifiedBank'), labelEs: t('navbar.unifiedBank'), action: 'openUnifiedBankManager', shortcut: 'Ctrl+B' },
        { label: t('navbar.importSyx'), labelEs: t('navbar.importSyx'), action: 'importSyx', shortcut: 'Ctrl+O' },
        { label: t('navbar.exportSyx'), labelEs: t('navbar.exportSyx'), action: 'exportSyx', shortcut: 'Ctrl+E' },
      ],
    },
    {
      name: t('navbar.menuEdit'),
      nameEs: t('navbar.menuEdit'),
      items: [
        { label: t('navbar.undo'), labelEs: t('navbar.undo'), action: 'undo', shortcut: 'Ctrl+Z' },
        { label: t('navbar.redo'), labelEs: t('navbar.redo'), action: 'redo', shortcut: 'Ctrl+Y' },
        { separator: true },
        { label: t('navbar.tabSynth'), labelEs: t('navbar.tabSynth'), action: 'tabSynth', shortcut: 'Ctrl+1' },
        { label: t('navbar.randomize'), labelEs: t('navbar.randomize'), action: 'randomize', shortcut: 'Ctrl+Shift+R' },
        { label: t('navbar.compareAb'), labelEs: t('navbar.compareAb'), action: 'compare', shortcut: 'Ctrl+Shift+B' },
        { separator: true },
        { label: t('navbar.panic'), labelEs: t('navbar.panic'), action: 'panic', shortcut: 'Ctrl+Q' },
      ],
    },
    {
      name: 'Tools',
      nameEs: 'Herramientas',
      items: [
        { label: 'Scope (Oscilloscope)...', labelEs: 'Osciloscopio (Scope)...', action: 'openScope', shortcut: 'Ctrl+Shift+S' },
        { label: 'Arpeggiator (Groove)...', labelEs: 'Arpegiador (Groove)...', action: 'openArpeggiator', shortcut: 'Ctrl+Shift+A' },
        { label: 'Sequencer SEQ 1...', labelEs: 'Secuenciador SEQ 1...', action: 'openSeq1', shortcut: 'Ctrl+P' },
        { label: 'Sequencer SEQ 2...', labelEs: 'Secuenciador SEQ 2...', action: 'openSeq2', shortcut: 'Ctrl+Shift+P' },
        { label: 'Modulation Matrix...', labelEs: 'Matriz de Modulación...', action: 'openModMatrix', shortcut: 'Ctrl+M' },
        { label: "Show / Hide Effects Rack (19'')", labelEs: "Mostrar / Ocultar Rack de Efectos (19'')", action: 'toggleFxRack', shortcut: 'Ctrl+Shift+F' },
        { label: 'FX Topology & Routing...', labelEs: 'Topología y Enrutado FX...', action: 'openFxTopology', shortcut: 'Ctrl+Alt+F' },
        { label: 'Chord Memory...', labelEs: 'Memoria de Acordes (Chord)...', action: 'openChordMemory', shortcut: 'Ctrl+Shift+C' },
        { label: 'MIDI Effects (6 Modules)...', labelEs: 'Efectos MIDI (6 Módulos)...', action: 'openMidiEffects', shortcut: 'Ctrl+Shift+M' },
        { label: 'MIDI Monitor...', labelEs: 'Monitor MIDI...', action: 'openMidiMonitor', shortcut: 'Ctrl+Shift+L' },
        { label: 'Micro-Tuning...', labelEs: 'Micro-afinación (Tune)...', action: 'openMicroTuning', shortcut: 'Ctrl+Shift+T' },
        { separator: true },
        { label: t('navbar.toggleKeyboard'), labelEs: t('navbar.toggleKeyboard'), action: 'toggleKeyboard' },
        { label: t('navbar.audioMidi'), labelEs: t('navbar.audioMidi'), action: 'audioMidiSettings', shortcut: 'Ctrl+,' },
      ],
    },
    buildStandardViewMenu({ toggleKeyboard: true }),
    buildStandardHelpMenu({ aboutLabel: 'About ABDPro008...', aboutLabelEs: 'Acerca de ABDPro008...' }),
  ];
}

export function createNavRightHud(initialPolarity, initialLocale, callbacks = {}) {
  const el = document.createElement('div');
  el.className = 'pro008-nav-hud';

  const hwPill = createKitStatusPill(el, { label: 'HW', value: 'Scan', hasLed: true, lit: false });
  hwPill.pillEl.classList.add('pro008-clickable-pill');
  hwPill.pillEl.setAttribute('role', 'button');
  hwPill.pillEl.setAttribute('tabindex', '0');
  hwPill.pillEl.dataset.el = 'hw-scan';
  hwPill.pillEl.dataset.navPriority = '6';
  hwPill.pillEl.addEventListener('click', () => callbacks.onScanHardware?.());
  hwPill.pillEl.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); callbacks.onScanHardware?.(); } });

  const audioPill = createKitStatusPill(el, { label: 'AUDIO', value: t('hud.audioOn'), hasLed: true, lit: false });
  audioPill.pillEl.classList.add('pro008-clickable-pill');
  audioPill.pillEl.setAttribute('role', 'button');
  audioPill.pillEl.setAttribute('tabindex', '0');
  audioPill.pillEl.dataset.el = 'audio-enable';
  audioPill.pillEl.dataset.navPriority = '6';
  const bootAudio = () => callbacks.onInitAudio?.();
  audioPill.pillEl.addEventListener('click', bootAudio);
  audioPill.pillEl.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); bootAudio(); } });

  const voicesPill = createKitStatusPill(el, { label: t('navbar.voicesLabel').replace(/:$/, ''), value: '0/8', hasLed: false, lit: true });
  voicesPill.pillEl.dataset.navPriority = '1';
  const voicesLabelEl = voicesPill.pillEl.firstElementChild;

  const vuHost = document.createElement('div');
  vuHost.className = 'pro008-hud-vu';
  vuHost.dataset.navPriority = '4';
  el.appendChild(vuHost);
  const vuMeter = new CompactStereoVu(vuHost, { showModal: true, title: t('hud.vuTitle') });

  const midiLed = createMidiActivityLed(el, { label: t('hud.midiLabel'), holdMs: 90, ariaLabel: t('hud.midiLabel') });
  midiLed.element.dataset.navPriority = '4';

  const makeBtn = (dataEl, priority, onClick) => {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'abd-engine-btn'; b.dataset.el = dataEl;
    b.dataset.navPriority = priority;
    b.addEventListener('click', onClick);
    return b;
  };

  const undoBtn = makeBtn('undo-btn', '4', () => callbacks.onUndo?.());
  undoBtn.disabled = true; undoBtn.innerHTML = NAV_UNDO_SVG;
  const redoBtn = makeBtn('redo-btn', '3', () => callbacks.onRedo?.());
  redoBtn.disabled = true; redoBtn.innerHTML = NAV_REDO_SVG;
  const midiBtn = makeBtn('audio-midi-btn', '5', () => callbacks.onOpenAudioMidi?.());
  const themeBtn = makeBtn('theme-toggle', '3', () => callbacks.onToggleTheme?.());
  const langBtn = makeBtn('locale-toggle', '2', () => callbacks.onToggleLocale?.());

  let curPol = initialPolarity;
  let audioIdle = true;
  const syncTexts = () => {
    undoBtn.title = `${t('navbar.undo')} (Ctrl+Z)`; undoBtn.setAttribute('aria-label', t('navbar.undo'));
    redoBtn.title = `${t('navbar.redo')} (Ctrl+Y)`; redoBtn.setAttribute('aria-label', t('navbar.redo'));
    themeBtn.textContent = curPol === 'dark' ? t('hud.polarityLight') : t('hud.polarityDark');
    themeBtn.title = t('navbar.btnThemeTitle');
    langBtn.title = t('navbar.btnLangTitle');
    midiBtn.textContent = t('navbar.midi');
    midiBtn.title = t('navbar.btnSettingsTitle');
    audioPill.pillEl.title = t('hud.audioTooltip');
    if (audioIdle) audioPill.setValue(t('hud.audioOn'));
    if (voicesLabelEl) voicesLabelEl.textContent = t('navbar.voicesLabel').replace(/:$/, '');
  };

  syncTexts();
  langBtn.textContent = String(initialLocale || 'es').toUpperCase();
  el.append(undoBtn, redoBtn, midiBtn, themeBtn, langBtn);

  return {
    el, hwPill, audioPill, voicesPill, vuMeter, midiLed, undoBtn, redoBtn, midiBtn, themeBtn, langBtn,
    setHardwareStatus: (st) => { hwPill.setLit(Boolean(st?.connected)); hwPill.setValue(st?.connected ? (st.portName || 'PRO-800') : 'Scan'); },
    setAudioStatus: (st, detail) => {
      audioIdle = st === 'idle';
      audioPill.pillEl.dataset.status = st;
      audioPill.setLit(st === 'ready');
      audioPill.setValue(audioIdle ? t('hud.audioOn') : (detail || st.toUpperCase()));
    },
    setHistoryStatus: (st) => { undoBtn.disabled = !st?.canUndo; redoBtn.disabled = !st?.canRedo; },
    setPolarity: (p) => { curPol = p; syncTexts(); },
    setLocale: (l) => { langBtn.textContent = String(l || 'es').toUpperCase(); syncTexts(); },
    destroy: () => { vuMeter.destroy?.(); midiLed.destroy?.(); el.remove(); },
  };
}
