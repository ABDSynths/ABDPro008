/**
 * ABDPro008 — ui/keyboardMount.js
 * Mounts the shared @abdsynths/midi-keyb collapsible footer + KeyboardMasterStrip on the right (< 60 lines).
 */

import { createKeyboard } from '@abdsynths/midi-keyb';
import { UnitBindingScope, mountKeyboardMasterStrip } from '@abdsynths/shared/components/unit-kit';
import { PRO008_PARAM_LOOKUP } from '../panel/pro008ParamSpecs.js';
import { PRO008_STANDALONE_UNIT_ID } from '../panel/pro008BlockDrawer.js';

export function mountStandaloneKeyboard(keyboardEl, bridge, options = {}) {
  if (!keyboardEl) return null;
  keyboardEl.innerHTML = `
    <div class="pro008-fx-rack-host" id="pro008-fx-rack-host"></div>
    <footer class="keyboard-container pro008-keyboard-footer" id="synth-keyboard-footer">
      <div class="keyboard-lower-section">
        <div class="wheels-block"><div id="pitch-wheel-container"></div><div id="mod-wheel-container"></div></div>
        <div class="kbd-octave-controls">
          <button id="oct-up" class="kbd-octave-btn" type="button"><span>OCT +</span><div class="kbd-octave-led" id="led-up"></div></button>
          <button id="oct-down" class="kbd-octave-btn" type="button"><span>OCT -</span><div class="kbd-octave-led" id="led-down"></div></button>
        </div>
        <div id="piano-keyboard"></div>
        <div class="kbd-master-volume" id="kbd-master-volume"></div>
      </div>
    </footer>`;
  const kbd = createKeyboard({
    containerId: 'piano-keyboard', wheelPitchId: 'pitch-wheel-container', wheelModId: 'mod-wheel-container',
    octUpId: 'oct-up', octDownId: 'oct-down', ledUpId: 'led-up', ledDownId: 'led-down',
    onNoteOn: (n, v) => { if (!options.onNoteInput?.(n, true, v)) bridge.noteOn(n, v); }, onNoteOff: (n) => { if (!options.onNoteInput?.(n, false, 0)) bridge.noteOff(n); },
    onPitchBend: (v) => bridge.setPitchBend?.(v), onModWheel: (v) => bridge.setModWheel?.(v),
    onSustainChange: (d) => bridge.setSustainPedal(d), onPanic: () => bridge.allNotesOff(),
    onCollapseChange: (c) => document.getElementById('synth-keyboard-footer')?.classList.toggle('collapsed', c),
    config: { numOctaves: 4, startNote: 36, maxOctaveShift: 3, velocitySource: 'yPosition', velocityCurve: 'normal', enableCollapse: true, enableIvoryTexture: true, enableQwerty: true, showQwertyLabels: true, enableHold: true, enableRetrig: true, enableTouch: true },
  });

  const masterHost = keyboardEl.querySelector('#kbd-master-volume');
  const scope = new UnitBindingScope();
  let locale = options.locale === 'en' ? 'en' : 'es';
  const masterStrip = masterHost ? mountKeyboardMasterStrip(masterHost, {
    bridge,
    scope,
    unitId: PRO008_STANDALONE_UNIT_ID,
    tuneSpec: PRO008_PARAM_LOOKUP.get('masterTune'),
    panSpec: PRO008_PARAM_LOOKUP.get('masterPan'),
    volumeSpec: PRO008_PARAM_LOOKUP.get('mainVolume'),
    getLocale: () => locale,
    size: 48,
    numLeds: 15,
  }) : null;
  scope.sync(bridge?.getState?.() || {}, bridge);
  const unsub = bridge?.onStateChange?.((st) => scope.sync(st, bridge));

  return {
    ...kbd,
    setLocale: (nextLoc) => { locale = nextLoc === 'en' ? 'en' : 'es'; masterStrip?.setLocale?.(locale); },
    destroy: () => { unsub?.(); masterStrip?.destroy?.(); scope.destroy(); kbd?.destroy?.(); },
  };
}
