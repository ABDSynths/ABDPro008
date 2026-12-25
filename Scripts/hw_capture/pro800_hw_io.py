#!/usr/bin/env python3
"""E/S MIDI + Audio para captura automatizada del Behringer Pro-800."""

import math
import time
from pathlib import Path

import mido
import numpy as np
import sounddevice as sd
import soundfile as sf

from pro800_hw_recipes import CC, clean_init_ccs

PRO800_PORT_KEYWORDS = ("pro-800", "pro 800", "pro800", "behringer")


def list_all_devices() -> None:
    print("=== Puertos MIDI de salida ===")
    for idx, name in enumerate(mido.get_output_names()):
        tag = " [AUTO-MATCH]" if any(k in name.lower() for k in PRO800_PORT_KEYWORDS) else ""
        print(f"  [{idx}] {name}{tag}")

    print("\n=== Dispositivos de entrada de audio ===")
    host_apis = sd.query_hostapis()
    for idx, dev in enumerate(sd.query_devices()):
        if dev["max_input_channels"] > 0:
            api = host_apis[dev["hostapi"]]["name"]
            print(
                f"  [{idx}] {dev['name']} ({api}) | "
                f"in={dev['max_input_channels']}ch | default_sr={int(dev['default_samplerate'])}"
            )


def resolve_midi_out(selector: str | None) -> str:
    names = mido.get_output_names()
    if not names:
        raise RuntimeError("No se encontró ningún puerto MIDI de salida.")
    if selector is None:
        for n in names:
            if any(k in n.lower() for k in PRO800_PORT_KEYWORDS):
                return n
        raise RuntimeError("No se autodetectó el Pro-800. Usa --list-devices y --midi-out <índice|nombre>.")
    if selector.isdigit():
        idx = int(selector)
        if 0 <= idx < len(names):
            return names[idx]
    for n in names:
        if selector.lower() in n.lower():
            return n
    raise RuntimeError(f"Puerto MIDI no encontrado: {selector}")


def resolve_audio_in(selector: str | None) -> int:
    if selector is None:
        default_in = sd.default.device[0]
        if default_in is None or default_in < 0:
            raise RuntimeError("Sin entrada de audio por defecto. Usa --list-devices y --audio-in <índice|nombre>.")
        return int(default_in)
    if selector.isdigit():
        return int(selector)
    for idx, dev in enumerate(sd.query_devices()):
        if dev["max_input_channels"] > 0 and selector.lower() in dev["name"].lower():
            return idx
    raise RuntimeError(f"Dispositivo de audio de entrada no encontrado: {selector}")


# Coarse CC (8..42) -> fine/LSB CC (fw 1.4.6 table, mirrors Pro008MidiMap.h fineCcToCoarse).
def coarse_to_fine(cc: int) -> int | None:
    if 8 <= cc <= 23:
        return cc + 72
    if 24 <= cc <= 37:
        return cc + 76
    if 39 <= cc <= 42:
        return cc + 75
    return None


def send_param_u16(port, channel0: int, coarse_cc: int, u16_0_65535: int) -> None:
    """Send an exact 14-bit value: MSB first, then LSB (MSB=(u16>>9)&0x7F, LSB=(u16>>2)&0x7F)."""
    u16 = max(0, min(65535, int(u16_0_65535)))
    val14 = min(16383, (u16 + 2) >> 2)
    msb = (val14 >> 7) & 0x7F
    lsb = val14 & 0x7F
    port.send(mido.Message("control_change", channel=channel0, control=int(coarse_cc), value=msb))
    time.sleep(0.0015)
    fine = coarse_to_fine(int(coarse_cc))
    if fine is not None:
        port.send(mido.Message("control_change", channel=channel0, control=fine, value=lsb))
        time.sleep(0.0015)


def _send_cc_dict(port, channel0: int, ccs: dict[int, int]) -> None:
    for cc_num, val in ccs.items():
        cc = int(cc_num)
        port.send(mido.Message("control_change", channel=channel0, control=cc, value=int(val) & 0x7F))
        time.sleep(0.0015)
        fine = coarse_to_fine(cc)
        if fine is not None and cc != 3:
            # Keep the 14-bit pair deterministic: LSB = 0 after a 7-bit coarse write.
            port.send(mido.Message("control_change", channel=channel0, control=fine, value=0))
            time.sleep(0.0015)


def _send_event(port, channel0: int, ev: dict) -> None:
    etype = ev["type"]
    if etype == "note_on":
        port.send(mido.Message("note_on", channel=channel0, note=int(ev["note"]), velocity=int(ev.get("velocity", 100))))
    elif etype == "note_off":
        port.send(mido.Message("note_off", channel=channel0, note=int(ev["note"]), velocity=0))
    elif etype == "cc":
        port.send(mido.Message("control_change", channel=channel0, control=int(ev["cc"]), value=int(ev["value"]) & 0x7F))
    elif etype == "pitchwheel":
        port.send(mido.Message("pitchwheel", channel=channel0, pitch=int(ev["pitch"])))
    elif etype == "aftertouch":
        port.send(mido.Message("aftertouch", channel=channel0, value=int(ev["value"]) & 0x7F))
    elif etype == "program_change":
        port.send(mido.Message("program_change", channel=channel0, program=int(ev["program"]) & 0x7F))
    else:
        raise ValueError(f"Tipo de evento MIDI no soportado: {etype}")


