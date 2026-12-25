#!/usr/bin/env python3
"""Tomas de corrección (Fase 3):
  1) Glide con Unison activo (en modo poly el hardware no desliza notas solapadas).
  2) VCF Release con VCA mantenido abierto (amp_rel lento) para que la caída del filtro sea audible.
Salida: hw_captures/pro800_fixups_20261223/  (ids lut_flt_rel_* y glide_uni_*)
"""
import json
import pathlib
import sys

import mido

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pro800_hw_io import resolve_midi_out, resolve_audio_in, record_take  # noqa: E402
from pro800_hw_recipes import CC, _u16_grid, _note_recipe, SWITCH_ON  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "hw_captures" / "pro800_fixups_20261223"


def build():
    out = []
    # --- Glide con Unison (mono) ---
    for mode_lbl, mode_val, pts in (("time", 0, [16384, 32768, 49151, 65535]), ("rate", 64, [32768, 65535])):
        for u16 in pts:
            out.append({
                "id": f"glide_uni_{mode_lbl}_{u16:05d}", "group": "glide_uni",
                "ccs": {CC["glide_mode"]: mode_val, CC["unison"]: SWITCH_ON, CC["unison_detune"]: 0},
                "ccs_u16": {CC["glide"]: u16}, "volume": 90,
                "events": [
                    {"t": 0.1, "type": "note_on", "note": 48, "velocity": 100},
                    {"t": 0.8, "type": "note_on", "note": 72, "velocity": 100},
                    {"t": 0.82, "type": "note_off", "note": 48, "velocity": 0},
                    {"t": 9.0, "type": "note_off", "note": 72, "velocity": 0},
                ],
                "duration_s": 9.4, "notes": f"Glide Unison {mode_lbl} legato C3->C5 u16={u16} (CC7=90)",
            })
    # --- VCF Release con VCA abierto (amp_rel lento lento) ---
    fenv_base = {CC["cutoff"]: 18, CC["resonance"]: 100, CC["filter_env_amt"]: 127,
                 CC["osc_a_level"]: 100, CC["amp_att"]: 0, CC["amp_dec"]: 0, CC["amp_sus"]: 127,
                 CC["amp_env_speed"]: 127}
    for shp_lbl, shp in (("exp", 0), ("lin", 127)):
        for spd_lbl, spd in (("fast", 0), ("slow", 127)):
            for u16 in _u16_grid(9):
                ccs = {**fenv_base, CC["filter_env_shape"]: shp, CC["filter_env_speed"]: spd,
                       CC["filter_att"]: 0, CC["filter_dec"]: 0, CC["filter_sus"]: 127}
                rec = _note_recipe(
                    f"lut_flt_rel_{shp_lbl}_{spd_lbl}_{u16:05d}", "lut_env_fix", ccs,
                    ccs_u16={CC["filter_rel"]: u16, CC["amp_rel"]: 62000}, hold_s=0.5, tail_s=12.0,
                    pre_s=0.1, notes=f"VCF Release {shp_lbl}/{spd_lbl} u16={u16} (VCA release largo)",
                )
                out.append(rec)
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    midi_name = resolve_midi_out("PRO 800")
    audio_idx = resolve_audio_in("62")
    recipes = build()
    manifest_path = OUT / "manifest.json"
    manifest = {"hardware": "Behringer Pro-800", "suite": "fixups", "sample_rate": 96000, "takes": []}
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    done = {t["id"] for t in manifest["takes"]}
    with mido.open_output(midi_name) as port:
        for i, rec in enumerate(recipes, 1):
            wav = OUT / f"{i:03d}_{rec['id']}.wav"
            if rec["id"] in done and wav.is_file():
                continue
            res = record_take(port, audio_idx, 0, rec, wav, sr=96000, channels=1, channel_offset=0, settle_s=0.25)
            res.update({"ccs": rec.get("ccs", {}), "ccs_u16": rec.get("ccs_u16", {}),
                        "events": rec["events"], "notes": rec["notes"]})
            if rec.get("volume") is not None:
                res["volume_cc7"] = rec["volume"]
            manifest["takes"] = [t for t in manifest["takes"] if t["id"] != rec["id"]] + [res]
            manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"[{i:02d}/{len(recipes)}] {rec['id']} peak={res['peak_dbfs']} rms={res['rms_dbfs']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
