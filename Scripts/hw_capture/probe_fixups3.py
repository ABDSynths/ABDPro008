#!/usr/bin/env python3
"""Sondas de cierre (2026-12-24) — 4 grupos, salen a hw_captures/pro800_fixups3_20261224/:
  1) VCF Env CV real por auto-oscilacion (OscA/B/Noise=0, Res=127, Cutoff=16384, FEnvAmt=65535):
     Attack/Decay/Release para u16=[32768,49151,65535] en los 4 modos (exp/lin x fast/slow).
     ids: vcfcv_att_<mode>_<u16>, vcfcv_dec_<mode>_<u16>, vcfcv_rel_<mode>_<u16>
  2) Filter Env Amount bipolar completo por auto-oscilacion (Res=127, OscA=0, Cutoff=49151):
     FEnvAmt en u16=[0,8192,16384,24576,32768,40959,49151,57343,65535]. ids: fenvsc_<u16>
  3) Vibrato Amount aislado con MW=0 (CC1=0, CC70=0) y vib_speed fijo (~2.4 Hz, CC34=26214):
     vib_amt en 11 puntos. ids: vibfree2_<u16>
     Poly-Mod OscB->FreqA con OscB Saw ON + OscB Level=32768 + OscB Freq=16384 (modo Free):
     CC27 en 5 puntos. ids: pmoscb_on_<u16>
Resume-safe: salta tomas cuyo id ya existe en el manifiesto y su wav existe. No borra nada.
"""
import json
import pathlib
import sys

import mido

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pro800_hw_io import resolve_midi_out, resolve_audio_in, record_take  # noqa: E402
from pro800_hw_recipes import CC, _u16_grid  # noqa: E402
from pro800_laws import env_attack_sec, env_decay_sec, env_release_sec  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "hw_captures" / "pro800_fixups3_20261224"

MODES = (("exp", 0), ("lin", 127))
SPEEDS = (("fast", 0), ("slow", 127))


