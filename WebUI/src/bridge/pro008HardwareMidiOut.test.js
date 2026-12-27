import { describe, expect, it } from 'vitest';
import { PARAMETERS_SPEC } from '../contracts/registry.gen.js';
import { encodePro008ParamMidiMessages } from './pro008HardwareMidiOut.js';

describe('pro008HardwareMidiOut', () => {
  it('encodes 14-bit CC coarse+fine and discrete switches from registry.gen.js', () => {
    expect(PARAMETERS_SPEC.parameters.length).toBe(83);
    const cut = encodePro008ParamMidiMessages('filterCutoff', 63.5, { channel: 2 });
    expect(cut.length).toBe(2);
    expect(Array.from(cut[0])).toEqual([0xb1, 15, 64]);
    expect(cut[1][1]).toBe(15 + 72);

    const sw = encodePro008ParamMidiMessages('unison', 1, { channel: 1 });
    expect(sw.length).toBe(1);
    expect(Array.from(sw[0])).toEqual([0xb0, 65, 64]);

    const modeA = encodePro008ParamMidiMessages('oscAFreqMode', 1, { channel: 1 });
    const modeB = encodePro008ParamMidiMessages('oscBFreqMode', 2, { channel: 1 });
    expect(Array.from(modeA[0])).toEqual([0xb0, 68, 32]);
    expect(Array.from(modeB[0])).toEqual([0xb0, 69, 64]);
  });

  it('encodes 14-bit NRPN messages using canonical parameter index', () => {
    const msgs = encodePro008ParamMidiMessages('filterCutoff', 63.5, { channel: 1, useNrpn: true });
    expect(msgs.length).toBe(4);
    expect(Array.from(msgs[0])).toEqual([0xb0, 99, 0]);
    expect(Array.from(msgs[1])).toEqual([0xb0, 98, 17]);
    expect(Array.from(msgs[2])).toEqual([0xb0, 6, 64]);
  });
});
