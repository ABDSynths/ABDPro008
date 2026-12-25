#!/usr/bin/env python3
"""Python replica of the current ABDPro008 DSP response laws (for sizing + gap reports).

Mirrors Source/Dsp/Pro008Curves.h, Pro008Osc.h and ABDShared/Code/SynthCore/DualCurveAdsr.h.
u is always normalized 0..1.
"""

import math


def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def _poly(c, u):
    r = c[-1]
    for a in reversed(c[:-1]):
        r = r * u + a
    return r


def _piecewise_log3(lo, hi, knot, u):
    x = _clamp(u)
    return math.exp(_poly(lo, x) if x <= knot else _poly(hi, x))


def _log_lut(y, u):
    x = _clamp(u) * 16.0
    i = min(15, int(x))
    t = x - i
    return y[i] + t * (y[i + 1] - y[i])


# ---- Pro008Curves.h ----
def mixer_gain(u):
    g = (u - 0.08) / 0.92
    return g if g > 0.0 else 0.0


def pulse_duty(u):
    # Measured linear decreasing 0.907 (u=0) -> 0.089 (u=1).
    return _clamp(0.907 - 0.818 * _clamp(u), 0.05, 0.95)


def noise_gain(u):
    # Linear ramp: zero ~u=0.09, 0.36 max at u=1.
    g = (_clamp(u) - 0.09) / 0.91
    return 0.36 * g if g > 0.0 else 0.0


# 17 measured knots (u=k/16), normalized u=0.5 = 0 c (-3593.5..+3594.0 c).
_FREE = [-3593.5, -3135.5, -2694.2, -2237.3, -1796.1, -1340.6, -891.3, -440.3, 0.0,
         459.3, 901.6, 1357.5, 1796.5, 2252.5, 2703.6, 3153.6, 3594.0]


def free_cents(u):
    return _log_lut(_FREE, u)


def osc_freq_cents(mode, u):
    v = _clamp(u) * 65535.0
    if mode == 1:
        return (min(24.0, round(v / (65536.0 / 24.0))) - 12.0) * 100.0
    if mode == 2:
        zones = [-3600.0, -2400.0, -1200.0, 0.0, 1200.0, 2400.0, 3600.0]
        return zones[min(6, int(v * 7.0 / 65536.0))]
    return free_cents(u)


def fine_b_cents(u):
    fb = _clamp(u) * 65535.0 - 32768.0
    return (fb / 32767.0) * 25.5 if fb > 0.0 else (fb / 32768.0) * 22.0


# Passband-calibrated cutoff polynomial (parity-validated; self-osc LUT rejected: self-osc freq
# with res max is ~0.7-0.9 oct below the small-signal filter cutoff).
_CUTOFF_POLY = [4.390308, 4.370989, 6.415463, -9.993078, 5.541415]


def cutoff_hz(u, cal_scale=1.0):
    uc = _clamp(u)
    u2 = uc * uc
    u4 = u2 * u2
    u8 = u4 * u4
    return min(36000.0, math.exp(_poly(_CUTOFF_POLY, uc) + u8 * (0.06 + 0.18 * u4))) * cal_scale


# Envelope rescale factors: [exp_fast, exp_slow, lin_fast, lin_slow].
_VCA_ENV_ATT = (0.753, 0.741, 0.783, 0.767)
_VCA_ENV_DEC = (0.766, 0.782, 0.883, 0.769)
_VCA_ENV_REL = (0.750, 0.755, 0.821, 0.864)
_VCF_ENV_ATT = (0.788, 0.778, 0.800, 0.779)
_VCF_ENV_DEC = (0.787, 0.770, 1.001, 0.970)
_VCF_ENV_REL = (0.766, 0.778, 0.967, 0.977)

_FATT = ([(-5.950660, 5.590634, 18.957506, -29.648418), (-7.486645, 13.300945, -4.935301, -0.416169)],
         [(-5.534072, 20.402447, -26.650725, 14.631896), (-5.516709, 13.198486, -4.729225, -0.534158)])
_FDEC = ([(-6.805198, 10.607491, 9.251070, -23.542479), (-7.297970, 12.410602, -3.659837, -0.990933)],
         [(-5.404310, 19.147084, -23.011814, 11.343219), (-5.600477, 13.558508, -5.225704, -0.305362)])
_FREL = ([(-4.080442, 0.709537, 0.177659, 21.157609), (-2.833584, -5.431139, 19.746971, -11.004312)],
         [(-4.483656, 10.442331, 3.958210, -15.131691), (-5.467943, 13.018638, -4.510718, -0.624766)])


def env_attack_sec(u, slow, exp_shape=True, vcf=False):
    lo, hi = _FATT[1 if slow else 0]
    t = _piecewise_log3(lo, hi, 0.5, u)
    k = (0 if exp_shape else 2) + (1 if slow else 0)
    return t * ((_VCF_ENV_ATT if vcf else _VCA_ENV_ATT)[k])


