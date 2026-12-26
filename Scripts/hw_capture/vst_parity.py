#!/usr/bin/env python3
"""Fase 2.3 — Paridad offline hardware vs ABDPro008.vst3 (tomas aisladas + corpus SysEx).

Usa ABDAudioLab_Cli.exe compare --ref <hw.wav> --cand-vst3 <vst3> --align --normalize-gain
--midi-note N --param idx=norm ... y agrega los resultados en VST_PARITY_REPORT.md + CSV.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import math
import pathlib
import re
import subprocess
import sys

import numpy as np
import soundfile as sf

ROOT = pathlib.Path(__file__).resolve().parents[2]
CLI = pathlib.Path(r"D:/desarrollos/ABDSynths/ABDAudioLab/build/ABDAudioLab_Cli_artefacts/Release/ABDAudioLab_Cli.exe")
VST3 = ROOT / "build-dry" / "Release" / "ABDPro008.vst3"

# Ventana SysEx: la nota sostenida C3 se deduce del manifiesto (note-on/note-off).
# Ataque = primeros 0.50 s tras note-on (o 40 % del hold si es mas corto);
# sostenido = resto hasta note-off; cola = note-off hasta 0.05 s antes del siguiente evento.
SYSEX_ATTACK_S = 0.50
SYSEX_TAIL_GUARD_S = 0.05

# Validación de brillo modulado LFO->VCF: centroide por frames activos.
# Ventana Hann de 4096 muestras, hop 2048, magnitud, igual peso por frame.
FRAME_CENT_N = 4096
FRAME_CENT_HOP = 2048
FRAME_CENT_ACTIVE_REL = 0.01  # -40 dB respecto al frame de mayor RMS

# Compuerta de la banda sub: si el sub del HW esta a <= 10 dB del piso de silencio medido,
# su diferencia no penaliza el score (se conserva como diagnostico).
SUB_GATE_FLOOR_DB = 10.0
# Medida local de bands5Db.sub (20-120 Hz) replicando el STFT del CLI: Hann 4096/hop 2048,
# potencia media por bin, recorte +-60 dB. El piso se analiza una sola vez y se reutiliza.
SUB_BAND_LO_HZ = 20.0
SUB_BAND_HI_HZ = 120.0
SUB_BAND_NFFT = 4096
SUB_BAND_HOP = 2048
SUB_BAND_CLAMP_DB = 60.0
# Compuerta de cola casi silenciosa (sysex_tail): si HW y VST estan ambos a <= 10 dB
# del piso de silencio medido, el composite de la cola se neutraliza a 100 y las
# metricas originales quedan como diagnostico.
TAIL_GATE_FLOOR_DB = 10.0

# Mapa kSpecs(posicion) -> indice real de parametro VST (vst3 inspect, build #816).
# El plugin actual expone los 83 parametros en el mismo orden que kSpecs (identidad).
POS_TO_VST = list(range(83))


def _v(pos: int) -> int:
    return POS_TO_VST[pos]


# El wrapper VST3 expone los stepped con stepCount=N+1 y redondea norm*N (verificado
# con Freq Mode y Osc A Saw): para fijar un estado se codifica (estado-lo+0.25)/N.
STEP_RANGES = {
    25: (0, 2), 44: (0, 5), 46: (0, 127), 56: (0, 6), 59: (0, 2), 60: (0, 2),
    61: (0, 3), 64: (0, 10), 66: (0, 9), 69: (0, 3), 70: (0, 2), 73: (0, 3),
    74: (0, 5), 77: (0, 2),
}


def st(pos: int, state: int) -> float:
    lo, hi = STEP_RANGES[pos]
    state = max(lo, min(hi, int(state)))
    return (state - lo + 0.25) / (hi - lo + 1)


def step_state(params: dict[int, float], pos: int) -> int:
    """Estado discreto actual de un parametro stepped (inversa de st)."""
    lo, hi = STEP_RANGES[pos]
    raw = float(params.get(_v(pos), st(pos, lo)))
    return int(round(raw * (hi - lo + 1) - 0.25 - lo))


# CC -> (posicion kSpecs, tipo)
CC_TO_PARAM = {
    1: (53, "cont"), 3: (54, "cont"), 7: (55, "cont"),
    8: (0, "cont"), 9: (1, "cont"), 10: (2, "cont"), 11: (3, "cont"), 12: (4, "cont"), 13: (5, "cont"),
    14: (6, "cont"), 36: (7, "cont"), 37: (8, "cont"),
    48: (9, "bool"), 49: (10, "bool"), 50: (11, "bool"), 51: (12, "bool"), 52: (13, "bool"), 53: (14, "bool"),
    54: (15, "bool"), 65: (16, "bool"),
    15: (17, "cont"), 16: (18, "cont"), 17: (19, "cont"), 18: (20, "cont"), 19: (21, "cont"), 20: (22, "cont"), 21: (23, "cont"),
    40: (24, "cont"), 60: (25, "keytrack"), 61: (26, "bool"), 62: (27, "bool"),
    22: (28, "cont"), 23: (29, "cont"), 24: (30, "cont"), 25: (31, "cont"), 63: (32, "bool"), 72: (33, "bool"),
    26: (34, "cont"), 27: (35, "cont"), 33: (36, "cont"), 55: (37, "bool"), 56: (38, "bool"),
    28: (39, "cont"), 29: (40, "cont"), 34: (41, "cont"), 35: (42, "cont"), 41: (43, "cont"),
    57: (44, "lfo_shape"), 58: (45, "bool"), 59: (46, "lfo_dest"),
    30: (47, "cont"), 79: (48, "bool"), 31: (49, "cont"), 32: (50, "cont"), 39: (51, "cont"), 42: (52, "cont"),
    67: (61, "mw_amount"), 68: (59, "freq_mode"), 69: (60, "freq_mode"), 70: (62, "bool"),
    73: (56, "arp_mode"), 77: (57, "bool"), 78: (74, "keytrack_ref"),
    74: (46, "lfo_dest_freq"), 75: (46, "lfo_dest_filter"), 76: (46, "lfo_dest_pw"),
}


def set_cc(params: dict[int, float], cc: int, val: int) -> None:
    if cc not in CC_TO_PARAM:
        return
    pos, kind = CC_TO_PARAM[cc]
    idx = _v(pos)
    v = val / 127.0
    if kind == "cont":
        params[idx] = v
    elif kind == "bool":
        params[idx] = 1.0 if val >= 64 else 0.0
    elif kind == "keytrack":
        params[idx] = st(25, min(2, val // 43))
    elif kind == "lfo_shape":
        params[idx] = st(44, min(5, val // 22))
    elif kind == "lfo_dest":
        # fw 1.4.6: CC59 (AB/A/B/VCA) no enruta LFO audible; solo switches 74/75/76 (fixups8).
        pass
    elif kind in ("lfo_dest_freq", "lfo_dest_filter", "lfo_dest_pw"):
        bit = {"lfo_dest_freq": 1, "lfo_dest_filter": 2, "lfo_dest_pw": 4}[kind]
        cur = step_state(params, 46)
        cur = (cur & ~bit) | (bit if val >= 64 else 0)
        params[idx] = st(46, cur)
        mask = cur & 24
        params[_v(70)] = st(70, 1 if mask == 8 else (2 if mask == 16 else 0))
    elif kind == "freq_mode":
        params[idx] = st(pos, 0 if (val < 16 or val >= 80) else (1 if val < 48 else 2))
    elif kind == "mw_amount":
        params[idx] = st(61, min(3, val // 32))
    elif kind == "arp_mode":
        params[idx] = st(56, min(6, val // 18))
    elif kind == "keytrack_ref":
        params[idx] = st(74, min(5, round(val / 32.0)))


_VST_DEFAULTS: dict[int, float] | None = None


def vst_default_params() -> dict[int, float]:
    """Valores normalizados por defecto de los 83 parametros del VST (vst3 inspect)."""
    global _VST_DEFAULTS
    if _VST_DEFAULTS is None:
        r = subprocess.run([str(CLI), "vst3", "inspect", "--plugin", str(VST3)], capture_output=True, text=True)
        t = r.stdout
        j = json.loads(t[t.index("{"):])
        _VST_DEFAULTS = {int(pr["index"]): float(pr.get("normalizedValue", pr["defaultNormalizedValue"]))
                         for pr in j["hw"]["parameters"][:83]}
        for pos, (lo, hi) in STEP_RANGES.items():
            idx = _v(pos)
            state = max(lo, min(hi, lo + int(round(_VST_DEFAULTS[idx] * (hi - lo)))))
            _VST_DEFAULTS[idx] = st(pos, state)
    return dict(_VST_DEFAULTS)


def hw_init_params() -> dict[int, float]:
    """Estado del patch INIT de hardware (INIT_PATCH_CCS) sobre los defaults del VST."""
    import pro800_hw_recipes as R
    p = vst_default_params()
    for cc, val in R.clean_init_ccs().items():
        set_cc(p, int(cc), int(val) & 0x7F)
    # La referencia de keytrack no la envia el INIT de hardware: en HW el mando esta en C3 aprox.
    p[_v(74)] = st(74, 3)
    return p


# Switches fisicos LFO->Freq/Filter/PW (CC74/75/76). En la sesion de campana el INIT no los envia y
# persisten entre tomas; el switch Filter estaba ON desde el arranque (tomas 637-672: modular solo
# filtro, sin pitch) y Freq/PW se activan en 673/691 (audio HW + fixups8).
CAMPAIGN_LFO_SWITCH_INIT = {"freq": 0, "filter": 1, "pw": 0}
LFO_SWITCH_CC = {74: "freq", 75: "filter", 76: "pw"}

# Recapturas corregidas que sustituyen a la toma de campana del mismo id.
# lut_mod_delay_*: la campana envio CC28=32768 en CC de 7 bits (HW &0x7F=0 -> LFO fast u=0 =
# 0.145 Hz) con los tres switches Freq|Filter|PW ON persistentes; el LFO libre tiene fase
# arbitraria al note-on y no es un objetivo de paridad determinista (la reconstruccion
# CC28&0x7F=0 + switches 1|2|4 ya se aplica a las demas tomas de campana). Fixups5 recapturo
# los mismos ids con CC 14-bit reales y la ruta correcta del Mod Delay (vibrato VIB LFO2).
# lut_lfo_amt_filter_*: barrido LFO->VCF de fixups5 con LFO Amount 14-bit real (u=1/8..1);
# se usa en paridad la toma u=0.875 (57343/65535) para ejercitar lfoFilterOct en ese tramo.
CORRECTED_TAKE_DIRS = (("pro800_fixups5_20261224", ("lut_mod_delay_", "lut_lfo_amt_filter_")),)


def campaign_lfo_switch_states(man: dict) -> dict[str, dict[str, int]]:
    state = dict(CAMPAIGN_LFO_SWITCH_INIT)
    out: dict[str, dict[str, int]] = {}
    for t in man.get("takes", []):
        for cc, val in (t.get("ccs") or {}).items():
            k = LFO_SWITCH_CC.get(int(cc))
            if k is not None:
                state[k] = 1 if (int(val) & 0x7F) >= 64 else 0
        out[t["id"]] = dict(state)
    return out


def _apply_lfo_switch_bits(p: dict[int, float], sw: dict[str, int]) -> None:
    bits = (1 if sw.get("freq") else 0) | (2 if sw.get("filter") else 0) | (4 if sw.get("pw") else 0)
    idx = _v(46)
    p[idx] = st(46, bits)
    p[_v(70)] = st(70, 0)  # A+B: el adaptador del VST fija los bits 8|16 en lfoDest


def take_to_params(rec: dict) -> dict[int, float]:
    p = hw_init_params()
    if rec.get("_lfo_sw"):
        _apply_lfo_switch_bits(p, rec["_lfo_sw"])
    for cc, val in (rec.get("ccs") or {}).items():
        set_cc(p, int(cc), int(val) & 0x7F)  # el HW envia ccs de 7 bits (mascara &0x7F)
    for cc, u16 in (rec.get("ccs_u16") or {}).items():
        cc = int(cc)
        if cc in CC_TO_PARAM and CC_TO_PARAM[cc][1] == "cont":
            p[_v(CC_TO_PARAM[cc][0])] = min(65535, int(u16)) / 65535.0
    return p


# ---- SysEx preset decode (PRO-800_SysEx_Reference.md §4/§5) ----
def unpack7to8(packed: bytes) -> list[int]:
    out = []
    src = 0
    while src < len(packed):
        coll = packed[src]
        src += 1
        for i in range(7):
            if src >= len(packed):
                break
            out.append((packed[src] & 0x7F) | (((coll >> i) & 1) << 7))
            src += 1
    return out


def read_syx_slots(path: pathlib.Path) -> dict[int, list[int]]:
    data = path.read_bytes()
    slots: dict[int, list[int]] = {}
    i = 0
    while True:
        s = data.find(b"\xF0", i)
        if s < 0:
            break
        e = data.find(b"\xF7", s)
        if e < 0:
            break
        msg = data[s:e + 1]
        i = e + 1
        if len(msg) > 11 and msg[8] == 0x78:
            slot = msg[9] | (msg[10] << 7)
            d = unpack7to8(msg[11:-1])
            if len(d) >= 173:
                slots[slot] = d[:173]
    return slots


def syx_patch_name(d: list[int]) -> str:
    """Nombre del parche: campo fijo d[150:166] (PRO-800_SysEx_Reference.md §5.6); corta en NUL o no imprimible."""
    out = []
    for b in d[150:166]:
        if b == 0 or not (32 <= b <= 126):
            break
        out.append(chr(b))
    return "".join(out).strip()


VST_TO_POS = {v: i for i, v in enumerate(POS_TO_VST)}
HW_INIT_POS = {VST_TO_POS[k]: val for k, val in hw_init_params().items()}


def sysex_to_params(d: list[int]) -> dict[int, float]:
    p = dict(HW_INIT_POS)  # espacio de posiciones kSpecs; se remapea al final
    cont = {0: (5, 6), 1: (7, 8), 2: (9, 10), 3: (11, 12), 4: (13, 14), 5: (15, 16), 6: (17, 18),
            7: (82, 83), 8: (142, 143), 17: (19, 20), 18: (21, 22), 19: (23, 24), 20: (25, 26),
            21: (27, 28), 22: (29, 30), 23: (31, 32), 28: (33, 34), 29: (35, 36), 30: (37, 38),
            31: (39, 40), 34: (41, 42), 35: (43, 44), 36: (76, 77), 39: (45, 46), 40: (47, 48),
            41: (78, 79), 42: (80, 81), 47: (49, 50), 49: (51, 52), 50: (53, 54),
            24: (146, 147), 43: (166, 167), 51: (144, 145), 52: (171, 172)}
    for idx, (lo, hi) in cont.items():
        v = d[lo] | (d[hi] << 8)
        p[idx] = min(65535, v) / 65535.0
    # stepped
    p[9] = float(d[55] & 1); p[10] = float(d[56] & 1); p[11] = float(d[57] & 1)
    p[12] = float(d[58] & 1); p[13] = float(d[59] & 1); p[14] = float(d[60] & 1)
    p[15] = float(d[61] & 1); p[37] = float(d[62] & 1); p[38] = float(d[63] & 1)
    p[44] = st(44, min(5, d[64]))
    p[45] = float(d[65] & 1)
    p[46] = st(46, min(127, d[66]))
    p[25] = st(25, min(2, d[67]))
    p[26] = float(d[68] & 1)
    p[27] = float(d[69] & 1)
    p[32] = float(d[70] & 1)
    p[16] = float(d[71] & 1)
    p[69] = st(69, min(3, d[72]))
    p[61] = st(61, min(3, d[73]))
    p[62] = 1.0 if (d[84] & 1) else 0.0  # Mod Wheel Target: 0=LFO, 1=Vibrato
    p[53] = 0.0  # Mod Wheel no viaja en el dump SysEx (d[73..74] son MW Amount y OscA mode)
    p[59] = st(59, min(2, d[74]))
    p[60] = st(60, min(2, d[75]))
    lfo_mask = d[66] & 24
    p[70] = st(70, 1 if lfo_mask == 8 else (2 if lfo_mask == 16 else 0))
    p[57] = float(d[168] & 1)
    p[33] = float(d[148] & 1)  # ampEnvSpeed: 0=Fast, 1=Slow (verificado en HW)
    p[56] = st(56, min(6, d[149]))
    p[74] = st(74, min(5, d[169]))
    p[48] = float(d[170] & 1)
    return {POS_TO_VST[pos]: val for pos, val in p.items()}


def sub_gate_active(sub_rel: float | None) -> bool:
    return sub_rel is not None and sub_rel <= SUB_GATE_FLOOR_DB


def tail_gate_active(hw_rel: float | None, vst_rel: float | None) -> bool:
    return (hw_rel is not None and vst_rel is not None
            and hw_rel <= TAIL_GATE_FLOOR_DB and vst_rel <= TAIL_GATE_FLOOR_DB)


def apply_tail_gate(sc: dict, hw_rel: float | None, vst_rel: float | None) -> bool:
    gated = tail_gate_active(hw_rel, vst_rel)
    if gated:
        sc["composite_ungated"] = sc["composite"]
        sc["composite"] = 100.0
    return gated


def score_from_compare(hw: dict, sub_gated: bool = False) -> dict:
    spectral = hw.get("spectral", {})
    time = hw.get("time", {})
    bands = spectral.get("bands5Db", {})
    # La banda sub gated cuenta 0 en la media (misma escala de 5 bandas); su delta queda como diagnostico.
    band_vals = [(0.0 if (sub_gated and k == "sub") else abs(v)) for k, v in bands.items()]
    band_mean = float(np.mean(band_vals)) if band_vals else 50.0
    spec_score = max(0.0, 100.0 - 10.0 * band_mean)
    env_corr = float(hw.get("alignment", {}).get("correlationPeak", 0.0))
    env_score = max(0.0, min(100.0, env_corr * 100.0))
    rms_d = abs(float(time.get("rmsDeltaDb", 30.0)))
    peak_d = abs(float(time.get("peakDeltaDb", 30.0)))
    level_score = max(0.0, 100.0 - 20.0 * (rms_d + peak_d) / 2.0)
    esr = float(hw.get("esrDb", 30.0))
    esr_score = max(0.0, min(100.0, 100.0 - 10.0 * esr))
    # centroid en octavas (aprox: usa delta Hz relativo a banda media 1 kHz si no hay centroide ref)
    cd = spectral.get("spectralCentroidDeltaHz")
    cent_oct = abs(math.log2((1000.0 + float(cd)) / 1000.0)) if cd is not None and (1000.0 + float(cd)) > 0 else None
    comp = 0.40 * spec_score + 0.20 * env_score + 0.20 * level_score + 0.20 * esr_score
    return {"bands_mean_abs_db": round(band_mean, 2),
            "sub_delta_db": round(float(bands.get("sub", 0.0)), 2), "sub_gated": bool(sub_gated),
            "spec_score": round(spec_score, 1),
            "wave_corr": round(env_corr, 4), "env_score": round(env_score, 1),
            "rms_delta_db": round(float(time.get("rmsDeltaDb", 0.0)), 2),
            "peak_delta_db": round(float(time.get("peakDeltaDb", 0.0)), 2),
            "level_score": round(level_score, 1), "esr_db": round(esr, 2), "esr_score": round(esr_score, 1),
            "centroid_delta_hz": cd, "centroid_oct_est": round(cent_oct, 3) if cent_oct is not None else None,
            "spectral_correlation": round(float(spectral.get("spectralCorrelation", 0.0)), 4),
            "composite": round(comp, 1)}


def _mono_f64(a: np.ndarray) -> np.ndarray:
    x = np.asarray(a, dtype=np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    return x


def frame_centroid_percentiles(a: np.ndarray, sr: int) -> dict | None:
    """Centroide de magnitud por frames activos (Hann 4096, hop 2048); devuelve n, p05, p50, p95 en Hz."""
    a = _mono_f64(a)
    n, hop = FRAME_CENT_N, FRAME_CENT_HOP
    if a.size < n:
        return None
    win = np.hanning(n)
    freqs = np.fft.rfftfreq(n, 1.0 / float(sr))
    cents: list[float] = []
    rmss: list[float] = []
    for s in range(0, a.size - n + 1, hop):
        fr = a[s:s + n]
        rmss.append(float(np.sqrt(np.mean(fr * fr))))
        mag = np.abs(np.fft.rfft(fr * win))
        tot = float(mag.sum())
        cents.append(float((freqs * mag).sum() / tot) if tot > 1e-12 else 0.0)
    if not cents:
        return None
    c_arr = np.asarray(cents)
    r_arr = np.asarray(rmss)
    active = c_arr[r_arr >= FRAME_CENT_ACTIVE_REL * float(r_arr.max())]
    if active.size == 0:
        return None
    p05, p50, p95 = np.percentile(active, [5.0, 50.0, 95.0])
    return {"n": int(active.size), "p05": round(float(p05), 1), "p50": round(float(p50), 1), "p95": round(float(p95), 1)}


def lfo_to_vcf(params: dict[int, float]) -> bool:
    """True si LFO Destination (idx46) incluye Filter (bit 2) y LFO Amount (idx40) > 0."""
    return bool(step_state(params, 46) & 2) and float(params.get(_v(40), 0.0)) > 0.0


def frame_fields(hw_fc: dict | None, vst_fc: dict | None) -> dict:
    out: dict = {}
    if hw_fc:
        out.update({"frames_cent_hw_frames": hw_fc["n"], "frames_cent_hw_p05_hz": hw_fc["p05"],
                    "frames_cent_hw_p50_hz": hw_fc["p50"], "frames_cent_hw_p95_hz": hw_fc["p95"]})
    if vst_fc:
        out.update({"frames_cent_vst_frames": vst_fc["n"], "frames_cent_vst_p05_hz": vst_fc["p05"],
                    "frames_cent_vst_p50_hz": vst_fc["p50"], "frames_cent_vst_p95_hz": vst_fc["p95"]})
    return out


def floor_sub_profile(floor_wav: pathlib.Path | None) -> dict | None:
    """Perfil del piso para bands5Db.sub: potencia de sub por frame (prefijo acumulado)."""
    if floor_wav is None or not pathlib.Path(floor_wav).is_file():
        return None
    a, sr = sf.read(str(floor_wav), dtype="float32")
    x = _mono_f64(a)
    n, hop = SUB_BAND_NFFT, SUB_BAND_HOP
    if len(x) < n:
        return None
    win = np.hanning(n)
    freqs = np.fft.rfftfreq(n, 1.0 / float(sr))
    mask = (freqs >= SUB_BAND_LO_HZ) & (freqs <= SUB_BAND_HI_HZ)
    per_frame = []
    for s in range(0, len(x) - n + 1, hop):
        X = np.fft.rfft(x[s:s + n] * win)
        per_frame.append(float(np.sum(np.abs(X)[mask] ** 2)))
    if not per_frame:
        return None
    return {"sr": int(round(sr)), "n_samples": len(x), "path": pathlib.Path(floor_wav),
            "win": win, "mask": mask, "prefix": np.cumsum(np.asarray(per_frame, dtype=np.float64))}


def _sub_above_floor_cli(hw_wav: pathlib.Path, floor_wav: pathlib.Path) -> float | None:
    """Fallback por CLI si el piso y la toma tienen sample rate distinto."""
    cmd = [str(CLI), "compare", "--ref", str(floor_wav), "--cand", str(hw_wav),
           "--no-align", "--format", "json", "--fail-on", "none"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    txt = r.stdout
    j = txt.find("{")
    if j < 0:
        return None
    try:
        hw = json.loads(txt[j:]).get("hw", {})
    except Exception:  # noqa: BLE001
        return None
    sub = hw.get("spectral", {}).get("bands5Db", {}).get("sub")
    return float(sub) if sub is not None else None


def sub_above_floor(hw_audio: np.ndarray, sr: float, floor_profile: dict | None,
                    hw_wav: pathlib.Path | None = None) -> float | None:
    """Nivel de la banda sub (20-120 Hz) sobre el piso, sin lanzar un compare por toma."""
    if floor_profile is None:
        return None
    if int(round(sr)) != floor_profile["sr"]:
        return _sub_above_floor_cli(hw_wav, floor_profile["path"]) if hw_wav is not None else None
    x = _mono_f64(hw_audio)
    n = min(len(x), floor_profile["n_samples"])
    nfft, hop = SUB_BAND_NFFT, SUB_BAND_HOP
    if n < nfft:
        return None
    acc = None
    frames = 0
    for s in range(0, n - nfft + 1, hop):
        X = np.fft.rfft(x[s:s + nfft] * floor_profile["win"])
        p = np.abs(X) ** 2
        acc = p if acc is None else acc + p
        frames += 1
    if acc is None or frames > len(floor_profile["prefix"]):
        return None
    p_hw = float(np.sum((acc / frames)[floor_profile["mask"]]))
    p_floor = float(floor_profile["prefix"][frames - 1]) / frames
    v = 10.0 * math.log10(max(p_hw, 1e-30) / max(p_floor, 1e-30))
    return float(np.clip(v, -SUB_BAND_CLAMP_DB, SUB_BAND_CLAMP_DB))


def run_compare(ref_wav: pathlib.Path, note: int, params: dict[int, float], velocity: int = 100) -> dict:
    cmd = [str(CLI), "compare", "--ref", str(ref_wav), "--cand-vst3", str(VST3),
           "--align", "--normalize-gain", "--format", "json", "--midi-note", str(note),
           "--velocity", str(int(velocity)), "--fail-on", "none"]
    for idx in sorted(params):
        cmd += ["--param", f"{idx}={params[idx]:.6f}"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    txt = r.stdout
    j = txt.find("{")
    if j < 0:
        return {"error": (r.stderr or txt)[:400]}
    try:
        return json.loads(txt[j:])
    except Exception as exc:  # noqa: BLE001
        return {"error": f"json parse: {exc}"}


def slice_wav(src: pathlib.Path, dst: pathlib.Path, t0: float, t1: float) -> None:
    a, sr = sf.read(str(src), dtype="float32")
    dst.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(dst), a[int(t0 * sr): int(t1 * sr)], sr, subtype="FLOAT")


def slice_wav_file(a: np.ndarray, sr: int, t0: float, t1: float, dst: pathlib.Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(dst), a[int(round(t0 * sr)): int(round(t1 * sr))], sr, subtype="FLOAT")


def rms_dbfs(a: np.ndarray) -> float:
    """RMS en dBFS (mono por media de canales) para comparar contra el piso medido."""
    x = np.asarray(a, dtype=np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if x.size == 0:
        return -120.0
    return float(20.0 * np.log10(max(float(np.sqrt(np.mean(x * x))), 1e-12)))


def run_compare_wavs(ref_wav: pathlib.Path, cand_wav: pathlib.Path) -> dict:
    cmd = [str(CLI), "compare", "--ref", str(ref_wav), "--cand", str(cand_wav),
           "--align", "--normalize-gain", "--format", "json", "--fail-on", "none"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    txt = r.stdout
    j = txt.find("{")
    if j < 0:
        return {"error": (r.stderr or txt)[:400]}
    try:
        return json.loads(txt[j:])
    except Exception as exc:  # noqa: BLE001
        return {"error": f"json parse: {exc}"}


def render_vst_wav(out_wav: pathlib.Path, note: int, velocity: int, params: dict[int, float],
                   dur_s: float, note_off_s: float, sr: int) -> dict:
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(CLI), "vst3", "render", "--plugin", str(VST3), "--out", str(out_wav),
           "--format", "json", "--midi-note", str(int(note)), "--velocity", str(int(velocity)),
           "--dur-sec", f"{dur_s:.6f}", "--note-off-sec", f"{note_off_s:.6f}", "--sr", str(int(sr))]
    for idx in sorted(params):
        cmd += ["--param", f"{idx}={params[idx]:.6f}"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    txt = r.stdout
    j = txt.find("{")
    if j < 0:
        return {"error": (r.stderr or txt)[:400]}
    try:
        jd = json.loads(txt[j:])
    except Exception as exc:  # noqa: BLE001
        return {"error": f"json parse: {exc}"}
    hw = jd.get("hw", jd)
    if hw.get("valid") is False or hw.get("error"):
        return {"error": str(hw.get("error") or "vst3 render invalido")[:400]}
    return jd


def pick_sustained_note(events: list[dict]) -> tuple[int, int, float, float]:
    """Nota C3 (note 60, vel 100) con mayor hold; fallback a la nota 60 o al mayor par."""
    open_on: dict[int, dict] = {}
    pairs: list[tuple[int, int, float, float]] = []
    for e in sorted(events or [], key=lambda x: float(x.get("t", 0.0))):
        typ = e.get("type")
        n = int(e.get("note", 60))
        if typ == "note_on":
            open_on[n] = e
        elif typ == "note_off" and n in open_on:
            on = open_on.pop(n)
            pairs.append((n, int(on.get("velocity", 100)), float(on["t"]), float(e["t"])))
    if not pairs:
        return 60, 100, 1.0, 3.0
    c3 = [p for p in pairs if p[0] == 60 and p[1] == 100] or [p for p in pairs if p[0] == 60] or pairs
    return max(c3, key=lambda p: p[3] - p[2])


def sysex_phase_windows(rec: dict, wav_dur: float):
    """Devuelve note, vel, hold, ventanas relativas (al note-on) y absolutas (en la toma)."""
    events = rec.get("events") or []
    note, vel, t_on, t_off = pick_sustained_note(events)
    hold = max(0.05, t_off - t_on)
    atk = min(SYSEX_ATTACK_S, 0.4 * hold)
    nexts = [float(e.get("t", 0.0)) for e in events if float(e.get("t", 0.0)) > t_off + 1e-6]
    tail_end = (min(nexts) - SYSEX_TAIL_GUARD_S) if nexts else wav_dur
    tail_end = min(wav_dur, max(t_off + 0.05, tail_end))
    rel = {"attack": (0.0, atk), "sustain": (atk, hold), "tail": (hold, hold + (tail_end - t_off))}
    abs_win = {"attack": (t_on, t_on + atk), "sustain": (t_on + atk, t_off), "tail": (t_off, tail_end)}
    return note, vel, hold, rel, abs_win


def main() -> int:
    campaign = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "hw_captures" / "pro800_lut_campaign_20261223"
    out_dir = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "hw_captures" / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "_tmp"
    tmp.mkdir(exist_ok=True)
    man = json.loads((campaign / "manifest.json").read_text(encoding="utf-8"))
    floor_take = next((t for t in man.get("takes", []) if t.get("id") == "base_silence_floor"), None)
    floor_wav = (campaign / floor_take["wav"]) if floor_take else None
    floor_rms_db = rms_dbfs(sf.read(str(floor_wav), dtype="float32")[0]) if floor_wav and floor_wav.is_file() else None
    floor_profile = floor_sub_profile(floor_wav)
    lfo_sw = campaign_lfo_switch_states(man)
    takes = {t["id"]: {**t, "_dir": campaign, "_lfo_sw": lfo_sw.get(t["id"])} for t in man["takes"]}
    # Tomas corregidas (fixups5) para ids de campana con receta defectuosa.
    for dname, prefixes in CORRECTED_TAKE_DIRS:
        cdir = ROOT / "hw_captures" / dname
        mp = cdir / "manifest.json"
        if not mp.is_file():
            continue
        for t in json.loads(mp.read_text(encoding="utf-8")).get("takes", []):
            tid = str(t.get("id", ""))
            if tid.startswith(prefixes) and (cdir / t["wav"]).is_file():
                takes[tid] = {**t, "_dir": cdir, "_lfo_sw": None}
    # Corpus SysEx: puede estar en la misma carpeta o en hw_captures/pro800_sysex_corpus_20261223
    for extra in (campaign, ROOT / "hw_captures" / "pro800_sysex_corpus_20261223"):
        mp = extra / "manifest.json"
        if not mp.is_file():
            continue
        for t in json.loads(mp.read_text(encoding="utf-8"))["takes"]:
            if t["id"] not in takes and t["id"].startswith("sysex_preset_"):
                takes[t["id"]] = {**t, "_dir": extra}

    # 1) Tomas aisladas representativas (bloque -> ids con prefijo / exactos)
    ISO_IDS = [
        "base_init_saw_c3", "base_8voices_dispersion",
        "lut_wave_saw_c4", "lut_wave_tri_c4", "lut_wave_rect_c4",
        "lut_pw_a_32768", "lut_pw_b_32768",
        "lut_oscb_fine_00000", "lut_oscb_fine_65535", "lut_osc_free_32768", "lut_osc_semi_32768",
        "lut_mix_a_32768", "lut_mix_a_00000", "lut_mix_ab_hot", "lut_mix_noise_32768",
        "lut_vcf_selfosc_16384", "lut_vcf_selfosc_32768", "lut_vcf_selfosc_49151",
        "lut_vcf_noisecut_24576", "lut_vcf_resnoise_45055", "lut_vcf_ressaw_45055",
        "lut_keytrack_full_c4", "lut_fenv_amt_65535", "lut_overdrive_a65535_r26214",
        "lut_amp_att_lin_fast_32768", "lut_amp_att_lin_slow_32768", "lut_amp_dec_exp_fast_32768",
        "lut_amp_rel_lin_fast_32768", "lut_amp_sus_30146",
        "lut_flt_att_lin_fast_32768", "lut_flt_dec_exp_fast_32768",
        "lut_lfo_rate_fast_32768", "lut_lfo_shape_sin", "lut_lfo_amt_freq_32768",
        "lut_lfo_amt_filter_57343",
        "lut_vib_speed_32768", "lut_mod_delay_26214",
        "lut_pm_fenv_freqa_32768", "lut_pm_oscb_freqa_24576", "lut_pm_oscb_vcf_24576",
        "lut_glide_time_32768", "lut_unison_detune_32768",
        "lut_vel_vca_050", "lut_vel_vca_110", "lut_vel_vcf_050",
    ]
    rows = []
    missing = []
    for tid in ISO_IDS:
        if tid not in takes:
            missing.append(tid)
            continue
        rec = takes[tid]
        a, sr = sf.read(str(rec["_dir"] / rec["wav"]))
        if rec.get("clipped"):
            rows.append({"preset_id": tid, "preset_name": tid, "block": "isolated", "error": "clipped"})
            continue
        note = next((e["note"] for e in rec.get("events", []) if e["type"] == "note_on"), 60)
        vel = next((int(e.get("velocity", 100)) for e in rec.get("events", []) if e["type"] == "note_on"), 100)
        params = take_to_params(rec)
        res = run_compare(rec["_dir"] / rec["wav"], int(note), params, velocity=vel)
        if "error" in res:
            rows.append({"preset_id": tid, "preset_name": tid, "block": "isolated", "error": res["error"]})
            continue
        sub_rel = sub_above_floor(a, sr, floor_profile, rec["_dir"] / rec["wav"])
        sub_gated = sub_gate_active(sub_rel)
        sc = score_from_compare(res["hw"], sub_gated=sub_gated)
        sc["sub_hw_above_floor_db"] = round(sub_rel, 2) if sub_rel is not None else None
        extra = {}
        if lfo_to_vcf(params):
            hw_a = _mono_f64(a)
            hw_sr = int(round(sr))
            _, _, t_on, t_off = pick_sustained_note(rec.get("events") or [])
            hold = max(0.05, t_off - t_on)
            hw_body = hw_a[int(round(t_on * hw_sr)): int(round(t_off * hw_sr))]
            vst_wav = tmp / f"{tid}_vst_lfo.wav"
            rr = render_vst_wav(vst_wav, int(note), int(vel), params, hold, hold, hw_sr)
            if "error" not in rr:
                va, vsr = sf.read(str(vst_wav), dtype="float32")
                extra = frame_fields(frame_centroid_percentiles(hw_body, hw_sr),
                                     frame_centroid_percentiles(va, int(round(vsr))))
        rows.append({"preset_id": tid, "preset_name": tid, "block": "isolated", **sc, **extra})

    # 2) Corpus SysEx (18 presets de fábrica): ventana alineada a note-on/note-off,
    # separada en ataque, sostenido y cola. El VST se renderiza con el mismo note-off.
    syx = ROOT / "DOCS" / "PRO-800_Presets_v1-4-4.syx"
    if syx.is_dir():
        cands = sorted(syx.glob("*.syx"))
        syx = cands[0] if cands else syx
    slots = read_syx_slots(syx) if syx.is_file() else {}
    syx_names = {slot: (syx_patch_name(d) or f"slot {slot}") for slot, d in slots.items()}
    for tid in sorted(t for t in takes if t.startswith("sysex_preset_")):
        prog = int(tid.rsplit("_", 1)[1])
        rec = takes[tid]
        pname = syx_names.get(prog, f"slot {prog}")
        if prog not in slots:
            rows.append({"preset_id": tid, "preset_name": pname,
                         "block": "sysex", "error": "slot ausente en .syx"})
            continue
        if rec.get("clipped"):
            rows.append({"preset_id": tid, "preset_name": pname, "block": "sysex", "error": "clipped"})
            continue
        hw, sr = sf.read(str(rec["_dir"] / rec["wav"]), dtype="float32")
        if hw.ndim > 1:
            hw = hw.mean(axis=1)
        note, vel, hold, rel_win, abs_win = sysex_phase_windows(rec, len(hw) / sr)
        params = sysex_to_params(slots[prog])
        lfo_vcf = lfo_to_vcf(params)
        tail_dur = abs_win["tail"][1] - abs_win["tail"][0]
        vst_full = tmp / f"{tid}_vst.wav"
        rr = render_vst_wav(vst_full, note, vel, params, hold + tail_dur, hold, sr)
        if "error" in rr:
            rows.append({"preset_id": tid, "preset_name": pname, "block": "sysex", "error": rr["error"]})
            continue
        va, vsr = sf.read(str(vst_full), dtype="float32")
        if va.ndim > 1:
            va = va.mean(axis=1)
        if int(round(vsr)) != int(round(sr)):
            rows.append({"preset_id": tid, "preset_name": pname, "block": "sysex",
                         "error": f"sr VST {vsr} != HW {sr}"})
            continue
        for phase in ("attack", "sustain", "tail"):
            r0, r1 = rel_win[phase]
            h0, h1 = abs_win[phase]
            hw_seg = tmp / f"{tid}_{phase}_hw.wav"
            vst_seg = tmp / f"{tid}_{phase}_vst.wav"
            slice_wav_file(hw, sr, h0, h1, hw_seg)
            slice_wav_file(va, vsr, r0, r1, vst_seg)
            res = run_compare_wavs(hw_seg, vst_seg)
            block = f"sysex_{phase}"
            if "error" in res:
                rows.append({"preset_id": tid, "preset_name": pname, "block": block, "error": res["error"]})
                continue
            hseg = hw[int(round(h0 * sr)): int(round(h1 * sr))]
            sub_rel = sub_above_floor(hseg, sr, floor_profile, hw_seg)
            sub_gated = sub_gate_active(sub_rel)
            tail_hw_rel = tail_vst_rel = None
            if phase == "tail" and floor_rms_db is not None:
                h0i, h1i = int(round(h0 * sr)), int(round(h1 * sr))
                r0i, r1i = int(round(r0 * vsr)), int(round(r1 * vsr))
                tail_hw_rel = round(rms_dbfs(hw[h0i:h1i]) - floor_rms_db, 2)
                tail_vst_rel = round(rms_dbfs(va[r0i:r1i]) - floor_rms_db, 2)
            sc = score_from_compare(res["hw"], sub_gated=sub_gated)
            sc["sub_hw_above_floor_db"] = round(sub_rel, 2) if sub_rel is not None else None
            if phase == "tail":
                sc["tail_hw_above_floor_db"] = tail_hw_rel
                sc["tail_vst_above_floor_db"] = tail_vst_rel
                sc["tail_gated"] = apply_tail_gate(sc, tail_hw_rel, tail_vst_rel)
            extra = {}
            if lfo_vcf:
                vseg = va[int(round(r0 * vsr)): int(round(r1 * vsr))]
                extra = frame_fields(frame_centroid_percentiles(hseg, int(round(sr))),
                                     frame_centroid_percentiles(vseg, int(round(vsr))))
            rows.append({"preset_id": tid, "preset_name": pname, "block": block, **sc, **extra})

    # 3) Escribir CSV + MD
    ok_rows = [r for r in rows if "error" not in r]
    fields = ["preset_id", "preset_name", "block", "spec_score", "env_score", "level_score", "esr_score",
              "wave_corr", "spectral_correlation", "bands_mean_abs_db",
              "sub_hw_above_floor_db", "sub_delta_db", "sub_gated", "rms_delta_db", "peak_delta_db",
              "esr_db", "centroid_delta_hz", "centroid_oct_est", "composite",
              "tail_hw_above_floor_db", "tail_vst_above_floor_db", "tail_gated", "composite_ungated",
              "frames_cent_hw_frames", "frames_cent_hw_p05_hz", "frames_cent_hw_p50_hz", "frames_cent_hw_p95_hz",
              "frames_cent_vst_frames", "frames_cent_vst_p05_hz", "frames_cent_vst_p50_hz", "frames_cent_vst_p95_hz",
              "error"]
    csv_path = out_dir / "VST_PARITY_REPORT.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)

    md = ["# VST_PARITY_REPORT — Hardware Pro-800 vs ABDPro008.vst3 (offline)", ""]
    md.append(f"- Campaña HW: `{campaign}`")
    md.append(f"- Generado: {dt.datetime.now().isoformat()}")
    md.append(f"- VST3: `{VST3}`")
    md.append("- Herramienta: `ABDAudioLab_Cli compare --ref <hw.wav> --cand-vst3 ... --align --normalize-gain --midi-note N --velocity V --param idx=norm`")
    md.append("- SysEx: el VST se renderiza con `vst3 render --sr <sr> --dur-sec <hold+cola> --note-off-sec <hold>` y cada fase se compara como WAV con `compare --ref <hw_fase.wav> --cand <vst_fase.wav> --align --normalize-gain`.")
    md.append("- La velocity real de cada receta (primer `note_on` del manifiesto) se propaga al render del VST con `--velocity`; el corpus SysEx usa velocity 100 (nota sostenida C3).")
    md.append("- `lut_lfo_amt_filter_57343`: toma de fixups5 (`pro800_fixups5_20261224`, LFO→VCF con LFO Amount 14-bit real u=0.875, filtro y resonancia fijos) incluida en las tomas aisladas para ejercitar `lfoFilterOct` en u=0.875, tramo que la campaña original no cubre.")
    md.append("- `lut_mod_delay_26214`: se compara la toma corregida de fixups5 (`pro800_fixups5_20261224`, CC 14-bit reales, Mod Delay sobre el vibrato VIB LFO2 a 33 Hz) en vez de la toma de campana, que envio CC28=32768 por CC de 7 bits (HW &0x7F=0 -> LFO fast 0.145 Hz) con los switches Freq|Filter|PW ON: el LFO libre tiene fase arbitraria al note-on. `vst_parity.py` sigue reconstruyendo CC28&0x7F=0 y los switches persistentes para las demas tomas de campana.")
    md.append("- Score compuesto = 0.40·espectro(bandas) + 0.20·correlación envolvente + 0.20·nivel(RMS/peak) + 0.20·ESR.")
    md.append(f"  Compuerta de la banda `sub`: si el sub del hardware está a ≤{SUB_GATE_FLOOR_DB:.0f} dB del piso de silencio medido (`base_silence_floor`, `bands5Db.sub` 20–120 Hz: STFT Hann 4096/hop 2048 con potencia media, recorte ±{SUB_BAND_CLAMP_DB:.0f} dB; el piso se precalcula una vez con `floor_sub_profile` y se reutiliza por prefijo de frames), su diferencia cuenta como 0 en `bands_mean_abs_db`/`spec_score` (media de 5 bandas); el sub queda como diagnóstico (`sub_hw_above_floor_db`, `sub_delta_db`, `sub_gated`).")
    md.append(f"  Compuerta de cola casi silenciosa (`sysex_tail`): si el RMS de la cola HW y del VST están ambos a ≤{TAIL_GATE_FLOOR_DB:.0f} dB del RMS medido del piso (`base_silence_floor`), el `composite` de esa fila se neutraliza a 100 y sus métricas quedan como diagnóstico (`tail_hw_above_floor_db`, `tail_vst_above_floor_db`, `tail_gated`, `composite_ungated`).")
    md.append("  (El CLI expone 5 bandas; el centroide se informa en Hz y en octavas estimadas.)")
    md.append("")
    if missing:
        md.append(f"- Tomas aisladas no encontradas en la campaña: `{', '.join(missing)}`")
        md.append("")
    for block, title in (("isolated", "Tomas aisladas por bloque"),):
        sub = [r for r in ok_rows if r["block"] == block]
        errs = [r for r in rows if r["block"] == block and "error" in r]
        md.append(f"## {title}")
        md.append("")
        md.append("| ID | Nombre | Spec | Env | Level | ESR | Wave corr | ESR dB | RMS Δ dB | Peak Δ dB | Centroid Δ Hz | Composite |")
        md.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for r in sub:
            md.append(f"| {r['preset_id']} | {r['preset_name']} | {r['spec_score']} | {r['env_score']} | {r['level_score']} | {r['esr_score']} | "
                      f"{r['wave_corr']} | {r['esr_db']} | {r['rms_delta_db']} | {r['peak_delta_db']} | {r['centroid_delta_hz']} | {r['composite']} |")
        if sub:
            comps = [r["composite"] for r in sub]
            md.append("")
            md.append(f"- Media composite: **{np.mean(comps):.1f}** | mediana: {np.median(comps):.1f} | min: {min(comps):.1f} | max: {max(comps):.1f} (n={len(sub)})")
        if errs:
            md.append("")
            md.append(f"- Con error ({len(errs)}): " + "; ".join(f"{e['preset_id']}: {e['error']}" for e in errs[:6]))
        md.append("")
    md.append("## Corpus SysEx (18 presets de fábrica, ventana alineada a note-on/note-off)")
    md.append("")
    md.append(f"- Ventana por eventos del manifiesto: C3 sostenida (mayor hold entre note_on/note_off de note 60 vel 100); "
              f"ataque = [note_on, note_on + min({SYSEX_ATTACK_S:.2f} s, 0.40·hold)]; sostenido = [fin ataque, note_off]; "
              f"cola = [note_off, min(siguiente evento − {SYSEX_TAIL_GUARD_S:.2f} s, fin del wav)].")
    md.append("")
    for phase, phase_title in (("attack", "Ataque"), ("sustain", "Sostenido"), ("tail", "Cola")):
        block = f"sysex_{phase}"
        sub = [r for r in ok_rows if r["block"] == block]
        errs = [r for r in rows if r["block"] == block and "error" in r]
        md.append(f"### {phase_title} (`{phase}`)")
        md.append("")
        md.append("| ID | Nombre | Spec | Env | Level | ESR | Wave corr | ESR dB | RMS Δ dB | Peak Δ dB | Centroid Δ Hz | Composite |")
        md.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for r in sub:
            md.append(f"| {r['preset_id']} | {r['preset_name']} | {r['spec_score']} | {r['env_score']} | {r['level_score']} | {r['esr_score']} | "
                      f"{r['wave_corr']} | {r['esr_db']} | {r['rms_delta_db']} | {r['peak_delta_db']} | {r['centroid_delta_hz']} | {r['composite']} |")
        if sub:
            comps = [r["composite"] for r in sub]
            bands = [r["bands_mean_abs_db"] for r in sub]
            md.append("")
            md.append(f"- Media composite: **{np.mean(comps):.1f}** | mediana: {np.median(comps):.1f} | min: {min(comps):.1f} | max: {max(comps):.1f} | bandas medias: {np.mean(bands):.2f} dB (n={len(sub)})")
        if errs:
            md.append("")
            md.append(f"- Con error ({len(errs)}): " + "; ".join(f"{e['preset_id']}: {e['error']}" for e in errs[:6]))
        md.append("")
    sysex_errs = [r for r in rows if r["block"] == "sysex" and "error" in r]
    if sysex_errs:
        md.append(f"- SysEx con error de render ({len(sysex_errs)}): " + "; ".join(f"{e['preset_id']}: {e['error']}" for e in sysex_errs[:6]))
        md.append("")
    md.append("## Banda sub: diagnóstico (compuerta a ≤10 dB sobre el piso de silencio)")
    md.append("")
    gate_n = sum(1 for r in ok_rows if r.get("sub_gated"))
    md.append(f"- Filas con `sub` fuera del score: {gate_n}/{len(ok_rows)} (sub del HW a ≤{SUB_GATE_FLOOR_DB:.0f} dB del piso de silencio medido). `Sub Δ dB` = `bands5Db.sub` (VST−HW, positivo = más sub en el VST); `Sub HW−piso dB` = `bands5Db.sub` comparando el HW contra `base_silence_floor`.")
    md.append("")
    md.append("| ID | Fase | Sub HW−piso dB | Sub Δ dB (VST−HW) | Sub en score |")
    md.append("|---|---|---|---|---|")
    for r in ok_rows:
        if r.get("sub_hw_above_floor_db") is None and r.get("sub_delta_db") is None:
            continue
        phase = "isolated" if r["block"] == "isolated" else r["block"].split("_", 1)[1]
        en_score = "no" if r.get("sub_gated") else "sí"
        md.append(f"| {r['preset_id']} | {phase} | {r.get('sub_hw_above_floor_db', '—')} | {r.get('sub_delta_db', '—')} | {en_score} |")
    md.append("")
    md.append(f"## Cola casi silenciosa: compuerta de piso (HW y VST a ≤{TAIL_GATE_FLOOR_DB:.0f} dB del piso)")
    md.append("")
    tail_rows = [r for r in ok_rows if r.get("tail_hw_above_floor_db") is not None]
    tail_gate_rows = [r for r in tail_rows if r.get("tail_gated")]
    floor_txt = f"{floor_rms_db:.2f} dBFS" if floor_rms_db is not None else "no disponible"
    md.append(f"- Piso de silencio medido (`base_silence_floor`): RMS {floor_txt}.")
    md.append(f"- Colas con `tail_gated`: {len(tail_gate_rows)}/{len(tail_rows)}. En esas filas el `composite` final es 100; el resto de columnas y el `composite_ungated` son diagnóstico.")
    md.append("")
    md.append("| ID | Cola HW−piso dB | Cola VST−piso dB | Composite sin gate | Composite final | Spec | Env | Level | ESR | RMS Δ dB | Peak Δ dB | Bandas medias dB |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in tail_gate_rows:
        md.append(f"| {r['preset_id']} | {r['tail_hw_above_floor_db']} | {r['tail_vst_above_floor_db']} | {r.get('composite_ungated', '—')} | "
                  f"{r['composite']} | {r['spec_score']} | {r['env_score']} | {r['level_score']} | {r['esr_score']} | "
                  f"{r['rms_delta_db']} | {r['peak_delta_db']} | {r['bands_mean_abs_db']} |")
    if not tail_gate_rows:
        md.append("| — | — | — | — | — | — | — | — | — | — | — | — |")
    md.append("")
    md.append("## Brillo modulado con LFO→VCF: centroide por frames (p05/p50/p95)")
    md.append("")
    md.append("- Tomas con LFO→VCF: destino LFO con bit Filter activo (idx46, estado & 2) y LFO Amount > 0 (idx40), segun los parametros reconstruidos de cada toma.")
    md.append(f"- Metrica: centroide de magnitud por frame con ventana Hann de {FRAME_CENT_N} muestras y hop {FRAME_CENT_HOP}; solo frames activos (RMS >= {FRAME_CENT_ACTIVE_REL:.0%} del maximo, -40 dB) con el mismo peso por frame; percentiles p05/p50/p95 en Hz.")
    md.append("- Ventana: cuerpo note-on..note-off en tomas aisladas; ataque/sostenido/cola en SysEx (las mismas ventanas de la comparacion). El `Centroid Δ Hz` del CLI queda como control global secundario.")
    md.append("")
    md.append("| ID | Fase | p05 HW | p50 HW | p95 HW | p05 VST | p50 VST | p95 VST |")
    md.append("|---|---|---|---|---|---|---|---|")
    fc_rows = [r for r in ok_rows if r.get("frames_cent_hw_p50_hz") is not None and r.get("frames_cent_vst_p50_hz") is not None]
    for r in fc_rows:
        phase = "isolated" if r["block"] == "isolated" else r["block"].split("_", 1)[1]
        md.append(f"| {r['preset_id']} | {phase} | {r['frames_cent_hw_p05_hz']} | {r['frames_cent_hw_p50_hz']} | "
                  f"{r['frames_cent_hw_p95_hz']} | {r['frames_cent_vst_p05_hz']} | {r['frames_cent_vst_p50_hz']} | {r['frames_cent_vst_p95_hz']} |")
    if not fc_rows:
        md.append("| — | — | — | — | — | — | — | — |")
    md.append("")
    md.append("## Lectura de resultados")
    md.append("")
    md.append("- `wave_corr` baja (<0.9) indica desalineación de fase/forma de onda: normal en un emulador con oscilador libre (fase no sincronizada con el hardware).")
    md.append("- `esr_db` y `spec_score` son las métricas discriminantes de timbre; `rms_delta_db`/`peak_delta_db` comparan niveles tras normalizar ganancia.")
    md.append(f"- Los presets SysEx se comparan por fases en la nota sostenida C3 (note_on/note_off tomados del manifiesto; en este corpus note 60 vel 100, hold 1.80 s) con el patch decodificado de `PRO-800_Presets_v1-4-4.syx` aplicado como parámetros del VST3; el ataque son los primeros {SYSEX_ATTACK_S:.2f} s, el sostenido va hasta el note_off y la cola hasta {SYSEX_TAIL_GUARD_S:.2f} s antes del siguiente evento. El nombre de cada preset se lee del campo de nombre del parche en el `.syx` (d[150:166], `PRO-800_SysEx_Reference.md` §5.6), buscado por el número de slot capturado (0–91).")
    r50 = next((r for r in ok_rows if r["preset_id"] == "lut_vel_vca_050"), None)
    if r50:
        md.append(f"- **Velocidad→VCA a vel=50:** ahora se pasa `--velocity 50` (velocity real de la receta) al render del VST: "
                  f"ESR {r50['esr_db']} dB, RMS Δ {r50['rms_delta_db']} dB, composite {r50['composite']} "
                  "(antes con velocity por defecto 100 daba ESR 6.41 dB, RMS Δ 8.25 dB, composite 33.6: falso positivo de la curva de velocity del VST). "
                  "El CLI acepta `--velocity` en `compare` aunque `--help compare` no lo liste (verificado: con 50 da RMS Δ 1.33 dB y ESR −0.6 dB; con 100, 8.25 dB y 6.41 dB). "
                  "La ley C++ `aVelMod = 1 − ampVel·(1 − pow(vel, 1.15))` (`Source/Dsp/Pro008Voice.cpp`) ya reproduce la curva de velocity medida del hardware.")
    md.append("")
    (out_dir / "VST_PARITY_REPORT.md").write_text("\n".join(md), encoding="utf-8")
    print(f"Parity: {len(ok_rows)} ok, {len(rows) - len(ok_rows)} con error -> {out_dir / 'VST_PARITY_REPORT.md'}")
    for r in ok_rows:
        pid = r["preset_id"] if r["block"] == "isolated" else f"{r['preset_id']}[{r['block'].split('_', 1)[1]}]"
        print(f"  {pid:<44} comp={r['composite']:5.1f} esr={r['esr_db']:5.2f} rmsD={r['rms_delta_db']:5.2f} bandsD={r['bands_mean_abs_db']:5.2f} corr={r['wave_corr']:.3f}")
    for r in rows:
        if "error" in r:
            print("  ERR", r["preset_id"], r["error"][:200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