def analyze_audio(audio: np.ndarray) -> dict:
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    rms = float(np.sqrt(np.mean(np.square(audio)))) if audio.size else 0.0
    dc = float(np.mean(audio)) if audio.size else 0.0
    peak_db = 20.0 * math.log10(peak) if peak > 1e-9 else -180.0
    rms_db = 20.0 * math.log10(rms) if rms > 1e-9 else -180.0
    return {
        "peak_linear": round(peak, 6),
        "peak_dbfs": round(peak_db, 2),
        "rms_dbfs": round(rms_db, 2),
        "dc_offset": round(dc, 6),
        "clipped": bool(peak >= 0.999),
    }


def record_take(
    midi_port, audio_dev: int, channel0: int, recipe: dict, out_wav: Path,
    sr: int = 48000, channels: int = 1, channel_offset: int = 0, settle_s: float = 0.15,
) -> dict:
    midi_port.send(mido.Message("control_change", channel=channel0, control=CC["all_notes_off"], value=0))
    midi_port.send(mido.Message("pitchwheel", channel=channel0, pitch=0))
    init_ccs = dict(clean_init_ccs())
    if recipe.get("volume") is not None:
        init_ccs[CC["volume"]] = int(recipe["volume"])
    _send_cc_dict(midi_port, channel0, init_ccs)
    if recipe.get("ccs"):
        _send_cc_dict(midi_port, channel0, recipe["ccs"])
    for cc_num, u16 in (recipe.get("ccs_u16") or {}).items():
        send_param_u16(midi_port, channel0, int(cc_num), int(u16))
    for ev in recipe.get("pre_events", []):
        _send_event(midi_port, channel0, ev)
        time.sleep(0.02)
    time.sleep(max(settle_s, float(recipe.get("settle_override_s", 0.0))))

    total_frames = int(round(recipe["duration_s"] * sr))
    capture_channels = channel_offset + channels
    chunks: list[np.ndarray] = []

    def _callback(indata, frames, time_info, status):
        chunks.append(indata[:, channel_offset:channel_offset + channels].copy())

    events = sorted(recipe.get("events", []), key=lambda e: e["t"])
    with sd.InputStream(device=audio_dev, samplerate=sr, channels=capture_channels, dtype="float32", callback=_callback):
        t0 = time.perf_counter()
        for ev in events:
            wait = ev["t"] - (time.perf_counter() - t0)
            if wait > 0:
                time.sleep(wait)
            _send_event(midi_port, channel0, ev)
        rem = recipe["duration_s"] - (time.perf_counter() - t0)
        if rem > 0:
            time.sleep(rem)

    midi_port.send(mido.Message("control_change", channel=channel0, control=CC["all_notes_off"], value=0))
    midi_port.send(mido.Message("pitchwheel", channel=channel0, pitch=0))

    audio = np.concatenate(chunks, axis=0) if chunks else np.zeros((total_frames, channels), dtype=np.float32)
    if len(audio) > total_frames:
        audio = audio[:total_frames]
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), audio, sr, subtype="FLOAT")
    stats = analyze_audio(audio)
    return {"id": recipe["id"], "group": recipe["group"], "wav": out_wav.name, "sr": sr, "channels": channels, **stats}


def run_probe(midi_port, audio_dev: int, channel0: int, tmp_dir: Path, sr: int, channels: int, channel_offset: int) -> None:
    silence = {"id": "probe_silence", "group": "probe", "ccs": {CC["osc_a_level"]: 0}, "events": [], "duration_s": 1.2}
    saw = {
        "id": "probe_saw_c3", "group": "probe", "ccs": {}, "duration_s": 1.8,
        "events": [{"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
                   {"t": 1.4, "type": "note_off", "note": 60, "velocity": 0}],
    }
    s_res = record_take(midi_port, audio_dev, channel0, silence, tmp_dir / "_probe_silence.wav", sr, channels, channel_offset)
    a_res = record_take(midi_port, audio_dev, channel0, saw, tmp_dir / "_probe_saw.wav", sr, channels, channel_offset)
    print(f"\n[PROBE] Piso de ruido : peak={s_res['peak_dbfs']} dBFS | rms={s_res['rms_dbfs']} dBFS | dc={s_res['dc_offset']}")
    print(f"[PROBE] Init Saw C3   : peak={a_res['peak_dbfs']} dBFS | rms={a_res['rms_dbfs']} dBFS | clipped={a_res['clipped']}")
    if a_res["clipped"]:
        print("-> AVISO: Hay clipping. Baja la ganancia de entrada de la interfaz o el volumen del Pro-800.")
    elif a_res["peak_dbfs"] < -24.0:
        print("-> AVISO: Señal muy baja (< -24 dBFS). Sube ganancia hasta obtener pico entre -12 y -6 dBFS.")
    elif a_res["peak_dbfs"] > -3.0:
        print("-> AVISO: Margen justo (> -3 dBFS). Baja un poco la ganancia para evitar saturación en acordes/resonancia.")
    else:
        print("-> OK: Nivel óptimo para capturar la suite completa.")
