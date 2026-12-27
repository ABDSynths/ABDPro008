import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { buildPro008Syx, parsePro008Syx } from './pro008SyxCodec.js';

describe('pro008SyxCodec', () => {
  it('parses real PRO-800_Presets_v1.4.4.syx (100 patches)', () => {
    const syxPath = path.resolve(__dirname, '../../../DOCS/PRO-800_Presets_v1-4-4.syx/PRO-800_Presets_v1.4.4.syx');
    const bytes = new Uint8Array(fs.readFileSync(syxPath));
    const entries = parsePro008Syx(bytes);
    expect(entries.length).toBe(100);
    expect(entries[0].name).toBe('Organ I');
    expect(entries[4].name).toBe('Metallic I');
    expect(entries[99].name).toBe('Alien');
  });

  it('roundtrips buildPro008Syx -> parsePro008Syx cleanly', () => {
    const syx = buildPro008Syx({
      filterCutoff: 88, filterResonance: 42, oscASaw: 1, oscASync: 1,
      oscAFreqMode: 1, oscBFreqMode: 2, bendTarget: 2, lfoOscTarget: 1, modWheelAmount: 3, modWheelTarget: 1,
    }, 'Test Patch', 12);
    expect(syx.length).toBe(210);
    const parsed = parsePro008Syx(syx);
    expect(parsed.length).toBe(1);
    expect(parsed[0].slot).toBe(12);
    expect(parsed[0].name).toBe('Test Patch');
    expect(Math.abs(parsed[0].params.filterCutoff - 88)).toBeLessThan(0.02);
    expect(parsed[0].params.oscASync).toBe(1);
    expect(parsed[0].params.oscAFreqMode).toBe(1);
    expect(parsed[0].params.oscBFreqMode).toBe(2);
    expect(parsed[0].params.bendTarget).toBe(2);
    expect(parsed[0].params.lfoOscTarget).toBe(1);
    expect(parsed[0].params.modWheelAmount).toBe(3);
    expect(parsed[0].params.modWheelTarget).toBe(1);
  });

  it('roundtrips the full 5-bit lfoDest mask and keeps legacy lfoOscTarget aligned', () => {
    for (const mask of [0, 1, 2, 4, 8, 16, 24, 29, 31]) {
      const parsed = parsePro008Syx(buildPro008Syx({ lfoDest: mask }, 'LfoMask', 0));
      expect(parsed[0].params.lfoDest).toBe(mask);
      expect(parsed[0].params.lfoOscTarget).toBe((mask & 24) === 8 ? 1 : ((mask & 24) === 16 ? 2 : 0));
    }
    const legacy = parsePro008Syx(buildPro008Syx({ lfoOscTarget: 2 }, 'Legacy', 0));
    expect(legacy[0].params.lfoDest).toBe(16);
    expect(legacy[0].params.lfoOscTarget).toBe(2);
  });

  it('preserves lfoDest bit 64 (VCA) and maps SysEx pitchbendRange 0x6000 to 12 st', () => {
    const vca = parsePro008Syx(buildPro008Syx({ lfoDest: 65 }, 'LfoVca', 0));
    expect(vca[0].params.lfoDest).toBe(65);
    const def = parsePro008Syx(buildPro008Syx({ pitchbendRange: 127 }, 'PB12', 0));
    expect(def[0].params.pitchbendRange).toBeCloseTo(127, 0);
    expect(def[0].params.pitchbendRange / 127 * 12).toBeCloseTo(12, 1);
    const syxPath = path.resolve(__dirname, '../../../DOCS/PRO-800_Presets_v1-4-4.syx/PRO-800_Presets_v1.4.4.syx');
    const real = parsePro008Syx(new Uint8Array(fs.readFileSync(syxPath)));
    expect(real[0].params.pitchbendRange).toBeCloseTo(127, 0);
  });
});
