import { describe, expect, it, vi } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { createPro008Bridge } from './bridge/Pro008Bridge.js';
import { mountStandalonePro008 } from './main.js';

const MEANTONE_SYX = path.resolve(__dirname, '../../DOCS/pro800-main/patches/pro800-101-Meantone.syx');
const MEANTONE_CENTS = [0, -24.71, -7.71, 10.5, -13.21, 3.21, -21.71, -3.21, -27.71, -10.5, 7.71, -17.71];

describe('ABDPro008 Micro-Tuning .syx import', () => {
  it('hydrates the modal with Meantone and sends the deviations to WASM audio', async () => {
    document.body.innerHTML = '<div id="app"></div>';
    const root = document.getElementById('app');
    const bridge = createPro008Bridge();
    const setStateJson = vi.fn();
    bridge.wasmTransport = { setStateJson };
    const app = mountStandalonePro008(root, { locale: 'es', initialPolarity: 'dark', bridge });
    try {
      app.shell.navBar.options.onAction('openMicroTuning');
      const dialog = document.querySelector('.abd-tuning-dialog');
      expect(dialog).not.toBeNull();
      expect(dialog.querySelector('[data-tuning-preset="12tet"]').classList.contains('is-active')).toBe(true);

      const bytes = new Uint8Array(fs.readFileSync(MEANTONE_SYX));
      const res = await bridge.importSyxBytes(bytes, 0);
      expect(res.ok).toBe(true);
      expect(res.presetName).toBe('Meantone');
      expect(bridge.getMicroTuning()).toEqual(MEANTONE_CENTS);

      const chip = dialog.querySelector('[data-tuning-preset="meantone"]');
      expect(chip.classList.contains('is-active')).toBe(true);
      expect(chip.getAttribute('aria-pressed')).toBe('true');
      expect(Number(dialog.querySelector('[data-tuning-slider="1"]').value)).toBeCloseTo(-24.7, 1);
      expect(dialog.querySelector('[data-tuning-value="1"]').textContent).toBe('-24.7 c');

      expect(setStateJson).toHaveBeenCalled();
      const payload = JSON.parse(setStateJson.mock.calls.at(-1)[0]);
      expect(payload.presetName).toBe('Meantone');
      expect(payload.tunePerNoteCents).toEqual(MEANTONE_CENTS);
    } finally {
      app.destroy?.();
      document.body.innerHTML = '';
    }
  });
});
