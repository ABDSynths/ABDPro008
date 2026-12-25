#!/usr/bin/env python3
"""Sonda de resolución CC 14-bit (Fase 0/3): verifica si MSB+LSB y el LSB (CC fine) tienen efecto real
en el hardware Pro-800 para CC15 (cutoff, auto-oscilación), CC8 (free) y CC17 (filter env amount).

Uso: python probe_cc_resolution.py
"""
import sys
import time
import pathlib
import json

import mido

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pro800_hw_io import (resolve_midi_out, resolve_audio_in, record_take, send_param_u16, _send_cc_dict)  # noqa: E402
from pro800_hw_recipes import CC, clean_init_ccs  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "hw_captures" / "pro800_cc_resolution_probe"


def main() -> int:
    midi_name = resolve_midi_out("PRO 800")
    audio_idx = resolve_audio_in("62")
    ch0 = 0
    OUT.mkdir(parents=True, exist_ok=True)
    recipes = []
    # --- CC15 cutoff self-osc: 7-bit only vs 14-bit ---
    for v in (0, 30, 31, 32, 33, 34, 48, 63, 64, 65, 66, 96, 97, 127):
        recipes.append({"id": f"cut_msb7_{v:03d}", "group": "cc15", "ccs": {CC["cutoff"]: v, CC["resonance"]: 127, CC["osc_a_level"]: 0, CC["noise"]: 0},
                        "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100}, {"t": 1.5, "type": "note_off", "note": 60, "velocity": 0}],
                        "duration_s": 1.8, "notes": f"CC15 7-bit only = {v}"})
    for lsb in (0, 1, 16, 32, 64, 96, 127):
        u16 = 32768 + lsb * 4  # msb=64, lsb=lsb  -> val14 = 8192+lsb
        recipes.append({"id": f"cut_u16_msb64_lsb{lsb:03d}", "group": "cc15_u16", "ccs": {CC["resonance"]: 127, CC["osc_a_level"]: 0, CC["noise"]: 0},
                        "ccs_u16": {CC["cutoff"]: u16},
                        "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100}, {"t": 1.5, "type": "note_off", "note": 60, "velocity": 0}],
                        "duration_s": 1.8, "notes": f"CC15 14-bit msb=64 lsb={lsb}"})
    # --- CC8 Free: 7-bit only ---
    for v in (0, 31, 32, 33, 63, 64, 65, 95, 96, 97, 127):
        recipes.append({"id": f"free_msb7_{v:03d}", "group": "cc8", "ccs": {CC["osc_a_freq_mode"]: 0, CC["osc_a_freq"]: v},
                        "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100}, {"t": 1.0, "type": "note_off", "note": 60, "velocity": 0}],
                        "duration_s": 1.3, "notes": f"CC8 Free 7-bit only = {v}"})
    # --- CC17 filter env amount: 7-bit only vs 14-bit (medida por excursion de brillo) ---
    for v in (0, 16, 32, 47, 48, 49, 63, 64, 65, 96, 112, 127):
        recipes.append({"id": f"fenv_msb7_{v:03d}", "group": "cc17", "ccs": {CC["filter_env_amt"]: v, CC["cutoff"]: 20, CC["resonance"]: 112,
                        CC["filter_env_shape"]: 127, CC["filter_env_speed"]: 0, CC["filter_att"]: 0, CC["filter_dec"]: 60, CC["filter_sus"]: 0,
                        CC["filter_rel"]: 0, CC["osc_a_level"]: 100},
                        "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100}, {"t": 1.5, "type": "note_off", "note": 60, "velocity": 0}],
                        "duration_s": 1.8, "notes": f"CC17 filter env amt 7-bit = {v}"})

    manifest = {"hardware": "Behringer Pro-800", "suite": "cc_resolution_probe", "sample_rate": 96000, "takes": []}
    with mido.open_output(midi_name) as port:
        for i, rec in enumerate(recipes, 1):
            wav = OUT / f"{i:03d}_{rec['id']}.wav"
            if wav.is_file():
                continue
            res = record_take(port, audio_idx, ch0, rec, wav, sr=96000, channels=1, channel_offset=0, settle_s=0.25)
            res.update({"ccs": rec["ccs"], "ccs_u16": rec.get("ccs_u16", {}), "events": rec["events"], "notes": rec["notes"]})
            manifest["takes"].append(res)
            print(i, rec["id"], res["peak_dbfs"], flush=True)
            (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
