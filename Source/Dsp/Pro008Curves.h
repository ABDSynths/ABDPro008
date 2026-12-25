#pragma once
// Pro008Curves.h — Closed-form analytical response laws for ABDPro008 (clean-room).
// Models CEM3340/CEM3320 electrical behavior with smooth mathematical functions.
// Curves calibrated against measured Pro-800 response using ABDAudioLab.

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace abd::pro008::dsp
{

inline constexpr double kPi = 3.14159265358979323846;
inline constexpr double kTwoPi = 2.0 * kPi;

struct VoiceTolerance
{
    float pitchCents{0.0f};
    float cutoffFactor{1.0f};
    float resFactor{1.0f};
    float panOffset{0.0f};
};

// Hook for future hardware-specific calibration overrides (ABDAudioLab).
struct Pro008Calibration
{
    float cutoffScale{1.0f};
    float resonanceScale{1.0f};
    float envTimeScale{1.0f};
    float dispersionScale{1.0f};
};

[[nodiscard]] inline float flushDenorm(float x) noexcept
{
    return (std::fabs(x) < 1.0e-24f) ? 0.0f : x;
}

[[nodiscard]] inline float fastTanh(float x) noexcept
{
    const float c = std::clamp(x, -3.0f, 3.0f);
    const float c2 = c * c;
    return c * (27.0f + c2) / (27.0f + 9.0f * c2);
}

// Horner evaluation of a polynomial in u.
[[nodiscard]] inline float polyEval(const float* c, int n, float u) noexcept
{
    float r = c[n - 1];
    for (int i = n - 2; i >= 0; --i)
        r = r * u + c[i];
    return r;
}

// Piecewise analytic curve: log-scaled cubic on each side of a knot.
[[nodiscard]] inline float piecewiseLog3(const float* cLow, const float* cHigh, float knot, float u) noexcept
{
    const float x = std::clamp(u, 0.0f, 1.0f);
    const float l = (x <= knot) ? polyEval(cLow, 4, x) : polyEval(cHigh, 4, x);
    return std::exp(l);
}

[[nodiscard]] inline float mixerGain(float u) noexcept
{
    const float g = (u - 0.08f) / 0.92f;
    return g > 0.0f ? g : 0.0f;
}

// Noise pot level: measured curve is a linear ramp (0 dB at u=1, ~-27 dB at u=0.125), zero ~u=0.09.
[[nodiscard]] inline float noiseGain(float u) noexcept
{
    const float g = (std::clamp(u, 0.0f, 1.0f) - 0.09f) / 0.91f;
    return g > 0.0f ? 0.36f * g : 0.0f;
}

// Continuous log-linear interpolation over 17 equally spaced knots (u = k/16).
[[nodiscard]] inline float logLut17(const float* y, float u) noexcept
{
    const float x = std::clamp(u, 0.0f, 1.0f) * 16.0f;
    const int i = std::min(15, static_cast<int>(x));
    const float t = x - static_cast<float>(i);
    return y[i] + t * (y[i + 1] - y[i]);
}

// Pulse width duty A/B: 17 measured knots (u=k/16) per oscillator (lut_pw_a/b).
[[nodiscard]] inline float pulseDuty(float u, bool oscB = false) noexcept
{
    static constexpr float kA[17] = { 0.9073f, 0.8564f, 0.8064f, 0.7544f, 0.7028f, 0.6499f, 0.5961f, 0.5477f, 0.4940f,
                                      0.4441f, 0.3910f, 0.3402f, 0.2902f, 0.2391f, 0.1888f, 0.1348f, 0.0887f };
    static constexpr float kB[17] = { 0.9090f, 0.8580f, 0.8065f, 0.7542f, 0.7025f, 0.6483f, 0.5964f, 0.5451f, 0.4917f,
                                      0.4421f, 0.3914f, 0.3420f, 0.2879f, 0.2362f, 0.1870f, 0.1341f, 0.0821f };
    return logLut17(oscB ? kB : kA, u);
}

// LFO Amount -> PW depth (duty half-ptp): 9 measured knots (u=k/8, fixups5).
[[nodiscard]] inline float lfoPwDepth(float u) noexcept
{
    static constexpr float kDepth[9] = { 0.0f, 0.0377f, 0.0889f, 0.1399f, 0.1912f, 0.2425f, 0.2919f, 0.3441f, 0.3945f };
    const float x = std::clamp(u, 0.0f, 1.0f) * 8.0f;
    const int i = std::min(7, static_cast<int>(x));
    return kDepth[i] + (x - static_cast<float>(i)) * (kDepth[i + 1] - kDepth[i]);
}

// Oscillator Free pot mode: 17 measured knots (u=k/16), cents rel. C3 (u=0.5 = 0 c; -3594..+3594 c).
[[nodiscard]] inline float freeCents(float u) noexcept
{
    static constexpr float kCents[17] = {
        -3593.5f, -3135.5f, -2694.2f, -2237.3f, -1796.1f, -1340.6f, -891.3f, -440.3f, 0.0f,
        459.3f, 901.6f, 1357.5f, 1796.5f, 2252.5f, 2703.6f, 3153.6f, 3594.0f };
    return logLut17(kCents, u);
}

// 0 = Free, 1 = Semi (24 detents, +/-12 semitones), 2 = Oct (7 zones, +/-3 octaves).
[[nodiscard]] inline float oscFreqCents(int mode, float u) noexcept
{
    const float v = std::clamp(u, 0.0f, 1.0f) * 65535.0f;
    if (mode == 1)
        return (std::min(24.0f, std::round(v / (65536.0f / 24.0f))) - 12.0f) * 100.0f;
    if (mode == 2)
    {
        static constexpr float kZones[7] = { -3600.0f, -2400.0f, -1200.0f, 0.0f, 1200.0f, 2400.0f, 3600.0f };
        return kZones[std::min(6, static_cast<int>(v * 7.0f / 65536.0f))];
    }
    return freeCents(u);
}

// PRO8-main asymmetric Fine B: -22 c at full left, +25.5 c at full right.
[[nodiscard]] inline float fineBCents(float u) noexcept
{
    const float fb = std::clamp(u, 0.0f, 1.0f) * 65535.0f - 32768.0f;
    return fb > 0.0f ? (fb / 32767.0f) * 25.5f : (fb / 32768.0f) * 22.0f;
}

// Cutoff knob -> filter pole frequency (Hz). Polynomial calibrated to the hardware passband
// response (parity-validated). The 17-knot self-oscillation LUT was rejected: hardware
// self-oscillation (res max) sits ~0.7-0.9 oct below the small-signal cutoff, so using it
// as cutoffHz made normal filtering too dark/quiet (VST parity SysEx fell ~10 pts).
[[nodiscard]] inline float cutoffHz(float u, float calScale = 1.0f) noexcept
{
    static constexpr float c[5] = { 4.390308f, 4.370989f, 6.415463f, -9.993078f, 5.541415f };
    const float uc = std::clamp(u, 0.0f, 1.0f);
    const float u2 = uc * uc, u4 = u2 * u2, u8 = u4 * u4;
    return std::min(36000.0f, std::exp(polyEval(c, 5, uc) + u8 * (0.06f + 0.18f * u4))) * calScale;
    // Pie del VCF (sonda de sierra C1/C2, hallazgo 17 de CURVE_GAP_REPORT): polo real HW ~53 Hz en u=0.
    // Se probó a corregir u<0.15 (52/81/121 Hz); paridad 62 tomas 64.70->64.70 (aisl. +0.15, SysEx -0.36,
    // PWM I 72.2->68.8), sin mejora global: se descarta y se conserva la ley calibrada.
}

// Envelope time rescale vs base fits: [0]=exp_fast, [1]=exp_slow, [2]=lin_fast, [3]=lin_slow.
// VCA from measured 10-90 % (u>=0.35); VCF from fixups3 self-oscillation pitch f(t).
inline constexpr float kVcaEnvAtt[4] = { 0.753f, 0.741f, 0.783f, 0.767f };
inline constexpr float kVcaEnvDec[4] = { 0.766f, 0.782f, 0.883f, 0.769f };
inline constexpr float kVcaEnvRel[4] = { 0.750f, 0.755f, 0.821f, 0.864f };
inline constexpr float kVcfEnvAtt[4] = { 0.788f, 0.778f, 0.800f, 0.779f };
inline constexpr float kVcfEnvDec[4] = { 0.787f, 0.770f, 1.001f, 0.970f };
inline constexpr float kVcfEnvRel[4] = { 0.766f, 0.778f, 0.967f, 0.977f };

// Envelope segment times (seconds) rescaled to measured hardware. Piecewise log-cubic base fits
// (Fast/Slow); expShape picks the shape factor, vcf=true uses the VCF self-osc factors.
[[nodiscard]] inline float envAttackSec(float u, bool slow, bool expShape = true, bool vcf = false) noexcept
{
    static constexpr float fLo[4] = { -5.950660f, 5.590634f, 18.957506f, -29.648418f };
    static constexpr float fHi[4] = { -7.486645f, 13.300945f, -4.935301f, -0.416169f };
    static constexpr float sLo[4] = { -5.534072f, 20.402447f, -26.650725f, 14.631896f };
    static constexpr float sHi[4] = { -5.516709f, 13.198486f, -4.729225f, -0.534158f };
    const float t = slow ? piecewiseLog3(sLo, sHi, 0.5f, u) : piecewiseLog3(fLo, fHi, 0.5f, u);
    const int k = (expShape ? 0 : 2) + (slow ? 1 : 0);
    return t * (vcf ? kVcfEnvAtt[k] : kVcaEnvAtt[k]);
}

[[nodiscard]] inline float envDecaySec(float u, bool slow, bool expShape = true, bool vcf = false) noexcept
{
    static constexpr float fLo[4] = { -6.805198f, 10.607491f, 9.251070f, -23.542479f };
    static constexpr float fHi[4] = { -7.297970f, 12.410602f, -3.659837f, -0.990933f };
    static constexpr float sLo[4] = { -5.404310f, 19.147084f, -23.011814f, 11.343219f };
    static constexpr float sHi[4] = { -5.600477f, 13.558508f, -5.225704f, -0.305362f };
    const float t = slow ? piecewiseLog3(sLo, sHi, 0.5f, u) : piecewiseLog3(fLo, fHi, 0.5f, u);
    // Measured high-end trim; leaves the grid at u<=0.95 untouched.
    const float h = std::clamp((u - 0.95f) / 0.05f, 0.0f, 1.0f);
    const float tt = t * (1.0f + h * h * (slow ? 0.002f : 0.040f));
    const int k = (expShape ? 0 : 2) + (slow ? 1 : 0);
    return tt * (vcf ? kVcfEnvDec[k] : kVcaEnvDec[k]);
}

[[nodiscard]] inline float envReleaseSec(float u, bool slow, bool expShape = true, bool vcf = false) noexcept
{
    static constexpr float fLo[4] = { -4.080442f, 0.709537f, 0.177659f, 21.157609f };
    static constexpr float fHi[4] = { -2.833584f, -5.431139f, 19.746971f, -11.004312f };
    static constexpr float sLo[4] = { -4.483656f, 10.442331f, 3.958210f, -15.131691f };
    static constexpr float sHi[4] = { -5.467943f, 13.018638f, -4.510718f, -0.624766f };
    const float t = slow ? piecewiseLog3(sLo, sHi, 0.5f, u) : piecewiseLog3(fLo, fHi, 0.375f, u);
    const int k = (expShape ? 0 : 2) + (slow ? 1 : 0);
    return t * (vcf ? kVcfEnvRel[k] : kVcaEnvRel[k]);
}

// Sustain knob -> amplitude. Dead zone below ~8 %, short ramp to 12.5 %, then linear.
[[nodiscard]] inline float sustainLevel(float u) noexcept
{
    const float uc = std::clamp(u, 0.0f, 1.0f);
    if (uc <= 0.08f) return 0.0f;
    if (uc < 0.125f) return (uc - 0.08f) * 1.9556f;
    return 1.042f * uc - 0.04225f;
}

// LFO rate (Hz): Fast follows a log-quartic fit; Slow uses a two-piece log-quartic fit.
[[nodiscard]] inline float lfoHz(float u, bool fast) noexcept
{
    const float uc = std::clamp(u, 0.0f, 1.0f);
    if (fast)
    {
        static constexpr float c[5] = { -1.934445f, 6.269953f, -4.258978f, 5.741770f, -2.666045f };
        return std::exp(polyEval(c, 5, uc));
    }
    static constexpr float lo[5] = { -3.241633f, 1.803991f, -15.469380f, 91.099738f, -105.004860f };
    static constexpr float hi[5] = { 11.450530f, -78.924656f, 167.696715f, -145.623116f, 46.530960f };
    const float l = (uc <= 0.5f) ? polyEval(lo, 5, uc) : polyEval(hi, 5, uc);
    return std::exp(l);
}

[[nodiscard]] inline float vibHz(float u) noexcept
{
    static constexpr float c[4] = { -1.109792f, 4.874407f, 0.656711f, -0.916898f };
    return std::exp(polyEval(c, 4, std::clamp(u, 0.0f, 1.0f)));
}

// Mod Delay (vibrato fade t50): measured fixups2 curve, 11 knots, log-linear interpolation.
[[nodiscard]] inline float modDelaySec(float u) noexcept
{
    static constexpr float kT[11] = { 0.0f, 0.09f, 0.21f, 0.28f, 0.57f, 1.09f,
                                      2.01f, 3.78f, 4.98f, 9.25f, 16.22f };
    const float x = std::clamp(u, 0.0f, 1.0f) * 10.0f;
    const int i = std::min(9, static_cast<int>(x));
    const float t = x - static_cast<float>(i);
    if (i == 0) return kT[1] * x;
    const float a = std::log(kT[i]), b = std::log(kT[i + 1]);
    return std::exp(a + t * (b - a));
}

// Glide time rescaled to fixups2 measurements (measured/law factor ~1.57-1.60).
[[nodiscard]] inline float glideSec(float u) noexcept
{
    static constexpr float c[6] = { -6.051866f, 44.148379f, -161.264787f, 301.513463f, -260.571450f, 83.837024f };
    const float uc = std::clamp(u, 0.0f, 1.0f);
    return 1.575f * uc * std::exp(polyEval(c, 6, uc));
}

// Vibrato depth (cents, peak): fixups3 isolated measurement ~6100 c at u=1.
[[nodiscard]] inline float vibratoDepthCents(float u) noexcept
{
    return 6025.0f * std::clamp(u, 0.0f, 1.0f);
}

// LFO Amount -> Osc Freq (cents peak, fixups5 14-bit sweep) and -> VCF (octaves peak).
[[nodiscard]] inline float lfoFreqCents(float u) noexcept
{
    return 3049.2f * std::pow(std::clamp(u, 0.0f, 1.0f), 1.1225f);
}

// LFO Amount -> VCF (octaves peak, sine shape): measured HW filter sweep (fixups5 filter + campaign
// shape_sin/rate_fast), PCHIP monotone; drops noisy (0.875, 4.25), keeps 4.33/4.40 at 0.75/0.756.
[[nodiscard]] inline float lfoFilterOct(float u) noexcept
{
    static constexpr float kU[9] = { 0.0f, 0.125f, 0.25f, 0.375f, 0.5f, 0.625f, 0.75f, 0.756f, 1.0f };
    static constexpr float kOct[9] = { 0.0f, 0.49f, 1.10f, 1.77f, 2.48f, 3.70f, 4.33f, 4.40f, 4.96f };
    static constexpr float kM[9] = { 3.44f, 4.347636f, 5.10875f, 5.515362f, 7.180933f, 6.647351f, 7.999935f, 4.873747f, 0.0f };
    const float uc = std::clamp(u, 0.0f, 1.0f);
    int i = 0;
    while (i < 7 && uc > kU[i + 1]) ++i;
    const float h = kU[i + 1] - kU[i], t = (uc - kU[i]) / h, t2 = t * t, t3 = t2 * t;
    return (2.0f * t3 - 3.0f * t2 + 1.0f) * kOct[i] + (t3 - 2.0f * t2 + t) * h * kM[i]
         + (-2.0f * t3 + 3.0f * t2) * kOct[i + 1] + (t3 - t2) * h * kM[i + 1];
}

// Unison Detune spread: measured 8-voice span ~205 c plateau from u~0.35 (pair +-25.6 c).
// At u=0 the hardware keeps a residual analog spread (peaks span 9.1 c, lut_unison_detune_00000);
// it fades out as the user detune takes over (span 9.1 c for 2..8 voices).
[[nodiscard]] inline float unisonDetuneCents(int voiceSlot, float u) noexcept
{
    const int pair = (voiceSlot & 7) / 2;
    const float sign = ((voiceSlot & 1) == 0) ? 1.0f : -1.0f;
    const float eff = std::min(1.0f, std::clamp(u, 0.0f, 1.0f) / 0.35f);
    const float user = sign * static_cast<float>(pair + 1) * 25.6f * eff;
    const float resid = sign * static_cast<float>(4 - pair) * 1.1375f * (1.0f - eff);
    return user + resid;
}

[[nodiscard]] inline VoiceTolerance voiceTolerance(int voiceIdx) noexcept
{
    // Deterministic analytical tolerances modeling 8 discrete analog voice cards
    static constexpr float kPitch[8]  = { -1.6f, 2.1f, -0.8f, 1.4f, -2.3f, 0.9f, 1.8f, -1.2f };
    static constexpr float kCut[8]    = { 1.004f, 0.992f, 1.008f, 0.996f, 0.989f, 1.005f, 0.994f, 1.002f };
    static constexpr float kRes[8]    = { 1.005f, 0.985f, 1.010f, 0.995f, 0.980f, 1.002f, 0.990f, 1.008f };
    static constexpr float kPan[8]    = { -0.18f, 0.18f, -0.11f, 0.11f, -0.22f, 0.22f, -0.06f, 0.06f };
    const int i = voiceIdx & 7;
    return { kPitch[i], kCut[i], kRes[i], kPan[i] };
}

} // namespace abd::pro008::dsp
