#!/usr/bin/env python3
"""Sondas de cierre 7 (2026-12-24) — 12 tomas:
  1) PolyMod FEnv -> FreqA exacto (2 tomas): pm_filter_env u16=0 y 65535 con Filter Env
     sostenido al maximo (att=0, dec=0, sus=127, lin, fast).
  2) Suma multi-forma de PolyMod OscB (10 tomas): OscB Free u=0 (~32.7 Hz), osc_b_level=0,
     CC27=65535. Combos Saw, Tri, Rect, Tri+Rect, Saw+Tri+Rect para OscB->FreqA (5) y
     OscB->VCF (5, cutoff=24576, res=32).
Resume-safe: salta tomas cuyo id ya existe en el manifiesto y su wav existe. No borra nada.
"""
import json
import pathlib
import sys

import mido

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pro800_hw_io import resolve_midi_out, resolve_audio_in, record_take  # noqa: E402
from pro800_hw_recipes import CC, SWITCH_ON  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "hw_captures" / "pro800_fixups7_20261224"

COMBOS = (
    ("none", 0, 0, 0),
    ("saw", 127, 0, 0),
    ("tri", 0, 127, 0),
    ("rect", 0, 0, 127),
    ("trirect", 0, 127, 127),
    ("all3", 127, 127, 127),
)


def build():
    out = []
    # ---------------- 1) PolyMod FEnv -> FreqA (env sostenido al maximo) ----------------
    fenv_base = {
        CC["pm_dest_freq_a"]: 127, CC["pm_dest_filter"]: 0, CC["pm_osc_b"]: 0,
        CC["osc_a_saw"]: 127, CC["osc_a_tri"]: 0, CC["osc_a_rect"]: 0, CC["osc_a_level"]: 100,
        CC["osc_b_saw"]: 127, CC["osc_b_tri"]: 0, CC["osc_b_rect"]: 0,
        CC["cutoff"]: 127, CC["resonance"]: 0, CC["filter_env_amt"]: 64,
        CC["filter_att"]: 0, CC["filter_dec"]: 0, CC["filter_sus"]: 127, CC["filter_rel"]: 0,
        CC["filter_env_shape"]: 0, CC["filter_env_speed"]: 0,
        CC["amp_att"]: 0, CC["amp_dec"]: 0, CC["amp_sus"]: 127, CC["amp_rel"]: 0,
        CC["amp_env_shape"]: 0, CC["amp_env_speed"]: 0,
    }
    for u16 in (0, 16384, 49151, 65535):
        out.append({
            "id": f"pm7_fenv_{u16:05d}", "group": "pm7_fenv",
            "ccs": {**fenv_base},
            "ccs_u16": {CC["pm_filter_env"]: u16},
            "events": [{"t": 0.10, "type": "note_on", "note": 60, "velocity": 100},
                       {"t": 1.95, "type": "note_off", "note": 60, "velocity": 0}],
            "duration_s": 2.15,
            "notes": f"PolyMod FEnv->FreqA CC26 u16={u16}, Filter Env Sostenido max (sus=127), OscA saw C3",
        })

    # ---------------- 2) Suma multi-forma PolyMod OscB -> FreqA / VCF ----------------
    fa_base = {
        CC["pm_dest_freq_a"]: 127, CC["pm_dest_filter"]: 0, CC["pm_filter_env"]: 64,
        CC["osc_a_saw"]: 127, CC["osc_a_tri"]: 0, CC["osc_a_rect"]: 0, CC["osc_a_level"]: 100,
        CC["osc_b_freq_mode"]: 0, CC["cutoff"]: 127, CC["resonance"]: 0,
        CC["filter_env_amt"]: 64,
    }
    fv_base = {
        CC["pm_dest_filter"]: 127, CC["pm_dest_freq_a"]: 0, CC["pm_filter_env"]: 64,
        CC["osc_a_saw"]: 127, CC["osc_a_tri"]: 0, CC["osc_a_rect"]: 0, CC["osc_a_level"]: 100,
        CC["osc_b_freq_mode"]: 0, CC["filter_att"]: 0, CC["filter_dec"]: 0,
        CC["filter_sus"]: 127, CC["filter_rel"]: 0,
        CC["filter_env_shape"]: 0, CC["filter_env_speed"]: 0,
        CC["filter_env_amt"]: 64, CC["resonance"]: 32,
    }
    for name, saw, tri, rect in COMBOS:
        shapes = {CC["osc_b_saw"]: saw, CC["osc_b_tri"]: tri, CC["osc_b_rect"]: rect}
        out.append({
            "id": f"pm7_fa_{name}", "group": "pm7_oscb_freqa",
            "ccs": {**fa_base, **shapes},
            "ccs_u16": {CC["osc_b_freq"]: 0, CC["osc_b_level"]: 0, CC["pm_osc_b"]: 65535},
            "events": [{"t": 0.10, "type": "note_on", "note": 60, "velocity": 100},
                       {"t": 1.95, "type": "note_off", "note": 60, "velocity": 0}],
            "duration_s": 2.15,
            "notes": f"PolyMod OscB->FreqA CC27=65535, OscB Free u=0 (~32.7 Hz), level=0, shapes={name}",
        })
        out.append({
            "id": f"pm7_fv_{name}", "group": "pm7_oscb_vcf",
            "ccs": {**fv_base, **shapes},
            "ccs_u16": {CC["osc_b_freq"]: 0, CC["osc_b_level"]: 0,
                        CC["cutoff"]: 24576, CC["pm_osc_b"]: 65535},
            "events": [{"t": 0.10, "type": "note_on", "note": 60, "velocity": 100},
                       {"t": 1.95, "type": "note_off", "note": 60, "velocity": 0}],
            "duration_s": 2.15,
            "notes": f"PolyMod OscB->VCF CC27=65535, OscB Free u=0 (~32.7 Hz), level=0, cutoff=24576, res=32, shapes={name}",
        })
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    midi_name = resolve_midi_out("PRO 800")
    audio_idx = resolve_audio_in("62")
    recipes = build()
    manifest_path = OUT / "manifest.json"
    manifest = {"hardware": "Behringer Pro-800", "suite": "fixups7", "sample_rate": 96000, "takes": []}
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
                        "pre_events": rec.get("pre_events", []),
                        "events": rec["events"], "notes": rec["notes"]})
            existing[rec["id"]] = res["wav"]
            manifest["takes"] = [t for t in manifest["takes"] if t["id"] != rec["id"]] + [res]
            manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"[{i:02d}/{len(recipes)}] {rec['id']} dur={rec['duration_s']} peak={res['peak_dbfs']} rms={res['rms_dbfs']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
