import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { mountStandalonePro008 } from '../WebUI/src/main.js';

describe('ABDPro008 6-Module MIDI Effects & WASM Deployment', () => {
  let root;
  let app;

  beforeEach(() => {
    document.body.innerHTML = '<div id="app"></div>';
    root = document.getElementById('app');
    app = mountStandalonePro008(root, { locale: 'es', initialPolarity: 'dark' });
  });

  afterEach(() => {
    vi.useRealTimers();
    app?.destroy?.();
    document.querySelectorAll('dialog').forEach((d) => d.remove());
    document.body.innerHTML = '';
  });

  it('abre el modal Efectos MIDI con 6 pestañas, LEDs y cero <select>', () => {
    app.shell.navBar.options.onAction('openMidiEffects');
    const dlg = document.querySelector('dialog.abd-midi-dialog');
    expect(dlg).not.toBeNull();
    expect(dlg.querySelectorAll('select').length).toBe(0);
    expect(dlg.querySelectorAll('[data-midi-tab]').length).toBe(6);
    expect(dlg.querySelector('#midi-modal-part-val')).toBeNull();
  });

  it('procesa Velocity + Scale/Harmonizer + Chase Echo en notas del teclado hacia bridge.noteOn', () => {
    vi.useFakeTimers();
    const noteOnSpy = vi.spyOn(app.bridge, 'noteOn');
    app.shell.navBar.options.onAction('openMidiEffects');

    const dlg = document.querySelector('dialog.abd-midi-dialog');
    dlg.querySelector('[data-midi-preset="1"]')?.click(); // Chase P2: Fast U-L
    expect(dlg.querySelector('[data-midi-led="chase"]')?.classList.contains('is-on')).toBe(true);

    dlg.querySelector('[data-midi-tab="scale_harm"]')?.click();
    dlg.querySelector('[data-midi-preset="1"]')?.click(); // C Maj +3rd

    app.toolsModals.handleKeyboardNote(61, true, 0.8);
    expect(noteOnSpy).toHaveBeenCalledTimes(2); // snapped +3rd
    vi.advanceTimersByTime(1000);
    expect(noteOnSpy).toHaveBeenCalledTimes(4); // + 2 Chase echoes
  });

  it('mantiene sincronizados abdpro008_dsp.wasm y pro008Worklet.js para carga web', () => {
    const repoRoot = path.resolve(__dirname, '..');
    expect(fs.existsSync(path.join(repoRoot, 'WebUI', 'public', 'wasm', 'abdpro008_dsp.wasm'))).toBe(true);
    expect(fs.existsSync(path.join(repoRoot, 'WebUI', 'public', 'wasm', 'pro008Worklet.js'))).toBe(true);
    expect(fs.existsSync(path.join(repoRoot, 'WebUI', 'dist', 'wasm', 'abdpro008_dsp.wasm'))).toBe(true);
    expect(fs.existsSync(path.join(repoRoot, 'WebUI', 'dist', 'wasm', 'pro008Worklet.js'))).toBe(true);
  });
});
