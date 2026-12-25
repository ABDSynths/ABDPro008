#!/usr/bin/env python3
"""Sondas de cierre 9 (2026-12-24) — corte real del VCF en el pie (u<0.15) con saw grave.

Saw C2 (MIDI 36 = 65.4 Hz), Res=0, Filter Env Amount neutro, Keytrack Off, env sostenida.
Barrido de Cutoff a 14 bits (CC15 MSB + CC87 LSB): u = 0, 0.03, 0.06, 0.10, 0.15, 0.20, 0.30
y referencia Cutoff=127 (u16=65535). Se miden las caidas H1..H8 en dB respecto a la referencia.
96 kHz mono, --audio-in 62, MIDI out "PRO 800". Resume-safe: salta tomas ya presentes.
"""
import json
import pathlib
import sys

import mido

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pro800_hw_io import resolve_midi_out, resolve_audio_in, record_take  # noqa: E402
from pro800_hw_recipes import CC  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "hw_captures" / "pro800_fixups9_20261224"
NOTE = 36  # C2 = 65.4 Hz
U16_BY_U = {
    "u0000": 0,
    "u0300": 1966,
    "u0600": 3932,
    "u1000": 6554,
    "u1500": 9830,
    "u2000": 13107,
    "u3000": 19660,
    "uref": 65535,
}
# Puntos extra solo para C1 (densificar el pie: 0.015, 0.02, 0.04, 0.045, 0.05, 0.075, 0.08, 0.125, 0.175)
U16_C1_EXTRA = {
    "u0150": 983,
    "u0200": 1311,
    "u0400": 2621,
    "u0450": 2949,
    "u0500": 3277,
    "u0750": 4915,
    "u0800": 5243,
    "u1250": 8192,
    "u1750": 11469,
}


def build():
    base = {
        CC["osc_a_saw"]: 127, CC["osc_a_tri"]: 0, CC["osc_a_rect"]: 0, CC["osc_a_level"]: 100,
        CC["osc_b_saw"]: 0, CC["osc_b_tri"]: 0, CC["osc_b_rect"]: 0, CC["osc_b_level"]: 0,
        CC["noise"]: 0,
        CC["resonance"]: 0, CC["filter_env_amt"]: 64,
        CC["keytrack"]: 0,
        CC["filter_att"]: 0, CC["filter_dec"]: 0, CC["filter_sus"]: 127, CC["filter_rel"]: 0,
        CC["filter_env_shape"]: 0, CC["filter_env_speed"]: 0,
        CC["amp_att"]: 0, CC["amp_dec"]: 0, CC["amp_sus"]: 127, CC["amp_rel"]: 0,
        CC["amp_env_shape"]: 0, CC["amp_env_speed"]: 0,
        CC["unison"]: 0, CC["glide"]: 0, CC["lfo_amt"]: 0, CC["mod_wheel"]: 0,
    }
    out = []
    base_u = U16_BY_U
    c1_u = {**{k: v for k, v in base_u.items() if k in ("u0000", "u0300", "u0600", "u1000", "u1500", "uref")},
            **U16_C1_EXTRA}
    for note, tag, label, table in ((NOTE, "vcfped", "C2 65.4 Hz", base_u), (24, "vcfped1", "C1 32.7 Hz", c1_u)):
        for name, u16 in table.items():
            out.append({
                "id": f"{tag}_{name}", "group": "vcf_foot",
                "ccs": dict(base),
                "ccs_u16": {CC["cutoff"]: u16},
                "events": [{"t": 0.10, "type": "note_on", "note": note, "velocity": 100},
                           {"t": 2.00, "type": "note_off", "note": note, "velocity": 0}],
                "duration_s": 2.20,
                "notes": f"VCF pie: Saw {label}, Res=0, Cutoff CC15 u16={u16} ({name})",
            })
    # Repeticiones identicas para medir dispersion (voz asignada / deriva): C1, u=0.04 y u=0.
    for tag, u16 in (("vcfrep_a", 2621), ("vcfrep_z", 0)):
        for rep in range(1, 5):
            out.append({
                "id": f"{tag}_{rep}", "group": "vcf_foot_rep",
                "ccs": dict(base),
                "ccs_u16": {CC["cutoff"]: u16},
                "events": [{"t": 0.10, "type": "note_on", "note": 24, "velocity": 100},
                           {"t": 2.00, "type": "note_off", "note": 24, "velocity": 0}],
                "duration_s": 2.20,
                "notes": f"VCF pie repeticion {rep}: Saw C1 32.7 Hz, Res=0, Cutoff CC15 u16={u16}",
            })
    # Barrido limpio MSB/LSB de CC15 (cutoff) con lsb=0 (msb variable) y con msb=16 (lsb variable).
    for msb in (0, 1, 2, 4, 8, 12, 16, 24, 32, 48, 64):
        val14 = msb * 128
        out.append({
            "id": f"vcfmsb_{msb:03d}", "group": "vcf_msb",
            "ccs": dict(base), "ccs_u16": {CC["cutoff"]: val14 * 4},
            "events": [{"t": 0.10, "type": "note_on", "note": 24, "velocity": 100},
                       {"t": 2.00, "type": "note_off", "note": 24, "velocity": 0}],
            "duration_s": 2.20,
            "notes": f"VCF pie C1: CC15 msb={msb} lsb=0 (val14={val14})",
        })
    for lsb in (0, 16, 32, 64, 96, 104, 127):
        val14 = 16 * 128 + lsb
        out.append({
            "id": f"vcflsb_{lsb:03d}", "group": "vcf_lsb",
            "ccs": dict(base), "ccs_u16": {CC["cutoff"]: val14 * 4},
            "events": [{"t": 0.10, "type": "note_on", "note": 24, "velocity": 100},
                       {"t": 2.00, "type": "note_off", "note": 24, "velocity": 0}],
            "duration_s": 2.20,
            "notes": f"VCF pie C1: CC15 msb=16 lsb={lsb} (val14={val14})",
        })
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    midi_name = resolve_midi_out("PRO 800")
    audio_idx = resolve_audio_in("62")
    recipes = build()
    manifest_path = OUT / "manifest.json"
    manifest = {"hardware": "Behringer Pro-800", "suite": "fixups9", "sample_rate": 96000, "takes": []}
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    existing = {t["id"]: t["wav"] for t in manifest["takes"]}
    with mido.open_output(midi_name) as port:
        for i, rec in enumerate(recipes, 1):
            wav = OUT / f"{i:03d}_{rec['id']}.wav"
            if rec["id"] in existing and (OUT / existing[rec["id"]]).is_file():
                print(f"[{i}/{len(recipes)}] SKIP {rec['id']}", flush=True)
                continue
            res = record_take(port, audio_idx, 0, rec, wav, sr=96000, channels=1, channel_offset=0, settle_s=0.25)
            res.update({"ccs": rec.get("ccs", {}), "ccs_u16": rec.get("ccs_u16", {}),
                        "pre_events": rec.get("pre_events", []),
                        "events": rec["events"], "notes": rec["notes"]})
            existing[rec["id"]] = res["wav"]
            manifest["takes"] = [t for t in manifest["takes"] if t["id"] != rec["id"]] + [res]
            manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"[{i}/{len(recipes)}] {rec['id']} peak={res['peak_dbfs']} rms={res['rms_dbfs']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
