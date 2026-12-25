#!/usr/bin/env python3
"""Sonda corta (2026-12-24) — polaridad de Env Speed en presets SysEx.

Solo usa Program Change + CC (nunca SysEx de escritura). Compara el preset de
fabrica tal cual (bit d[69]/d[148] del blob) contra el mismo preset forzado por
CC62 (VCF Env Speed) / CC72 (VCA Env Speed) a Fast (0) y Slow (127).

Presets: 14 Perc EPiano (d69=1, d148=1), 1 Classical Brass (d69=1, d148=1),
36 Buddy (d69=0, d148=0, unico preset del banco con d148=0).
Resume-safe: salta tomas cuyo id ya existe en el manifiesto y su wav existe.
"""
import json
import pathlib
import sys

import mido

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pro800_hw_io import resolve_midi_out, resolve_audio_in, record_take  # noqa: E402
from pro800_hw_recipes import CC  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "hw_captures" / "pro800_fixups6_20261224"


def build():
    out = []

    def preset_take(rid, prog, name, extra_ccs, notes, hold=3.0):
        pre = [{"type": "cc", "cc": 0, "value": 0},
               {"type": "program_change", "program": prog}]
        for k, v in extra_ccs.items():
            pre.append({"type": "cc", "cc": k, "value": v})
        return {
            "id": rid, "group": "env_speed_polarity",
            "ccs": {}, "ccs_u16": {}, "pre_events": pre,
            "events": [
                {"t": 0.10, "type": "note_on", "note": 60, "velocity": 100},
                {"t": round(0.10 + hold, 3), "type": "note_off", "note": 60, "velocity": 0},
            ],
            "duration_s": round(0.10 + hold + 0.35, 3),
            "settle_override_s": 0.35,
            "notes": notes,
        }

    for prog, pname in ((14, "Perc EPiano"), (1, "Classical Brass"), (36, "Buddy")):
        hold = 4.5 if prog == 36 else 2.9
        out.append(preset_take(
            f"env6_p{prog:03d}_sysex", prog, pname, {},
            f"{pname}: preset SysEx tal cual (sin override de Env Speed); nota C3 vel=100 hold={hold}s",
            hold=hold))
        if prog == 36:
            out.append(preset_take(
                f"env6_p{prog:03d}_amp_ccfast", prog, pname,
                {CC["amp_env_speed"]: 0},
                f"{pname}: PC{prog} + CC72=0 (Amp Env Fast); hold={hold}s", hold=hold))
            out.append(preset_take(
                f"env6_p{prog:03d}_amp_ccslow", prog, pname,
                {CC["amp_env_speed"]: 127},
                f"{pname}: PC{prog} + CC72=127 (Amp Env Slow); hold={hold}s", hold=hold))
        else:
            out.append(preset_take(
                f"env6_p{prog:03d}_flt_ccfast", prog, pname,
                {CC["filter_env_speed"]: 0},
                f"{pname}: PC{prog} + CC62=0 (VCF Env Fast); hold={hold}s", hold=hold))
            out.append(preset_take(
                f"env6_p{prog:03d}_flt_ccslow", prog, pname,
                {CC["filter_env_speed"]: 127},
                f"{pname}: PC{prog} + CC62=127 (VCF Env Slow); hold={hold}s", hold=hold))
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    midi_name = resolve_midi_out("PRO 800")
    audio_idx = resolve_audio_in("62")
    recipes = build()
    manifest_path = OUT / "manifest.json"
    manifest = {"hardware": "Behringer Pro-800", "suite": "fixups6", "sample_rate": 96000, "takes": []}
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
