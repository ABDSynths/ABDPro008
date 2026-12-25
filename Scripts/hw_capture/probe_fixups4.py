#!/usr/bin/env python3
"""Sonda corta (2026-12-24) — Poly-Mod Osc B -> Freq A y Osc B -> VCF con OscB audible.

Motivo: en la campana original las tomas `lut_pm_oscb_*` tenian `osc_b_level=0` y el
estimador de pitch dio ~0 cents; no se pudo concluir si OscB funciona como fuente de
Poly-Mod. Aqui Osc B se deja en Free u=0 (~32 Hz), saw ON y nivel moderado (u16=16384,
u=0.25) para que module sin tapar a Osc A en el analisis de pitch.

Grupos (salen a hw_captures/pro800_fixups4_20261224/):
  1) Poly-Mod OscB -> FreqA: CC27 en u16=[0,16384,32768,49151,65535] con
     osc_b_level=16384 + controles (osc_b_level=0 con CC27=65535; osc_b_level=32768
     con CC27=65535) + referencia OscB sola (OscA muteado) para medir f_B.
     ids: pm4_fa_<u16>, pm4_fa_lvl0_65535, pm4_fa_lvl32768_65535, pm4_oscb_ref
  2) Poly-Mod OscB -> VCF: mismo barrido con cutoff=24576, res=32, filtro estatico.
     ids: pm4_fv_<u16>, pm4_fv_lvl0_65535
Resume-safe: salta tomas cuyo id ya existe en el manifiesto y su wav existe. No borra nada.
"""
import json
import pathlib
import sys

import mido

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pro800_hw_io import resolve_midi_out, resolve_audio_in, record_take  # noqa: E402
from pro800_hw_recipes import CC  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "hw_captures" / "pro800_fixups4_20261224"

U16_GRID = (0, 16384, 32768, 49151, 65535)
U16_GRID_VCF = (0, 8192, 16384, 32768, 49151, 65535)


def build():
    out = []

    # ---------------- 1) OscB -> FreqA (OscB Free u=0 ~32 Hz, nivel moderado) ----------------
    fa_base = {
        CC["pm_dest_freq_a"]: 127, CC["pm_dest_filter"]: 0, CC["pm_filter_env"]: 64,
        CC["osc_a_saw"]: 127, CC["osc_a_tri"]: 0, CC["osc_a_rect"]: 0, CC["osc_a_level"]: 100,
        CC["osc_b_saw"]: 127, CC["osc_b_tri"]: 0, CC["osc_b_rect"]: 0, CC["osc_b_freq_mode"]: 0,
    }
    fa_u16 = {CC["osc_b_freq"]: 0, CC["osc_b_level"]: 16384}

    def fa_take(rid: str, pm: int, level: int, notes: str, group: str = "pm4_freqa"):
        return {
            "id": rid, "group": group,
            "ccs": {**fa_base},
            "ccs_u16": {**fa_u16, CC["osc_b_level"]: level, CC["pm_osc_b"]: pm},
            "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                       {"t": 1.9, "type": "note_off", "note": 60, "velocity": 0}],
            "duration_s": 2.15,
            "notes": notes,
        }

    for u16 in U16_GRID:
        out.append(fa_take(
            f"pm4_fa_{u16:05d}", u16, 16384,
            f"PolyMod OscB->FreqA u16={u16} (OscB saw, Free u=0 ~32 Hz, level=16384, OscA saw lvl=100)",
        ))
    out.append(fa_take(
        "pm4_fa_lvl0_65535", 65535, 0,
        "Control negativo: OscB->FreqA CC27=65535 con osc_b_level=0 (fuente muteada)",
    ))
    out.append(fa_take(
        "pm4_fa_lvl32768_65535", 65535, 32768,
        "PolyMod OscB->FreqA CC27=65535, level=32768, Free u=0 (compara con fixups3 freq=16384)",
    ))
    # Referencia: solo OscB (OscA muteado), mismo Free u=0 y nivel 16384
    out.append({
        "id": "pm4_oscb_ref", "group": "pm4_ref",
        "ccs": {**fa_base, CC["osc_a_level"]: 0, CC["pm_dest_freq_a"]: 0},
        "ccs_u16": {**fa_u16, CC["pm_osc_b"]: 0},
        "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                   {"t": 1.9, "type": "note_off", "note": 60, "velocity": 0}],
        "duration_s": 2.15,
        "notes": "Referencia: solo OscB saw, Free u=0, level=16384 (OscA muteado, sin PolyMod)",
    })

    # ---------------- 2) OscB -> VCF (filtro estatico, cutoff=24576, res=32) ----------------
    fv_base = {
        CC["pm_dest_filter"]: 127, CC["pm_dest_freq_a"]: 0, CC["pm_filter_env"]: 64,
        CC["osc_a_saw"]: 127, CC["osc_a_tri"]: 0, CC["osc_a_rect"]: 0, CC["osc_a_level"]: 100,
        CC["osc_b_saw"]: 127, CC["osc_b_tri"]: 0, CC["osc_b_rect"]: 0, CC["osc_b_freq_mode"]: 0,
        CC["filter_att"]: 0, CC["filter_dec"]: 0, CC["filter_sus"]: 127, CC["filter_rel"]: 0,
        CC["filter_env_amt"]: 64, CC["resonance"]: 32,
    }
    fv_u16 = {CC["osc_b_freq"]: 0, CC["osc_b_level"]: 16384, CC["cutoff"]: 24576}

    def fv_take(rid: str, pm: int, level: int, notes: str):
        return {
            "id": rid, "group": "pm4_vcf",
            "ccs": {**fv_base},
            "ccs_u16": {**fv_u16, CC["osc_b_level"]: level, CC["pm_osc_b"]: pm},
            "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                       {"t": 1.9, "type": "note_off", "note": 60, "velocity": 0}],
            "duration_s": 2.15,
            "notes": notes,
        }

    for u16 in U16_GRID_VCF:
        out.append(fv_take(
            f"pm4_fv_{u16:05d}", u16, 16384,
            f"PolyMod OscB->VCF u16={u16} (OscB saw, Free u=0 ~32 Hz, level=16384, cutoff=24576, res=32)",
        ))
    out.append(fv_take(
        "pm4_fv_lvl0_65535", 65535, 0,
        "Control negativo: OscB->VCF CC27=65535 con osc_b_level=0 (fuente muteada)",
    ))
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    midi_name = resolve_midi_out("PRO 800")
    audio_idx = resolve_audio_in("62")
    recipes = build()
    manifest_path = OUT / "manifest.json"
    manifest = {"hardware": "Behringer Pro-800", "suite": "fixups4", "sample_rate": 96000, "takes": []}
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
