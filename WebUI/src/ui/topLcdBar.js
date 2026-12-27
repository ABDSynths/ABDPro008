/**
 * ABDPro008 — ui/topLcdBar.js
 * Persistent operational Top LCD Bar below SynthNavBar powered by @abdsynths/shared createLcdPanel.
 * Strictly < 200 lines.
 */

import { createLcdPanel } from '@abdsynths/shared/components';
import { safeSetBridgeParam } from '@abdsynths/shared/components/unit-kit';
import { PRO008_PARAM_SPECS } from '../panel/pro008ParamSpecs.js';
import { t } from '../i18n/index.js';
import { createSyncStatusIndicator } from './syncStatusIndicator.js';

const SPEC_BY_KEY = new Map(PRO008_PARAM_SPECS.map((s) => [s.key, s]));

function buildLcdMenu(bridge) {
  const presets = bridge?.listFactoryPresets?.() || [];
  return [
    {
      label: 'PRESETS',
      sub: presets.map((name, idx) => ({ label: name.slice(0, 16), type: 'action', paramId: `PRESET:${idx}` })),
    },
    {
      label: 'OSC A / B',
      sub: [
        { label: 'OSC A FREQ', paramId: 'oscAFreq' },
        { label: 'OSC A LVL', paramId: 'oscALevel' },
        { label: 'OSC B FREQ', paramId: 'oscBFreq' },
        { label: 'OSC B LVL', paramId: 'oscBLevel' },
        { label: 'NOISE', paramId: 'noiseAmount' },
      ],
    },
    {
      label: 'FILTER CEM3320',
      sub: [
        { label: 'CUTOFF', paramId: 'filterCutoff' },
        { label: 'RESONANCE', paramId: 'filterResonance' },
        { label: 'ENV AMT', paramId: 'filterEnvAmount' },
        { label: 'KEY TRACK', paramId: 'filterKeyTrack' },
      ],
    },
    {
      label: 'ENVELOPES',
      sub: [
        { label: 'AMP ATK', paramId: 'ampAttack' },
        { label: 'AMP DEC', paramId: 'ampDecay' },
        { label: 'AMP SUS', paramId: 'ampSustain' },
        { label: 'AMP REL', paramId: 'ampRelease' },
        { label: 'FLT ATK', paramId: 'filterAttack' },
        { label: 'FLT DEC', paramId: 'filterDecay' },
      ],
    },
    { label: 'POLY-MOD', sub: [{ label: 'FLT ENV', paramId: 'polyModFilterEnv' }, { label: 'OSC B', paramId: 'polyModOscB' }, { label: 'TO FREQ A', paramId: 'polyModDestFreqA' }, { label: 'TO FILTER', paramId: 'polyModDestFilter' }] },
    { label: 'LFO / VIBRATO', sub: [{ label: 'LFO FREQ', paramId: 'lfoFreq' }, { label: 'LFO AMT', paramId: 'lfoAmount' }, { label: 'LFO SYNC', paramId: 'lfoSync' }, { label: 'LFO DIV', paramId: 'lfoDiv' }, { label: 'SYNC SRC', paramId: 'syncSource' }, { label: 'VIB SPD', paramId: 'vibratoSpeed' }, { label: 'VIB AMT', paramId: 'vibratoAmount' }] },
    { label: 'GLIDE / MASTER', sub: [{ label: 'GLIDE', paramId: 'glideAmount' }, { label: 'UNISON', paramId: 'unison' }, { label: 'DETUNE', paramId: 'unisonDetune' }, { label: 'VOLUME', paramId: 'mainVolume' }] },
    { label: 'PANIC (ALL OFF)', type: 'action', paramId: 'PANIC' },
  ];
}

