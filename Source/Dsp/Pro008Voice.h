#pragma once
// Pro008Voice.h — Single analog voice for ABDPro008 (2x PolyBLEP VCO, Sync, Noise, Poly-Mod, CEM3320 VCF, 2x ADSR, DriftEngine).

#include "Pro008Curves.h"
#include "Pro008Env.h"
#include "Pro008Patch.h"
#include "Pro008Vcf3320.h"

#include <SynthCore/DriftEngine.h>

#include <algorithm>
#include <cstdint>

namespace abd::pro008::dsp
{

struct VoiceModInputs
{
    float lfo{0.0f};
    float lfoNoise{0.0f};
    float lfoPw{0.0f};
    float vibratoCents{0.0f};
    float pitchBendNorm{0.0f};
    float modWheel{0.0f};
    float aftertouch{0.0f};
    // Block-constant precomputed patch values (bit-identical to per-sample evaluation)
    bool hasBlockCache{false};
    float ampA{0}, ampD{0}, ampS{0}, ampR{0}, filtA{0}, filtD{0}, filtS{0}, filtR{0}, mdSec{0};
    float baseDutyA{0.5f}, baseDutyB{0.5f}, oscACents{0}, oscBCents{0};
    float pmU{0}, pmOscB{0}, pmFiltAmt{0}, pmEnvAmt{0}, baseCut{1000.0f}, fenvScale{0}, ktFactor{0}, kbdRef{24.0f};
};

class Pro008Voice
{
public:
    void prepare(double sampleRate, int voiceIndex) noexcept;
    void reset() noexcept;

    void startNote(int midiNote, float velocity01, float lastPitch,
                   const Pro008Patch& patch, uint32_t ageStamp, int unisonSlot, bool fromZero) noexcept;

    void scheduleSteal(int midiNote, float velocity01, int unisonSlot) noexcept
    {
        stealSec_ = 0.005f;
        pendNote_ = midiNote;
        pendVel_ = std::clamp(velocity01, 0.0f, 1.0f);
        pendUnisonSlot_ = unisonSlot;
        gate_ = true;
        note_ = midiNote;
    }

    void releaseNote() noexcept
    {
        gate_ = false;
        pendNote_ = -1;
        ampEnv_.gateOff();
        filtEnv_.gateOff();
    }

    void killImmediate() noexcept { reset(); }

    void renderSample(const Pro008Patch& patch, const Pro008Calibration& cal,
                      const VoiceModInputs& mod, float& outL, float& outR) noexcept;

    [[nodiscard]] bool isActive() const noexcept
    {
        return gate_ || !ampEnv_.isIdle() || stealSec_ > 0.0f || std::fabs(cvAs_) > 1.0e-6f
            || std::fabs(rbp_) + std::fabs(rlp_) > 1.0e-6f;
    }
    [[nodiscard]] bool isGateOpen() const noexcept { return gate_; }
    [[nodiscard]] bool isStealing() const noexcept { return stealSec_ > 0.0f; }
    [[nodiscard]] int note() const noexcept { return note_; }
    [[nodiscard]] int pendingNote() const noexcept { return pendNote_; }
    [[nodiscard]] uint32_t age() const noexcept { return age_; }
    [[nodiscard]] float currentPitch() const noexcept { return pitch_; }

private:
    float filterCv(float oct) noexcept
    {
        if (!cvFInit_) { cvF_ = cvFs_ = oct; cvFInit_ = true; }
        cvF_ = flushDenorm(cvF_ + rcCv_ * (oct - cvF_));
        cvFs_ = flushDenorm(cvFs_ + fslewK_ * (cvF_ - cvFs_));
        const float d = cvF_ - cvFs_;
        if (d > 1.0f) cvFs_ = cvF_ - 1.0f;
        else if (d < -1.0f) cvFs_ = cvF_ + 1.0f;
        return cvFs_;
    }

    float vcaCvChain(float aeRaw, bool attacking) noexcept
    {
        vcaSm_ = flushDenorm(vcaSm_ + (aeRaw - vcaSm_) * vcaSmK_);
        float ae = flushDenorm(vcaCvSmooth_ + (vcaSm_ - vcaCvSmooth_) * rcCv_);
        vcaCvSmooth_ = ae;
        float d = ae - cvAs_;
        cvAs_ = flushDenorm(cvAs_ + d * aslewK_);
        d = ae - cvAs_;
        if (d > 0.06f) cvAs_ = ae - 0.06f;
        else if (d < -0.06f) cvAs_ = ae + 0.06f;
        ae = std::max(0.0f, cvAs_);
        constexpr float R = 1.0f; // Q 0.5
        const float g = ringG_;
        const float hp = (ae - (2.0f * R + g) * rbp_ - rlp_) / (1.0f + 2.0f * R * g + g * g);
        const float b = g * hp + rbp_;
        const float l = g * b + rlp_;
        rbp_ = flushDenorm(g * hp + b);
        rlp_ = flushDenorm(g * b + l);
        if (std::fabs(rbp_) + std::fabs(rlp_ - ae) < 1.0e-7f) { rbp_ = 0.0f; rlp_ = ae; }
        return attacking ? ae : std::max(0.0f, ae - 0.07f * b);
    }

    float nextNoise() noexcept
    {
        rngState_ ^= rngState_ >> 12;
        rngState_ ^= rngState_ << 25;
        rngState_ ^= rngState_ >> 27;
        const uint64_t v = rngState_ * 2685821657736338717ULL;
        return static_cast<float>((v >> 11) & 0xFFFFFFFFFFFFULL) * (2.0f / 281474976710656.0f) - 1.0f;
    }

    int voiceIndex_{0};
    float sr_{48000.0f};
    float dt_{1.0f / 48000.0f};
    float rcCv_{0.1f};
    float vcaSmK_{0.01f};
    float aslewK_{0.01f};
    float fslewK_{0.01f};
    float ringG_{0.001f};
    float vcaSm_{0.0f};
    float cvAs_{0.0f};
    float cvF_{0.0f};
    float cvFs_{0.0f};
    bool cvFInit_{false};
    float rbp_{0.0f};
    float rlp_{0.0f};
    float rcNoise_{0.5f};
    float hpA_{0.0f};   // 6 Hz coupling HP state for osc A
    float hpB_{0.0f};   // 6 Hz coupling HP state for osc B

    int note_{-1};
    float vel_{0.0f};
    float velPow115_{0.0f};
    bool gate_{false};
    uint32_t age_{0};
    int unisonSlot_{-1};

    int pendNote_{-1};
    float pendVel_{0.0f};
    int pendUnisonSlot_{-1};
    float stealSec_{0.0f};

    float pitch_{60.0f};
    float pitchTarget_{60.0f};
    float glideRate_{0.0f};
    float pitchCvA_{0.0f};
    float pitchCvB_{0.0f};
    bool pitchCvInit_{false};
    float timeOnSec_{0.0f};

    float phA_{0.0f};
    float phB_{0.25f};
    float oscAPrev_{0.0f};
    float noiseState_{0.0f};
    float vcaCvSmooth_{0.0f};
    uint64_t rngState_{1};

    Pro008Env ampEnv_;
    Pro008Env filtEnv_;
    Pro008Vcf3320 vcf_;
    abd::synth::DriftEngine drift_{};
};

} // namespace abd::pro008::dsp
