#!/usr/bin/env python3
"""Tomas de corrección 2 (2026-12-24):
  1) Glide Unison modo Time con hold largo de la 1a nota (4 s) -> tiempo de glide real.
  2) Mod Delay con LFO1 en frecuencia fija rápida por CC28 14-bit (65535 -> ~23.4 Hz fast).
     (control negativo: LFO1->VCA no muestra ramp en esta sesion)
  3) Mod Delay real (CC33) sobre el vibrato VIB LFO2 con VIB Speed fijo rápido (CC34=65535, 33.26 Hz),
     mw_target=LFO, MW=0, vib_amt=8 -> retardo + fade medibles (ids mod_delay_vib3_*).
Salida: hw_captures/pro800_fixups2_20261224/  (no borra nada; salta tomas ya existentes)
"""
import json
import pathlib
import sys

import mido

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pro800_hw_io import resolve_midi_out, resolve_audio_in, record_take  # noqa: E402
from pro800_hw_recipes import CC, _u16_grid, SWITCH_ON, LFO_SHAPE_CC, LFO_TARGET_OSC_CC  # noqa: E402
from pro800_laws import mod_delay_sec  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "hw_captures" / "pro800_fixups2_20261224"
LFO_FAST_U16 = 65535  # CC28 14-bit: LFO fast maximo


def build():
    out = []
    # --- Glide Unison modo Time, hold largo de la primera nota (CC30 = 32768, 49151, 65535) ---
    for u16 in (32768, 49151, 65535):
        out.append({
            "id": f"glide_time_long_{u16:05d}", "group": "glide_uni_long",
            "ccs": {CC["glide_mode"]: 0, CC["unison"]: SWITCH_ON, CC["unison_detune"]: 0},
            "ccs_u16": {CC["glide"]: u16}, "volume": 90,
            "events": [
                {"t": 0.15, "type": "note_on", "note": 48, "velocity": 100},
                {"t": 4.15, "type": "note_on", "note": 72, "velocity": 100},
                {"t": 4.17, "type": "note_off", "note": 48, "velocity": 0},
                {"t": 12.15, "type": "note_off", "note": 72, "velocity": 0},
            ],
            "duration_s": 12.6,
            "notes": f"Glide Unison Time legato C3->C5 u16={u16}, 1a nota 4 s (CC7=90)",
        })
    # --- Mod Delay con LFO fijo rapido (CC28 por 14 bits) ---
    for u16 in _u16_grid(11):
        d = mod_delay_sec(u16 / 65535.0)
        hold = max(2.0, min(13.5, d * 1.35 + 1.0))
        out.append({
            "id": f"lut_mod_delay_fast_{u16:05d}", "group": "mod_delay_fast",
            "ccs": {CC["lfo_amt"]: 96, CC["lfo_shape"]: LFO_SHAPE_CC["sin"],
                    CC["lfo_dest"]: LFO_TARGET_OSC_CC["vca"]},
            "ccs_u16": {CC["lfo_freq"]: LFO_FAST_U16, CC["mod_delay"]: u16},
            "events": [
                {"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                {"t": round(0.1 + hold, 3), "type": "note_off", "note": 60, "velocity": 0},
            ],
            "duration_s": round(0.1 + hold + 0.15, 3),
            "notes": f"Mod Delay u16={u16} con LFO fast CC28=65535 (14-bit, ~23.4 Hz); ley: {d:.3f} s",
        })
    # --- Mod Delay real: retardo del vibrato VIB LFO2 (mw_target=LFO, MW=0, vib_amt=8) ---
    for u16 in _u16_grid(11):
        d = mod_delay_sec(u16 / 65535.0)
        hold = round(max(2.5, min(25.0, d * 2.2 + 3.0)), 2)
        out.append({
            "id": f"mod_delay_vib3_{u16:05d}", "group": "mod_delay_vib3",
            "ccs": {CC["mod_wheel"]: 0, CC["mw_target"]: 0, CC["vib_amt"]: 8},
            "ccs_u16": {CC["vib_speed"]: LFO_FAST_U16, CC["mod_delay"]: u16},
            "events": [
                {"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                {"t": round(0.1 + hold, 3), "type": "note_off", "note": 60, "velocity": 0},
            ],
            "duration_s": round(0.1 + hold + 0.15, 3),
            "notes": f"Mod Delay u16={u16} sobre VIB LFO2 (mw_target=LFO, MW=0, vib_amt=8, CC34=65535 ~33 Hz); ley: {d:.3f} s",
        })
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    midi_name = resolve_midi_out("PRO 800")
    audio_idx = resolve_audio_in("62")
    recipes = build()
    manifest_path = OUT / "manifest.json"
    manifest = {"hardware": "Behringer Pro-800", "suite": "fixups2", "sample_rate": 96000, "takes": []}
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    existing = {t["id"]: t["wav"] for t in manifest["takes"]}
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
            if rec.get("volume") is not None:
                res["volume_cc7"] = rec["volume"]
            manifest["takes"] = [t for t in manifest["takes"] if t["id"] != rec["id"]] + [res]
            manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"[{i:02d}/{len(recipes)}] {rec['id']} peak={res['peak_dbfs']} rms={res['rms_dbfs']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
