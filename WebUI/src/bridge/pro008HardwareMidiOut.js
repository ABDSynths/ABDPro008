/**
 * ABDPro008 — bridge/pro008HardwareMidiOut.js
 * Contract-driven parameter -> MIDI CC (7/14-bit) / NRPN encoder from registry.gen.js (< 70 lines).
 */

import { PARAMETERS_SPEC } from '../contracts/registry.gen.js';

const PARAM_MAP = new Map(PARAMETERS_SPEC.parameters.map((p) => [p.id, p]));

function coarseToFineCc(cc) {
  if (cc >= 8 && cc <= 23) return cc + 72;
  if (cc >= 24 && cc <= 37) return cc + 76;
  if (cc >= 39 && cc <= 42) return cc + 75;
  return 0;
}

export function encodePro008ParamMidiMessages(key, value, { channel = 1, useNrpn = false, fine14Bit = true } = {}) {
  const num = Number(value);
  const spec = PARAM_MAP.get(key);
  if (!spec || !Number.isFinite(num)) return [];
  const ch = (Math.max(1, Math.min(16, Number(channel) || 1)) - 1) & 0x0f;
  const st = 0xb0 | ch;
  const span = Math.max(1e-6, spec.max - spec.min);
  const u = Math.max(0, Math.min(1, (num - spec.min) / span));

  if (useNrpn || spec.cc < 0) {
    const v14 = Math.max(0, Math.min(16383, Math.round(u * 16383)));
    return [
      new Uint8Array([st, 99, (spec.index >> 7) & 0x7f]),
      new Uint8Array([st, 98, spec.index & 0x7f]),
      new Uint8Array([st, 6, (v14 >> 7) & 0x7f]),
      new Uint8Array([st, 38, v14 & 0x7f]),
    ];
  }

  if (spec.isDiscrete) {
    const iv = Math.max(spec.min, Math.min(spec.max, Math.round(num)));
    let w = iv >= 1 ? 64 : 0;
    if (spec.cc === 57) w = Math.min(127, iv * 22 + 10);
    else if (spec.cc === 59) w = iv & 31;
    else if (spec.cc === 60) w = iv === 2 ? 96 : (iv === 1 ? 48 : 0);
    else if (spec.cc === 67 || spec.cc === 68 || spec.cc === 69) w = iv * 32;
    else if (spec.cc === 73) w = Math.min(127, iv * 18 + 8);
    return [new Uint8Array([st, spec.cc & 0x7f, w & 0x7f])];
  }

  const v14 = Math.max(0, Math.min(16383, Math.round(u * 16383)));
  const msgs = [new Uint8Array([st, spec.cc & 0x7f, (v14 >> 7) & 0x7f])];
  const fine = coarseToFineCc(spec.cc);
  if (fine14Bit && fine >= 80) msgs.push(new Uint8Array([st, fine, v14 & 0x7f]));
  return msgs;
}
