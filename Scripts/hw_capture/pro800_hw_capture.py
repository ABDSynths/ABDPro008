#!/usr/bin/env python3
"""Captura automatizada de dataset offline del Behringer Pro-800 real.

Genera WAVs 32-bit float (@48 kHz por defecto) + manifest.json para poder
contrastar ABDPro008 offline cuando el hardware esté desconectado.
"""

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import mido
import sounddevice as sd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pro800_hw_io import list_all_devices, record_take, resolve_audio_in, resolve_midi_out, run_probe
from pro800_hw_recipes import build_recipes, clean_init_ccs

SUITES = ("all", "quick", "baseline", "osc", "filter", "env", "lfo", "polymod", "perf", "musical",
          "probe", "lut_full", "sysex")


def save_manifest(path: Path, manifest: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Captura automatizada Behringer Pro-800 -> dataset offline WAV+JSON")
    parser.add_argument("--list-devices", action="store_true", help="Lista puertos MIDI y entradas de audio")
    parser.add_argument("--probe", action="store_true", help="Mide piso de ruido y nivel Init Saw C3 para calibrar ganancia")
    parser.add_argument("--dry-run", action="store_true", help="Muestra plan y duración sin abrir hardware")
    parser.add_argument("--resume", action="store_true", help="Reanuda saltando WAVs ya existentes en --out-dir")
    parser.add_argument("--suite", choices=SUITES, default="all", help="Subconjunto de pruebas a capturar (default: all)")
    parser.add_argument("--midi-out", default=None, help="Nombre parcial o índice del puerto MIDI Out del Pro-800")
    parser.add_argument("--midi-channel", type=int, default=1, help="Canal MIDI 1..16 (default: 1)")
    parser.add_argument("--audio-in", default=None, help="Nombre parcial o índice del dispositivo de audio de entrada")
    parser.add_argument("--channels", type=int, choices=(1, 2), default=1, help="Canales a grabar: 1=mono (default), 2=estéreo")
    parser.add_argument("--channel-offset", type=int, default=0, help="Canal inicial 0-based en interfaces multicanal")
    parser.add_argument("--sr", type=int, default=48000, help="Frecuencia de muestreo (default: 48000)")
    parser.add_argument("--settle-ms", type=int, default=150, help="Pausa de asentamiento analógico tras CCs (ms, default: 150)")
    parser.add_argument("--out-dir", default=None, help="Directorio de salida")
    args = parser.parse_args(argv)

    if args.list_devices:
        list_all_devices()
        return 0

    recipes = build_recipes(args.suite)
    total_sec = sum(r["duration_s"] + (args.settle_ms / 1000.0) + 0.15 for r in recipes)

    if args.dry_run:
        print(f"Suite '{args.suite}': {len(recipes)} tomas | Duración estimada: {total_sec / 60:.1f} min ({total_sec:.0f} s)")
        by_group = {}
        for r in recipes:
            by_group[r["group"]] = by_group.get(r["group"], 0) + 1
        for g, n in by_group.items():
            print(f"  - {g}: {n} tomas")
        print("\nPrimeras 10 tomas:")
        for r in recipes[:10]:
            print(f"  * {r['id']} ({r['duration_s']}s) — {r['notes']}")
        return 0

    midi_name = resolve_midi_out(args.midi_out)
    audio_idx = resolve_audio_in(args.audio_in)
    audio_name = sd.query_devices(audio_idx)["name"]
    ch0 = max(0, min(15, args.midi_channel - 1))

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    repo_root = Path(__file__).resolve().parents[2]
    out_dir = Path(args.out_dir).resolve() if args.out_dir else (repo_root / "hw_captures" / f"pro800_{stamp}")
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"MIDI Out : {midi_name} (canal {args.midi_channel})")
    print(f"Audio In : [{audio_idx}] {audio_name} ({args.channels}ch @ {args.sr} Hz, offset={args.channel_offset})")
    print(f"Salida   : {out_dir}")

    with mido.open_output(midi_name) as port:
        if args.probe:
            run_probe(port, audio_idx, ch0, out_dir, args.sr, args.channels, args.channel_offset)
            return 0

        manifest_path = out_dir / "manifest.json"
        existing = {}
        if args.resume and manifest_path.is_file():
            old = json.loads(manifest_path.read_text(encoding="utf-8"))
            existing = {t["id"]: t for t in old.get("takes", [])}

        manifest = {
            "hardware": "Behringer Pro-800",
            "captured_at": dt.datetime.now().isoformat(),
            "suite": args.suite,
            "midi_out": midi_name,
            "midi_channel": args.midi_channel,
            "audio_in": audio_name,
            "sample_rate": args.sr,
            "channels": args.channels,
            "init_ccs": clean_init_ccs(),
            "takes": list(existing.values()),
        }

        print(f"\nIniciando captura de {len(recipes)} tomas (~{total_sec / 60:.1f} min)...")
        for idx, rec in enumerate(recipes, 1):
            wav_path = out_dir / f"{idx:03d}_{rec['id']}.wav"
            if args.resume and rec["id"] in existing and wav_path.is_file():
                print(f"[{idx:03d}/{len(recipes):03d}] SKIP (ya existe): {wav_path.name}")
                continue
            res = record_take(
                port, audio_idx, ch0, rec, wav_path,
                sr=args.sr, channels=args.channels, channel_offset=args.channel_offset,
                settle_s=args.settle_ms / 1000.0,
            )
            res["ccs"] = rec.get("ccs", {})
            res["ccs_u16"] = rec.get("ccs_u16", {})
            if rec.get("volume") is not None:
                res["volume_cc7"] = rec["volume"]
            if rec.get("pre_events"):
                res["pre_events"] = rec["pre_events"]
            res["events"] = rec["events"]
            res["notes"] = rec.get("notes", "")
            manifest["takes"] = [t for t in manifest["takes"] if t["id"] != rec["id"]] + [res]
            save_manifest(manifest_path, manifest)
            flag = " [CLIP!]" if res["clipped"] else ""
            print(f"[{idx:03d}/{len(recipes):03d}] {wav_path.name} | peak={res['peak_dbfs']:>6.1f} dBFS | rms={res['rms_dbfs']:>6.1f} dBFS{flag}")

    print(f"\nCaptura completada. Manifest guardado en: {out_dir / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
