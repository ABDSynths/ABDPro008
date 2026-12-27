/**
 * ABDPro008 — bank/pro008SyxCodec.js
 * Wraps canonical Pro-800 SysEx codec and adds oscillator Free/Semi/Oct range fields (bytes 74/75).
 */

import {
  parsePro008Syx as sharedParse,
  buildPro008Syx as sharedBuild,
  unpack7to8,
  pack8to7,
} from '@abdsynths/shared/components/synthEngines/Pro008/pro008SysexCodec.js';

export { unpack7to8, pack8to7 };

const PRO800_HEADER = [0x00, 0x20, 0x32, 0x00, 0x01, 0x24, 0x00];
const CMD_PATCH = 0x78;
const decodeMode = (m) => (m <= 2 ? m : 0);

export function parsePro008Syx(bytes) {
  const data = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes || []);
  const entries = sharedParse(data);
  let entryIdx = 0;
  for (let pos = 0; pos < data.length; pos += 1) {
    if (data[pos] !== 0xf0) continue;
    let end = pos + 1;
    while (end < data.length && data[end] !== 0xf7) end += 1;
    if (end >= data.length) break;
    const len = end - pos + 1;
    const hdrOk = len > 12 && PRO800_HEADER.every((b, i) => data[pos + 1 + i] === b) && data[pos + 8] === CMD_PATCH;
    if (hdrOk) {
      const raw = unpack7to8(data.subarray(pos + 11, end));
      if (raw.length > 75 && entries[entryIdx]) {
        entries[entryIdx].params.oscAFreqMode = decodeMode(raw[74]);
        entries[entryIdx].params.oscBFreqMode = decodeMode(raw[75]);
        entryIdx += 1;
      }
    }
    pos = end;
  }
  return entries;
}

export function buildPro008Syx(params = {}, name = 'Init Saw', slot = 0) {
  const base = sharedBuild(params, name, slot);
  const raw = unpack7to8(base.subarray(11, base.length - 1));
  raw[74] = Math.max(0, Math.min(2, Math.round(Number(params.oscAFreqMode ?? 0))));
  raw[75] = Math.max(0, Math.min(2, Math.round(Number(params.oscBFreqMode ?? 0))));
  const packed = pack8to7(raw);
  const out = new Uint8Array(12 + packed.length);
  out.set(base.subarray(0, 11), 0);
  out.set(packed, 11);
  out[out.length - 1] = 0xf7;
  return out;
}