def build():
    out = []
    # ---------------- 1) VCF Env CV real por auto-oscilacion ----------------
    sc_base = {CC["osc_a_level"]: 0, CC["osc_b_level"]: 0, CC["noise"]: 0,
               CC["resonance"]: 127, CC["amp_att"]: 0, CC["amp_dec"]: 0, CC["amp_sus"]: 127}
    for shp_lbl, shp in MODES:
        for spd_lbl, spd in SPEEDS:
            mode = f"{shp_lbl}_{spd_lbl}"
            slow = spd == 127
            for u16 in (32768, 49151, 65535):
                u = u16 / 65535.0
                # Attack
                hold = round(max(0.8, env_attack_sec(u, slow) * 1.15 + 0.5), 3)
                out.append({
                    "id": f"vcfcv_att_{mode}_{u16:05d}", "group": "vcf_env_cv",
                    "ccs": {**sc_base, CC["amp_env_shape"]: 0, CC["amp_env_speed"]: 0, CC["amp_rel"]: 0,
                            CC["filter_env_shape"]: shp, CC["filter_env_speed"]: spd,
                            CC["filter_dec"]: 0, CC["filter_sus"]: 127, CC["filter_rel"]: 0},
                    "ccs_u16": {CC["cutoff"]: 16384, CC["resonance"]: 65535, CC["filter_env_amt"]: 65535,
                                CC["filter_att"]: u16},
                    "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                               {"t": round(0.1 + hold, 3), "type": "note_off", "note": 60, "velocity": 0}],
                    "duration_s": round(0.1 + hold + 0.25, 3),
                    "notes": f"VCF Env CV Attack {mode} u16={u16} (auto-osc, ley VCA: {env_attack_sec(u, slow):.3f} s)",
                })
                # Decay
                hold = round(max(0.8, env_decay_sec(u, slow) * 1.15 + 0.5), 3)
                out.append({
                    "id": f"vcfcv_dec_{mode}_{u16:05d}", "group": "vcf_env_cv",
                    "ccs": {**sc_base, CC["amp_env_shape"]: 0, CC["amp_env_speed"]: 0, CC["amp_rel"]: 0,
                            CC["filter_env_shape"]: shp, CC["filter_env_speed"]: spd,
                            CC["filter_att"]: 0, CC["filter_sus"]: 0, CC["filter_rel"]: 0},
                    "ccs_u16": {CC["cutoff"]: 16384, CC["resonance"]: 65535, CC["filter_env_amt"]: 65535,
                                CC["filter_dec"]: u16},
                    "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                               {"t": round(0.1 + hold, 3), "type": "note_off", "note": 60, "velocity": 0}],
                    "duration_s": round(0.1 + hold + 0.25, 3),
                    "notes": f"VCF Env CV Decay {mode} u16={u16} (auto-osc, ley VCA: {env_decay_sec(u, slow):.3f} s)",
                })
                # Release: VCA con release lento al maximo para oir la caida del filtro
                tail = round(max(0.9, env_release_sec(u, slow) * 1.15 + 0.5), 3)
                out.append({
                    "id": f"vcfcv_rel_{mode}_{u16:05d}", "group": "vcf_env_cv",
                    "ccs": {**sc_base, CC["amp_env_shape"]: 0, CC["amp_env_speed"]: 127, CC["amp_rel"]: 127,
                            CC["filter_env_shape"]: shp, CC["filter_env_speed"]: spd,
                            CC["filter_att"]: 0, CC["filter_dec"]: 0, CC["filter_sus"]: 127},
                    "ccs_u16": {CC["cutoff"]: 16384, CC["resonance"]: 65535, CC["filter_env_amt"]: 65535,
                                CC["filter_rel"]: u16, CC["amp_rel"]: 65535},
                    "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                               {"t": 0.6, "type": "note_off", "note": 60, "velocity": 0}],
                    "duration_s": round(0.6 + tail + 0.15, 3),
                    "notes": f"VCF Env CV Release {mode} u16={u16} (auto-osc, VCA rel lento, ley VCA: {env_release_sec(u, slow):.3f} s)",
                })

    # ---------------- 2) Filter Env Amount bipolar por auto-oscilacion ----------------
    for u16 in (0, 8192, 16384, 24576, 32768, 40959, 49151, 57343, 65535):
        out.append({
            "id": f"fenvsc_{u16:05d}", "group": "fenv_selfosc",
            "ccs": {CC["osc_a_level"]: 0, CC["osc_b_level"]: 0, CC["noise"]: 0, CC["resonance"]: 127,
                    CC["filter_env_shape"]: 0, CC["filter_env_speed"]: 0, CC["filter_att"]: 0,
                    CC["filter_sus"]: 0, CC["filter_rel"]: 0,
                    CC["amp_att"]: 0, CC["amp_dec"]: 0, CC["amp_sus"]: 127, CC["amp_rel"]: 0},
            "ccs_u16": {CC["cutoff"]: 49151, CC["resonance"]: 65535, CC["filter_dec"]: 32768,
                        CC["filter_env_amt"]: u16},
            "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                       {"t": 1.6, "type": "note_off", "note": 60, "velocity": 0}],
            "duration_s": 1.85,
            "notes": f"Filter Env Amount bipolar u16={u16} (auto-osc, Cutoff=49151, Decay=32768, Sus=0)",
        })

    # ---------------- 3a) Vibrato Amount aislado (MW=0, mw_target=LFO) ----------------
    for u16 in _u16_grid(11):
        out.append({
            "id": f"vibfree2_{u16:05d}", "group": "vib_amount_iso",
            "ccs": {CC["mod_wheel"]: 0, CC["mw_target"]: 0, CC["mw_amt"]: 0, CC["mod_delay"]: 0},
            "ccs_u16": {CC["vib_speed"]: 26214, CC["vib_amt"]: u16},
            "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                       {"t": 3.1, "type": "note_off", "note": 60, "velocity": 0}],
            "duration_s": 3.25,
            "notes": f"Vibrato Amount aislado u16={u16} (MW=0, target=LFO, vib_speed=26214 ~2.4 Hz)",
        })

    # ---------------- 3b) Poly-Mod OscB->FreqA con OscB Saw ON + Level=32768 + Freq=16384 ----------------
    for u16 in (0, 16384, 32768, 49151, 65535):
        out.append({
            "id": f"pmoscb_on_{u16:05d}", "group": "pm_oscb_on",
            "ccs": {CC["pm_dest_freq_a"]: 127, CC["osc_a_saw"]: 127, CC["osc_a_level"]: 100,
                    CC["osc_b_saw"]: 127, CC["osc_b_tri"]: 0, CC["osc_b_rect"]: 0,
                    CC["osc_b_freq_mode"]: 0, CC["pm_filter_env"]: 64},
            "ccs_u16": {CC["osc_b_level"]: 32768, CC["osc_b_freq"]: 16384, CC["pm_osc_b"]: u16},
            "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                       {"t": 1.9, "type": "note_off", "note": 60, "velocity": 0}],
            "duration_s": 2.1,
            "notes": f"PolyMod OscB->FreqA con OscB audible u16={u16} (OscB saw, level=32768, freq=16384, free)",
        })
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    midi_name = resolve_midi_out("PRO 800")
    audio_idx = resolve_audio_in("62")
    recipes = build()
    manifest_path = OUT / "manifest.json"
    manifest = {"hardware": "Behringer Pro-800", "suite": "fixups3", "sample_rate": 96000, "takes": []}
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
