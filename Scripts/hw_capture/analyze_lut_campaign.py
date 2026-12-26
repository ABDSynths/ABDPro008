#!/usr/bin/env python3
"""Fase 2 — Extrae curvas medidas (measured_luts.json) del dataset offline y las compara
con las leyes C++ actuales de ABDPro008 (CURVE_GAP_REPORT.md).

Solo depende de numpy + soundfile. Se puede ejecutar sobre una campaña parcial.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import pathlib
import re
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pro800_laws as laws  # noqa: E402

NOTE_C3_HZ = 261.625565  # nota MIDI 60
CENTS = 1200.0


# ----------------------------------------------------------------------------- basic helpers
def to_db(x: float) -> float:
    return 20.0 * math.log10(max(x, 1e-12))


def cents(f: float, ref: float = NOTE_C3_HZ) -> float:
    return CENTS * math.log2(max(f, 1e-9) / ref)


def load_mono(path: pathlib.Path) -> tuple[np.ndarray, int]:
    a, sr = sf.read(str(path), dtype="float64")
    if a.ndim > 1:
        a = a.mean(axis=1)
    return a, int(sr)


def rms_env(a: np.ndarray, sr: int, win_s: float = 0.005) -> np.ndarray:
    w = max(1, int(win_s * sr))
    c = np.cumsum(np.concatenate([[0.0], a * a]))
    e2 = np.maximum(0.0, (c[w:] - c[:-w]) / w)
    e = np.sqrt(e2)
    pad_l = w // 2
    pad_r = len(a) - len(e) - pad_l
    return np.concatenate([np.full(pad_l, e[0]), e, np.full(max(0, pad_r), e[-1])])[: len(a)]


def spec_peak(seg: np.ndarray, sr: int, fmin: float, fmax: float, pad: int = 8) -> tuple[float, float]:
    """Frequency (Hz, parabolic-interpolated) and magnitude of the strongest bin in [fmin, fmax]."""
    n = len(seg)
    if n < 64:
        return 0.0, 0.0
    w = np.hanning(n)
    nfft = 1 << int(math.ceil(math.log2(max(1024, n * pad))))
    X = np.abs(np.fft.rfft(seg * w, nfft))
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    m = (f >= fmin) & (f <= fmax)
    if not m.any():
        return 0.0, 0.0
    idx = np.where(m)[0]
    i = idx[int(np.argmax(X[idx]))]
    if 0 < i < len(X) - 1:
        y0, y1, y2 = np.log(X[i - 1] + 1e-30), np.log(X[i] + 1e-30), np.log(X[i + 1] + 1e-30)
        d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2 + 1e-30)
        d = float(np.clip(d, -0.5, 0.5))
    else:
        d = 0.0
    df = sr / nfft
    return float((i + d) * df), float(X[i])


def spect(seg: np.ndarray, sr: int, pad: int = 2) -> tuple[np.ndarray, np.ndarray]:
    n = len(seg)
    nfft = 1 << int(math.ceil(math.log2(max(2048, n * pad))))
    X = np.abs(np.fft.rfft(seg * np.hanning(n), nfft)) / max(n, 1)
    return np.fft.rfftfreq(nfft, 1.0 / sr), X


def centroid_hz(seg: np.ndarray, sr: int) -> float:
    f, X = spect(seg, sr)
    p = X * X
    return float((f * p).sum() / (p.sum() + 1e-30))


def hf_energy_ratio(seg: np.ndarray, sr: int, lo: float = 2000.0, hi: float = 16000.0) -> float:
    f, X = spect(seg, sr, pad=1)
    p = X * X
    tot = p.sum() + 1e-30
    return float(p[(f >= lo) & (f <= hi)].sum() / tot)


def inst_freq_cents(a: np.ndarray, sr: int, f0: float, win_s: float = 0.012) -> tuple[np.ndarray, np.ndarray]:
    t = np.arange(len(a)) / sr
    z = a * np.exp(-2j * np.pi * f0 * t)
    w = max(8, int(win_s * sr))
    c = np.concatenate([[0.0 + 0.0j], np.cumsum(z)])
    zl = (c[w:] - c[:-w]) / w
    zl = np.concatenate([np.full(w // 2, zl[0]), zl, np.full(max(0, len(z) - len(zl) - w // 2), zl[-1])])[: len(z)]
    ph = np.unwrap(np.angle(zl))
    fi = f0 + np.gradient(ph) * sr / (2.0 * np.pi)
    fi = np.where(fi > 5.0, fi, f0)
    tt = (np.arange(len(fi)) + w / 2.0) / sr
    return tt, CENTS * np.log2(fi / f0)


def trailing_u16(tid: str) -> int:
    m = re.search(r"_(\d{5})$", tid)
    return int(m.group(1)) if m else -1


def interp_curve(x: np.ndarray, y: np.ndarray, n: int = 100) -> list[float]:
    if len(x) < 2:
        return [float(y[0])] * n if len(y) else [0.0] * n
    xi = np.linspace(x[0], x[-1], n)
    return [float(v) for v in np.interp(xi, x, y)]


# ----------------------------------------------------------------------------- measurements
def env_metrics(a: np.ndarray, sr: int, t_on: float, t_off: float, kind: str) -> dict:
    e = rms_env(a, sr, 0.004)
    n = len(e)
    i_on = int(t_on * sr)
    i_off = min(n - 1, int(t_off * sr))
    floor = float(np.percentile(e[: max(32, i_on - 8)], 50)) if i_on > 64 else 0.0
    seg_start = max(0, i_on - int(0.03 * sr))
    win_end = min(n, i_off + int(0.05 * sr))
    k_peak = seg_start + int(np.argmax(e[seg_start:win_end]))
    peak = float(e[k_peak])
    out: dict = {"onset_s": t_on, "note_off_s": t_off, "peak": peak, "peak_dbfs": to_db(peak), "floor": floor}
    if kind in ("att", "all"):
        thr10, thr90 = peak * 0.1, peak * 0.9
        i10 = seg_start + int(np.where(e[seg_start:k_peak + 1] > max(thr10, floor * 1.5))[0][0]) if k_peak > seg_start else k_peak
        w90 = np.where(e[i10:k_peak + 1] > thr90)[0]
        i90 = i10 + int(w90[0]) if len(w90) else k_peak
        out["attack_10_90_s"] = float((i90 - i10) / sr)
        out["attack_start_s"] = float(i10 / sr)
        out["attack_y"] = interp_curve((np.arange(i10, k_peak + 1) - i10) / max(1, sr) * 1.0, e[i10:k_peak + 1] / peak, 100)
        out["attack_dur_s"] = float((k_peak - i10) / sr)
    if kind in ("dec", "rel", "all"):
        sus_end = float(np.median(e[max(0, i_off - int(0.15 * sr)): max(1, i_off - int(0.02 * sr))])) if i_off > 2 * sr * 0.05 else floor
        out["sustain_amp"] = sus_end
        span = peak - sus_end
        if span > 0.05 * peak:
            w90 = np.where(e[k_peak:i_off + 1] < sus_end + 0.9 * span)[0]
            w10 = np.where(e[k_peak:i_off + 1] < sus_end + 0.1 * span)[0]
            i90 = k_peak + int(w90[0]) if len(w90) else i_off
            i10 = k_peak + int(w10[0]) if len(w10) else i_off
            out["decay_10_90_s"] = float((i10 - i90) / sr)
            out["decay_full_s"] = float((i10 - k_peak) / sr)
            yy = (e[k_peak:i10 + 1] - sus_end) / max(span, 1e-12)
            out["decay_y"] = interp_curve(np.arange(len(yy)) / max(1, sr), yy, 100)
    if kind in ("rel", "all"):
        lvl = float(np.median(e[max(0, i_off - int(0.05 * sr)): max(1, i_off - int(0.005 * sr))]))
        lvl = max(lvl, floor * 1.2)
        after = e[i_off:]
        w90 = np.where(after < 0.9 * lvl)[0]
        w10 = np.where(after < max(0.1 * lvl, floor * 1.2))[0]
        i90 = i_off + int(w90[0]) if len(w90) else i_off
        i10 = i_off + int(w10[0]) if len(w10) else n - 1
        out["release_level"] = lvl
        out["release_90_10_s"] = float((i10 - i90) / sr)
        out["release_full_s"] = float((i10 - i_off) / sr)
        yy = e[i_off:i10 + 1] / max(lvl, 1e-12)
        out["release_y"] = interp_curve(np.arange(len(yy)) / max(1, sr), yy, 100)
    return out


def estimate_cutoff_hz(seg: np.ndarray, sr: int, f0: float = NOTE_C3_HZ, kmax: int = 40) -> float:
    """Fit CEM3320 4-pole low-pass corner fc to significant saw harmonics (H_k ~ (1/k)/(1+(k f0/fc)^4))."""
    n = len(seg)
    if n < 256 or float(np.sqrt(np.mean(seg ** 2))) < 6.0e-4:
        return 0.0
    nfft = 1 << int(math.ceil(math.log2(max(2048, n * 2))))
    X = np.abs(np.fft.rfft(seg * np.hanning(n), nfft))
    df = sr / nfft
    amps, ks = [], []
    for k in range(1, kmax + 1):
        fk = k * f0
        if fk > 0.45 * sr:
            break
        b0 = int(round(fk / df))
        span = max(1, int(round(fk * 0.03 / df)))
        lo, hi = max(1, b0 - span), min(len(X) - 1, b0 + span)
        amps.append(float(X[lo:hi + 1].max()))
        ks.append(k)
    if len(amps) < 3:
        return 0.0
    amps_a = np.array(amps)
    ks_a = np.array(ks, dtype=float)
    if amps_a.max() < 1e-7:
        return 0.0
    sig = amps_a > amps_a.max() * 10 ** (-45.0 / 20.0)
    amps_a, ks_a = amps_a[sig], ks_a[sig]
    if len(amps_a) < 3:
        return 0.0
    logA = np.log(amps_a + 1e-12) - np.log(1.0 / ks_a)
    grid = 30.0 * (2.0 ** np.linspace(0.0, 10.0, 160))
    Xg = (ks_a[:, None] * f0) / grid[None, :]
    model = -np.log1p(Xg ** 4)
    D = logA[:, None] - model
    D = D - np.median(D, axis=0)
    errs = (D * D).sum(axis=0)
    best = float(grid[int(np.argmin(errs))])
    return best if best < 25000.0 else 0.0


def brightness_track(a: np.ndarray, sr: int, n: int = 2048, hop: int = 960, f0: float = NOTE_C3_HZ) -> tuple[np.ndarray, np.ndarray]:
    vals = []
    for i in range(0, max(1, len(a) - n), hop):
        vals.append(estimate_cutoff_hz(a[i:i + n], sr, f0=f0))
    tt = (np.arange(len(vals)) * hop + n / 2.0) / sr
    return tt, np.array(vals)


def hf_track(a: np.ndarray, sr: int, n: int = 2048, hop: int = 480, lo: float = 1200.0, hi: float = 16000.0) -> tuple[np.ndarray, np.ndarray]:
    """Fraccion de energia en la banda [lo, hi] (brillo) por ventana; 0 si el nivel es ruido."""
    f = np.fft.rfftfreq(n, 1.0 / sr)
    band = (f >= lo) & (f <= hi)
    w = np.hanning(n)
    vals = []
    for i in range(0, max(1, len(a) - n), hop):
        seg = a[i:i + n]
        if float(np.sqrt(np.mean(seg ** 2))) < 6.0e-4:
            vals.append(0.0)
            continue
        p = np.abs(np.fft.rfft(seg * w)) ** 2
        vals.append(float(p[band].sum() / (p.sum() + 1e-30)))
    tt = (np.arange(len(vals)) * hop + n / 2.0) / sr
    return tt, np.array(vals)


def pitch_track(a: np.ndarray, sr: int, fmin: float, fmax: float, n: int = 4096, hop: int = 480, gate_rms: float = 6.0e-4) -> tuple[np.ndarray, np.ndarray]:
    """F0 por frame via pico FFT interpolado (robusto para vibrato/modulacion)."""
    ts, fs = [], []
    for i in range(0, max(1, len(a) - n), hop):
        seg = a[i:i + n]
        if float(np.sqrt(np.mean(seg ** 2))) < gate_rms:
            continue
        f, _ = spec_peak(seg, sr, fmin, fmax, pad=4)
        if f > 0:
            ts.append((i + n / 2.0) / sr)
            fs.append(f)
    return np.array(ts), np.array(fs)


def acf_f0_track(a: np.ndarray, sr: int, fmin: float, fmax: float, win_s: float = 0.060, hop_s: float = 0.020) -> tuple[np.ndarray, np.ndarray]:
    """F0 robusto por autocorrelacion normalizada (decima a ~12 kHz, primer pico local >= 0.88*max).
    Sin errores de octava en sierra C3/C5; adecuado para glides largos."""
    dec = max(1, int(round(sr / 12000.0)))
    sr2 = sr / dec
    x = a[::dec]
    n = max(16, int(win_s * sr2))
    hop = max(1, int(hop_s * sr2))
    lag_lo = int(math.floor(sr2 / fmax))
    lag_hi = int(math.ceil(sr2 / fmin))
    ts, fs = [], []
    for i in range(0, max(1, len(x) - n), hop):
        seg = x[i:i + n]
        seg = seg - seg.mean()
        e = float(np.dot(seg, seg))
        if e < 1e-12:
            continue
        nfft = 1 << int(math.ceil(math.log2(2 * n)))
        X = np.fft.rfft(seg, nfft)
        r = np.fft.irfft(X * np.conj(X), nfft)[:n]
        r = r / max(r[0], 1e-20)
        hi = min(n - 1, lag_hi + 1)
        if lag_lo >= hi - 1:
            continue
        seg_r = r[lag_lo:hi]
        gmax = float(seg_r.max())
        if gmax < 0.3:
            continue
        k = None
        for j in range(1, len(seg_r) - 1):
            if seg_r[j] >= seg_r[j - 1] and seg_r[j] >= seg_r[j + 1] and seg_r[j] >= 0.88 * gmax:
                k = j
                break
        if k is None:
            continue
        y0, y1, y2 = seg_r[k - 1], seg_r[k], seg_r[k + 1]
        d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2 + 1e-30)
        lag = lag_lo + k + float(np.clip(d, -0.5, 0.5))
        ts.append((i + n / 2.0) / sr2)
        fs.append(sr2 / lag)
    return np.array(ts), np.array(fs)


def inst_f0_track(a: np.ndarray, sr: int, f_lo: float, f_hi: float, t0: float, t1: float) -> tuple[np.ndarray, np.ndarray]:
    """Frecuencia instantanea (Hz) por filtro paso-banda FFT + fase desarrollada; tiempos absolutos."""
    seg = a[int(t0 * sr): int(t1 * sr)]
    n = len(seg)
    if n < 64:
        return np.array([]), np.array([])
    X = np.fft.fft(seg)
    f = np.fft.fftfreq(n, 1.0 / sr)
    X[(f < f_lo) | (f > f_hi)] = 0
    z = np.fft.ifft(X) * 2
    ph = np.unwrap(np.angle(z))
    fi = np.gradient(ph) * sr / (2 * np.pi)
    w = max(1, int(0.002 * sr))
    fi = np.convolve(fi, np.ones(w) / w, mode="same")
    return np.arange(n) / sr + t0, fi


def fall_time_90_10(tt: np.ndarray, y: np.ndarray, t0: float, t1: float) -> dict:
    m = (tt >= t0) & (tt <= t1)
    if m.sum() < 6:
        return {"fall_90_10_s": None}
    ts, ys = tt[m], y[m]
    n_tail = max(3, len(ys) // 6)
    base = float(np.median(ys[-n_tail:]))
    ip = int(np.argmax(ys))
    pk = float(ys[ip])
    span = pk - base
    if span < 0.02:
        return {"fall_90_10_s": None, "peak": pk, "base": base}
    tail = ys[ip:]
    t_tail = ts[ip:]
    w90 = np.where(tail < base + 0.9 * span)[0]
    w10 = np.where(tail < base + 0.1 * span)[0]
    if not len(w90) or not len(w10):
        return {"fall_90_10_s": None, "peak": pk, "base": base}
    return {"fall_90_10_s": float(t_tail[w10[0]] - t_tail[w90[0]]), "peak": pk, "base": base,
            "fall_full_s": float(t_tail[w10[0]] - t_tail[0])}


def rise_time_10_90(tt: np.ndarray, y: np.ndarray, t_start: float, t_end: float) -> dict:
    m = (tt >= t_start) & (tt <= t_end)
    if m.sum() < 4:
        return {"rise_10_90_s": None, "peak": None}
    ts, ys = tt[m], y[m]
    base = float(np.median(ys[-max(3, len(ys) // 6):]))
    pk = float(ys.max())
    if pk <= base + 1e-12:
        return {"rise_10_90_s": 0.0, "peak": pk, "base": base}
    i10 = int(np.where(ys > base + 0.1 * (pk - base))[0][0])
    i90 = int(np.where(ys > base + 0.9 * (pk - base))[0][0])
    return {"rise_10_90_s": float(ts[i90] - ts[i10]), "peak": pk, "base": base,
            "t_peak_s": float(ts[int(np.argmax(ys))]), "y": interp_curve(ts[i10:i90 + 1] - ts[i10], (ys[i10:i90 + 1] - base) / (pk - base), 64)}


def modulation_rate(tt: np.ndarray, x: np.ndarray, fmin: float = 0.02, fmax: float = 40.0) -> dict:
    """Dominant modulation frequency via mean-crossing periods + FFT fallback."""
    x = x - np.mean(x)
    if len(x) < 16:
        return {"hz": None}
    # FFT estimate
    nfft = 1 << int(math.ceil(math.log2(max(4096, len(x) * 8))))
    fs = 1.0 / max(1e-9, float(np.median(np.diff(tt))))
    X = np.abs(np.fft.rfft(x * np.hanning(len(x)), nfft))
    f = np.fft.rfftfreq(nfft, 1.0 / fs)
    m = (f >= fmin) & (f <= fmax)
    hz_fft = float(f[m][int(np.argmax(X[m]))]) if m.any() else None
    # mean-crossing periods
    s = np.sign(x)
    s[s == 0] = 1
    idx = np.where(np.diff(s) > 0)[0]
    hz_cross = None
    if len(idx) >= 2:
        periods = np.diff(tt[idx])
        periods = periods[(periods > 0) & (periods < 1.0 / fmin)]
        if len(periods):
            hz_cross = float(1.0 / np.mean(periods))
    return {"hz": hz_fft if hz_fft else hz_cross, "hz_fft": hz_fft, "hz_cross": hz_cross}


def _stft_peak_track(seg: np.ndarray, sr: int, win: int = 4096, hop: int = 256,
                     lo: float = 150.0, hi: float = 700.0):
    """Frecuencia del pico dominante en [lo, hi] por frame STFT (interpolación parabólica)."""
    nf = 1 + (len(seg) - win) // hop
    w = np.hanning(win)
    ii = np.arange(win)[None, :] + hop * np.arange(nf)[:, None]
    P = np.abs(np.fft.rfft(seg[ii] * w, axis=1, n=win * 2))
    f = np.fft.rfftfreq(win * 2, 1.0 / sr)
    b = (f >= lo) & (f <= hi)
    Pb, fb = P[:, b], f[b]
    k = np.argmax(Pb, axis=1)
    df = float(fb[1] - fb[0])
    pf = np.empty(nf)
    for i, kk in enumerate(k):
        if 0 < kk < len(fb) - 1:
            y0, y1, y2 = Pb[i, kk - 1], Pb[i, kk], Pb[i, kk + 1]
            den = y0 - 2.0 * y1 + y2
            pf[i] = fb[kk] + (0.5 * (y0 - y2) / den if abs(den) > 1e-12 else 0.0) * df
        else:
            pf[i] = fb[kk]
    tt = (np.arange(nf) * hop + win * 0.5) / sr
    return tt, pf


def _stft_band_track(seg: np.ndarray, sr: int, win: int = 2048, hop: int = 128,
                     lo: float = 40.0, hi: float = 6000.0, split_hz: float = 500.0):
    """Centroide y fracción de energía por encima de split_hz por frame STFT."""
    nf = 1 + (len(seg) - win) // hop
    w = np.hanning(win)
    ii = np.arange(win)[None, :] + hop * np.arange(nf)[:, None]
    P = np.abs(np.fft.rfft(seg[ii] * w, axis=1)) ** 2
    f = np.fft.rfftfreq(win, 1.0 / sr)
    b = (f >= lo) & (f <= hi)
    Pb, fb = P[:, b], f[b]
    tot = Pb.sum(axis=1) + 1e-30
    cen = (Pb * fb).sum(axis=1) / tot
    hfrac = Pb[:, fb >= split_hz].sum(axis=1) / tot
    tt = (np.arange(nf) * hop + win * 0.5) / sr
    return tt, cen, hfrac


# ----------------------------------------------------------------------------- main extraction
def extract(campaign_dir: pathlib.Path) -> dict:
    man = json.loads((campaign_dir / "manifest.json").read_text(encoding="utf-8"))
    takes = {t["id"]: t for t in man["takes"]}
    take_dirs: dict[str, pathlib.Path] = {}
    for fdir_name in ("pro800_fixups_20261223", "pro800_fixups2_20261224", "pro800_fixups3_20261224",
                      "pro800_fixups4_20261224", "pro800_fixups5_20261224"):
        fix_dir = campaign_dir.parent / fdir_name
        if (fix_dir / "manifest.json").is_file():
            fman = json.loads((fix_dir / "manifest.json").read_text(encoding="utf-8"))
            for t in fman["takes"]:
                tid = t["id"]
                if fdir_name == "pro800_fixups5_20261224" and tid.startswith("lut_mod_delay_"):
                    tid = "mod_delay_vib5_" + tid.rsplit("_", 1)[1]
                    t = {**t, "id": tid}
                takes[tid] = t
                take_dirs[tid] = fix_dir

    def audio(tid: str):
        return load_mono(take_dirs.get(tid, campaign_dir) / takes[tid]["wav"])

    def ev_ts(tid: str):
        ev = takes[tid]["events"]
        on = next((e["t"] for e in ev if e["type"] == "note_on"), 0.1)
        offs = [e["t"] for e in ev if e["type"] == "note_off"]
        return on, (offs[0] if offs else takes[tid]["duration_s"])

    def by_prefix(prefix: str) -> list[tuple[int, str]]:
        return sorted((trailing_u16(tid), tid) for tid in takes if tid.startswith(prefix) and trailing_u16(tid) >= 0)

    luts: dict = {"campaign": str(campaign_dir), "generated_at": dt.datetime.now().isoformat(),
                  "sample_rate": man.get("sample_rate"), "takes": len(takes)}

    # ---- OSC: free / semi / oct (cents vs C3)
    for name, prefix in (("osc_a_free_cents", "lut_osc_free_"), ("osc_a_semi_cents", "lut_osc_semi_"), ("osc_a_oct_cents", "lut_osc_oct_")):
        pts = []
        for u16, tid in by_prefix(prefix):
            a, sr = audio(tid)
            on, _ = ev_ts(tid)
            seg = a[int((on + 0.15) * sr): int((on + 0.55) * sr)]
            f, _ = spec_peak(seg, sr, 15.0, 45000.0)
            pts.append({"u16": u16, "u": u16 / 65535.0, "f0_hz": round(f, 3), "cents_rel_c3": round(cents(f), 2)})
        if pts:
            luts[name] = pts

    # ---- Osc B Fine
    pts = []
    for u16, tid in by_prefix("lut_oscb_fine_"):
        a, sr = audio(tid)
        on, _ = ev_ts(tid)
        f, _ = spec_peak(a[int((on + 0.15) * sr): int((on + 0.55) * sr)], sr, 15.0, 45000.0)
        pts.append({"u16": u16, "u": u16 / 65535.0, "f0_hz": round(f, 3), "cents_rel_c3": round(cents(f), 2)})
    if pts:
        base = pts[len(pts) // 2]["cents_rel_c3"]
        for p in pts:
            p["cents_rel_center"] = round(p["cents_rel_c3"] - base, 2)
        luts["osc_b_fine_cents"] = pts

    # ---- Pulse width duty (A y B)
    for name, prefix in (("pw_a_duty", "lut_pw_a_"), ("pw_b_duty", "lut_pw_b_")):
        pts = []
        for u16, tid in by_prefix(prefix):
            a, sr = audio(tid)
            on, _ = ev_ts(tid)
            seg = a[int((on + 0.2) * sr): int((on + 0.6) * sr)]
            ac = seg - seg.mean()
            hi = float(np.mean(ac > 0))
            pts.append({"u16": u16, "u": u16 / 65535.0, "duty_high": round(hi, 4), "duty_low": round(1.0 - hi, 4)})
        if pts:
            luts[name] = pts

    # ---- Waveforms: harmonic profile + tri skew + rms
    waves: dict = {}
    for tid in sorted(takes):
        if not (tid.startswith("lut_wave_") and trailing_u16(tid) < 0):
            continue
        a, sr = audio(tid)
        on, _ = ev_ts(tid)
        seg = a[int((on + 0.15) * sr): int((on + 0.6) * sr)]
        f0, _ = spec_peak(seg, sr, 30.0, 4000.0)
        if f0 <= 0:
            continue
        acc = np.zeros(16)
        for k in range(1, 17):
            _, acc[k - 1] = spec_peak(seg, sr, k * f0 * 0.97, k * f0 * 1.03, pad=4)
        thd = float(math.sqrt(max(0.0, (acc[1:] ** 2).sum())) / max(acc[0], 1e-12))
        rms = float(np.sqrt(np.mean(seg ** 2)))
        rec = {"f0_hz": round(f0, 2), "rms_dbfs": round(to_db(rms), 2),
               "h_rel": [round(float(v / max(acc[0], 1e-12)), 4) for v in acc], "thd": round(thd, 4)}
        # time-domain shape: fraction of period rising (triangle skew) or high (pulse)
        period = int(round(sr / f0))
        if period > 4 and len(seg) > 3 * period:
            ov = np.mean([seg[i * period:(i + 1) * period] for i in range(3)], axis=0)
            rec["high_fraction"] = round(float(np.mean(ov > ov.mean())), 4)
            imax, imin = int(np.argmax(ov)), int(np.argmin(ov))
            rec["rise_fraction"] = round(((imax - imin) % period) / period, 4)
        waves[tid] = rec
    if waves:
        luts["osc_waveforms"] = waves

    # ---- Hard sync
    pts = []
    for tid in sorted(t for t in takes if t.startswith("lut_sync_")):
        a, sr = audio(tid)
        on, _ = ev_ts(tid)
        seg = a[int((on + 0.15) * sr): int((on + 0.55) * sr)]
        f, X = spect(seg, sr, pad=1)
        p = X * X
        cen = float((f * p).sum() / (p.sum() + 1e-30))
        pts.append({"id": tid, "spectral_centroid_hz": round(cen, 1),
                    "rms_dbfs": round(to_db(float(np.sqrt(np.mean(seg ** 2)))), 2)})
    if pts:
        luts["osc_hard_sync"] = pts

    # ---- Mixer levels (dB relative to max take) + dead zone
    for name, prefix in (("mixer_osc_a_gain_db", "lut_mix_a_"), ("mixer_osc_b_gain_db", "lut_mix_b_"), ("mixer_noise_gain_db", "lut_mix_noise_")):
        pts = []
        for u16, tid in by_prefix(prefix):
            a, sr = audio(tid)
            on, off = ev_ts(tid)
            seg = a[int((on + 0.2) * sr): int((min(off, on + 0.8)) * sr)]
            pts.append({"u16": u16, "u": u16 / 65535.0, "rms_dbfs": round(to_db(float(np.sqrt(np.mean(seg ** 2)))), 2)})
        if pts:
            ref = max(p["rms_dbfs"] for p in pts)
            floor_db = -78.3
            for p in pts:
                p["gain_db_rel_max"] = round(p["rms_dbfs"] - ref, 2)
                p["above_floor_db"] = round(p["rms_dbfs"] - floor_db, 2)
            dead = next((p["u"] for p in pts if p["above_floor_db"] > 12.0), None)
            luts[name] = {"points": pts, "ref_dbfs": ref, "first_audible_u": dead}

    # ---- VCF cutoff by self-oscillation
    pts = []
    for u16, tid in by_prefix("lut_vcf_selfosc_"):
        a, sr = audio(tid)
        on, _ = ev_ts(tid)
        seg = a[int((on + 0.6) * sr): int((on + 1.2) * sr)]
        f, _ = spec_peak(seg, sr, 20.0, 40000.0)
        pts.append({"u16": u16, "u": u16 / 65535.0, "f0_hz": round(f, 2),
                    "rms_dbfs": round(to_db(float(np.sqrt(np.mean(seg ** 2)))), 2)})
    if pts:
        luts["vcf_cutoff_selfosc_hz"] = pts

    # ---- VCF cutoff response on noise: -3 dB point relative to full-open reference
    noise_pts = by_prefix("lut_vcf_noisecut_")
    if noise_pts:
        ref_tid = dict(noise_pts).get(65535)
        if ref_tid:
            a_ref, sr = audio(ref_tid)
            on, _ = ev_ts(ref_tid)
            seg_ref = a_ref[int((on + 0.2) * sr): int((on + 1.0) * sr)]
            fref, Xref = spect(seg_ref, sr, pad=1)
            psd_ref = Xref * Xref
            ref_rms = float(np.sqrt(np.mean(seg_ref ** 2)))
            pts = []
            for u16, tid in noise_pts:
                a, sr = audio(tid)
                on, off = ev_ts(tid)
                seg = a[int((on + 0.2) * sr): int((min(off, on + 1.0)) * sr)]
                f, X = spect(seg, sr, pad=1)
                H = (X * X) / (psd_ref + 1e-30)
                # smooth H over ~1/6 octave
                m = (f >= 30.0) & (f <= 30000.0)
                fs, Hs = f[m], H[m]
                sm = np.convolve(Hs, np.ones(31) / 31.0, mode="same")
                # find -3 dB crossing relative to low-frequency plateau
                plat = float(np.median(sm[: max(8, len(sm) // 12)]))
                fc3 = None
                below = np.where(sm < plat * 0.5)[0]
                if len(below):
                    fc3 = float(fs[below[0]])
                pts.append({"u16": u16, "u": u16 / 65535.0, "hf_gain_db_ref": round(to_db(float(np.sqrt(np.mean(seg ** 2))) / max(ref_rms, 1e-12)), 2),
                            "fc_minus3db_hz": round(fc3, 1) if fc3 else None,
                            "spectral_centroid_hz": round(centroid_hz(seg, sr), 1)})
            luts["vcf_noise_response"] = pts

    # ---- Resonance: noise peak + saw fundamental drop
    res_noise = by_prefix("lut_vcf_resnoise_")
    res_saw = by_prefix("lut_vcf_ressaw_")
    if res_noise:
        ref_tid = dict(res_noise).get(0)
        ref_seg = None
        if ref_tid:
            a0, sr = audio(ref_tid)
            on0, _ = ev_ts(ref_tid)
            ref_seg = a0[int((on0 + 0.2) * sr): int((on0 + 1.0) * sr)]
        pts = []
        for u16, tid in res_noise:
            a, sr = audio(tid)
            on, off = ev_ts(tid)
            seg = a[int((on + 0.2) * sr): int((min(off, on + 1.0)) * sr)]
            f, X = spect(seg, sr, pad=1)
            p = X * X
            m = (f >= 40.0) & (f <= 20000.0)
            fm, pm = f[m], p[m]
            ip = int(np.argmax(pm))
            fpk = float(fm[ip])
            # peak prominence vs ±1/3 octave median
            m_lo = (fm < fpk / 1.26) & (fm > fpk / 1.6)
            m_hi = (fm > fpk * 1.26) & (fm < fpk * 1.6)
            nb = np.median(pm[m_lo | m_hi]) if (m_lo | m_hi).any() else np.median(pm)
            prom = float(10 * math.log10((pm[ip] + 1e-30) / (nb + 1e-30)))
            pts.append({"u16": u16, "u": u16 / 65535.0, "peak_hz": round(fpk, 1), "peak_prominence_db": round(prom, 2),
                        "rms_dbfs": round(to_db(float(np.sqrt(np.mean(seg ** 2)))), 2)})
        luts["vcf_resonance_noise"] = pts
    if res_saw:
        pts = []
        base_fund = None
        for u16, tid in res_saw:
            a, sr = audio(tid)
            on, off = ev_ts(tid)
            seg = a[int((on + 0.2) * sr): int((min(off, on + 1.0)) * sr)]
            f0, _ = spec_peak(seg, sr, 40.0, 4000.0)
            fund, _ = spec_peak(seg, sr, NOTE_C3_HZ * 0.94, NOTE_C3_HZ * 1.06, pad=4)
            f, X = spect(seg, sr, pad=1)
            p = X * X
            m = (f >= 40.0) & (f <= 20000.0)
            cen = float((f[m] * p[m]).sum() / (p[m].sum() + 1e-30))
            demod = complex(np.sum(seg * np.exp(-2j * np.pi * NOTE_C3_HZ * np.arange(len(seg)) / sr)))
            amp_fund = abs(demod) * 2.0 / max(1, len(seg))
            pts.append({"u16": u16, "u": u16 / 65535.0, "f0_hz": round(f0, 2), "fund_amp": round(amp_fund, 5),
                        "centroid_hz": round(cen, 1)})
        if pts:
            base = pts[0]["fund_amp"] or 1e-12
            for p_ in pts:
                p_["fund_db_rel_res0"] = round(to_db(p_["fund_amp"] / base), 2)
            luts["vcf_resonance_saw"] = pts

    # ---- Keytrack + ref
    kt: dict = {}
    for tid in sorted(t for t in takes if t.startswith("lut_keytrack_") and "ref" not in t):
        a, sr = audio(tid)
        on, _ = ev_ts(tid)
        seg = a[int((on + 0.55) * sr): int((on + 1.0) * sr)]
        f, _ = spec_peak(seg, sr, 20.0, 30000.0)
        kt[tid] = {"f0_hz": round(f, 2)}
        on_ev = next(e for e in takes[tid]["events"] if e["type"] == "note_on")
        kt[tid]["note"] = on_ev["note"]
    if kt:
        # semitones per octave for half/full relative to off at same note (c4)
        for mode in ("half", "full"):
            ref = kt.get(f"lut_keytrack_off_c4")
            pairs = [(kt[f"lut_keytrack_{mode}_{n}"]["note"], kt[f"lut_keytrack_{mode}_{n}"]["f0_hz"], kt[f"lut_keytrack_off_{n}"]["f0_hz"])
                     for n in ("c1", "c2", "c3", "c4", "c5") if f"lut_keytrack_{mode}_{n}" in kt and f"lut_keytrack_off_{n}" in kt]
            if len(pairs) >= 2:
                notes = np.array([p[0] for p in pairs], dtype=float)
                st = np.array([CENTS / 100 * math.log2(p[1] / p[2]) for p in pairs])
                slope = float(np.polyfit(notes, st, 1)[0])
                kt[f"{mode}_semitones_per_note"] = round(slope, 4)
                kt[f"{mode}_semitones_per_octave"] = round(slope * 12, 3)
        luts["vcf_keytrack"] = kt
    kt_ref = {}
    for tid in sorted(t for t in takes if t.startswith("lut_keytrack_ref_")):
        a, sr = audio(tid)
        on, _ = ev_ts(tid)
        f, _ = spec_peak(a[int((on + 0.55) * sr): int((on + 1.0) * sr)], sr, 20.0, 30000.0)
        kt_ref[tid] = {"f0_hz": round(f, 2), "cents_rel_ref_c4": round(cents(f), 2)}
    if kt_ref:
        luts["vcf_keytrack_ref"] = kt_ref

    # ---- Filter Env Amount: excursion en octavas via fc estimada (CEM3320 4 polos)
    pts = []
    for u16, tid in by_prefix("lut_fenv_amt_"):
        a, sr = audio(tid)
        on, off = ev_ts(tid)
        f0, _ = spec_peak(a[int((on + 0.5) * sr): int((on + 1.0) * sr)], sr, 150.0, 400.0, pad=4) or NOTE_C3_HZ
        tt, y = brightness_track(a, sr, f0=f0)
        m = (tt > on + 0.04) & (tt < off)
        if m.sum() < 8:
            continue
        ts, ys = tt[m], y[m]
        ys = np.where(ys > 5.0, ys, np.nan)
        if np.isnan(ys).all():
            continue
        pk = float(np.nanpercentile(ys, 90))
        steady = float(np.nanmedian(ys[-max(4, len(ys) // 5):]))
        exc = math.log2(max(pk, 1.0) / max(steady, 1.0))
        pts.append({"u16": u16, "u": u16 / 65535.0, "fc_peak_hz": round(pk, 1), "fc_steady_hz": round(steady, 1),
                    "excursion_oct": round(exc, 2)})
    if pts:
        luts["filter_env_amount"] = pts

    # ---- Overdrive OTA
    pts = []
    for tid in sorted(t for t in takes if t.startswith("lut_overdrive_")):
        a, sr = audio(tid)
        on, off = ev_ts(tid)
        seg = a[int((on + 0.2) * sr): int((min(off, on + 0.9)) * sr)]
        f0, _ = spec_peak(seg, sr, 150.0, 400.0)
        h = []
        for k in range(1, 5):
            _, amp = spec_peak(seg, sr, k * NOTE_C3_HZ * 0.96, k * NOTE_C3_HZ * 1.04, pad=4)
            h.append(amp)
        pts.append({"id": tid, "rms_dbfs": round(to_db(float(np.sqrt(np.mean(seg ** 2)))), 2),
                    "h2_h1_db": round(to_db(h[1] / max(h[0], 1e-12)), 2),
                    "h3_h1_db": round(to_db(h[2] / max(h[0], 1e-12)), 2)})
    if pts:
        luts["vcf_overdrive"] = pts

    # ---- VCA envelopes
    for seg_name, prefix, kind in (("env_amp_attack", "lut_amp_att_", "att"),
                                   ("env_amp_decay", "lut_amp_dec_", "dec"),
                                   ("env_amp_release", "lut_amp_rel_", "rel")):
        pts = []
        for tid in sorted(t for t in takes if t.startswith(prefix) and trailing_u16(t) >= 0):
            u16 = trailing_u16(tid)
            mode = tid[len(prefix):].rsplit("_", 1)[0]  # e.g. exp_slow
            a, sr = audio(tid)
            on, off = ev_ts(tid)
            m = env_metrics(a, sr, on, off, kind)
            rec = {"id": tid, "mode": mode, "u16": u16, "u": round(u16 / 65535.0, 5)}
            for k, v in m.items():
                if isinstance(v, float):
                    rec[k] = round(v, 4)
                elif k.endswith("_y"):
                    rec[k] = [round(x, 4) for x in v]
            pts.append(rec)
        if pts:
            luts[seg_name] = pts

    # Separate shape arrays to keep measured_luts.json readable
    for key in ("env_amp_attack", "env_amp_decay", "env_amp_release"):
        if key in luts:
            shapes = {}
            for p in luts[key]:
                yk = next((k for k in p if k.endswith("_y")), None)
                if yk:
                    shapes.setdefault(p["mode"], []).append({"u16": p["u16"], "y": p.pop(yk)})
            if shapes:
                luts[key + "_normalized_shapes"] = shapes

    # ---- VCA sustain: amplitude relative to full-sustain take
    sus_pts = []
    sus_takes = by_prefix("lut_amp_sus_")
    if sus_takes:
        full_tid = dict(sus_takes).get(65535) or sus_takes[-1][1]
        a_ref, sr = audio(full_tid)
        on, off = ev_ts(full_tid)
        ref_rms = float(np.sqrt(np.mean(a_ref[int((on + 0.2) * sr): int((on + 0.7) * sr)] ** 2)))
        for u16, tid in sus_takes:
            a, sr = audio(tid)
            on, off = ev_ts(tid)
            r = float(np.sqrt(np.mean(a[int((on + 0.2) * sr): int((on + 0.7) * sr)] ** 2)))
            sus_pts.append({"u16": u16, "u": round(u16 / 65535.0, 5), "rms_dbfs": round(to_db(r), 2),
                            "amp_rel_full": round(r / max(ref_rms, 1e-12), 4),
                            "amp_db_rel_full": round(to_db(r / max(ref_rms, 1e-12)), 2)})
        luts["env_amp_sustain"] = sus_pts

    # ---- VCF envelopes (brillo HF: fraccion de energia 1.2-16 kHz) + sustain (fc)
    for seg_name, prefix in (("env_vcf_attack", "lut_flt_att_"), ("env_vcf_decay", "lut_flt_dec_"), ("env_vcf_release", "lut_flt_rel_")):
        pts = []
        for tid in sorted(t for t in takes if t.startswith(prefix) and trailing_u16(tid) >= 0):
            u16 = trailing_u16(tid)
            mode = tid[len(prefix):].rsplit("_", 1)[0]
            a, sr = audio(tid)
            on, off = ev_ts(tid)
            tt, y = hf_track(a, sr)
            if prefix == "lut_flt_rel_":
                m = (tt >= off - 0.02) & (tt <= min(off + 16.0, tt[-1]))
                ts, ys = tt[m], y[m]
                if len(ys) > 4:
                    hold_m = (tt > on + 0.3) & (tt < off)
                    lvl = float(np.median(y[hold_m])) if hold_m.any() else float(ys[0])
                    base = float(np.min(ys))
                    span = base - lvl
                    if span < -0.01:
                        w90 = np.where(ys < lvl + 0.1 * span)[0]
                        w10 = np.where(ys < lvl + 0.9 * span)[0]
                        if len(w90) and len(w10):
                            pts.append({"id": tid, "mode": mode, "u16": u16, "u": round(u16 / 65535.0, 5),
                                        "release_90_10_s": round(float(ts[w10[0]] - ts[w90[0]]), 4),
                                        "hf_before_off": round(lvl, 4), "hf_after": round(base, 4)})
                continue
            if prefix == "lut_flt_dec_":
                f = fall_time_90_10(tt, y, on - 0.02, min(off + 1.0, tt[-1]))
                pts.append({"id": tid, "mode": mode, "u16": u16, "u": round(u16 / 65535.0, 5),
                            "fall_90_10_s": round(f["fall_90_10_s"], 4) if f.get("fall_90_10_s") is not None else None,
                            "fall_full_s": round(f["fall_full_s"], 4) if f.get("fall_full_s") is not None else None,
                            "hf_peak": round(f["peak"], 4) if f.get("peak") is not None else None,
                            "hf_base": round(f["base"], 4) if f.get("base") is not None else None})
                continue
            pre = y[(tt > on - 0.09) & (tt < on - 0.01)]
            base = float(np.median(pre)) if len(pre) else 0.0
            m = (tt >= on - 0.02) & (tt <= min(off, on + 16.0))
            ts_, ys_ = tt[m], y[m]
            pk = float(ys_.max()) if len(ys_) else 0.0
            span = pk - base
            rt, sy = None, None
            if span > 0.03:
                i10 = np.where(ys_ > base + 0.1 * span)[0]
                i90 = np.where(ys_ > base + 0.9 * span)[0]
                if len(i10) and len(i90) and i90[0] >= i10[0]:
                    rt = float(ts_[i90[0]] - ts_[i10[0]])
                    sy = [round(v, 4) for v in interp_curve(ts_[i10[0]:i90[0] + 1] - ts_[i10[0]], (ys_[i10[0]:i90[0] + 1] - base) / span, 64)]
            rec = {"id": tid, "mode": mode, "u16": u16, "u": round(u16 / 65535.0, 5),
                   "rise_10_90_s": round(rt, 4) if rt is not None else None,
                   "hf_peak": round(pk, 4), "hf_base": round(base, 4)}
            if sy:
                rec["shape_y"] = sy
            pts.append(rec)
        if pts:
            luts[seg_name] = pts

    fsus = by_prefix("lut_flt_sus_")
    if fsus:
        ref_tid = dict(fsus).get(65535) or fsus[-1][1]
        a_ref, sr = audio(ref_tid)
        on_r, off_r = ev_ts(ref_tid)
        tt_r, y_r = brightness_track(a_ref, sr)
        m_r = (tt_r > on_r + 0.35) & (tt_r < off_r) & (y_r > 5.0)
        base_fc = float(np.median(y_r[m_r])) if m_r.any() else 1000.0
        pts = []
        for u16, tid in fsus:
            a, sr = audio(tid)
            on, off = ev_ts(tid)
            tt, y = brightness_track(a, sr)
            m = (tt > on + 0.3) & (tt < off) & (y > 5.0)
            fc = float(np.median(y[m])) if m.any() else 0.0
            pts.append({"u16": u16, "u": round(u16 / 65535.0, 5), "fc_hz": round(fc, 1),
                        "oct_rel_full": round(math.log2(max(fc, 10.0) / max(base_fc, 10.0)), 3)})
        luts["env_vcf_sustain"] = pts

    # ---- VCF Env CV real por auto-oscilacion (fixups3): pitch f(t) en octavas
    def _selfosc_oct(tid: str, t_pre: float = 0.03, t_post: float | None = 0.06):
        a_, sr_ = audio(tid)
        on_, off_ = ev_ts(tid)
        t0_ = max(0.0, on_ - t_pre)
        t1_ = len(a_) / sr_ - 0.02 if t_post is None else min(len(a_) / sr_ - 0.01, off_ + t_post)
        tt_, fi_ = inst_f0_track(a_, sr_, 40.0, 9500.0, t0_, t1_)
        if len(fi_) < 32:
            return None, None, None, None
        e_ = rms_env(a_[int(t0_ * sr_): int(t1_ * sr_)], sr_, 0.008)
        i_pre = (tt_ < on_ - 0.01)
        floor_ = float(np.percentile(e_[i_pre], 50)) if i_pre.sum() > 8 else float(np.percentile(e_, 5))
        thr_ = max(3.0 * floor_, 8.0e-5)
        valid_ = (fi_ > 25.0) & (fi_ < 16000.0) & (e_[: len(fi_)] > thr_)
        octs_ = np.log2(np.clip(fi_, 1.0, None))
        return tt_, octs_, valid_, float(2.0 ** np.median(octs_[valid_[: len(octs_)]])) if valid_.any() else None

    raw_vcf = {}
    base_cands = []
    peak_cands = []
    for stage in ("att", "dec", "rel"):
        prefix = f"vcfcv_{stage}_"
        for tid in sorted(t for t in takes if t.startswith(prefix) and trailing_u16(t) >= 0):
            u16 = trailing_u16(tid)
            mode = tid[len(prefix):].rsplit("_", 1)[0]
            tt_, octs_, valid_, _ = _selfosc_oct(tid, t_post=(None if stage == "rel" else 0.06))
            if tt_ is None or valid_ is None or valid_.sum() < 24:
                continue
            on_, off_ = ev_ts(tid)
            raw_vcf[(stage, mode, u16)] = (tid, tt_, octs_, valid_, on_, off_)
            if stage == "dec":
                lm = valid_ & (tt_ > off_ - 0.35) & (tt_ < off_ - 0.03)
                if lm.sum() > 5:
                    base_cands.append(float(np.median(octs_[lm])))
            if stage == "att":
                ml = valid_ & (tt_ >= off_ - 0.30) & (tt_ <= off_ - 0.03)
                if ml.sum() >= 5:
                    peak_cands.append(float(np.median(octs_[ml])))
    base_cv_oct = float(np.median(base_cands)) if base_cands else None
    peak_cv_oct = float(np.median(peak_cands)) if peak_cands else None
    for stage, key in (("att", "env_vcf_cv_attack"), ("dec", "env_vcf_cv_decay"), ("rel", "env_vcf_cv_release")):
        pts = []
        for (st_, mode, u16), (tid, tt_, octs_, valid_, on_, off_) in sorted(raw_vcf.items()):
            if st_ != stage:
                continue
            rec = {"id": tid, "mode": mode, "u16": u16, "u": round(u16 / 65535.0, 5)}
            if stage == "att":
                base_ = base_cv_oct
                ml = valid_ & (tt_ >= off_ - 0.30) & (tt_ <= off_ - 0.03)
                peak_ = float(np.median(octs_[ml])) if ml.sum() >= 3 else peak_cv_oct
                m2 = valid_ & (tt_ >= on_ + 0.002)
                t2, o2 = tt_[m2], octs_[m2]
                span = peak_ - base_
                i10 = np.where(o2 > base_ + 0.1 * span)[0] if span > 0.03 else []
                i90 = np.where(o2 > base_ + 0.9 * span)[0] if span > 0.03 else []
                rec.update({"base_hz": round(2.0 ** base_, 1), "peak_hz": round(2.0 ** peak_, 1),
                            "excursion_oct": round(span, 3),
                            "attack_10_90_s": round(float(t2[i90[0]] - t2[i10[0]]), 4) if len(i10) and len(i90) else None,
                            "attack_total_s": round(float(t2[i90[0]] - on_), 4) if len(i90) else None})
            elif stage == "dec":
                base_, peak_ = base_cv_oct, peak_cv_oct
                m2 = valid_ & (tt_ >= on_ + 0.004)
                t2, o2 = tt_[m2], octs_[m2]
                span = peak_ - base_
                t90 = np.where(o2 < peak_ - 0.1 * span)[0] if span > 0.03 else []
                t10 = np.where(o2 < base_ + 0.1 * span)[0] if span > 0.03 else []
                rec.update({"base_hz": round(2.0 ** base_, 1), "peak_hz": round(2.0 ** peak_, 1),
                            "excursion_oct": round(span, 3),
                            "decay_90_10_s": round(float(t2[t10[0]] - t2[t90[0]]), 4) if len(t90) and len(t10) else None,
                            "decay_total_s": round(float(t2[t10[0]] - on_), 4) if len(t10) else None,
                            "reached_10": bool(len(t10))})
            else:
                base_, peak_ = base_cv_oct, peak_cv_oct
                m2 = valid_ & (tt_ >= off_)
                t2, o2 = tt_[m2], octs_[m2]
                span = peak_ - base_
                t90 = np.where(o2 < peak_ - 0.1 * span)[0] if span > 0.03 else []
                t10 = np.where(o2 < base_ + 0.1 * span)[0] if span > 0.03 else []
                rec.update({"base_hz": round(2.0 ** base_, 1), "peak_hz": round(2.0 ** peak_, 1),
                            "excursion_oct": round(span, 3),
                            "release_90_10_s": round(float(t2[t10[0]] - t2[t90[0]]), 4) if len(t90) and len(t10) else None,
                            "release_total_s": round(float(t2[t10[0]] - off_), 4) if len(t10) else None,
                            "last_valid_rel_s": round(float(t2[-1] - off_), 3) if len(t2) else None,
                            "last_oct_rel_base": round(float(o2[-1] - base_), 3) if len(o2) else None,
                            "reached_10": bool(len(t10))})
            pts.append(rec)
        if pts:
            luts[key] = pts

    # ---- Filter Env Amount bipolar completo (auto-oscilacion, Cutoff=49151)
    pts = []
    for u16, tid in by_prefix("fenvsc_"):
        a_, sr_ = audio(tid)
        on_, off_ = ev_ts(tid)
        tt_, fi_ = inst_f0_track(a_, sr_, 30.0, 17000.0, max(0.0, on_ - 0.02), min(len(a_) / sr_ - 0.01, off_ + 0.06))
        if len(fi_) < 64:
            continue
        e_ = rms_env(a_[int(max(0.0, on_ - 0.02) * sr_): int(min(len(a_) / sr_ - 0.01, off_ + 0.06) * sr_)], sr_, 0.008)
        floor_ = float(np.percentile(e_[tt_ < on_ - 0.01], 50)) if (tt_ < on_ - 0.01).sum() > 8 else float(np.percentile(e_, 5))
        valid_ = (fi_ > 30.0) & (fi_ < 19000.0) & (e_[: len(fi_)] > max(3.0 * floor_, 8.0e-5))
        octs_ = np.log2(np.clip(fi_, 1.0, None))
        m_note = valid_ & (tt_ >= on_ + 0.01) & (tt_ <= off_ - 0.02)
        m_late = valid_ & (tt_ > off_ - 0.40) & (tt_ < off_ - 0.03)
        if m_note.sum() < 16 or m_late.sum() < 5:
            continue
        base_ = float(np.median(octs_[m_late]))
        m_head = valid_ & (tt_ >= on_ + 0.001) & (tt_ <= on_ + 0.01)
        head_ = float(np.median(octs_[m_head])) if m_head.sum() >= 2 else float(np.median(octs_[m_note][:10]))
        on_all = octs_[m_note]
        pts.append({"u16": u16, "u": round(u16 / 65535.0, 5),
                    "fc_base_hz": round(2.0 ** base_, 1), "fc_env_peak_hz": round(2.0 ** head_, 1),
                    "fc_min_hz": round(2.0 ** float(np.percentile(on_all, 0.5)), 1),
                    "fc_max_hz": round(2.0 ** float(np.percentile(on_all, 99.5)), 1),
                    "excursion_oct": round(head_ - base_, 3)})
    if pts:
        luts["filter_env_amount_selfosc"] = pts

    # ---- Vibrato Amount aislado (MW=0, target=LFO, vib_speed=26214 ~2.4 Hz)
    # Frecuencia instantanea por periodo entre flancos de bajada de la sierra (1 muestra por ciclo).
    pts = []
    for u16, tid in by_prefix("vibfree2_"):
        a_, sr_ = audio(tid)
        on_, off_ = ev_ts(tid)
        seg = a_[int((on_ + 0.15) * sr_): int((off_ - 0.05) * sr_)]
        seg = seg - np.median(seg)
        s_ = np.sign(seg + 1e-12)
        idx_ = np.where((s_[:-1] > 0) & (s_[1:] <= 0))[0]
        idx_ = idx_[(idx_ > 1) & (idx_ < len(seg) - 2)]
        if len(idx_) < 24:
            continue
        x0_, x1_ = seg[idx_], seg[idx_ + 1]
        fr_ = np.clip(x0_ / (x0_ - x1_ + 1e-30), 0.0, 1.0)
        tc_ = (idx_ + fr_) / sr_
        dt_ = np.diff(tc_)
        ok_ = (dt_ > 1.0 / 15000.0) & (dt_ < 1.0 / 10.0)
        f_ = 1.0 / dt_[ok_]
        tm_ = 0.5 * (tc_[1:][ok_] + tc_[:-1][ok_])
        if len(f_) < 24:
            continue
        fm_ = np.array([float(np.median(f_[max(0, i - 1):i + 2])) for i in range(len(f_))])
        c_ = CENTS * np.log2(fm_ / NOTE_C3_HZ)
        c_pos = float(np.percentile(c_, 99.7))
        c_neg = float(np.percentile(c_, 0.3))
        tu = np.arange(max(0.0, float(tm_[0])), float(tm_[-1]), 0.005)
        cu = np.interp(tu, tm_, c_)
        rate = modulation_rate(tu, cu, 0.5, 20.0)["hz"] if len(cu) > 64 else None
        pts.append({"u16": u16, "u": round(u16 / 65535.0, 5),
                    "depth_cents": round((c_pos - c_neg) / 2.0, 1),
                    "depth_high_side_cents": round(c_pos, 1),
                    "depth_low_side_cents": round(-c_neg, 1),
                    "f_min_hz": round(float(np.min(f_)), 1), "f_max_hz": round(float(np.max(f_)), 1),
                    "hz": round(float(rate), 3) if rate else None})
    if pts:
        luts["vib_amount_isolated"] = pts

    # ---- Poly-Mod OscB -> FreqA con OscB audible (Saw ON, Level=32768, Freq=16384)
    # Metricas espectrales (OscA y OscB estan ambos en la mezcla): centroide, ancho RMS y
    # similitud coseno frente a CC27=0 en la banda 50-4000 Hz.
    pts = []
    ref_f = ref_p = None
    for u16, tid in by_prefix("pmoscb_on_"):
        a_, sr_ = audio(tid)
        on_, off_ = ev_ts(tid)
        seg = a_[int((on_ + 0.2) * sr_): int((off_ - 0.05) * sr_)]
        f_b, _ = spec_peak(seg, sr_, 55.0, 140.0, pad=4)
        f_, X_ = spect(seg, sr_, pad=2)
        p_ = X_ * X_
        band = (f_ >= 50.0) & (f_ <= 4000.0)
        tot = float(p_[band].sum()) + 1e-30
        cen = float((f_[band] * p_[band]).sum() / tot)
        bw = float(math.sqrt(max(0.0, float((p_[band] * (f_[band] - cen) ** 2).sum()) / tot)))
        A1 = np.sqrt(p_[band])
        if ref_f is None:
            ref_f, ref_p = f_.copy(), p_.copy()
        A0 = np.sqrt(np.interp(f_[band], ref_f, ref_p))
        cosb = float(np.dot(A0, A1) / (np.linalg.norm(A0) * np.linalg.norm(A1) + 1e-30))
        pts.append({"u16": u16, "u": round(u16 / 65535.0, 5), "osc_b_hz": round(f_b, 1),
                    "centroid_hz": round(cen, 1), "rms_bw_hz": round(bw, 1),
                    "cos_vs_u0": round(cosb, 4)})
    if pts:
        luts["pm_oscb_freqa_b_on"] = pts

    # ---- Poly-Mod OscB con OscB en baja frecuencia (fixups4): Free u=0 ~32 Hz, nivel moderado
    if "pm4_oscb_ref" in takes:
        a_, sr_ = audio("pm4_oscb_ref")
        on_, off_ = ev_ts("pm4_oscb_ref")
        seg = a_[int((on_ + 0.2) * sr_): int((off_ - 0.05) * sr_)]
        f_b, _ = spec_peak(seg, sr_, 15.0, 120.0, pad=4)
        luts["pm_oscb_lowb_source_hz"] = round(float(f_b), 2)

    def _pm4_one(tid: str) -> dict:
        a_, sr_ = audio(tid)
        on_, off_ = ev_ts(tid)
        seg = a_[int((on_ + 0.2) * sr_): int((off_ - 0.05) * sr_)]
        f_, X_ = spect(seg, sr_, pad=2)
        p_ = X_ * X_
        band = (f_ >= 40.0) & (f_ <= 6000.0)
        tot = float(p_[band].sum()) + 1e-30
        cen = float((f_[band] * p_[band]).sum() / tot)
        bw = float(math.sqrt(max(0.0, float((p_[band] * (f_[band] - cen) ** 2).sum()) / tot)))
        A1 = np.sqrt(p_[band])
        tt, pf = _stft_peak_track(seg, sr_)
        med_pk = float(np.median(pf))
        lc = np.convolve(np.log2(pf), np.ones(3) / 3.0, mode="same")
        mod_oct = float(np.percentile(lc, 95) - np.percentile(lc, 5))
        rate_pk = modulation_rate(tt, lc - lc.mean(), 8.0, 60.0)["hz"]
        tb, cen_t, hf_t = _stft_band_track(seg, sr_)
        hf_db = 10.0 * np.log10(np.maximum(hf_t, 1e-9))
        hf_depth = float(np.percentile(hf_db, 95) - np.percentile(hf_db, 5))
        rate_hf = (modulation_rate(tb, hf_t - hf_t.mean(), 8.0, 60.0)["hz"]
                   if float(np.std(hf_t)) > 1e-6 else None)
        return {"f_band": f_[band], "A": A1, "peak_hz": med_pk, "centroid_hz": cen, "rms_bw_hz": bw,
                "mod_oct": mod_oct, "mod_hz": rate_pk, "hf_fraction": float(np.mean(hf_t)),
                "hf_depth_db": hf_depth, "hf_mod_hz": rate_hf}

    fa_pts, fa_ctrl = [], {}
    refA = None
    for u16, tid in by_prefix("pm4_fa_"):
        if tid.count("_") != 2:
            continue
        m = _pm4_one(tid)
        if refA is None:
            refA = (m["f_band"], m["A"], m["peak_hz"], m["centroid_hz"])
        A0 = np.sqrt(np.interp(m["f_band"], refA[0], refA[1] ** 2))
        cosb = float(np.dot(A0, m["A"]) / (np.linalg.norm(A0) * np.linalg.norm(m["A"]) + 1e-30))
        fa_pts.append({"u16": u16, "u": round(u16 / 65535.0, 5), "peak_hz": round(m["peak_hz"], 1),
                       "peak_ratio_vs_u0": round(m["peak_hz"] / refA[2], 3),
                       "peak_oct_vs_u0": round(math.log2(m["peak_hz"] / refA[2]), 4),
                       "centroid_hz": round(m["centroid_hz"], 1), "rms_bw_hz": round(m["rms_bw_hz"], 1),
                       "mod_oct": round(m["mod_oct"], 3), "mod_hz": round(m["mod_hz"], 2) if m["mod_hz"] else None,
                       "cos_vs_u0": round(cosb, 4)})
    for tid, lbl in (("pm4_fa_lvl0_65535", "lvl0_pm65535"), ("pm4_fa_lvl32768_65535", "lvl32768_pm65535")):
        if tid in takes:
            m = _pm4_one(tid)
            fa_ctrl[lbl] = {"peak_hz": round(m["peak_hz"], 1),
                            "peak_ratio_vs_u0": round(m["peak_hz"] / refA[2], 3) if refA else None,
                            "mod_oct": round(m["mod_oct"], 3),
                            "mod_hz": round(m["mod_hz"], 2) if m["mod_hz"] else None}
    if fa_pts:
        luts["pm_oscb_freqa_lowb"] = fa_pts
        if fa_ctrl:
            luts["pm_oscb_freqa_lowb_controls"] = fa_ctrl

    fv_pts, fv_ctrl = [], {}
    refF = None
    for u16, tid in by_prefix("pm4_fv_"):
        if tid.count("_") != 2:
            continue
        m = _pm4_one(tid)
        if refF is None:
            refF = (m["f_band"], m["A"], m["centroid_hz"])
        A0 = np.sqrt(np.interp(m["f_band"], refF[0], refF[1] ** 2))
        cosb = float(np.dot(A0, m["A"]) / (np.linalg.norm(A0) * np.linalg.norm(m["A"]) + 1e-30))
        fv_pts.append({"u16": u16, "u": round(u16 / 65535.0, 5),
                       "centroid_hz": round(m["centroid_hz"], 1),
                       "centroid_oct_vs_u0": round(math.log2(m["centroid_hz"] / refF[2]), 4),
                       "rms_bw_hz": round(m["rms_bw_hz"], 1),
                       "hf_fraction": round(m["hf_fraction"], 4),
                       "hf_depth_db": round(m["hf_depth_db"], 2),
                       "hf_mod_hz": round(m["hf_mod_hz"], 2) if m["hf_mod_hz"] else None,
                       "cos_vs_u0": round(cosb, 4)})
    if "pm4_fv_lvl0_65535" in takes:
        m = _pm4_one("pm4_fv_lvl0_65535")
        fv_ctrl["lvl0_pm65535"] = {
            "centroid_hz": round(m["centroid_hz"], 1),
            "centroid_oct_vs_u0": round(math.log2(m["centroid_hz"] / refF[2]), 4) if refF else None,
            "hf_fraction": round(m["hf_fraction"], 4),
            "hf_depth_db": round(m["hf_depth_db"], 2)}
    if fv_pts:
        luts["pm_oscb_vcf_lowb"] = fv_pts
        if fv_ctrl:
            luts["pm_oscb_vcf_lowb_controls"] = fv_ctrl

    # ---- LFO rate (VCA tremolo)
    for rng in ("slow", "fast"):
        pts = []
        for u16, tid in by_prefix(f"lut_lfo_rate_{rng}_"):
            a, sr = audio(tid)
            on, off = ev_ts(tid)
            e = rms_env(a, sr, 0.02)
            m = (np.arange(len(e)) > (on + 0.15) * sr) & (np.arange(len(e)) < off * sr)
            ts = np.arange(len(e))[m] / sr
            es = e[m]
            if len(es) < 32:
                continue
            mod = modulation_rate(ts, es, 0.02, 40.0)
            depth_db = to_db(float(es.max() / max(float(es.min()), 1e-9)))
            pts.append({"u16": u16, "u": round(u16 / 65535.0, 5), "hz": round(mod["hz"], 4) if mod["hz"] else None,
                        "hz_fft": round(mod["hz_fft"], 4) if mod["hz_fft"] else None,
                        "depth_db": round(depth_db, 2)})
        if pts:
            luts[f"lfo_rate_{rng}_hz"] = pts

    # ---- LFO shapes (VCA tremolo normalized cycle)
    shapes = {}
    for shp in ("pulse", "tri", "rand", "sin", "noise", "saw"):
        tid = f"lut_lfo_shape_{shp}"
        if tid not in takes:
            continue
        a, sr = audio(tid)
        on, off = ev_ts(tid)
        e = rms_env(a, sr, 0.01)
        m = (np.arange(len(e)) > (on + 0.5) * sr) & (np.arange(len(e)) < off * sr)
        ts, es = np.arange(len(e))[m] / sr, e[m]
        if len(es) < 64:
            continue
        mod = modulation_rate(ts, es, 0.05, 30.0)
        hz = mod["hz"] or mod["hz_fft"]
        cyc = int(round(sr / hz)) if hz and hz > 0.05 else len(es) // 2
        cyc = max(16, min(cyc, len(es) // 2))
        ncyc = max(1, len(es) // cyc)
        ov = np.mean([es[i * cyc:(i + 1) * cyc] for i in range(ncyc)], axis=0)
        lo, hi = float(ov.min()), float(ov.max())
        norm = (ov - lo) / max(hi - lo, 1e-12)
        shapes[shp] = {"hz": round(hz, 3) if hz else None, "depth_db": round(to_db(hi / max(lo, 1e-9)), 2),
                       "cycle_normalized": interp_curve(np.arange(len(norm)) / len(norm), norm, 64)}
    if shapes:
        luts["lfo_shapes"] = shapes

    # ---- LFO amount per destination
    # freq: modulation depth in cents (pitch_track FFT)
    pts = []
    for u16, tid in by_prefix("lut_lfo_amt_freq_"):
        a_, sr = audio(tid)
        on, off = ev_ts(tid)
        seg = a_[int((on + 0.15) * sr): int((off - 0.05) * sr)]
        f0, _ = spec_peak(seg, sr, 150.0, 400.0, pad=4) or NOTE_C3_HZ
        tt, fs = pitch_track(seg, sr, f0 * 0.08, f0 * 12.0, n=2048, hop=240)
        if len(fs) < 8:
            continue
        c = CENTS * np.log2(fs / f0)
        pts.append({"u16": u16, "u": round(u16 / 65535.0, 5),
                    "depth_cents": round(float(np.percentile(c, 95) - np.percentile(c, 5)) / 2.0, 2),
                    "hz": round(modulation_rate(tt, c, 0.2, 20.0)["hz_fft"] or 0, 3)})
    if pts:
        luts["lfo_amount_freq_cents"] = pts
    # filter: modulation of fc estimate
    pts = []
    for u16, tid in by_prefix("lut_lfo_amt_filter_"):
        a, sr = audio(tid)
        on, off = ev_ts(tid)
        tt, y = brightness_track(a, sr)
        m = (tt > on + 0.2) & (tt < off) & (y > 5.0)
        if m.sum() < 8:
            continue
        ts, ys = tt[m], np.log2(y[m])
        pts.append({"u16": u16, "u": round(u16 / 65535.0, 5),
                    "fc_p95_hz": round(float(2.0 ** np.percentile(ys, 95)), 1),
                    "fc_p05_hz": round(float(2.0 ** np.percentile(ys, 5)), 1),
                    "depth_oct": round(float(np.percentile(ys, 95) - np.percentile(ys, 5)) / 2.0, 3),
                    "hz": round(modulation_rate(ts, ys, 0.2, 20.0)["hz"] or 0, 3)})
    if pts:
        luts["lfo_amount_filter_oct"] = pts
    # pw: duty modulation (integer-number-of-periods window avoids estimator bias).
    pts = []
    for u16, tid in by_prefix("lut_lfo_amt_pw_"):
        a, sr = audio(tid)
        on, off = ev_ts(tid)
        seg = a[int((on + 0.3) * sr): int((off - 0.2) * sr)]
        f0, _ = spec_peak(seg, sr, 200.0, 320.0)
        w = int(round(8.0 * sr / max(f0, 1.0)))
        hop = max(1, int(0.01 * sr))
        duties = []
        for i in range(0, len(seg) - w, hop):
            s = seg[i:i + w]
            duties.append(float(np.mean((s - s.mean()) > 0)))
        duties = np.array(duties)
        pts.append({"u16": u16, "u": round(u16 / 65535.0, 5),
                    "duty_ptp": round(float(duties.max() - duties.min()), 4),
                    "duty_mean": round(float(duties.mean()), 4)})
    if pts:
        luts["lfo_amount_pw_duty"] = pts

    # ---- Mod Delay (CC33): retardo de la aparicion del vibrato (VIB LFO2)
    # Toma mod_delay_vib3_*: mw_target=LFO (0), MW=0, vib_amt=8 (vibrato directo), VIB Speed CC34=65535 (~33 Hz).
    # Con mw_target=LFO el vibrato no depende del mod wheel y el Mod Delay lo bloquea hasta el tiempo programado.
    for key, prefix in (("mod_delay_vib", "mod_delay_vib3_"), ("mod_delay_vib5", "mod_delay_vib5_")):
        pts = []
        for u16, tid in by_prefix(prefix):
            a_, sr = audio(tid)
            on, off = ev_ts(tid)
            tt, fi = inst_f0_track(a_, sr, 160.0, 400.0, on + 0.03, off - 0.02)
            if len(fi) < 64:
                continue
            c = CENTS * np.log2(np.clip(fi, 1.0, None) / NOTE_C3_HZ)
            w = int(0.06 * sr)  # +-60 ms -> ventana 120 ms (~4 ciclos a 33 Hz)
            step = max(1, int(0.01 * sr))
            dts, dep = [], []
            for i in range(w, len(c) - w, step):
                seg = c[i - w:i + w]
                dep.append(float((np.percentile(seg, 97) - np.percentile(seg, 3)) / 2.0))
                dts.append(float(tt[i] - on))
            if len(dep) < 20:
                continue
            dts_a, dep_a = np.array(dts), np.array(dep)
            # mediana movil (9 muestras = 90 ms) para eliminar picos del transitorio de ataque
            dep_a = np.array([float(np.median(dep_a[max(0, i - 4):i + 5])) for i in range(len(dep_a))])
            final = float(np.median(dep_a[-max(10, len(dep_a) // 5):]))
            if final < 20.0:
                continue

            def _cross(frac: float) -> float | None:
                thr = max(25.0, frac * final)
                ok = np.where((dep_a > thr) & (dts_a >= 0.06))[0]
                return round(max(0.0, float(dts_a[ok[0]])), 3) if len(ok) else None

            t10, t50, t90 = _cross(0.1), _cross(0.5), _cross(0.9)
            pts.append({"u16": u16, "u": round(u16 / 65535.0, 5), "vib_hz": round(laws.vib_hz(1.0), 2),
                        "final_depth_cents": round(final, 1),
                        "delay_10_s": t10, "t50_s": t50, "t90_s": t90,
                        "rise_10_90_s": round(t90 - t10, 3) if (t10 is not None and t90 is not None) else None})
        if pts:
            luts[key] = pts

    # ---- Mod Delay: controles negativos (misma ventana LFO) -> sin ramp
    # mod_delay_lfo1_fast  -> fixups2: LFO1->VCA con CC28=65535 14-bit (23.4 Hz); sin tremolo sensible
    # mod_delay_ramp_legacy -> campaña original: CC28=32768 en ccs 7-bit -> HW recibio 0 (0.145 Hz); t50 era artefacto
    for key, prefix in (("mod_delay_lfo1_fast", "lut_mod_delay_fast_"),
                        ("mod_delay_ramp_legacy", "lut_mod_delay_")):
        pts = []
        for u16, tid in by_prefix(prefix):
            if prefix == "lut_mod_delay_" and tid.startswith("lut_mod_delay_fast_"):
                continue
            a_, sr = audio(tid)
            on, off = ev_ts(tid)
            e = rms_env(a_, sr, 0.02)
            m = (np.arange(len(e)) > (on + 0.06) * sr) & (np.arange(len(e)) < (off - 0.08) * sr)
            ts, es = np.arange(len(e))[m] / sr, e[m]
            dec = 240
            ts, es = ts[::dec], es[::dec]
            if len(es) < 128:
                continue
            if key == "mod_delay_lfo1_fast":
                u_lfo = float((takes[tid].get("ccs_u16") or {}).get("28", 65535)) / 65535.0
                hz = laws.lfo_hz(u_lfo, True)
            else:
                hz = laws.lfo_hz(0.0, True)  # CC28=32768 en ccs 7-bit -> HW recibio 0; LFO range Fast (init)
            half = max(4, int(0.5 * (sr / dec) / hz))
            lvl0 = float(np.percentile(es, 90))
            depth = np.zeros(len(es))
            for i in range(len(es)):
                lo, hi = max(0, i - half), min(len(es), i + half)
                depth[i] = (float(es[lo:hi].max()) - float(es[lo:hi].min())) / max(lvl0, 1e-9)
            final = float(np.median(depth))
            maxd = float(depth.max())
            # solo hay ramp si la profundidad final supera claramente el rizado de medida (>=0.15)
            has_ramp = final >= 0.15
            i50 = int(np.where(depth > 0.5 * final)[0][0]) if (has_ramp and (depth > 0.5 * final).any()) else -1
            i90 = int(np.where(depth > 0.9 * final)[0][0]) if (has_ramp and (depth > 0.9 * final).any()) else -1
            pts.append({"u16": u16, "u": round(u16 / 65535.0, 5), "lfo_hz": round(hz, 3),
                        "ramp_50_s": round(max(0.0, float(ts[i50] - ts[0])), 3) if i50 >= 0 else None,
                        "ramp_90_s": round(max(0.0, float(ts[i90] - ts[0])), 3) if i90 >= 0 else None,
                        "final_depth": round(final, 4), "max_depth": round(maxd, 4)})
        if pts:
            luts[key] = pts

    # ---- Vibrato speed / amount (pitch_track FFT)
    pts = []
    for u16, tid in by_prefix("lut_vib_speed_"):
        a_, sr = audio(tid)
        on, off = ev_ts(tid)
        seg = a_[int((on + 0.12) * sr): int((off - 0.05) * sr)]
        f0, _ = spec_peak(seg, sr, 180.0, 380.0, pad=4) or NOTE_C3_HZ
        tt, fs = pitch_track(seg, sr, f0 * 0.70, f0 * 1.45, n=1024, hop=240)
        if len(fs) < 12:
            continue
        c = CENTS * np.log2(fs / f0)
        pts.append({"u16": u16, "u": round(u16 / 65535.0, 5),
                    "hz": round(modulation_rate(tt, c, 0.5, 60.0)["hz_fft"] or 0, 3),
                    "depth_cents": round(float(np.percentile(c, 95) - np.percentile(c, 5)) / 2.0, 2)})
    if pts:
        luts["vib_speed"] = pts
    pts = []
    for u16, tid in by_prefix("lut_vib_amt_"):
        a_, sr = audio(tid)
        on, off = ev_ts(tid)
        seg = a_[int((on + 0.12) * sr): int((off - 0.05) * sr)]
        f0, _ = spec_peak(seg, sr, 150.0, 420.0, pad=4) or NOTE_C3_HZ
        tt, fs = pitch_track(seg, sr, 15.0, 9000.0, n=2048, hop=240)
        if len(fs) < 12:
            continue
        c = CENTS * np.log2(fs / f0)
        pts.append({"u16": u16, "u": round(u16 / 65535.0, 5),
                    "depth_cents": round(float(np.percentile(c, 95) - np.percentile(c, 5)) / 2.0, 2)})
    if pts:
        luts["vib_amount"] = pts

    # ---- Poly-Mod
    pts = []
    for u16, tid in by_prefix("lut_pm_fenv_freqa_"):
        a_, sr = audio(tid)
        on, off = ev_ts(tid)
        seg = a_[int((on - 0.01) * sr): int((on + 0.8) * sr)]
        fnom, _ = spec_peak(a_[int((on + 0.5) * sr): int((on + 0.9) * sr)], sr, 120.0, 500.0, pad=4) or NOTE_C3_HZ
        tt, fs = pitch_track(seg, sr, fnom * 0.45, fnom * 2.2)
        if len(fs) < 8:
            continue
        c = CENTS * np.log2(fs / fnom)
        ref = float(np.median(c[-max(4, len(c) // 4):]))
        cr = c - ref
        idx = int(np.argmax(np.abs(cr)))
        pts.append({"u16": u16, "u": round(u16 / 65535.0, 5), "max_cents": round(float(abs(cr[idx])), 1),
                    "signed_peak_cents": round(float(cr[idx]), 1)})
    if pts:
        luts["pm_fenv_freqa_cents"] = pts
    for name, prefix in (("pm_fenv_vcf_fc", "lut_pm_fenv_vcf_"), ("pm_oscb_vcf_fc", "lut_pm_oscb_vcf_")):
        pts = []
        for u16, tid in by_prefix(prefix):
            a_, sr = audio(tid)
            on, off = ev_ts(tid)
            tt, y = brightness_track(a_, sr)
            m = (tt > on - 0.02) & (tt < off) & (y > 5.0)
            if m.sum() < 6:
                continue
            ts, ys = tt[m], y[m]
            pts.append({"u16": u16, "u": round(u16 / 65535.0, 5), "fc_peak_hz": round(float(ys.max()), 1),
                        "fc_median_hz": round(float(np.median(ys)), 1),
                        "excursion_oct": round(math.log2(max(float(ys.max()), 10.0) / max(float(np.median(ys)), 10.0)), 3)})
        if pts:
            luts[name] = pts
    pts = []
    for u16, tid in by_prefix("lut_pm_oscb_freqa_"):
        a_, sr = audio(tid)
        on, off = ev_ts(tid)
        seg = a_[int((on + 0.1) * sr): int((off - 0.05) * sr)]
        f0, _ = spec_peak(seg, sr, 150.0, 400.0, pad=4) or NOTE_C3_HZ
        tt, fs = pitch_track(seg, sr, f0 * 0.4, f0 * 2.5)
        if len(fs) < 8:
            continue
        c = CENTS * np.log2(fs / f0)
        c = c - np.median(c)
        pts.append({"u16": u16, "u": round(u16 / 65535.0, 5), "rms_cents": round(float(np.std(c)), 1),
                    "peak_cents": round(float(np.max(np.abs(c))), 1)})
    if pts:
        luts["pm_oscb_freqa_cents"] = pts

    # ---- Glide: poly (sin efecto medido) + unison legato (fixups)
    glide_poly = []
    for u16, tid in by_prefix("lut_glide_time_"):
        a_, sr = audio(tid)
        ev = takes[tid]["events"]
        t2 = [e["t"] for e in ev if e["type"] == "note_on"][1]
        tt, fs = pitch_track(a_[int((t2 - 0.15) * sr): int((t2 + 1.0) * sr)], sr, 80.0, 700.0, n=2048, hop=240)
        if len(fs) >= 8:
            st = CENTS / 100.0 * np.log2(fs / max(float(np.median(fs[-8:])), 1.0))
            glide_poly.append({"u16": u16, "semitones_first_frame": round(float(st[:3].mean()), 2)})
    if glide_poly:
        luts["glide_poly_no_effect_check"] = glide_poly
    for mode_lbl in ("time", "rate"):
        pts = []
        cand = [t for t in takes if re.search(rf"glide_(?:uni_{mode_lbl}|time_long)_(\d{{5}})", t)
                or (mode_lbl == "time" and re.search(r"glide_uni_(\d{5})_vlong", t))]
        best: dict[int, str] = {}
        for tid in sorted(cand):
            m_u = re.search(rf"glide_(?:uni_{mode_lbl}|time_long)_(\d{{5}})", tid)
            if m_u is None:
                m_u = re.search(r"glide_uni_(\d{5})_vlong", tid)
            if m_u is None:
                continue
            u16 = int(m_u.group(1))
            if mode_lbl != "time" and not tid.startswith(f"glide_uni_{mode_lbl}_"):
                continue
            rank = 3 if "vlong" in tid else (2 if tid.startswith("glide_time_long_") else 1)
            if u16 not in best or rank > (3 if "vlong" in best[u16] else (2 if best[u16].startswith("glide_time_long_") else 1)):
                best[u16] = tid
        for u16, tid in sorted(best.items()):
            a_, sr = audio(tid)
            ev = takes[tid]["events"]
            t1 = [e["t"] for e in ev if e["type"] == "note_on"][0]
            t2 = [e["t"] for e in ev if e["type"] == "note_on"][1]
            t_end = [e["t"] for e in ev if e["type"] == "note_off"][-1]
            off0 = t1 + 0.1
            if mode_lbl == "time":
                win_g = 0.020 if u16 <= 16384 else 0.060
                hop_g = 0.005 if u16 <= 16384 else 0.020
                tt, fs = acf_f0_track(a_[int(off0 * sr): int((t_end - 0.05) * sr)], sr, 90.0, 700.0, win_s=win_g, hop_s=hop_g)
            else:
                tt, fs = pitch_track(a_[int(off0 * sr): int((t_end - 0.05) * sr)], sr, 100.0, 620.0, n=2048, hop=240)
            if len(fs) < 12:
                continue
            tt = tt + off0
            st = CENTS / 100.0 * np.log2(fs / 130.8128)
            if mode_lbl == "time":
                # mediana movil (5 muestras) + rechazo de saltos de octava > 3 st
                half_m = 3 if u16 <= 16384 else 2
                med = np.array([float(np.median(st[max(0, i - half_m):i + half_m + 1])) for i in range(len(st))])
                st = np.where(np.abs(st - med) > 3.0, med, st)
            after = st[tt > t_end - 0.8]
            if not len(after):
                continue
            target = float(np.median(after))
            # tiempo que tarda la 1a nota en asentarse a +-0.5 st de C3 (0 st)
            m1 = (tt >= t1) & (tt < t2)
            t_settle = None
            if m1.any():
                st1, tt1 = st[m1], tt[m1]
                ok = np.where(np.abs(st1) < 0.5)[0]
                if len(ok):
                    t_settle = float(tt1[ok[0]] - t1)
            # arranque de la 2a nota (pitch justo antes de t2)
            pre2 = st[(tt > t2 - 0.08) & (tt < t2)]
            start = float(np.median(pre2)) if len(pre2) else 0.0
            span = target - start
            if abs(span) < 0.05:
                continue
            m = (tt >= t2 - 0.02)
            ts2, st2 = tt[m], st[m]
            i10 = int(np.where(st2 > start + 0.1 * span)[0][0]) if (st2 > start + 0.1 * span).any() else 0
            i90 = int(np.where(st2 > start + 0.9 * span)[0][0]) if (st2 > start + 0.9 * span).any() else len(st2) - 1
            pts.append({"u16": u16, "u": round(u16 / 65535.0, 5), "take": tid,
                        "glide_10_90_s": round(float(ts2[i90] - ts2[i10]), 3),
                        "glide_total_s": round(float(ts2[i90] - t2), 3),
                        "glide_rate_st_s": round(float(span / max(ts2[i90] - ts2[i10], 1e-6) * 0.8), 2),
                        "note1_settle_s": round(t_settle, 3) if t_settle is not None else None,
                        "note1_hold_s": round(t2 - t1, 2),
                        "semitones_start": round(start, 2), "semitones_end": round(target, 2)})
        if pts:
            luts[f"glide_{mode_lbl}"] = pts

    # ---- Unison detune: estructura espectral (picos y dispersion ponderada)
    pts = []
    for u16, tid in by_prefix("lut_unison_detune_"):
        a_, sr = audio(tid)
        on, off = ev_ts(tid)
        seg = a_[int((on + 0.4) * sr): int((on + 2.0) * sr)]
        nfft = 1 << 20
        X = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), nfft)) ** 2
        f = np.fft.rfftfreq(nfft, 1.0 / sr)
        m = (f > NOTE_C3_HZ * 0.94) & (f < NOTE_C3_HZ * 1.07)
        fm, pm = f[m], X[m]
        c_all = CENTS * np.log2(fm / NOTE_C3_HZ)
        w = pm / max(pm.sum(), 1e-30)
        cen = float((w * c_all).sum())
        spread = float(math.sqrt(max(0.0, ((w * (c_all - cen) ** 2).sum()))))
        peaks = []
        thr = pm.max() * 10 ** (-24.0 / 20.0)
        for j in range(2, len(pm) - 2):
            if pm[j] > thr and pm[j] >= pm[j - 1] and pm[j] >= pm[j + 1] and pm[j] > pm[j - 2] and pm[j] > pm[j + 2]:
                peaks.append(round(float(CENTS * math.log2(fm[j] / NOTE_C3_HZ)), 1))
        pts.append({"u16": u16, "u": round(u16 / 65535.0, 5), "peaks_cents": peaks,
                    "peaks_span_cents": round((max(peaks) - min(peaks)) if len(peaks) > 1 else 0.0, 1),
                    "weighted_spread_cents": round(spread, 1),
                    "rms_dbfs": round(to_db(float(np.sqrt(np.mean(seg ** 2)))), 2)})
    if pts:
        luts["unison_detune"] = pts

    # ---- Velocity
    pts_vca, pts_vcf = [], []
    ref_vca = None
    for vel in (16, 32, 50, 70, 90, 110, 127):
        tid = f"lut_vel_vca_{vel:03d}"
        if tid in takes:
            a, sr = audio(tid)
            on, off = ev_ts(tid)
            r = float(np.sqrt(np.mean(a[int((on + 0.2) * sr): int((on + 0.8) * sr)] ** 2)))
            if vel == 127:
                ref_vca = r
            pts_vca.append({"vel": vel, "rms_dbfs": round(to_db(r), 2), "rms": r})
        tid = f"lut_vel_vcf_{vel:03d}"
        if tid in takes:
            a, sr = audio(tid)
            on, off = ev_ts(tid)
            seg = a[int((on + 0.2) * sr): int((on + 0.8) * sr)]
            pts_vcf.append({"vel": vel, "centroid_hz": round(centroid_hz(seg, sr), 1),
                            "hf_ratio": round(hf_energy_ratio(seg, sr, 1000.0, 15000.0), 4)})
    if pts_vca and ref_vca:
        for p in pts_vca:
            p["gain_db_rel_vel127"] = round(to_db(p.pop("rms") / ref_vca), 2)
        luts["velocity_vca"] = pts_vca
    if pts_vcf:
        luts["velocity_vcf"] = pts_vcf

    # ---- Baseline reference
    if "base_init_saw_c3" in takes:
        a, sr = audio("base_init_saw_c3")
        on, off = ev_ts("base_init_saw_c3")
        seg = a[int((on + 0.2) * sr): int((on + 1.8) * sr)]
        f, _ = spec_peak(seg, sr, 150.0, 400.0, pad=4)
        luts["baseline_init_saw_c3"] = {"f0_hz": round(f, 3), "cents_rel_c3": round(cents(f), 2),
                                        "rms_dbfs": round(to_db(float(np.sqrt(np.mean(seg ** 2)))), 2)}
    return luts


# ----------------------------------------------------------------------------- gap report
def _fit_stats(x: list[float], hw: list[float], law: list[float]) -> dict:
    hw_a, law_a = np.array(hw, dtype=float), np.array(law, dtype=float)
    ok = np.isfinite(hw_a) & np.isfinite(law_a)
    if ok.sum() < 3:
        return {"n": int(ok.sum())}
    err = hw_a[ok] - law_a[ok]
    ss_res = float((err ** 2).sum())
    ss_tot = float(((hw_a[ok] - hw_a[ok].mean()) ** 2).sum())
    rel = np.abs(err) / np.maximum(np.abs(hw_a[ok]), 1e-9)
    lw = law_a[ok]
    ratio = hw_a[ok] / np.where(np.abs(lw) > 1e-12, lw, 1e-12)
    med_ratio = float(np.median(ratio)) if np.isfinite(ratio).all() else None
    r2_scaled = None
    if med_ratio and med_ratio > 0:
        err_s = hw_a[ok] - lw * med_ratio
        r2_scaled = round(1.0 - float((err_s ** 2).sum()) / max(ss_tot, 1e-30), 4)
    return {"n": int(ok.sum()), "r2": round(1.0 - ss_res / max(ss_tot, 1e-30), 4),
            "max_abs_err": round(float(np.abs(err).max()), 4),
            "max_rel_err_pct": round(float(rel.max() * 100.0), 2),
            "mean_abs_err": round(float(np.abs(err).mean()), 4),
            "median_hw_over_law": round(med_ratio, 4) if med_ratio else None,
            "r2_scaled": r2_scaled}


KEY_FINDINGS = """## Hallazgos clave de la campaña (resumen)

