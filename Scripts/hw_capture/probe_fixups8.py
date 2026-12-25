#!/usr/bin/env python3
"""Sondas de cierre 8 (2026-12-24) — semantica CC59 (LFO Dest) y switches 74/75/76.

6 tomas, 96 kHz mono, --audio-in 62, MIDI out "PRO 800". Resume-safe: salta tomas cuyo
id ya existe en el manifiesto y su wav existe. No borra nada.
Objetivo: explicar por que 659/670 (campana) tienen tremolo VCA con CC59=99 y
fixups2 q01/q03/q04 (init limpio con 74/75/76=0) no, y si el orden CC58/CC59 importa.
"""
import json
import pathlib
import sys
import time

import mido

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pro800_hw_io import (  # noqa: E402
    analyze_audio, resolve_midi_out, resolve_audio_in, _send_cc_dict, _send_event,
)
from pro800_hw_recipes import CC, clean_init_ccs  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "hw_captures" / "pro800_fixups8_20261224"
CAMPAIGN_INIT = ROOT / "hw_captures" / "pro800_lut_campaign_20261223" / "manifest.json"


def campaign_init():
    raw = json.loads(CAMPAIGN_INIT.read_text(encoding="utf-8"))["init_ccs"]
    return {int(k): int(v) for k, v in raw.items()}


def us_to_u16():
    return 32768  # ~1.99 Hz fast


def build():
    c59_58 = [(29, 96), (57, 66), (59, 99), (58, 127)]
    c58_59 = [(29, 96), (57, 66), (58, 127), (59, 99)]
    out = []
    out.append({"id": "vca_clean_59_58", "init": "clean", "ccs_list": c59_58,
                "notes": "init clean (74/75/76=0), CC59=99 antes de CC58=127"})
    out.append({"id": "vca_clean_58_59", "init": "clean", "ccs_list": c58_59,
                "notes": "init clean (74/75/76=0), CC59=99 despues de CC58=127 (repro q04)"})
    out.append({"id": "vca_camp_59_58", "init": "campaign", "ccs_list": c59_58,
                "notes": "init campana (sin 74/75/76), CC59=99 antes de CC58=127 (repro 659)"})
    out.append({"id": "vca_camp_58_59", "init": "campaign", "ccs_list": c58_59,
                "notes": "init campana (sin 74/75/76), CC59=99 despues de CC58=127"})
    out.append({"id": "vca_camp_74on", "init": "campaign",
                "ccs_list": [(29, 96), (57, 66), (58, 127), (74, 64), (59, 99)],
                "notes": "init campana, CC74=64 (switch Freq ON) + CC59=99"})
    out.append({"id": "vca_camp_ref", "init": "campaign",
                "ccs_list": [(29, 96), (57, 66), (58, 127)],
                "notes": "init campana, sin CC59 (referencia sin modulacion)"})
    # Fase 2: CC59 (AB/A/B/VCA) con switch Freq ON; OscA C3 (261 Hz) y OscB Semi+7 (392 Hz).
    base_tgt = [(29, 96), (57, 66), (58, 127), (74, 64), (69, 32), (11, 101), (12, 100)]
    for val in (0, 33, 66, 99):
        out.append({"id": f"tgt_59_{val:02d}", "init": "clean",
                    "ccs_list": base_tgt + [(59, val)],
                    "notes": f"CC74=64 + CC59={val}; OscA 261 Hz, OscB 392 Hz (Semi+7); que osc modula"})
    out.append({"id": "tgt_59_00_nosw", "init": "clean",
                "ccs_list": [(29, 96), (57, 66), (58, 127), (69, 32), (11, 101), (12, 100)],
                "notes": "Control sin CC74 ni CC59; OscA 261 Hz + OscB 392 Hz"})
    # Fase 3: igual pero OscB en modo Oct zona +2400 c (~1046 Hz), fuera del barrido de A (73-940 Hz).
    base_tgt2 = [(29, 96), (57, 66), (58, 127), (74, 64), (69, 64), (11, 95), (12, 100)]
    for val in (0, 33, 66, 99):
        out.append({"id": f"tgt2_59_{val:02d}", "init": "clean",
                    "ccs_list": base_tgt2 + [(59, val)],
                    "notes": f"CC74=64 + CC59={val}; OscA 261 Hz, OscB ~1046 Hz (Oct+2400c); que osc modula"})
    for r in out:
        r["ccs_u16"] = {28: us_to_u16()}
        r["events"] = [{"t": 0.10, "type": "note_on", "note": 60, "velocity": 100},
                       {"t": 2.60, "type": "note_off", "note": 60, "velocity": 0}]
        r["duration_s"] = 2.85
    return out