def env_decay_sec(u, slow, exp_shape=True, vcf=False):
    lo, hi = _FDEC[1 if slow else 0]
    t = _piecewise_log3(lo, hi, 0.5, u)
    h = _clamp((u - 0.95) / 0.05)
    tt = t * (1.0 + h * h * (0.002 if slow else 0.040))
    k = (0 if exp_shape else 2) + (1 if slow else 0)
    return tt * ((_VCF_ENV_DEC if vcf else _VCA_ENV_DEC)[k])


def env_release_sec(u, slow, exp_shape=True, vcf=False):
    lo, hi = _FREL[1 if slow else 0]
    t = _piecewise_log3(lo, hi, 0.5 if slow else 0.375, u)
    k = (0 if exp_shape else 2) + (1 if slow else 0)
    return t * ((_VCF_ENV_REL if vcf else _VCA_ENV_REL)[k])


def sustain_level(u):
    uc = _clamp(u)
    if uc <= 0.08:
        return 0.0
    if uc < 0.125:
        return (uc - 0.08) * 1.9556
    return 1.042 * uc - 0.04225


def lfo_hz(u, fast):
    uc = _clamp(u)
    if fast:
        return math.exp(_poly([-1.934445, 6.269953, -4.258978, 5.741770, -2.666045], uc))
    lo = [-3.241633, 1.803991, -15.469380, 91.099738, -105.004860]
    hi = [11.450530, -78.924656, 167.696715, -145.623116, 46.530960]
    return math.exp(_poly(lo, uc) if uc <= 0.5 else _poly(hi, uc))


def vib_hz(u):
    return math.exp(_poly([-1.109792, 4.874407, 0.656711, -0.916898], _clamp(u)))


# Mod Delay (vibrato fade t50): measured fixups2 knots, log-linear interpolation.
_MOD_DELAY_T = [0.0, 0.09, 0.21, 0.28, 0.57, 1.09, 2.01, 3.78, 4.98, 9.25, 16.22]


def mod_delay_sec(u):
    x = _clamp(u) * 10.0
    i = min(9, int(x))
    t = x - i
    if i == 0:
        return _MOD_DELAY_T[1] * x
    a = math.log(_MOD_DELAY_T[i])
    b = math.log(_MOD_DELAY_T[i + 1])
    return math.exp(a + t * (b - a))


def glide_sec(u):
    uc = _clamp(u)
    return 1.575 * uc * math.exp(_poly([-6.051866, 44.148379, -161.264787, 301.513463, -260.571450, 83.837024], uc))


def vibrato_depth_cents(u):
    # fixups3 isolated (target=LFO) + fixups5 (target=Vibrato, MW=127): ~6025 c at u=1.
    return 6025.0 * _clamp(u)


def lfo_freq_cents(u):
    return 3049.2 * (_clamp(u) ** 1.1225)


def lfo_filter_oct(u):
    # Puntos medidos en HW (fixups5 filter + campana shape_sin/rate_fast), interpolacion lineal.
    # Sustituye a 5.585*u^1.169, que daba 4.03 en u=0.756 frente a 4.40 medido.
    us = (0.0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.756, 0.875, 1.0)
    octs = (0.0, 0.49, 1.10, 1.77, 2.48, 3.70, 4.33, 4.40, 4.25, 4.96)
    uc = _clamp(u)
    for i in range(len(us) - 1):
        if uc <= us[i + 1]:
            t = (uc - us[i]) / (us[i + 1] - us[i])
            return octs[i] + t * (octs[i + 1] - octs[i])
    return octs[-1]


def lfo_pw_duty_pp(u):
    return 0.79 * _clamp(u)


def filter_env_oct(u):
    uc = _clamp(u)
    d = uc - 0.5
    return d * 2.0 * (4.83 if d < 0.0 else 5.15)


def unison_detune_cents(voice_slot, u):
    pair = (voice_slot & 7) // 2
    sign = 1.0 if (voice_slot & 7) % 2 == 0 else -1.0
    eff = min(1.0, _clamp(u) / 0.35)
    user = sign * (pair + 1) * 25.6 * eff
    resid = sign * (4 - pair) * 1.1375 * (1.0 - eff)
    return user + resid


# ---- Pro008Osc.h ----
def pw_high_law(u):
    return pulse_duty(u)


if __name__ == "__main__":
    for name, fn in [("attack slow", lambda: [round(env_attack_sec(i / 14, True), 3) for i in range(15)]),
                     ("attack fast", lambda: [round(env_attack_sec(i / 14, False), 3) for i in range(15)]),
                     ("decay slow", lambda: [round(env_decay_sec(i / 14, True), 3) for i in range(15)]),
                     ("release slow", lambda: [round(env_release_sec(i / 12, True), 3) for i in range(13)]),
                     ("lfo slow", lambda: [round(lfo_hz(i / 14, False), 3) for i in range(15)]),
                     ("lfo fast", lambda: [round(lfo_hz(i / 14, True), 3) for i in range(15)]),
                     ("mod delay", lambda: [round(mod_delay_sec(i / 10), 3) for i in range(11)]),
                     ("glide", lambda: [round(glide_sec(i / 10), 3) for i in range(11)]),
                     ("cutoff", lambda: [round(cutoff_hz(i / 32), 1) for i in range(33)])]:
        print(name, fn())