1. **Cuantización de CC en el hardware (fw 1.4.6):** CC8 (Free) y CC15 (cutoff) no usan los 14 bits lineales. El valor efectivo depende de `msb >> 3` (16 zonas gruesas) + `lsb/128` (fracción fina); con envío solo de 7 bits se obtienen 16–17 zonas. Ver `probe_cc_resolution.py` y la tabla self-osc (33 puntos = 17 zonas con 2 tomas por zona).
2. **VCF Cutoff:** la LUT de 17 knots de auto-oscilación (34.4 → 19608.5 Hz) se probó y se DESCARTÓ como `cutoffHz`: la auto-oscilación con Res=127 queda ~0.7–0.9 oct por debajo del corte de pequeña señal, y usarla hacía el filtrado normal demasiado oscuro/bajo (paridad VST SysEx −10 pts; saw+res −15 dB). `cutoffHz` conserva el polinomio de respuesta de paso calibrado por paridad (R²≈0.86 frente a la frecuencia de auto-oscilación; el residuo es la diferencia física self-osc vs corte, no un error de filtrado).
3. **Osc A Free:** 17 knots medidos ≈ `freeCents(k/16)` (±18 cents) salvo k=0..2 (−74..−151 c). Semi: detents i/24 con redondeo ±1.
4. **Polaridad de env speed en HW:** CC72/CC62 = 0 → rápido, 127 → lento (el INIT debe usar 127=slow). Las recetas y el análisis ya asumen esta polaridad.
5. **LFO Rate** (slow y fast): R² 0.999 con la ley `lfoHz` (error máx 0.06 Hz slow / 0.40 Hz fast).
6. **VCF Env CV vs VCA (auto-oscilación, fixups3):** midiendo el pitch de la auto-oscilación (OscA/B/Noise=0, Res=127, Cutoff=16384 → 171 Hz, FEnvAmt=65535 → 5.15 oct) el VCF Env NO es más rápido: sigue la misma escala temporal que la ley del VCA. 10-90 % (u=0.5 / 0.75 / 1.0): Attack exp_fast 0.092 / 0.497 / 1.252 s, exp_slow 0.656 / 3.476 / 8.759 s; lin_fast 0.087 / 0.505 / 1.271 s, lin_slow 0.663 / 3.477 / 8.537 s; Decay exp_fast 0.094 / 0.493 / 1.253 s, exp_slow 0.653 / 3.490 / 8.618 s; lin_fast 0.119 / 0.631 / 1.569 s, lin_slow 0.822 / 4.438 / 10.906 s; Release exp_fast 0.095 / 0.499 / 1.235 s, exp_slow 0.650 / 3.477 / 8.702 s; lin_fast 0.117 / 0.636 / 1.559 s, lin_slow 0.829 / 4.364 / 10.129 s. Frente a `envAttackSec/envDecaySec/envReleaseSec`: hw/ley ≈ 0.77–0.79 (exp) y 0.97–1.00 (lin) en las 12 curvas. La estimación anterior (~1 s) por brillo HF era incorrecta.
7. **Filter Env Amount bipolar (auto-oscilación, fixups3):** sí actúa en todo el recorrido. Con Cutoff=49151 (base ~4.28 kHz), Decay=32768 y Sustain=0, excursión firmada en octavas: u=0 → −4.83 oct (fc_env_peak 150 Hz), u=0.125 → −3.53, u=0.25 → −2.39, u=0.375 → −1.18, u=0.5 → 0.00, u=0.625 → +1.13, u=0.75 → +1.99, u=0.875 → +1.99, u=1.0 → +2.00. La zona positiva satura en ~17.0 kHz (techo de auto-oscilación del VCF); con Cutoff=16384 la excursión positiva llega a 5.15 oct (171 Hz → ~6.0–6.3 kHz). Amplitud real máxima ≈ ±5 oct (la medición por brillo HF que decía "no mueve hasta u≥0.58" era artefacto).
8. **PW duty:** lineal 0.907→0.089; ley actual `pulseDuty`/`pwHighLaw` R²=0.9999, error máx 0.005 (ley anterior smoothstep R²=0.94, error máx 0.088).
9. **Unison Detune:** dispersión ponderada medida ~40–90 c; span de picos ~197–211 c en u=0.33–0.5 (no monótono a alto u por fusión de picos). Ley actual: 25.6 c por par con saturación u/0.35 → span plateau 204.8 c (antes hasta 822 c).
10. **Glide:** en modo poly no hay glide medible (11/11 tomas con salto instantáneo). Con Unison y legato sí actúa (C3→C5 = 23.95 st). Tomas nuevas con hold largo de la 1ª nota (4 s; 13 s para u=1.0) y tracker ACF (`acf_f0_track`): u=0.25 → 10-90 0.105 s (resolución ±0.02 s); u=0.5 (CC30=32768) → 0.600 s (ley `glideSec()` 0.382 s → 1.57×; 1ª nota asentada a 0.35 s); u=0.75 (CC30=49151) → 3.16 s (ley 2.033 s → 1.55×; 1ª nota asentada a 3.93 s, arranque de la 2ª en 0.23 st); u=1.0 (CC30=65535) → 8.02 s (ley 5.007 s → 1.60×; velocidad 2.39 st/s; 1ª nota asentada a 4.81 s). Ley actual `glideSec` reescalada ×1.575: R²=0.9995, error máx 0.13 s (antes R²=0.74, error máx 3.01 s). Tomas rate (hold 0.7 s) siguen sin asentar la 1ª nota: no concluyentes.
11. **Vibrato (aislado, fixups3):** con MW=0 (CC1=0, CC70=LFO) y VIB Speed CC34=26214 (medido 2.27 Hz; ley `vibHz` 2.43 Hz), la profundidad medida por ciclo de la sierra (`vibfree2_*`, `vib_amount_isolated`) crece ≈6100·u cents: u=0.1 → ±682 c, 0.2 → ±1346, 0.3 → ±1643, 0.4 → ±2302, 0.5 → ±2889, 0.6 → ±3415, 0.7 → ±3923, 0.8 → ±4215, 0.9 → ±4584, 1.0 → ±5102 c (lado agudo 6089 c; f de 14 Hz a 8.8 kHz). El lado grave queda subestimado por promediar periodos largos; el lado agudo es preciso. La saturación ~±600–640 c de la campaña anterior era artefacto del tracker (rango ±750 c) y no de la ruta Mod Wheel→Vibrato: fixups5 (MW=127, target=Vibrato, `lut_vib_amt_*`, 14-bit) confirma ~6025·u c (u=1 → 5977 c). Ley actual `vibratoDepthCents`=6025·u. Velocidad en extremos: u=1 → 33.3 Hz vs ley 33.26.
12. **Mod Delay (CC33):** actúa sobre la aparición del vibrato VIB LFO2 cuando `mw_target = LFO` (CC70=0, MW=0): con VIB Speed fijo rápido (CC34=65535 14-bit, 33.26 Hz) el vibrato falta hasta el tiempo programado y luego sube (fade). Medido (11 puntos, CC33 14-bit: CC33 MSB + CC109 LSB, `mod_delay_vib3_*`): t50 0.09 s (u=0) → 0.21 s (u=0.2) → 1.09 s (u=0.5) → 2.01 s (u=0.6) → 4.98 s (u=0.8) → 9.25 s (u=0.9) → 16.22 s (u=1.0); en u=1.0 la profundidad pasa de 10% a 90% entre 13.16 y 20.75 s (fade 7.59 s). Ley actual `modDelaySec` (LUT log-lineal de 11 knots medidos): R²=1.0, error máx 0.09 s en fixups2; confirma fixups5 14-bit (`lut_mod_delay_*`: t50 16.01 s en u=1.0) con R²=0.9998, error máx 0.21 s. El Mod Delay actúa sobre el vibrato VIB LFO2, no sobre LFO1 (controles negativos LFO1→VCA/Freq sin ramp). Controles negativos sin ramp: LFO1→VCA con CC28=65535 14-bit (23.39 Hz, `lut_mod_delay_fast_*`) profundidad plana 0.044–0.048; LFO1→Freq (lfo_amt=8) ±91 c constante; con `mw_target = Vibrato` y MW arriba ±94 c constante; mod wheel→LFO ±94 c constante. Los t50 antiguos (4.7/9.1 s) eran artefacto del estimador (incluía el borde de note-off; el LFO real era 0.145 Hz por la máscara 7-bit).
13. **Poly-Mod FEnv→FreqA:** bipolar simétrico **±2880 cents** (span 5760 c, lineal, **720 c por paso de 1/8**), verificado en HW estático con Filter Env sostenido al máximo (fixups7, `pm7_fenv_*`: CC26 u16 0/16384/49151/65535 → 49.34/113.33/605.59/1373.79 Hz, base geométrica ~260.3 Hz; correlación lineal perfecta). Valores 2348/2350 c descartados. La tabla anterior de **~587 c/paso** (techo ±1336–1355 c) usaba una envolvente no sostenida (caída de la envolvente durante la captura) y queda solo como referencia histórica. Ley C++: `pmEnvAmt * 2880.0f * fe * fVelMod`. **Poly-Mod OscB→FreqA (fixups3, OscB Saw Free Freq=16384, f_B=92.5 Hz, level=32768):** centroide 454 Hz (u=0) → 483 (0.25) → 523 (0.5) → 575 (0.75) → 627 Hz (u=1), ancho RMS 547 → 567 → 583 → 615 → 639 Hz; cos vs u=0 cae a 0.23–0.27 desde u=0.25. **Poly-Mod OscB con OscB en baja frecuencia (fixups4, Free u=0 → f_B=32.75 Hz, OscB saw level=16384, OscA saw lvl=100):** FreqA: el pico dominante de Osc A sube 261.0 Hz (u=0) → 284.1 (0.25) → 327.7 (0.5) → 375.9 (0.75) → 430.7 Hz (u=1; 1.65×, +8.7 st), excursión del pico 0.006 → 0.110 oct a 32.7 Hz (=f_B), centroide 571 → 839 Hz, ancho RMS 716 → 860 Hz. Controles con CC27=65535: `osc_b_level=0` → 433.9 Hz (0.109 oct) y `level=32768` → 433.5 Hz (0.123 oct), igual que level=16384 → el Poly-Mod toma Osc B **pre-mezclador** (el nivel de mezcla no cambia la modulación; el ~0 c anterior era fallo del tracker de pitch con FM profunda, no falta de fuente). **OscB→VCF (fixups4, filtro estático cutoff=24576, res=32):** centroide 273.5 Hz (u=0) → 277.3 (0.125) → 293.3 (0.25) → 347.9 (0.5) → 390.0 (0.75) → 457.7 Hz (u=1; +0.74 oct), banda >500 Hz 5.1% → 33.0%, con fluctuación a 32.7 Hz (1.3–2.1 dB); control `osc_b_level=0` CC27=65535 → 452.2 Hz y 32.6% (igual que u=1) → confirma fuente pre-mezclador y descarta el 'no concluyente' previo (el estimador de fc por brillo HF fallaba con f_B baja).
14. **Velocity→VCF:** sin efecto observable (centroide constante 261 Hz con filter_vel=127). **Velocity→VCA:** sí escala el nivel (ver tabla).
15. **Keytrack:** half 5.97 st/oct, full 11.77 st/oct (≈6 y 12). **Keytrack Ref (CC78):** sin efecto medible en pitch (253–255 Hz en C1..C4).
16. **Limitaciones de captura y notas históricas:** `Sync I`/presets SysEx dependen de firmware. Nota histórica de la campaña ya capturada (`pro800_lut_campaign_20261223`): algunas recetas LFO enviaron valores >127 en CC de 7 bits y el HW los enmascaró (&0x7F), por lo que `lfo_amt_*` usó LFO ~0.49 Hz real en vez de ~0.9, `mod_delay_*` 0.16 Hz y `vib_amt_*` speed=0; las recetas de `pro800_hw_recipes.py` ya están corregidas (`lfo_freq` y `vib_speed` van por `ccs_u16`, igual que `lut_lfo_rate`). `INIT_PATCH_CCS` ahora resetea también CC74/75/76 (LFO Dest Freq/Filter/PW): las tomas de fixups2 (`probe_fixups2.py`, `_probe_md.py` → grupo `mod_delay_vib3_*`) los resetean; las de la campaña original no. El AM de `lfo_rate_*`/`lfo_shape_*` de la campaña (637–672) no es tremolo VCA: la profundidad crece con el armónico (h1 9 %→h8 79 % p-p, pitch fijo ±7 c), es **LFO→Filter** por el switch físico CC75 ON en esa sesión (el INIT de campaña no enviaba 74/75/76 y el estado persiste entre tomas; 673–699 activan 74 y 691–699 el 76, así que 700–710 tienen los tres). Fixups8 (`probe_fixups8.py`, 15 tomas, 96 kHz mono) verifica en HW real: CC59 (AB/A/B/VCA) no enruta nada audible (CC59=99 con switches OFF = 0 modulación; 0/33/66/99 con CC74=64 modulan igual ambos osciladores); solo los switches CC74/75/76 (bits 1/2/4) enrutan LFO→Freq/Filter/PW y el pitch va a ambos osciladores con target AB. `Pro008MidiMap.h` ya no escribe `lfoDest` desde CC59; `Pro008Voice.cpp` aplica LFO→Freq a A+B cuando no hay bits 8/16. `vst_parity.py` reconstruye el estado persistente de los switches por sesión (inicial Filter ON) al comparar tomas de campaña. Sondas fixups3 (`probe_fixups3.py`, 61 tomas): la auto-oscilación sustituye la estimación por brillo HF del VCF env (que daba tiempos falsamente cortos); su techo ~17 kHz limita la excursión positiva con Cutoff alto, y la medición de vibrato por ciclo sesga el lado grave. `vst_parity.py` propaga la velocity real de cada receta con `--velocity` (el CLI de compare lo acepta aunque `--help compare` no lo liste). Fixups5 (`probe_fixups5.py`, 47 tomas) recaptura los 3 barridos LFO corregidos a 14-bit reales (`lut_lfo_amt_*`, `lut_mod_delay_*` sobre vibrato, `lut_vib_amt_*` con MW=127): LFO→Freq `lfoFreqCents`=3049.2·u^1.1225, LFO→VCF `lfoFilterOct`=LUT monótona PCHIP de 9 knots (ver hallazgo 18), LFO→PW duty ptp=0.79·u.