def record_custom(port, audio_idx, rec, wav, sr=96000):
    import numpy as np
    import sounddevice as sd
    import soundfile as sf
    from pro800_hw_io import send_param_u16, coarse_to_fine

    ch = 0
    port.send(mido.Message("control_change", channel=ch, control=CC["all_notes_off"], value=0))
    port.send(mido.Message("pitchwheel", channel=ch, pitch=0))
    init_ccs = dict(clean_init_ccs()) if rec["init"] == "clean" else campaign_init()
    _send_cc_dict(port, ch, init_ccs)
    for cc_num, val in rec["ccs_list"]:
        port.send(mido.Message("control_change", channel=ch, control=int(cc_num), value=int(val) & 0x7F))
        time.sleep(0.0015)
        fine = coarse_to_fine(int(cc_num))
        if fine is not None and int(cc_num) != 3:
            port.send(mido.Message("control_change", channel=ch, control=fine, value=0))
            time.sleep(0.0015)
    for cc_num, u16 in rec["ccs_u16"].items():
        send_param_u16(port, ch, int(cc_num), int(u16))
    time.sleep(0.25)
    total = int(round(rec["duration_s"] * sr))
    chunks = []

    def cb(indata, frames, time_info, status):
        chunks.append(indata[:, :1].copy())

    events = sorted(rec["events"], key=lambda e: e["t"])
    with sd.InputStream(device=audio_idx, samplerate=sr, channels=1, dtype="float32", callback=cb):
        t0 = time.perf_counter()
        for ev in events:
            wait = ev["t"] - (time.perf_counter() - t0)
            if wait > 0:
                time.sleep(wait)
            _send_event(port, ch, ev)
        rem = rec["duration_s"] - (time.perf_counter() - t0)
        if rem > 0:
            time.sleep(rem)
    port.send(mido.Message("control_change", channel=ch, control=CC["all_notes_off"], value=0))
    port.send(mido.Message("pitchwheel", channel=ch, pitch=0))
    audio = np.concatenate(chunks, axis=0) if chunks else np.zeros((total, 1), dtype=np.float32)
    if len(audio) > total:
        audio = audio[:total]
    wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(wav), audio, sr, subtype="FLOAT")
    stats = analyze_audio(audio)
    return {"id": rec["id"], "group": "fixups8", "wav": wav.name, "sr": sr, "channels": 1, **stats}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    midi_name = resolve_midi_out("PRO 800")
    audio_idx = resolve_audio_in("62")
    recipes = build()
    manifest_path = OUT / "manifest.json"
    manifest = {"hardware": "Behringer Pro-800", "suite": "fixups8", "sample_rate": 96000, "takes": []}
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    existing = {t["id"]: t["wav"] for t in manifest["takes"]}
    with mido.open_output(midi_name) as port:
        for i, rec in enumerate(recipes, 1):
            wav = OUT / f"{i:03d}_{rec['id']}.wav"
            if rec["id"] in existing and (OUT / existing[rec["id"]]).is_file():
                print(f"[{i}/{len(recipes)}] SKIP {rec['id']}", flush=True)
                continue
            res = record_custom(port, audio_idx, rec, wav)
            res.update({"ccs_list": rec["ccs_list"], "ccs_u16": rec["ccs_u16"],
                        "init_kind": rec["init"], "events": rec["events"], "notes": rec["notes"]})
            existing[rec["id"]] = res["wav"]
            manifest["takes"] = [t for t in manifest["takes"] if t["id"] != rec["id"]] + [res]
            manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"[{i}/{len(recipes)}] {rec['id']} peak={res['peak_dbfs']} rms={res['rms_dbfs']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
