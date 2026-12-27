#pragma once
// Pro008Osc.h — Thin shim delegating to canonical MultiWavePolyBlepOsc in ABDShared::SynthCore,
// plus Pro-800 specific analytical waveshapers (triangle skew, pulse edge delay) and per-voice
// render helpers (osc B, osc A with sync, poly-mod from advanced phase, mix stage).
// Strictly < 300 lines.

#include <SynthCore/MultiWavePolyBlepOsc.h>
#include "Pro008Curves.h"
#include "Pro008Patch.h"

#include <algorithm>
#include <cmath>

namespace abd::pro008::dsp
{

[[nodiscard]] inline float polyBlep(float t, float dt) noexcept
{
    return abd::synth::polyBlepResidual(t, dt);
}

[[nodiscard]] inline float wrap01(float x) noexcept
{
    return abd::synth::wrapPhase01(x);
}

[[nodiscard]] inline float oscSample(float& phase, float inc, bool saw, bool tri, bool rect,
                                     float duty, bool& wrapped, float& wrapFrac) noexcept
{
    return abd::synth::multiWavePolyBlepSample(phase, inc, saw, tri, rect, duty, wrapped, wrapFrac);
}

// ---- Pro-800 oscillator character constants (calibrated against PRO8-main) ----
inline constexpr float kTriAmp    = 1.39f;   // triangle amplitude
inline constexpr float kSqrAmp    = 0.82f;   // pulse amplitude
inline constexpr float kTriDlySec = 2.0e-6f; // triangle shaper delay (s)
inline constexpr float kEdgeDlySec = 4.0e-6f; // pulse rising-edge delay (s)

// Frequency-dependent triangle skew (grows with pitch; TRI_SKEW table approximated analytically).
[[nodiscard]] inline float triSkew(float fhz) noexcept
{
    const float m = std::log2(std::max(fhz, 1.0f) / 440.0f);  // semitones above A4
    const float s = 0.0014f + 0.0021f * m;                    // linear fit to TRI_SKEW_T knots
    return std::clamp(s, 0.0005f, 0.0040f);
}

// Pulse width law: calibrated 17-knot per-oscillator LUT (pulseDuty, A default).
[[nodiscard]] inline float pwHighLaw(float u, bool oscB = false) noexcept
{
    return pulseDuty(u, oscB);
}

// Triangle core: amplitude kTriAmp, frequency-dependent skew, fixed shaper delay.
// phase is advanced by inc; wrapped/wrapFrac report the crossing for sync residual.
[[nodiscard]] inline float oscTri(float& phase, float inc, float fhz,
                                  bool& wrapped, float& wrapFrac) noexcept
{
    const float skew = triSkew(fhz);
    const float r = 0.5f + skew;
    const float dly = std::max(0.0f, kTriDlySec * fhz);     // phase delay grows with pitch
    float p = wrap01(phase - dly);
    wrapped = false; wrapFrac = 0.0f;
    float y = (p < r) ? (1.0f - 2.0f * p / r)
                      : (-1.0f + 2.0f * (p - r) / (1.0f - r));
    phase += inc;
    if (phase >= 1.0f) { phase -= 1.0f; wrapped = true; wrapFrac = phase / inc; }
    return kTriAmp * y;
}

// Pulse core: amplitude kSqrAmp, duty, fixed rising-edge delay (edge comes EDGE_DLY late).
[[nodiscard]] inline float oscPulse(float& phase, float inc, float fhz, float duty,
                                    bool& wrapped, float& wrapFrac) noexcept
{
    const float dly = std::max(0.0f, kEdgeDlySec * fhz);    // edge delayed by fixed time
    float q = wrap01(phase - dly);
    const float e = std::min(0.98f, duty + dly);            // edge shifts late at high pitch
    wrapped = false; wrapFrac = 0.0f;
    float y = (q < e) ? -1.0f : 1.0f;
    phase += inc;
    if (phase >= 1.0f) { phase -= 1.0f; wrapped = true; wrapFrac = phase / inc; }
    return kSqrAmp * y;
}

// One-pole DC-cut / coupling HP at 6 Hz per VCO (Maffez 47 uF coupling).
[[nodiscard]] inline float mixerHp1(float& state, float input, float fcHz, float sr) noexcept
{
    const float rc = 1.0f / (2.0f * (float)kPi * std::max(fcHz, 1.0f));
    const float a = 1.0f - std::exp(-1.0f / (sr * rc));
    state = flushDenorm(state + a * (input - state));
    return input - state;
}

// Soft OTA tanh saturation for the mix stage (calibrated, gentle).
[[nodiscard]] inline float mixerOtaTanh(float x, float k) noexcept
{
    return fastTanh(k * x) / k;
}

// ---- Per-voice render helpers (keeps Pro008Voice.cpp under the 300-line cap) ----

// Osc B: sum of selected waves (saw via polyBLEP, tri/pulse via analytical shapers).
// Each wave is evaluated at the same phase; phB advances once and wrapB/wrapFracB propagate for sync.
[[nodiscard]] inline float renderOscB(float& phB, float incB, float fhzB,
                                      bool sawB, bool triB, bool rectB, float dutyB,
                                      bool& wrapB, float& wrapFracB) noexcept
{
    const float p0 = wrap01(phB);
    const float pNext = p0 + incB;
    wrapB = false; wrapFracB = 0.0f;
    if (pNext >= 1.0f)
    {
        wrapB = true;
        wrapFracB = (pNext - 1.0f) / std::max(incB, 1.0e-9f);
    }
    float y = 0.0f;
    if (sawB)
    {
        bool wb = false; float wfB = 0.0f; float p = p0;
        y += oscSample(p, incB, true, false, false, dutyB, wb, wfB);
    }
    if (triB)
    {
        bool wt = false; float wfT = 0.0f; float p = p0;
        y += oscTri(p, incB, fhzB, wt, wfT);
    }
    if (rectB)
    {
        bool wr = false; float wfR = 0.0f; float p = p0;
        y += oscPulse(p, incB, fhzB, dutyB, wr, wfR);
    }
    phB = wrap01(pNext);
    return y;
}

// Osc A: sum of selected waves, with hard sync against osc B wrap (band-limited residual).
[[nodiscard]] inline float renderOscA(float& phA, float incA, float fhzA,
                                      bool sawA, bool triA, bool rectA, float dutyA,
                                      bool sync, bool wrapB, float wrapFracB,
                                      float& oscAPrev) noexcept
{
    bool wa = false; float wfA = 0.0f;
    float oa = oscSample(phA, incA, sawA, triA, rectA, dutyA, wa, wfA);
    float syncJump = 0.0f;
    if (sync && wrapB)
    {
        const float t = std::clamp(wrapFracB, 0.0f, 1.0f);
        const float phNew = -0.14f + t * incA;
        const float phReset = wrap01(phNew);
        // evaluate wave A at the reset phase (no polyBLEP here; residual handled below)
        float nv = 0.0f;
        const float skew = triSkew(fhzA);
        const float r = 0.5f + skew;
        if (sawA)  nv += 1.0f - 2.0f * phReset;
        if (triA)  nv += kTriAmp * (phReset < r ? (1.0f - 2.0f * phReset / r)
                                                : (-1.0f + 2.0f * (phReset - r) / (1.0f - r)));
        if (rectA) nv += kSqrAmp * (phReset < dutyA ? -1.0f : 1.0f);
        const float j = nv - oa;
        syncJump = j * t * t * 0.5f;
        oscAPrev = nv - j * (1.0f - t) * (1.0f - t) * 0.5f;
        phA = phReset;
    }
    else
    {
        oscAPrev = oa;
    }
    return oa + syncJump;
}

// Poly-mod sources from the already-advanced Osc B phase (removes the 1-sample audio-rate lag).
[[nodiscard]] inline void polyModSources(float phB, bool sawB, bool triB, bool rectB, float dutyB,
                                         float pmU, float& pmFreqSrc, float& pmFiltSrc) noexcept
{
    // Hardware Osc B sum node (measured fixups7): per-shape offsets + linear shape terms,
    // DC bias only when a shape is active, soft knee/span compression at the top.
    const float S = 1.0f - 2.0f * phB;                                  // falling saw
    const float T = (phB < 0.5f) ? (1.0f - 4.0f * phB) : (-3.0f + 4.0f * phB);
    const float R = (phB >= dutyB) ? 1.0f : -1.0f;
    float raw = 0.0f;
    if (sawB)  raw += 0.2499f + 0.2430f * S;
    if (triB)  raw += 0.2760f + 0.2129f * T;
    if (rectB) raw += -0.2047f + 0.2265f * R;
    const float knee = 0.8977f, span = 0.1864f;
    if (raw > knee) raw = knee + span * (1.0f - std::exp(-(raw - knee) / span));
    const float node = (sawB || triB || rectB) ? (0.4435f + raw) : 0.0f;
    pmFreqSrc = 1200.0f * node;  // cents before pmOscB amount curve
    pmFiltSrc = 2.876f * node;   // octaves before pmFiltAmt (pmU^1.25)
    (void)pmU; // pmU scales amount in the caller (kept for signature clarity)
}

// Vintage character: per-voice detune (cents, A and B) and cutoff factor from LCG draws.
// Mirrors PRO8-main VINTAGE (per-note detune sigma ~3 c) and VINTAGE_X (cutoff scatter ~3 %).
[[nodiscard]] inline void vintageCharacter(uint64_t& rngState, float vintageAmt, float vintageXAmt,
                                           float& detuneA, float& detuneB, float& cutoffOut) noexcept
{
    detuneA = 0.0f; detuneB = 0.0f; cutoffOut = 1.0f;
    if (vintageAmt <= 0.0f && vintageXAmt <= 0.0f) return;
    auto draw = [&]() -> float {
        rngState ^= rngState >> 12; rngState ^= rngState << 25; rngState ^= rngState >> 27;
        const uint64_t v = rngState * 2685821657736338717ULL;
        return static_cast<float>((v >> 11) & 0xFFFFFFFFFFFFULL) * (2.0f / 281474976710656.0f) - 1.0f;
    };
    const float r1 = draw(); const float r2 = draw(); const float r3 = draw();
    detuneA = (vintageAmt + vintageXAmt) * 1.5f * r1;   // cents
    detuneB = (vintageAmt + vintageXAmt) * 1.5f * r2;   // cents
    cutoffOut = std::exp2(vintageXAmt * 0.03f * r3);    // ~3 % scatter
}

// Mix stage: per-VCO 6 Hz HP, one mixerGain per level, soft OTA tanh, noise independent of vintage/spread.
[[nodiscard]] inline float mixStage(float oscA, float oscB, float levelA, float levelB,
                                    float noiseAmt, float& hpA, float& hpB,
                                    float& noiseState, uint64_t& rngState, float sr) noexcept
{
    float x = mixerHp1(hpA, oscA, 6.0f, sr) * mixerGain(levelA)
            + mixerHp1(hpB, oscB, 6.0f, sr) * mixerGain(levelB);
    x = mixerOtaTanh(x, 0.1f);
    if (noiseAmt > 1.0e-4f)
    {
        rngState ^= rngState >> 12; rngState ^= rngState << 25; rngState ^= rngState >> 27;
        const uint64_t v = rngState * 2685821657736338717ULL;
        const float nz = static_cast<float>((v >> 11) & 0xFFFFFFFFFFFFULL) * (2.0f / 281474976710656.0f) - 1.0f;
        noiseState = flushDenorm(noiseState + (1.0f - std::exp(-(float)kTwoPi * 11000.0f / sr)) * (nz - noiseState));
        x += noiseGain(noiseAmt) * noiseState;
    }
    return x;
}

} // namespace abd::pro008::dsp
