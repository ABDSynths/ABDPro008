#!/usr/bin/env python3
"""Sondas de cierre 5 (2026-12-24) — barridos LFO corregidos a 14-bit reales:
  1) LFO Amount -> Freq / Filter / PW (9 pts cada uno, ids lut_lfo_amt_*): lfo_freq=22937 via ccs_u16.
  2) Mod Delay sobre VIB LFO2 (11 pts, ids lut_mod_delay_*): mw_target=LFO, MW=0, vib_amt=8,
     vib_speed=65535 (33.26 Hz) via ccs_u16, mod_delay 0..65535 via ccs_u16 (sin mascara &0x7F).
  3) Vibrato Amount con MW=127 y mw_target=Vibrato (9 pts, ids lut_vib_amt_*):
     vib_speed=32768 via ccs_u16, vib_amt 0..65535 via ccs_u16.
Resume-safe: salta tomas cuyo id ya existe en el manifiesto y su wav existe. No borra nada.
"""
import json
import pathlib
import sys

import mido

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pro800_hw_io import resolve_midi_out, resolve_audio_in, record_take  # noqa: E402
from pro800_hw_recipes import (CC, _u16_grid, LFO_SHAPE_CC, LFO_TARGET_OSC_CC,  # noqa: E402
                               LFO_DEST_SWITCH_CC, SWITCH_ON)
from pro800_laws import mod_delay_sec  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "hw_captures" / "pro800_fixups5_20261224"
LFO_FREQ_U16 = 22937


def build():
    out = []
    # 1) LFO Amount -> Freq / Filter / PW (14-bit real en lfo_amt y lfo_freq)
    dests = {
        "freq": {LFO_DEST_SWITCH_CC["freq"]: SWITCH_ON},
        "filter": {LFO_DEST_SWITCH_CC["filter"]: SWITCH_ON},
        "pw": {LFO_DEST_SWITCH_CC["pw"]: SWITCH_ON, CC["osc_a_saw"]: 0, CC["osc_a_rect"]: 127},
    }
    for d_lbl, d_cc in dests.items():
        for u16 in _u16_grid(9):
            ccs = {CC["lfo_shape"]: LFO_SHAPE_CC["sin"], **d_cc}
            if d_lbl == "filter":
                ccs.update({CC["cutoff"]: 48, CC["resonance"]: 96})
            out.append({
                "id": f"lut_lfo_amt_{d_lbl}_{u16:05d}", "group": "lfo_amt_fix",
                "ccs": ccs,
                "ccs_u16": {CC["lfo_amt"]: u16, CC["lfo_freq"]: LFO_FREQ_U16},
                "events": [
                    {"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                    {"t": 2.5, "type": "note_off", "note": 60, "velocity": 0},
                ],
                "duration_s": 2.65,
                "notes": f"LFO Amount {d_lbl} u16={u16} (lfo_freq=22937 14-bit, sin mascara)",
            })

    # 2) Mod Delay real sobre vibrato VIB LFO2 (CC33 14-bit, CC34=65535 14-bit)
    for u16 in _u16_grid(11):
        d = mod_delay_sec(u16 / 65535.0)
        hold = round(max(2.6, min(24.0, d * 2.2 + 2.8)), 2)
        out.append({
            "id": f"lut_mod_delay_{u16:05d}", "group": "mod_delay_vib_fix",
            "ccs": {CC["mod_wheel"]: 0, CC["mw_target"]: 0, CC["vib_amt"]: 8},
            "ccs_u16": {CC["vib_speed"]: 65535, CC["mod_delay"]: u16},
            "events": [
                {"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                {"t": round(0.1 + hold, 3), "type": "note_off", "note": 60, "velocity": 0},
            ],
            "duration_s": round(0.1 + hold + 0.15, 3),
            "notes": f"Mod Delay u16={u16} sobre VIB LFO2 (mw_target=LFO, MW=0, vib_amt=8, CC34=65535); ley: {d:.3f} s",
        })

    # 3) Vibrato Amount con MW=127 y target=Vibrato (CC34=32768 14-bit)
    vib_base = {CC["mod_wheel"]: 127, CC["mw_target"]: 64, CC["mw_amt"]: 96}
    for u16 in _u16_grid(9):
        out.append({
            "id": f"lut_vib_amt_{u16:05d}", "group": "vib_amt_fix",
            "ccs": vib_base,
            "ccs_u16": {CC["vib_amt"]: u16, CC["vib_speed"]: 32768},
            "events": [
                {"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                {"t": 2.3, "type": "note_off", "note": 60, "velocity": 0},
            ],
            "duration_s": 2.45,
            "notes": f"Vibrato Amount u16={u16} (MW=127, mw_target=Vibrato, mw_amt=96, vib_speed=32768 14-bit)",
        })
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    midi_name = resolve_midi_out("PRO 800")
    audio_idx = resolve_audio_in("62")
    recipes = build()
    manifest_path = OUT / "manifest.json"
    manifest = {"hardware": "Behringer Pro-800", "suite": "fixups5", "sample_rate": 96000, "takes": []}
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    existing = {t["id"]: t["wav"] for t in manifest["takes"]}
    print(f"total recetas: {len(recipes)} | duracion nominal: {sum(r['duration_s'] for r in recipes):.1f} s", flush=True)
    with mido.open_output(midi_name) as port:
        for i, rec in enumerate(recipes, 1):
            wav = OUT / f"{i:03d}_{rec['id']}.wav"
            if rec["id"] in existing and (OUT / existing[rec["id"]]).is_file():
                print(f"[{i:02d}/{len(recipes)}] SKIP {rec['id']}", flush=True)
                continue
            res = record_take(port, audio_idx, 0, rec, wav, sr=96000, channels=1, channel_offset=0, settle_s=0.25)
            res.update({"ccs": rec.get("ccs", {}), "ccs_u16": rec.get("ccs_u16", {}),
                        "events": rec["events"], "notes": rec["notes"]})
            existing[rec["id"]] = res["wav"]
            manifest["takes"] = [t for t in manifest["takes"] if t["id"] != rec["id"]] + [res]
            manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"[{i:02d}/{len(recipes)}] {rec['id']} dur={rec['duration_s']} peak={res['peak_dbfs']} rms={res['rms_dbfs']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