17. **Pie del VCF (corte real en u=0, sonda fixups9):** sonda controlada de sierra grave C1 (32.59 Hz) y C2 (65.4 Hz) con Res=0, Osc A saw, envolventes de amp/filtro con sustain al maximo; se mide la caida en dB de H1..H8 respecto a Cutoff=127 (CC15/CC87=65535) y se ajusta el modelo ladder `-40*log10(1+(k*f0/fc)^2)` (`probe_fixups9.py`, 49 tomas, 96 kHz mono, `hw_captures/pro800_fixups9_20261224`: grupos `vcfped_*` C2/id, `vcfped1_*` C1/id, repeticiones `vcfrep_*`, barridos `vcfmsb_*`/`vcflsb_*`). El HW no da ~230 Hz en u=0: el polo real medido es **~53 Hz en u=0** (C1 53.3/54.8/54.9 Hz en 3 repeticiones; C2 ~55 Hz), **75 Hz en u=0.03**, **72 Hz en u=0.06**, **114 Hz en u=0.10**, **133 Hz en u=0.15** (C2: 77/74/116/135 Hz). La ley C++ `cutoffHz` da 80.7/92.5/107.1/131.9/174.1 Hz y el VST efectivo ~1.033x ley (83 Hz en u=0). El HW cuantiza CC15: usa solo `CC15>>3` como nivel grueso (16 niveles; los 3 bits bajos de CC15 no cambian el polo: msb 0/1/2/4 -> 53-55 Hz, msb 8/12 -> 82 Hz, 16 -> 121, 24 -> 182, 32 -> 268, 48 -> 563, 64 -> 941 Hz) y CC87 interpola finamente entre niveles (msb=16: lsb 0/16/32/64/96/127 -> 122/130/136/148/165/178 Hz). Por eso los u16 con lsb intermedio dan polos no monotonos (u=0.03 -> 75 Hz, u=0.06 -> 72 Hz); con fine=0 el polo sigue los niveles 53.2/82/121/182... El pie real es mas oscuro que la ley en todo u<0.15 (ratio HW/ley 0.64-0.85). **Correccion probada y descartada:** se sustituyo `u<0.15` por una curva que une (0 -> 51.5 Hz, 0.0625 -> 79.4, 0.125 -> 117.1) y empalma suave con la ley en u=0.15 (el VST pasa a 52.7/81.3/120.8 Hz en msb 0/8/16 y las tomas de sonda C1 suben comp 64.9->98.8, 84.0->100.6, 91.1->100.8); paridad completa (62 tomas): aisladas 64.03->64.18 (+0.15), SysEx 66.34->65.98 (-0.36), total 64.70->64.70 (0.00): `sysex_preset_053` PWM I 72.2->68.8 (spec 85.5->75.9, level 92.5->61.6), `sysex_preset_004` Metallic I 93.0->90.0, `lut_flt_att_lin_fast_32768` 40.1->46.5, `lut_flt_dec_exp_fast_32768` 84.1->84.2. Sin mejora global -> no se aplica; `cutoffHz` conserva la ley calibrada y `VST_PARITY_REPORT_before_vcffoot_20261224.csv/.md` guarda la paridad base.
18. **LFO Shape Sin (calibración 2026-12-25):** la forma real del seno HW medida por pitch modulation (`lut_lfo_amt_freq_*`, fixups5) es seno puro (h2/h1≈0.002–0.005, h3/h1≈0.001–0.005) con amplitud concordante con `lfoFreqCents` (VST 643/1400/2207/3046 c vs HW 675/1447/2221/2981 c en u=0.25/0.5/0.75/1); `sin(2πp)` en `Pro008Engine.cpp` ya es correcto. El exceso de brillo del VST en `lfo_shape_sin`/`lfo_rate_fast` era profundidad LFO→VCF insuficiente: `lfoFilterOct` es una LUT monótona PCHIP de 9 knots (fixups5 filter + campaña `lfo_shape_sin`/`lfo_rate_fast`): se descartó el punto `(0.875, 4.25)` por ruido de medida (el audio bruto en `.875` tiene pico de corte p99 13.9 kHz/máx 21.7 kHz frente a 10.3/12.8 kHz en `.75`, sobre 687 Hz base), y la PCHIP conserva `u=0.0/0.125/0.25/0.375/0.5/0.625/0.75/0.756/1.0` → `0.0/0.49/1.10/1.77/2.48/3.70/4.33/4.40/4.96` oct (4.33/4.40 en 0.75/0.756; 4.82 en 0.875), monótona; implementada en `pro800_laws.py` y `Source/Dsp/Pro008Curves.h`. Validación dirigida fixups5 filter (render alineado a note-off): comp 59.7/57.3/64.1/57.9/49.7/55.8 en u=0.375/0.5/0.625/0.75/0.875/1.0; en u=0.875 sube 42.6→49.7 frente al LUT lineal previo (0.75/1.0 sin cambio: 57.9/55.8). Paridad completa (99 filas, 45 aisladas + 54 SysEx por fases, 0 errores): la campaña original no cubría LFO→VCF en u>(0.756,1.0], así que se incorporó a las tomas aisladas `lut_lfo_amt_filter_57343` de fixups5 (LFO Amount 14-bit real u=0.875, filtro y resonancia fijos): comp 49.9, ESR 2.04 dB; medias: aisladas 64.14 (45 tomas), SysEx attack 72.58/sustain 69.01/tail 51.16, total 64.20; shape_sin/rate_fast quedan en u=0.756 exacto (58.4/55.1) y los SysEx con switch Filter en u=0.031/0.066. Compuerta de la banda `sub`: si el sub del HW está a ≤10 dB del piso de silencio medido (`base_silence_floor`, `bands5Db.sub` 20–120 Hz replicado en Python con STFT Hann 4096/hop 2048 y perfil del piso precalculado una vez con `floor_sub_profile`), su diferencia cuenta como 0 en `bands_mean_abs_db`/`spec_score` (media de 5 bandas) y el sub queda como diagnóstico (`sub_hw_above_floor_db`, `sub_delta_db`, `sub_gated`); en la paridad 2026-12-26 (VST actual, `POS_TO_VST` identidad) 3/99 filas gated. Compuerta de cola casi silenciosa (`sysex_tail`): si HW y VST están ambos a ≤10 dB del RMS del piso de silencio medido (`base_silence_floor`), el composite de la cola se neutraliza a 100 y sus métricas quedan como diagnóstico (`tail_gated`, `tail_hw_above_floor_db`, `tail_vst_above_floor_db`, `composite_ungated`); 1/18 colas gated (`sysex_preset_013`: HW 0.03 dB, VST −31.54 dB sobre piso; comp 30.4→100.0). Medias actuales: aisladas 59.48 (45 tomas), SysEx attack 64.14/sustain 57.67/tail 59.26, total 59.96; `lut_lfo_amt_filter_57343` comp 53.0, ESR 2.67 dB; `esr_score` acotado a 0–100 (ESR negativo ya no infla el composite). `vst_parity.py` lee `defaultNormalizedValue` y usa orden identidad para los 83 parámetros del VST actual. En paridad, `lut_mod_delay_26214` usa la toma corregida de fixups5 (CC 14-bit reales, Mod Delay sobre vibrato VIB LFO2 a 33 Hz) en lugar de la toma de campaña (CC28=32768→0 por máscara 7-bit: LFO fast 0.145 Hz con los 3 switches ON; fase libre arbitraria al note-on; no es forma del seno). **Métrica de brillo en tomas con LFO→VCF:** validar con el centroide espectral por frames activos con igual peso por frame (magnitud, Hann 4096/hop 2048, misma ventana y rango): comparar p05/p50/p95 (o la distribución/trayectoria) entre HW y VST, junto con `bands5Db`/`spectralCorrelation`; `VST_PARITY_REPORT.md` incluye una sección con p05/p50/p95 para las tomas con LFO→VCF (destino LFO con bit Filter activo y LFO Amount > 0). El `spectralCentroidDeltaHz` del CLI no debe ser el criterio principal: usa un único centroide del espectro de magnitud promedio de todos los frames en Hz absolutos, queda dominado por los frames brillantes y sensible al nivel/alineación/cola, y apenas cambia con la profundidad LFO→VCF; en `lut_lfo_shape_sin` el valle por frames mejora 770→657 Hz frente a HW 662 Hz mientras el Δ del CLI empeora 198.5→202.2 Hz, y con la profundidad antigua simulada el Δ del CLI cambia solo +0.018 Hz (246.274→246.292 Hz); úsese solo como control global secundario. Paridad 2026-12-26 (compuerta de cola + orden VST actual): `vst_parity.py` lee `defaultNormalizedValue` y usa `POS_TO_VST` identidad para los 83 parámetros del VST actual; 1/18 colas gated (`sysex_preset_013`, HW 0.03 dB/VST −31.54 dB sobre piso, comp 30.4→100.0 neutralizado), `sub_gated` 3/99, medias aisladas 59.48 (45), SysEx attack 64.14/sustain 57.67/tail 59.26, total 59.96; `lut_lfo_amt_filter_57343` comp 53.0 (ESR 2.67 dB); `esr_score` acotado a 0–100 (ESR negativo ya no infla el composite)."""


PM_FENV_FREQA_VERIFIED_MD = [
    "- Sonda: CC26 (u16) con Filter Env sostenido al máximo (Sustain=127), Osc A saw C3; FFT 30 Hz–4 kHz (`hw_captures/pro800_fixups7_20261224`, grupo `pm7_fenv`).",
    "- Resultado: **±2880 cents** (span 5760 c), lineal; **720 c por paso de 1/8** (u=0.125). Valores 2348/2350 c descartados.",
    "- Ley C++: `pmEnvAmt * 2880.0f * fe * fVelMod` en `Source/Dsp/Pro008Voice.cpp`.",
    "",
    "| u16 | u | Hz | cents rel base |",
    "|---|---|---|---|",
    "| 0 | 0.0000 | 49.34 | -2880 |",
    "| 16384 | 0.2500 | 113.33 | -1440 |",
    "| 49151 | 0.7500 | 605.59 | +1440 |",
    "| 65535 | 1.0000 | 1373.79 | +2880 |",
    "",
    "Base geométrica ~260.3 Hz.",
]

PM_FENV_FREQA_HIST_NOTE = (
    "> La tabla siguiente viene de la campaña original con **envolvente no sostenida**: el pico medido "
    "(~587 c por paso de 1/8, techo ±1336–1355 c) subestima el recorrido real. No usar como ley; "
    "sustituida por la medición fixups7 (±2880 c)."
)


def build_gap_report(luts: dict, out_md: pathlib.Path) -> dict:
    rows = []
    gap_findings: list[str] = []

    def add(name, unit, hw, law, stats, verdict=None):
        rows.append((name, unit, stats, hw, law, verdict))

    # Osc A Free
    if "osc_a_free_cents" in luts:
        pts = luts["osc_a_free_cents"]
        hw = [p["cents_rel_c3"] for p in pts]
        law = [laws.free_cents(p["u"]) for p in pts]
        off = float(np.median(np.array(hw) - np.array(law)))
        st = _fit_stats([p["u"] for p in pts], hw, [l + off for l in law])
        add("Osc A Free (cents)", "cents", hw, law, st, f"offset sistemático HW-Ley = {off:+.1f} c (la ley ya incluye -14 c)")
    # Semi
    if "osc_a_semi_cents" in luts:
        pts = luts["osc_a_semi_cents"]
        hw = [p["cents_rel_c3"] for p in pts]
        law = [laws.osc_freq_cents(1, p["u"]) for p in pts]
        add("Osc A Semi (cents)", "cents", hw, law, _fit_stats([p["u"] for p in pts], hw, law))
    if "osc_a_oct_cents" in luts:
        pts = luts["osc_a_oct_cents"]
        hw = [p["cents_rel_c3"] for p in pts]
        law = [laws.osc_freq_cents(2, p["u"]) for p in pts]
        add("Osc A Oct (cents)", "cents", hw, law, _fit_stats([p["u"] for p in pts], hw, law))
    # Fine B
    if "osc_b_fine_cents" in luts:
        pts = luts["osc_b_fine_cents"]
        hw = [p["cents_rel_center"] for p in pts]
        law = [laws.fine_b_cents(p["u"]) for p in pts]
        add("Osc B Fine (cents)", "cents", hw, law, _fit_stats([p["u"] for p in pts], hw, law))
    # PW
    for name, osc_b, label in (("pw_a_duty", False, "A"), ("pw_b_duty", True, "B")):
        if name in luts:
            pts = luts[name]
            hw = [p["duty_high"] for p in pts]
            law_d = [laws.pulse_duty(p["u"], osc_b) for p in pts]
            law_h = [laws.pw_high_law(p["u"], osc_b) for p in pts]
            st1 = _fit_stats([p["u"] for p in pts], hw, law_d)
            st2 = _fit_stats([p["u"] for p in pts], hw, law_h)
            add(f"Pulse Width {label} duty vs pulseDuty()", "%", hw, law_d, st1)
            add(f"Pulse Width {label} duty vs pwHighLaw()", "%", hw, law_h, st2)
    # Mixer
    for name, prefix, lawfn, label in (("mixer_osc_a_gain_db", "lut_mix_a_", laws.mixer_gain, "mixerGain()"),
                                       ("mixer_osc_b_gain_db", "lut_mix_b_", laws.mixer_gain, "mixerGain()"),
                                       ("mixer_noise_gain_db", "lut_mix_noise_", laws.noise_gain, "noiseGain()")):
        if name in luts:
            pts = [p for p in luts[name]["points"] if p["u"] >= 0.11]
            hw_db = np.array([p["rms_dbfs"] for p in pts])
            ref_db = float(hw_db.max())
            hw_rel = hw_db - ref_db
            # law gain converted to dB relative to its own max
            lg = np.array([lawfn(p["u"]) for p in pts])
            lg_db = 20 * np.log10(np.maximum(lg, 1e-9))
            lg_db = lg_db - lg_db.max()
            st = _fit_stats([p["u"] for p in pts], list(hw_rel), list(lg_db))
            add(f"{name} vs {label}()", "dB", [round(float(v), 2) for v in hw_rel], [round(float(v), 2) for v in lg_db], st,
                f"primer u audible (>{12} dB sobre piso): {luts[name]['first_audible_u']}")
    # Cutoff self-osc
    if "vcf_cutoff_selfosc_hz" in luts:
        pts = [p for p in luts["vcf_cutoff_selfosc_hz"] if p["f0_hz"] > 20]
        hw = [p["f0_hz"] for p in pts]
        law = [laws.cutoff_hz(p["u"]) for p in pts]
        st = _fit_stats([p["u"] for p in pts], hw, law)
        # in log space
        ok = [(p, h) for p, h in zip(pts, hw) if h > 20]
        if ok:
            us = [p["u"] for p, _ in ok]
            hwl = [math.log2(h) for _, h in ok]
            lwl = [math.log2(max(laws.cutoff_hz(u), 1e-9)) for u in us]
            st_oct = _fit_stats(us, hwl, lwl)
            add("VCF Cutoff self-osc (Hz)", "Hz", hw, [round(x, 1) for x in law], st,
                f"en octavas: R2={st_oct.get('r2')}, error máx {st_oct.get('max_abs_err')} oct")
            gap_findings.append(
                f"**VCF Cutoff (`cutoffHz(u)` vs self-osc; objetivo no equivalente al corte de paso):** R² lineal={st.get('r2')}, error máx={st.get('max_abs_err')} Hz; "
                f"en octavas R²={st_oct.get('r2')}, error máx={st_oct.get('max_abs_err')} oct (n={len(pts)}).")
    # Envelopes
    for name, key, lawfn, label in (
            ("VCA Attack", "env_amp_attack", laws.env_attack_sec, "envAttackSec()"),
            ("VCA Decay", "env_amp_decay", laws.env_decay_sec, "envDecaySec()"),
            ("VCA Release", "env_amp_release", laws.env_release_sec, "envReleaseSec()")):
        if key not in luts:
            continue
        metric = {"VCA Attack": "attack_10_90_s", "VCA Decay": "decay_10_90_s", "VCA Release": "release_90_10_s"}[name]
        for mode in sorted(set(p["mode"] for p in luts[key])):
            pts = [p for p in luts[key] if p["mode"] == mode and p.get(metric) is not None]
            if len(pts) < 3:
                continue
            slow = mode.endswith("slow")
            exp_shape = mode.startswith("exp")
            hw = [p[metric] for p in pts]
            law = [lawfn(p["u"], slow, exp_shape) for p in pts]
            st = _fit_stats([p["u"] for p in pts], hw, law)
            add(f"{name} [{mode}] vs {label}()", "s", hw, [round(x, 4) for x in law], st)
            gap_findings.append(f"**{name} [{mode}] (`{label}`):** R²={st.get('r2')}, error máx={st.get('max_abs_err')} s "
                                f"(rel {st.get('max_rel_err_pct')}%), n={len(pts)}.")
    # VCF Env CV (auto-oscilacion) vs leyes de envolvente (las mismas del VCA en C++)
    for name, key, lawfn, metric, label in (
            ("VCF Env CV Attack", "env_vcf_cv_attack", laws.env_attack_sec, "attack_10_90_s", "envAttackSec()"),
            ("VCF Env CV Decay", "env_vcf_cv_decay", laws.env_decay_sec, "decay_90_10_s", "envDecaySec()"),
            ("VCF Env CV Release", "env_vcf_cv_release", laws.env_release_sec, "release_90_10_s", "envReleaseSec()")):
        if key not in luts:
            continue
        for mode in sorted(set(p["mode"] for p in luts[key])):
            pts = [p for p in luts[key] if p["mode"] == mode and p.get(metric) is not None]
            if len(pts) < 2:
                continue
            slow = mode.endswith("slow")
            exp_shape = mode.startswith("exp")
            hw = [p[metric] for p in pts]
            law = [lawfn(p["u"], slow, exp_shape, True) for p in pts]
            st = _fit_stats([p["u"] for p in pts], hw, law)
            add(f"{name} [{mode}] vs {label}()", "s", hw, [round(x, 4) for x in law], st)
            gap_findings.append(f"**{name} [{mode}] (`{label}`):** R²={st.get('r2')}, error máx={st.get('max_abs_err')} s "
                                f"(hw/ley mediana={st.get('median_hw_over_law')}), n={len(pts)}.")
    if "filter_env_amount_selfosc" in luts:
        fpts = luts["filter_env_amount_selfosc"]
        neg = [p for p in fpts if p["u"] < 0.49]
        pos = [p for p in fpts if p["u"] > 0.51]
        gap_findings.append(
            "**Filter Env Amount bipolar (auto-oscilación, Cutoff=49151):** excursión negativa máx "
            f"{min((p['excursion_oct'] for p in neg), default=None)} oct (u={min(neg, key=lambda p: p['excursion_oct'])['u'] if neg else '-'}), "
                                f"positiva máx +{max((p['excursion_oct'] for p in pos), default=None)} oct (u={max(pos, key=lambda p: p['excursion_oct'])['u'] if pos else '-'}).")
    if "filter_env_amount_selfosc" in luts:
        fpts = [p for p in luts["filter_env_amount_selfosc"] if p["fc_env_peak_hz"] < 16000.0]
        hw = [p["excursion_oct"] for p in fpts]
        law = [laws.filter_env_oct(p["u"]) for p in fpts]
        st = _fit_stats([p["u"] for p in fpts], hw, law)
        add("Filter Env Amount bipolar vs filterEnvOct()", "oct", hw, [round(x, 3) for x in law], st,
            "puntos no saturados por el techo de auto-oscilación (~17 kHz)")
        gap_findings.append(f"**Filter Env Amount bipolar (`filterEnvOct`):** R²={st.get('r2')}, error máx={st.get('max_abs_err')} oct, n={len(fpts)}.")
    if "lfo_amount_freq_cents" in luts:
        pts = [p for p in luts["lfo_amount_freq_cents"] if p["u"] > 0]
        hw = [p["depth_cents"] for p in pts]
        law = [laws.lfo_freq_cents(p["u"]) for p in pts]
        st = _fit_stats([p["u"] for p in pts], hw, law)
        add("LFO Amount -> Freq A vs lfoFreqCents()", "cents", hw, [round(x, 1) for x in law], st)
        gap_findings.append(f"**LFO Amount -> Freq A (`lfoFreqCents`):** R²={st.get('r2')}, error máx={st.get('max_abs_err')} c, n={len(pts)}.")
    if "lfo_amount_filter_oct" in luts:
        pts = [p for p in luts["lfo_amount_filter_oct"] if p["u"] > 0]
        hw = [p["depth_oct"] for p in pts]
        law = [laws.lfo_filter_oct(p["u"]) for p in pts]
        st = _fit_stats([p["u"] for p in pts], hw, law)
        add("LFO Amount -> VCF vs lfoFilterOct()", "oct", hw, [round(x, 3) for x in law], st)
        gap_findings.append(f"**LFO Amount -> VCF (`lfoFilterOct`):** R²={st.get('r2')}, error máx={st.get('max_abs_err')} oct, n={len(pts)}.")
    if "lfo_amount_pw_duty" in luts:
        pts = [p for p in luts["lfo_amount_pw_duty"] if p["u"] > 0]
        hw = [p["duty_ptp"] for p in pts]
        law = [laws.lfo_pw_duty_pp(p["u"]) for p in pts]
        st = _fit_stats([p["u"] for p in pts], hw, law)
        add("LFO Amount -> PW (duty ptp) vs lfoPwDutyPP()", "frac", hw, [round(x, 3) for x in law], st)
        gap_findings.append(f"**LFO Amount -> PW (`lfoPwDutyPP`):** R²={st.get('r2')}, error máx={st.get('max_abs_err')}, n={len(pts)}.")
    if "vib_amount_isolated" in luts:
        vpts = [p for p in luts["vib_amount_isolated"] if p["u16"] > 0]
        if vpts:
            hw = [p["depth_high_side_cents"] for p in vpts]
            law = [laws.vibrato_depth_cents(p["u"]) for p in vpts]
            st = _fit_stats([p["u"] for p in vpts], hw, law)
            add("Vibrato Amount aislado (lado agudo) vs vibratoDepthCents()", "cents", hw, [round(x, 1) for x in law], st)
            gap_findings.append(f"**Vibrato Amount aislado (`vibratoDepthCents`):** R²={st.get('r2')}, error máx={st.get('max_abs_err')} c, n={len(vpts)}.")
            gap_findings.append(f"**Vibrato Amount aislado (MW=0, target=LFO):** profundidad {vpts[0]['depth_cents']} c en u={vpts[0]['u']} "
                                f"→ {vpts[-1]['depth_cents']} c en u={vpts[-1]['u']} (lado agudo {vpts[-1]['depth_high_side_cents']} c; "
                                f"f de {vpts[-1]['f_min_hz']} a {vpts[-1]['f_max_hz']} Hz), frecuencia {vpts[-1]['hz']} Hz.")
    if "vib_amount" in luts:
        vpts = [p for p in luts["vib_amount"] if p["u"] > 0 and p["depth_cents"] > 50]
        if len(vpts) >= 3:
            hw = [p["depth_cents"] for p in vpts]
            law = [laws.vibrato_depth_cents(p["u"]) for p in vpts]
            st = _fit_stats([p["u"] for p in vpts], hw, law)
            add("Vibrato Amount (fixups5, MW=127, target=Vibrato) vs vibratoDepthCents()", "cents", hw, [round(x, 1) for x in law], st)
            gap_findings.append(f"**Vibrato Amount fixups5 (`vibratoDepthCents`):** R²={st.get('r2')}, error máx={st.get('max_abs_err')} c, n={len(vpts)}.")
    if "pm_oscb_freqa_b_on" in luts:
        ppts = luts["pm_oscb_freqa_b_on"]
        if ppts:
            base_p = ppts[0]
            last_p = ppts[-1]
            gap_findings.append(f"**Poly-Mod OscB→FreqA con OscB audible (CC27, OscB Saw Level=32768 Freq=16384):** centroide "
                                f"{base_p['centroid_hz']} Hz (u=0) → {last_p['centroid_hz']} Hz (u=1), ancho RMS {base_p['rms_bw_hz']} → "
                                f"{last_p['rms_bw_hz']} Hz; similitud espectral con u=0 cae a {min(p['cos_vs_u0'] for p in ppts[1:]):.3f} desde u={ppts[1]['u']} (Osc B en {last_p['osc_b_hz']} Hz).")
    if "pm_oscb_freqa_lowb" in luts:
        ppts = luts["pm_oscb_freqa_lowb"]
        ctl = luts.get("pm_oscb_freqa_lowb_controls", {})
        if ppts:
            gap_findings.append(
                f"**Poly-Mod OscB→FreqA con OscB en baja frecuencia (Free u=0 ≈{luts.get('pm_oscb_lowb_source_hz', 32.75)} Hz, "
                f"OscB level=16384; fixups4):** pico de Osc A {ppts[0]['peak_hz']} Hz (u=0) → {ppts[-1]['peak_hz']} Hz (u=1; "
                f"{ppts[-1]['peak_ratio_vs_u0']}×), excursión del pico {ppts[0]['mod_oct']} → {ppts[-1]['mod_oct']} oct a "
                f"{ppts[-1]['mod_hz']} Hz (=f_B); centroide {ppts[0]['centroid_hz']} → {ppts[-1]['centroid_hz']} Hz. "
                f"Controles: osc_b_level=0 CC27=65535 → {ctl.get('lvl0_pm65535', {}).get('peak_hz')} Hz, level=32768 → "
                f"{ctl.get('lvl32768_pm65535', {}).get('peak_hz')} Hz (igual que level=16384 → fuente pre-mezclador).")
    if "pm_oscb_vcf_lowb" in luts:
        vpts = luts["pm_oscb_vcf_lowb"]
        vctl = luts.get("pm_oscb_vcf_lowb_controls", {}).get("lvl0_pm65535", {})
        if vpts:
            gap_findings.append(
                f"**Poly-Mod OscB→VCF con OscB en baja frecuencia (fixups4):** centroide {vpts[0]['centroid_hz']} Hz (u=0) → "
                f"{vpts[-1]['centroid_hz']} Hz (u=1; +{vpts[-1]['centroid_oct_vs_u0']} oct), banda >500 Hz "
                f"{vpts[0]['hf_fraction']*100:.1f}% → {vpts[-1]['hf_fraction']*100:.1f}%; fluctuación de esa banda a "
                f"{vpts[-1]['hf_mod_hz']} Hz. Control osc_b_level=0 CC27=65535: centroide {vctl.get('centroid_hz')} Hz, "
                f"banda >500 Hz {100*vctl.get('hf_fraction', 0.0):.1f}% (igual que u=1 → fuente pre-mezclador).")
    if "env_amp_sustain" in luts:
        pts = luts["env_amp_sustain"]
        hw = [p["amp_rel_full"] for p in pts]
        law = [laws.sustain_level(p["u"]) for p in pts]
        st = _fit_stats([p["u"] for p in pts], hw, law)
        add("VCA Sustain vs sustainLevel()", "rel", hw, [round(x, 4) for x in law], st)
        gap_findings.append(f"**VCA Sustain (`sustainLevel`):** R²={st.get('r2')}, error máx={st.get('max_abs_err')}, n={len(pts)}.")
    # LFO
    for rng in ("slow", "fast"):
        key = f"lfo_rate_{rng}_hz"
        if key in luts:
            pts = [p for p in luts[key] if p.get("hz")]
            hw = [p["hz"] for p in pts]
            law = [laws.lfo_hz(p["u"], rng == "fast") for p in pts]
            st = _fit_stats([p["u"] for p in pts], hw, law)
            add(f"LFO Rate [{rng}] vs lfoHz()", "Hz", hw, [round(x, 4) for x in law], st)
            gap_findings.append(f"**LFO Rate [{rng}] (`lfoHz`):** R²={st.get('r2')}, error máx={st.get('max_abs_err')} Hz, n={len(pts)}.")
    if "vib_speed" in luts:
        pts = [p for p in luts["vib_speed"] if p.get("hz")]
        hw = [p["hz"] for p in pts]
        law = [laws.vib_hz(p["u"]) for p in pts]
        st = _fit_stats([p["u"] for p in pts], hw, law)
        add("Vibrato Speed vs vibHz()", "Hz", hw, [round(x, 3) for x in law], st)
        gap_findings.append(f"**Vibrato Speed (`vibHz`):** R²={st.get('r2')}, error máx={st.get('max_abs_err')} Hz, n={len(pts)}.")
    for mkey, mlabel in (("mod_delay_vib", "fixups2"), ("mod_delay_vib5", "fixups5 14-bit")):
        if mkey in luts:
            pts = [p for p in luts[mkey] if p.get("t50_s") is not None]
            hw = [p["t50_s"] for p in pts]
            law = [laws.mod_delay_sec(p["u"]) for p in pts]
            st = _fit_stats([p["u"] for p in pts], hw, law)
            add(f"Mod Delay t50 ({mlabel}) vs modDelaySec()", "s", hw, [round(x, 3) for x in law], st)
            gap_findings.append(f"**Mod Delay ({mlabel}, `modDelaySec`, t50):** R²={st.get('r2')}, error máx={st.get('max_abs_err')} s, n={len(pts)}.")
    # Mejora antes vs despues: leyes C++ anteriores vs actuales sobre los mismos puntos.
    def _old_env(fn, u, slow, exp_shape, vcf):
        k = (0 if exp_shape else 2) + (1 if slow else 0)
        fac = (laws._VCF_ENV_ATT if fn is laws.env_attack_sec else
               laws._VCF_ENV_DEC if fn is laws.env_decay_sec else laws._VCF_ENV_REL)
        if not vcf:
            fac = (laws._VCA_ENV_ATT if fn is laws.env_attack_sec else
                   laws._VCA_ENV_DEC if fn is laws.env_decay_sec else laws._VCA_ENV_REL)
        return fn(u, slow, exp_shape, vcf) / fac[k]

    def _old_cutoff(u):
        c = [4.390308, 4.370989, 6.415463, -9.993078, 5.541415]
        u2 = u * u; u4 = u2 * u2; u8 = u4 * u4
        return min(36000.0, math.exp(laws._poly(c, u) + u8 * (0.06 + 0.18 * u4)))

    legacy = []

    def add_cmp(name, unit, us, hw, old_law, new_law):
        so = _fit_stats(us, hw, old_law)
        sn = _fit_stats(us, hw, new_law)
        legacy.append((name, unit, so, sn))

    # VCF Cutoff: no se incluye en antes/después. La LUT de self-osc se descartó (ver hallazgo 2):
    # el polinomio de paso se mantiene porque la paridad VST valida el filtrado real.
    for key, label, osc_b in (("pw_a_duty", "Pulse Width A duty", False), ("pw_b_duty", "Pulse Width B duty", True)):
        if key in luts:
            pts = luts[key]; us = [p["u"] for p in pts]; hw = [p["duty_high"] for p in pts]
            def _old_pw(u):
                s = u * u * (3.0 - 2.0 * u)
                return laws._clamp(0.919 + (0.0734 - 0.919) * s, 0.04, 0.96)
            add_cmp(label, "frac", us, hw, [_old_pw(u) for u in us], [laws.pulse_duty(u, osc_b) for u in us])
    if "mixer_noise_gain_db" in luts:
        pts = [p for p in luts["mixer_noise_gain_db"]["points"] if p["u"] >= 0.11]
        hw_db = np.array([p["rms_dbfs"] for p in pts]); rel = hw_db - hw_db.max()
        us = [p["u"] for p in pts]
        def _old_noise_db(u):
            return 20.0 * math.log10(max(0.36 * (laws._clamp(u) ** 2.2), 1e-9))
        old = np.array([_old_noise_db(u) for u in us]); old -= old.max()
        new = np.array([20.0 * math.log10(max(laws.noise_gain(u), 1e-9)) for u in us]); new -= new.max()
        add_cmp("Mixer Noise gain", "dB", us, list(rel), list(old), list(new))
    for key, fn, lname in (("env_amp_attack", laws.env_attack_sec, "VCA Attack"),
                           ("env_amp_decay", laws.env_decay_sec, "VCA Decay"),
                           ("env_amp_release", laws.env_release_sec, "VCA Release")):
        # same measured points as the main table
        if key in luts:
            metric = {"VCA Attack": "attack_10_90_s", "VCA Decay": "decay_10_90_s", "VCA Release": "release_90_10_s"}[lname]
            for mode in sorted(set(p["mode"] for p in luts[key])):
                pts = [p for p in luts[key] if p["mode"] == mode and p.get(metric) is not None]
                if len(pts) < 3:
                    continue
                slow = mode.endswith("slow"); exp_shape = mode.startswith("exp")
                us = [p["u"] for p in pts]; hw = [p[metric] for p in pts]
                add_cmp(f"{lname} [{mode}]", "s", us, hw,
                        [_old_env(fn, u, slow, exp_shape, False) for u in us],
                        [fn(u, slow, exp_shape, False) for u in us])
    for key, fn, lname in (("env_vcf_cv_attack", laws.env_attack_sec, "VCF Env CV Attack"),
                           ("env_vcf_cv_decay", laws.env_decay_sec, "VCF Env CV Decay"),
                           ("env_vcf_cv_release", laws.env_release_sec, "VCF Env CV Release")):
        if key in luts:
            metric = {"VCF Env CV Attack": "attack_10_90_s", "VCF Env CV Decay": "decay_90_10_s", "VCF Env CV Release": "release_90_10_s"}[lname]
            for mode in sorted(set(p["mode"] for p in luts[key])):
                pts = [p for p in luts[key] if p["mode"] == mode and p.get(metric) is not None]
                if len(pts) < 2:
                    continue
                slow = mode.endswith("slow"); exp_shape = mode.startswith("exp")
                us = [p["u"] for p in pts]; hw = [p[metric] for p in pts]
                add_cmp(f"{lname} [{mode}]", "s", us, hw,
                        [_old_env(fn, u, slow, exp_shape, True) for u in us],
                        [fn(u, slow, exp_shape, True) for u in us])
    if "lfo_amount_freq_cents" in luts:
        pts = [p for p in luts["lfo_amount_freq_cents"] if p["u"] > 0]
        us = [p["u"] for p in pts]; hw = [p["depth_cents"] for p in pts]
        add_cmp("LFO Amount -> Freq A", "cents", us, hw,
                [2889.26 * (u ** 0.989) for u in us], [laws.lfo_freq_cents(u) for u in us])
    if "lfo_amount_filter_oct" in luts:
        pts = [p for p in luts["lfo_amount_filter_oct"] if p["u"] > 0]
        us = [p["u"] for p in pts]; hw = [p["depth_oct"] for p in pts]
        add_cmp("LFO Amount -> VCF", "oct", us, hw,
                [4.5 * 2889.26 * (u ** 0.989) / 1200.0 for u in us], [laws.lfo_filter_oct(u) for u in us])
    if "lfo_amount_pw_duty" in luts:
        pts = [p for p in luts["lfo_amount_pw_duty"] if p["u"] > 0]
        us = [p["u"] for p in pts]; hw = [p["duty_ptp"] for p in pts]
        add_cmp("LFO Amount -> PW (duty ptp)", "frac", us, hw,
                [0.84 * u for u in us], [laws.lfo_pw_duty_pp(u) for u in us])  # 0.84 = antigua escala 0.42 por lado
    if "vib_amount_isolated" in luts:
        pts = [p for p in luts["vib_amount_isolated"] if p["u16"] > 0]
        us = [p["u"] for p in pts]; hw = [p["depth_high_side_cents"] for p in pts]
        add_cmp("Vibrato Amount (lado agudo)", "cents", us, hw,
                [700.0 * u for u in us], [laws.vibrato_depth_cents(u) for u in us])
    if "vib_amount" in luts:
        pts = [p for p in luts["vib_amount"] if p["u"] > 0 and p["depth_cents"] > 50]
        if len(pts) >= 3:
            us = [p["u"] for p in pts]; hw = [p["depth_cents"] for p in pts]
            add_cmp("Vibrato Amount fixups5", "cents", us, hw,
                    [700.0 * u for u in us], [laws.vibrato_depth_cents(u) for u in us])
    if "mod_delay_vib" in luts:
        pts = [p for p in luts["mod_delay_vib"] if p.get("t50_s") is not None]
        us = [p["u"] for p in pts]; hw = [p["t50_s"] for p in pts]
        old = [u * math.exp(laws._poly([-2.347775, 10.186524, -10.313143, 4.776979], u)) for u in us]
        add_cmp("Mod Delay t50 (fixups2)", "s", us, hw, old, [laws.mod_delay_sec(u) for u in us])
    if "glide_time" in luts:
        pts = [p for p in luts["glide_time"] if p.get("glide_10_90_s") is not None]
        us = [p["u"] for p in pts]; hw = [p["glide_10_90_s"] for p in pts]
        add_cmp("Glide [time] 10-90%", "s", us, hw,
                [laws.glide_sec(u) / 1.575 for u in us], [laws.glide_sec(u) for u in us])
    if "unison_detune" in luts:
        pts = [p for p in luts["unison_detune"] if 0.0 < p["u"] < 0.99]
        us = [p["u"] for p in pts]; hw = [p["peaks_span_cents"] for p in pts]
        add_cmp("Unison Detune span (u<1)", "cents", us, hw,
                [8 * 102.8 * u for u in us], [204.8 * min(1.0, u / 0.35) for u in us])
    for mode_lbl, law_mode in (("time", True), ("rate", False)):
        key = f"glide_{mode_lbl}"
        if key in luts:
            pts = [p for p in luts[key] if p.get("glide_10_90_s") is not None]
            hw = [p["glide_10_90_s"] for p in pts]
            law = [laws.glide_sec(p["u"]) for p in pts]
            st = _fit_stats([p["u"] for p in pts], hw, law)
            add(f"Glide [{mode_lbl}] 10-90% vs glideSec()", "s", hw, [round(x, 3) for x in law], st)
            gap_findings.append(f"**Glide [{mode_lbl}] (`glideSec`):** R²={st.get('r2')}, error máx={st.get('max_abs_err')} s, n={len(pts)}.")
    if "unison_detune" in luts:
        pts = [p for p in luts["unison_detune"] if 0.0 < p["u"] < 0.99]
        hw = [p.get("peaks_span_cents", 0.0) for p in pts]
        law = [204.8 * min(1.0, p["u"] / 0.35) for p in pts]
        st = _fit_stats([p["u"] for p in pts], hw, law)
        add("Unison Detune spread (max-min cents)", "cents", hw, [round(x, 1) for x in law], st,
            "span de picos no monótono por fusión de picos; u=1 excluido")
        gap_findings.append(f"**Unison Detune spread (`unisonDetuneCents` 8 voces):** R²={st.get('r2')}, error máx={st.get('max_abs_err')} c, n={len(pts)}.")

    # Write markdown
    md = ["# CURVE_GAP_REPORT — Leyes físicas medidas vs leyes C++ de ABDPro008", ""]
    md.append(f"- Campaña: `{luts.get('campaign')}`")
    md.append(f"- Generado: {luts.get('generated_at')} | tomas: {luts.get('takes')}")
    md.append("- Referencias C++: `Source/Dsp/Pro008Curves.h`, `Source/Dsp/Pro008Osc.h`, `ABDShared/Code/SynthCore/DualCurveAdsr.h`.")
    md.append("- Métrica: `r2` sobre la curva completa; `max_abs_err` y `max_rel_err_pct` respecto al valor medido.")
    md.append("")
    md.append("## Hallazgos principales (resumen automático)")
    md.append("")
    md.extend([f"- {g}" for g in gap_findings] or ["- (sin datos suficientes todavía)"])
    md.append("")
    md.append("## Mejora antes vs después (leyes C++ anteriores vs actuales)")
    md.append("")
    if legacy:
        md.append("| Curva | Unidad | n | R² antes | R² después | Err máx antes | Err máx después | Err rel máx % antes | Err rel máx % después |")
        md.append("|---|---|---|---|---|---|---|---|---|")
        for name, unit, so, sn in legacy:
            md.append(f"| {name} | {unit} | {sn.get('n')} | {so.get('r2')} | {sn.get('r2')} | "
                      f"{so.get('max_abs_err')} | {sn.get('max_abs_err')} | {so.get('max_rel_err_pct')} | {sn.get('max_rel_err_pct')} |")
    else:
        md.append("- (sin datos)")
    md.append("")
    md.append("## Tabla comparativa parámetro a parámetro")
    md.append("")
    md.append("| Parámetro | Unidad | n | R² | hw/ley (mediana) | R² reescalada | Error máx abs | Error máx rel % | Nota |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for name, unit, st, hw, law, verdict in rows:
        md.append(f"| {name} | {unit} | {st.get('n')} | {st.get('r2')} | {st.get('median_hw_over_law')} | {st.get('r2_scaled')} | {st.get('max_abs_err')} | {st.get('max_rel_err_pct')} | {verdict or ''} |")
    md.append("")
    md.append("## Curvas medidas (resumen numérico)")
    md.append("")
    for name, unit, st, hw, law, verdict in rows:
        md.append(f"### {name}")
        md.append("")
        md.append(f"- Hardware: `{hw}`")
        md.append(f"- Ley C++  : `{law}`")
        md.append("")
    md.append("")
    md.append("## Tablas medidas sin ley C++ equivalente directa (referencia para calibrar)")
    md.append("")
    # VCF envelopes
    for key, field_name, title in (
            ("env_vcf_attack", "rise_10_90_s", "VCF Attack (10-90% de brillo HF) [s]"),
            ("env_vcf_decay", "fall_90_10_s", "VCF Decay (90-10% de brillo HF) [s]"),
            ("env_vcf_release", "release_90_10_s", "VCF Release (90-10% de brillo HF) [s]")):
        if key in luts:
            md.append(f"### {title}")
            md.append("")
            modes = sorted(set(p["mode"] for p in luts[key]))
            md.append("| u16 | " + " | ".join(modes) + " |")
            md.append("|---|" + "---|" * len(modes))
            by_u = {}
            for pt in luts[key]:
                by_u.setdefault(pt["u16"], {})[pt["mode"]] = pt.get(field_name)
            for u16 in sorted(by_u):
                md.append(f"| {u16} | " + " | ".join(str(by_u[u16].get(m)) for m in modes) + " |")
            md.append("")
    if "env_vcf_sustain" in luts:
        md.append("### VCF Sustain (fc estimada, octavas rel. a sus=127)")
        md.append("")
        md.append("| u16 | fc Hz | oct |")
        md.append("|---|---|---|")
        for pt in luts["env_vcf_sustain"]:
            md.append(f"| {pt['u16']} | {pt['fc_hz']} | {pt['oct_rel_full']} |")
        md.append("")
    if "filter_env_amount" in luts:
        md.append("### Filter Env Amount (excursión de fc en octavas, cutoff=24576)")
        md.append("")
        md.append("| u16 | fc pico Hz | fc estable Hz | excursión oct |")
        md.append("|---|---|---|---|")
        for pt in luts["filter_env_amount"]:
            md.append(f"| {pt['u16']} | {pt['fc_peak_hz']} | {pt['fc_steady_hz']} | {pt['excursion_oct']} |")
        md.append("")
    if "osc_a_free_cents" in luts:
        md.append("### Osc A Free — puntos medidos (niveles cuantizados de hardware)")
        md.append("")
        md.append("| u16 | Hz | cents rel C3 |")
        md.append("|---|---|---|")
        for pt in luts["osc_a_free_cents"]:
            md.append(f"| {pt['u16']} | {pt['f0_hz']} | {pt['cents_rel_c3']} |")
        md.append("")
    if "vcf_cutoff_selfosc_hz" in luts:
        md.append("### VCF Cutoff self-osc — tabla de 17 zonas (LUT medida)")
        md.append("")
        md.append("| u16 | u | Hz |")
        md.append("|---|---|---|")
        for pt in luts["vcf_cutoff_selfosc_hz"]:
            md.append(f"| {pt['u16']} | {pt['u']:.4f} | {pt['f0_hz']} |")
        md.append("")
    if "unison_detune" in luts:
        md.append("### Unison Detune (picos y dispersión espectral)")
        md.append("")
        md.append("| u16 | picos (cents) | span cents | dispersión ponderada cents |")
        md.append("|---|---|---|---|")
        for pt in luts["unison_detune"]:
            md.append(f"| {pt['u16']} | {pt['peaks_cents']} | {pt['peaks_span_cents']} | {pt['weighted_spread_cents']} |")
        md.append("")
    for key, title, fields_x in (
            ("lfo_amount_freq_cents", "LFO Amount -> Freq A", ("depth_cents", "hz")),
            ("lfo_amount_filter_oct", "LFO Amount -> Filter", ("depth_oct", "hz")),
            ("lfo_amount_pw_duty", "LFO Amount -> PW (CC76, parámetro fantasma)", ("duty_ptp",)),
            ("pm_fenv_freqa_cents", "PolyMod FEnv -> Freq A", ("max_cents", "signed_peak_cents")),
            ("pm_oscb_freqa_cents", "PolyMod OscB -> Freq A", ("rms_cents", "peak_cents")),
            ("pm_fenv_vcf_fc", "PolyMod FEnv -> VCF", ("fc_peak_hz", "excursion_oct")),
            ("pm_oscb_vcf_fc", "PolyMod OscB -> VCF", ("fc_peak_hz", "excursion_oct")),
            ("vcf_keytrack_ref", "Keytrack Ref", ("f0_hz",)),
            ("env_vcf_cv_attack", "VCF Env CV Attack (auto-oscilación; octavas de pitch)", ("mode", "u16", "base_hz", "peak_hz", "excursion_oct", "attack_10_90_s", "attack_total_s")),
            ("env_vcf_cv_decay", "VCF Env CV Decay (auto-oscilación; octavas de pitch)", ("mode", "u16", "base_hz", "peak_hz", "excursion_oct", "decay_90_10_s", "decay_total_s", "reached_10")),
            ("env_vcf_cv_release", "VCF Env CV Release (auto-oscilación; octavas de pitch)", ("mode", "u16", "base_hz", "peak_hz", "excursion_oct", "release_90_10_s", "release_total_s", "last_valid_rel_s", "last_oct_rel_base", "reached_10")),
            ("filter_env_amount_selfosc", "Filter Env Amount bipolar (auto-oscilación, Cutoff=49151; octavas firmadas)", ("u16", "u", "fc_base_hz", "fc_env_peak_hz", "fc_min_hz", "fc_max_hz", "excursion_oct")),
            ("vib_amount_isolated", "Vibrato Amount aislado (MW=0, target=LFO, vib_speed=26214 ~2.4 Hz; por ciclo)", ("u16", "u", "depth_cents", "depth_high_side_cents", "depth_low_side_cents", "f_min_hz", "f_max_hz", "hz")),
            ("pm_oscb_freqa_b_on", "Poly-Mod OscB→FreqA con OscB audible (Saw ON, Level=32768, Freq=16384)", ("u16", "u", "osc_b_hz", "centroid_hz", "rms_bw_hz", "cos_vs_u0")),
            ("pm_oscb_freqa_lowb", "Poly-Mod OscB→FreqA con OscB Free u=0 (~32 Hz), level=16384 (fixups4)", ("u16", "u", "peak_hz", "peak_ratio_vs_u0", "peak_oct_vs_u0", "centroid_hz", "rms_bw_hz", "mod_oct", "mod_hz", "cos_vs_u0")),
            ("pm_oscb_vcf_lowb", "Poly-Mod OscB→VCF con OscB Free u=0 (~32 Hz), level=16384, cutoff=24576 (fixups4)", ("u16", "u", "centroid_hz", "centroid_oct_vs_u0", "rms_bw_hz", "hf_fraction", "hf_depth_db", "hf_mod_hz", "cos_vs_u0")),
            ("mod_delay_vib", "Mod Delay (CC33) -> retardo de vibrato VIB LFO2; VIB Speed CC34=65535 (~33 Hz fijo)", ("vib_hz", "final_depth_cents", "delay_10_s", "t50_s", "t90_s", "rise_10_90_s")),
            ("mod_delay_vib5", "Mod Delay (fixups5, 14-bit real) -> retardo de vibrato VIB LFO2; VIB Speed CC34=65535", ("vib_hz", "final_depth_cents", "delay_10_s", "t50_s", "t90_s", "rise_10_90_s")),
            ("mod_delay_lfo1_fast", "Mod Delay con LFO1 fast CC28=65535 14-bit (control negativo: sin ramp)", ("lfo_hz", "ramp_50_s", "ramp_90_s", "final_depth", "max_depth")),
            ("mod_delay_ramp_legacy", "Mod Delay (campaña original, LFO 0.145 Hz por máscara 7-bit; t50 era artefacto)", ("lfo_hz", "ramp_50_s", "ramp_90_s", "final_depth", "max_depth")),
            ("vib_amount", "Vibrato Amount (cents)", ("depth_cents",)),
            ("glide_time", "Glide [Time] Unison (legato C3->C5, tracker ACF)", ("take", "glide_10_90_s", "glide_total_s", "note1_hold_s", "note1_settle_s", "semitones_start", "semitones_end")),
            ("glide_rate", "Glide [Rate] Unison (legato C3->C5, tracker ACF)", ("take", "glide_10_90_s", "glide_rate_st_s", "note1_hold_s", "note1_settle_s", "semitones_start", "semitones_end")),
            ("velocity_vca", "Velocity -> VCA", ("vel", "gain_db_rel_vel127")),
            ("velocity_vcf", "Velocity -> VCF", ("vel", "centroid_hz", "hf_ratio")),
    ):
        if key not in luts:
            continue
        if key == "pm_fenv_freqa_cents":
            md.append("### PolyMod FEnv -> Freq A — verificado (fixups7)")
            md.append("")
            md.extend(PM_FENV_FREQA_VERIFIED_MD)
            md.append("")
            md.append("### PolyMod FEnv -> Freq A — tabla histórica (envolvente no sostenida)")
            md.append("")
            md.append(PM_FENV_FREQA_HIST_NOTE)
            md.append("")
        else:
            md.append(f"### {title}")
            md.append("")
        data = luts[key]
        if isinstance(data, dict):
            data = [{"id": k, **v} for k, v in data.items()]
        head = ["id/u16"] + list(fields_x)
        md.append("| " + " | ".join(head) + " |")
        md.append("|" + "---|" * len(head))
        for pt in data:
            keyv = pt.get("id") or pt.get("u16") or pt.get("vel")
            md.append("| " + " | ".join([str(keyv)] + [str(pt.get(f)) for f in fields_x]) + " |")
        md.append("")
    md.append("")
    md.append(KEY_FINDINGS.strip())
    md.append("")
    out_md.write_text("\n".join(md), encoding="utf-8")
    return {"rows": len(rows), "findings": gap_findings}


def main() -> int:
    root = pathlib.Path(__file__).resolve().parents[2]
    campaign = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else root / "hw_captures" / "pro800_lut_campaign_20261223"
    out_dir = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else root / "hw_captures" / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    luts = extract(campaign)
    (out_dir / "measured_luts.json").write_text(json.dumps(luts, indent=1, ensure_ascii=False), encoding="utf-8")
    info = build_gap_report(luts, out_dir / "CURVE_GAP_REPORT.md")
    print(f"measured_luts.json: {len(luts)} bloques | CURVE_GAP_REPORT.md: {info['rows']} filas")
    for f in info["findings"]:
        print(" -", f)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
