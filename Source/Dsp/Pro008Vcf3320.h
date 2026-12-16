#pragma once
// Pro008Vcf3320.h — Clean-room 4-pole OTA-C low-pass filter inspired by CEM3320.
// Features 2x internal oversampling, zero-delay-feedback (TPT) topology, leaky pole DC gain,
// bass-preserving Q-compensation (OUT4 - alpha*OUT2), and soft OTA saturation.

#include "Pro008Curves.h"
#include <algorithm>
#include <cmath>

namespace abd::pro008::dsp
{

class Pro008Vcf3320
{
public:
    void setSampleRate(double sampleRate) noexcept
    {
        const float sr = static_cast<float>(std::max(sampleRate, 8000.0));
        osSr_ = sr * 2.0f;
        osDt_ = 1.0f / osSr_;
        // Coupling HPF at 1.6 Hz in the feedback path (preserves sub-bass at high Q)
        const float gh = std::tan(static_cast<float>(kPi) * 1.6f * osDt_);
        gh_ = gh / (1.0f + gh);
        reset();
    }

    void reset() noexcept
    {
        for (float& s : s_) s = 0.0f;
        sPost_ = 0.0f;
        sFb_ = 0.0f;
        sLp_ = 0.0f;
        prevX_ = 0.0f;
    }

    float processSample(float input, float cutoffHzIn, float resonance01) noexcept
    {
        const float xIn = 2.5f * fastTanh(input * 0.4f);
        const float xMid = 0.5f * (prevX_ + xIn);
        prevX_ = xIn;

        const float y0 = stepCore(xMid, cutoffHzIn, resonance01);
        const float y1 = stepCore(xIn, cutoffHzIn, resonance01);
        const float out = 0.5f * (y0 + y1);
        if (!std::isfinite(out))
        {
            reset();
            return 0.0f;
        }
        return out;
    }

private:
    float stepCore(float xIn, float cutoffHzIn, float resonance01) noexcept
    {
        const float wc = std::clamp(cutoffHzIn, 20.0f, 0.45f * osSr_);
        const float leakHz = 0.5f;
        const float g = std::tan(static_cast<float>(kPi) * std::min(wc + leakHz, 0.48f * osSr_) * osDt_);
        const float G = g / (1.0f + g);
        const float H = 1.0f - G;
        const float aIn = wc / (wc + leakHz);
        const float Geff = G * aIn;

        const float r = std::clamp(resonance01, 0.0f, 1.0f);
        // Resonance control law: cubic baseline plus two localized corrections fitted to the
        // measured peak-gain curve and oscillation onset.
        auto bump = [r](float c, float w) { const float x = (r - c) * w; const float q = 1.0f + x * x; return 1.0f / (q * q); };
        const float K = 0.2991602f + r * (2.4729038f + r * (2.8612825f - 2.8258906f * r))
                      - 0.0911115f * bump(0.844f, 70.0f) - 0.0843729f * bump(0.916f, 40.0f);

        // Feedback from OUT4 minus a blend of OUT2 and a lagged OUT2 (phase lag polishes
        // the self-oscillation frequency and onset to match the measured analog behavior).
        const float gq = std::tan(static_cast<float>(kPi) * std::min(0.30f * wc, 0.42f * osSr_) * osDt_);
        const float Gq = gq / (1.0f + gq);
        constexpr float kBlend = 0.50f;
        const float W = kBlend + kBlend * Gq;
        const float S1 = H * s_[0];
        const float S2 = H * s_[1];
        const float S3 = H * s_[2];
        const float S4 = H * s_[3];

        const float G2 = Geff * Geff;
        const float G4 = G2 * G2;
        const float o2c = Geff * S1 + S2;
        const float A = G4 - W * G2;
        const float B = (Geff * G2 * S1 + G2 * S2 + Geff * S3 + S4) - W * o2c
                      - kBlend * (1.0f - Gq) * sLp_;
        const float c1 = 1.0f - gh_;

        float u = 0.0f;
        float fbh = sFb_;
        for (int it = 0; it < 2; ++it)
        {
            const float z = fbh * 0.28f;
            const float ke = K * (std::fabs(z) < 1.0e-5f ? 1.0f : (fastTanh(z) / z));
            u = (xIn - ke * c1 * (B - sPost_)) / (1.0f + ke * c1 * A);
            fbh = c1 * (A * u + B - sPost_);
        }

        float y = 4.5f * fastTanh(u / 4.5f);
        float y2 = 0.0f;
        for (int st = 0; st < 4; ++st)
        {
            if (st > 0)
                y = 8.0f * fastTanh(y / 8.0f);
            const float v = (aIn * y - s_[st]) * G;
            const float o = v + s_[st];
            s_[st] = flushDenorm(o + v);
            y = o;
            if (st == 1) y2 = y;
        }

        const float y2lp = Gq * y2 + (1.0f - Gq) * sLp_;
        const float vlp = (y2 - sLp_) * Gq;
        sLp_ = flushDenorm(sLp_ + vlp + vlp);
        const float fb = y - kBlend * y2 - kBlend * y2lp;
        const float vv = (fb - sPost_) * gh_;
        const float vo = vv + sPost_;
        sPost_ = flushDenorm(vo + vv);
        sFb_ = flushDenorm(fb - vo);
        return y;
    }

    float osSr_{96000.0f};
    float osDt_{1.0f / 96000.0f};
    float gh_{0.0f};
    float s_[4]{0.0f, 0.0f, 0.0f, 0.0f};
    float sPost_{0.0f};
    float sFb_{0.0f};
    float sLp_{0.0f};
    float prevX_{0.0f};
};

} // namespace abd::pro008::dsp