export function mountTopLcdBar(hostEl, bridge, callbacks = {}) {
  const presets = bridge?.listFactoryPresets?.() || [];
  const bar = document.createElement('div');
  bar.className = 'pro008-top-lcd-bar';

  const leftSlot = document.createElement('div');
  leftSlot.className = 'pro008-lcd-left';
  const thumbImg = document.createElement('img');
  thumbImg.className = 'pro008-model-thumb';
  thumbImg.src = './assets/models/thumbs/abd-pro008.webp';
  thumbImg.alt = 'ABDPro008';
  leftSlot.appendChild(thumbImg);

  const lcdHost = document.createElement('div');
  lcdHost.className = 'pro008-lcd-console';
  lcdHost.setAttribute('aria-live', 'polite');

  const voicesSlot = document.createElement('div');
  voicesSlot.className = 'pro008-lcd-voices';
  const syncStatus = createSyncStatusIndicator(bridge);

  const centerGroup = document.createElement('div');
  centerGroup.className = 'pro008-lcd-center';
  centerGroup.append(lcdHost, syncStatus.el, voicesSlot);

  const opsGroup = document.createElement('div');
  opsGroup.className = 'pro008-lcd-ops';
  bar.append(leftSlot, centerGroup, opsGroup);
  hostEl.appendChild(bar);

  const menu = buildLcdMenu(bridge);
  let presetIdx = 0;
  let transient = null;
  let transientTimer = null;

  const formatParam = (sp, raw) => {
    const val = Math.round(raw ?? sp?.defaultValue ?? 0);
    if (sp?.role === 'boolean') return val >= 1 ? 'ON' : 'OFF';
    const ch = sp?.choices?.[val];
    return ch != null ? (typeof ch === 'object' ? (ch.label ?? String(val)) : String(ch)) : String(val);
  };

  const lcd = createLcdPanel(lcdHost, {
    menu,
    lines: 2,
    widthChars: 20,
    screen: { measure: () => 20 },
    idle: () => {
      if (transient) return [transient.line1, transient.line2];
      const total = Math.max(1, presets.length);
      const curName = bridge?.getPresetName?.() || 'Init Saw';
      const idx = presets.indexOf(curName);
      const slot = idx >= 0 ? `P${String(idx + 1).padStart(2, '0')}/${String(total).padStart(2, '0')}` : 'SYX';
      return [`${t('lcd.bankLabel')}  ${slot}`, curName.slice(0, 20)];
    },
    editValue: (item) => formatParam(SPEC_BY_KEY.get(item?.paramId), bridge?.getParam?.(item?.paramId)),
    hooks: {
      onEdit: (paramId, dir) => {
        const sp = SPEC_BY_KEY.get(paramId);
        if (!sp) return;
        const cur = bridge?.getParam?.(paramId) ?? sp.defaultValue ?? 0;
        const next = Math.max(sp.min ?? 0, Math.min(sp.max ?? 127, cur + dir * (sp.step ?? 1)));
        safeSetBridgeParam(bridge, paramId, next);
        callbacks.onParamChanged?.(paramId, next);
      },
      onAction: (item) => {
        if (item?.paramId === 'PANIC') { bridge?.allNotesOff?.(); return; }
        const pid = String(item?.paramId || '');
        if (pid.startsWith('PRESET:')) {
          presetIdx = Number(pid.split(':')[1]) || 0;
          bridge?.loadFactoryPreset?.(presetIdx);
          callbacks.onParamChanged?.('preset', presetIdx);
        }
      },
    },
  });

  const makeOp = (textOrKey, action, isLiteral = false) => {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'abd-engine-btn';
    b.dataset.lcdAction = action;
    b.textContent = isLiteral ? textOrKey : t(textOrKey);
    b.addEventListener('click', () => callbacks.onAction?.(action));
    return b;
  };
  const seq1Btn = makeOp('SEQ 1', 'openSeq1', true);
  const seq2Btn = makeOp('SEQ 2', 'openSeq2', true);
  const arpBtn = makeOp('ARP', 'openArpeggiator', true);
  const fxBtn = makeOp('FX', 'openFxRack', true);
  const initBtn = makeOp('lcd.init', 'initPatch');
  const rndBtn = makeOp('lcd.rnd', 'randomize');
  const cmpBtn = makeOp('lcd.compare', 'compare');
  const panicBtn = makeOp('lcd.panic', 'panic');
  opsGroup.append(seq1Btn, seq2Btn, arpBtn, fxBtn, initBtn, rndBtn, cmpBtn, panicBtn);

  const showParam = (key, value) => {
    const sp = SPEC_BY_KEY.get(key);
    const label = (sp?.label || key || '').toUpperCase().slice(0, 20);
    transient = { line1: label, line2: `VAL: ${formatParam(sp, value)}`.slice(0, 20) };
    if (transientTimer) clearTimeout(transientTimer);
    transientTimer = setTimeout(() => { transient = null; transientTimer = null; lcd.repaint?.(); }, 1800);
    lcd.repaint?.();
  };

  return {
    bar,
    lcd,
    showParam,
    sync: () => lcd.repaint?.(),
    mountTelemetry: ({ voiceLedsEl } = {}) => {
      if (voiceLedsEl && voiceLedsEl.parentElement !== voicesSlot) {
        voicesSlot.innerHTML = '';
        voicesSlot.appendChild(voiceLedsEl);
      }
    },
    setLocale: () => {
      initBtn.textContent = t('lcd.init');
      rndBtn.textContent = t('lcd.rnd');
      cmpBtn.textContent = t('lcd.compare');
      panicBtn.textContent = t('lcd.panic');
      lcd.repaint?.();
    },
    destroy: () => { if (transientTimer) clearTimeout(transientTimer); syncStatus.destroy(); lcd.destroy?.(); bar.remove(); },
  };
}
