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

[[nodiscard]] inline float pulseDuty(float u) noexcept
{
    return std::clamp(0.075f + 0.845f * u, 0.05f, 0.95f);
}

[[nodiscard]] inline float noiseGain(float u) noexcept
{
    if (u <= 1.0e-4f) return 0.0f;
    return 0.36f * std::pow(std::clamp(u, 0.0f, 1.0f), 2.2f);
}

// Oscillator Free pot mode: PRO8-main FREE_CENTS table (full ~7-octave range) plus -14 c trim.
[[nodiscard]] inline float freeCents(float u) noexcept
{
    struct Pt { float x; float y; };
    static constexpr Pt kFree[] = {
        { 0.0f, -3436.6f }, { 2048.0f, -3226.7f }, { 4095.9f, -3019.4f }, { 6143.9f, -2814.9f },
        { 8191.9f, -2613.9f }, { 10239.8f, -2434.7f }, { 12287.8f, -2225.5f }, { 14335.8f, -1999.3f },
        { 16383.8f, -1773.9f }, { 18431.7f, -1552.7f }, { 20479.7f, -1329.2f }, { 22527.7f, -1106.8f },
        { 24575.6f, -880.8f }, { 26623.6f, -658.0f }, { 28671.6f, -433.5f }, { 30719.5f, -209.8f },
        { 32767.5f, 12.9f }, { 34815.5f, 234.7f }, { 36863.4f, 460.1f }, { 38911.4f, 685.0f },
        { 40959.4f, 908.9f }, { 43007.3f, 1128.0f }, { 45055.3f, 1352.0f }, { 47103.3f, 1577.8f },
        { 49151.2f, 1802.8f }, { 51199.2f, 2023.7f }, { 53247.2f, 2246.9f }, { 55295.2f, 2469.3f },
        { 57343.1f, 2695.1f }, { 59391.1f, 2917.4f }, { 61439.1f, 3141.6f }, { 63487.0f, 3364.8f },
        { 65535.0f, 3587.4f },
    };
    const float v = std::clamp(u, 0.0f, 1.0f) * 65535.0f;
    int i = 1;
    while (i < 32 && v > kFree[i].x) ++i;
    const float x0 = kFree[i - 1].x, x1 = kFree[i].x;
    const float t = (x1 > x0) ? std::clamp((v - x0) / (x1 - x0), 0.0f, 1.0f) : 0.0f;
    return kFree[i - 1].y + t * (kFree[i].y - kFree[i - 1].y) - 14.0f;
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

// Cutoff knob -> pole frequency (Hz). Log-quartic fit to measured -12 dB / self-oscillation
// points, clamped at the analog CV ceiling. Max deviation < 2.5 % over MIDI 0..120.
[[nodiscard]] inline float cutoffHz(float u, float calScale = 1.0f) noexcept
{
    static constexpr float c[5] = { 4.390308f, 4.370989f, 6.415463f, -9.993078f, 5.541415f };
    const float uc = std::clamp(u, 0.0f, 1.0f);
    const float u2 = uc * uc;
    const float u4 = u2 * u2;
    const float u8 = u4 * u4;
    const float rawLog = polyEval(c, 5, uc) + u8 * (0.06f + 0.18f * u4);
    return std::min(36000.0f, std::exp(rawLog)) * calScale;
}

// Envelope segment times (full-scale linear segment, seconds). Piecewise log-cubic fits
// to measured Fast/Slow attack, decay and release across the knob range.
[[nodiscard]] inline float envAttackSec(float u, bool slow) noexcept
{
    static constexpr float fLo[4] = { -5.950660f, 5.590634f, 18.957506f, -29.648418f };
    static constexpr float fHi[4] = { -7.486645f, 13.300945f, -4.935301f, -0.416169f };
    static constexpr float sLo[4] = { -5.534072f, 20.402447f, -26.650725f, 14.631896f };
    static constexpr float sHi[4] = { -5.516709f, 13.198486f, -4.729225f, -0.534158f };
    return slow ? piecewiseLog3(sLo, sHi, 0.5f, u) : piecewiseLog3(fLo, fHi, 0.5f, u);
}

[[nodiscard]] inline float envDecaySec(float u, bool slow) noexcept
{
    static constexpr float fLo[4] = { -6.805198f, 10.607491f, 9.251070f, -23.542479f };
    static constexpr float fHi[4] = { -7.297970f, 12.410602f, -3.659837f, -0.990933f };
    static constexpr float sLo[4] = { -5.404310f, 19.147084f, -23.011814f, 11.343219f };
    static constexpr float sHi[4] = { -5.600477f, 13.558508f, -5.225704f, -0.305362f };
    const float t = slow ? piecewiseLog3(sLo, sHi, 0.5f, u) : piecewiseLog3(fLo, fHi, 0.5f, u);
    // Measured high-end trim; leaves the grid at u<=0.95 untouched.
    const float h = std::clamp((u - 0.95f) / 0.05f, 0.0f, 1.0f);
    return t * (1.0f + h * h * (slow ? 0.002f : 0.040f));
}

[[nodiscard]] inline float envReleaseSec(float u, bool slow) noexcept
{
    static constexpr float fLo[4] = { -4.080442f, 0.709537f, 0.177659f, 21.157609f };
    static constexpr float fHi[4] = { -2.833584f, -5.431139f, 19.746971f, -11.004312f };
    static constexpr float sLo[4] = { -4.483656f, 10.442331f, 3.958210f, -15.131691f };
    static constexpr float sHi[4] = { -5.467943f, 13.018638f, -4.510718f, -0.624766f };
    return slow ? piecewiseLog3(sLo, sHi, 0.5f, u) : piecewiseLog3(fLo, fHi, 0.375f, u);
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

[[nodiscard]] inline float modDelaySec(float u) noexcept
{
    static constexpr float c[4] = { -2.347775f, 10.186524f, -10.313143f, 4.776979f };
    const float uc = std::clamp(u, 0.0f, 1.0f);
    return uc * std::exp(polyEval(c, 4, uc));
}

[[nodiscard]] inline float glideSec(float u) noexcept
{
    static constexpr float c[6] = { -6.051866f, 44.148379f, -161.264787f, 301.513463f, -260.571450f, 83.837024f };
    const float uc = std::clamp(u, 0.0f, 1.0f);
    return uc * std::exp(polyEval(c, 6, uc));
}

[[nodiscard]] inline float unisonDetuneCents(int voiceSlot, float u) noexcept
{
    const int pair = (voiceSlot & 7) / 2;
    const float sign = ((voiceSlot & 1) == 0) ? 1.0f : -1.0f;
    return sign * static_cast<float>(pair + 1) * 102.8f * std::clamp(u, 0.0f, 1.0f);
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
