#include "Pro008Voice.h"
#include "Pro008Osc.h"

#include <algorithm>
#include <cmath>

namespace abd::pro008::dsp
{

void Pro008Voice::prepare(double sampleRate, int voiceIndex) noexcept
{
    voiceIndex_ = voiceIndex;
    sr_ = static_cast<float>(std::max(sampleRate, 8000.0));
    dt_ = 1.0f / sr_;
    rcCv_ = 1.0f - std::exp(-static_cast<float>(kTwoPi) * 720.0f * dt_);
    rcNoise_ = 1.0f - std::exp(-static_cast<float>(kTwoPi) * 11000.0f * dt_);
    rngState_ = 0x9E3779B97F4A7C15ULL * static_cast<uint64_t>(voiceIndex + 1);
    ampEnv_.setAttackStart(-0.045f);
    filtEnv_.setAttackStart(0.0f);
    vcf_.setSampleRate(sampleRate);
    drift_.setSampleRate(sr_);
    drift_.setDriftParams(0.22f, 0.18f, 0.15f);
    drift_.resetForNote(static_cast<float>(voiceIndex));
    reset();
}

void Pro008Voice::reset() noexcept
{
    note_ = -1;
    vel_ = 0.0f;
    gate_ = false;
    age_ = 0;
    unisonSlot_ = -1;
    stealSec_ = 0.0f;
    pendNote_ = -1;
    pendVel_ = 0.0f;
    pendUnisonSlot_ = -1;
    pitch_ = 60.0f;
    pitchTarget_ = 60.0f;
    glideRate_ = 0.0f;
    timeOnSec_ = 0.0f;
    phA_ = 0.0f;
    phB_ = 0.25f;
    vcaCvSmooth_ = 0.0f;
    noiseState_ = 0.0f;
    oscAPrev_ = 0.0f;
    rngState_ = 0x9E3779B97F4A7C15ULL * static_cast<uint64_t>(voiceIndex_ + 1);
    ampEnv_.reset();
    filtEnv_.reset();
    vcf_.reset();
    drift_ = abd::synth::DriftEngine{};
    drift_.setSampleRate(sr_);
    drift_.setDriftParams(0.22f, 0.18f, 0.15f);
    drift_.resetForNote(static_cast<float>(voiceIndex_));
}

void Pro008Voice::startNote(int midiNote, float velocity01, float lastPitch,
                            const Pro008Patch& patch, uint32_t ageStamp, int unisonSlot, bool fromZero) noexcept
{
    stealSec_ = 0.0f;
    pendNote_ = -1;
    pendUnisonSlot_ = -1;

    const bool hadHistory = (note_ >= 0) || (lastPitch >= 0.0f);
    if (note_ < 0 && lastPitch >= 0.0f)
        pitch_ = lastPitch;

    if (ampEnv_.isIdle() && !gate_)
    {
        phA_ = 0.5f * (nextNoise() + 1.0f);
        phB_ = 0.5f * (nextNoise() + 1.0f);
    }

    note_ = midiNote;
    vel_ = std::clamp(velocity01, 0.0f, 1.0f);
    gate_ = true;
    age_ = ageStamp;
    unisonSlot_ = unisonSlot;
    timeOnSec_ = 0.0f;
    pitchTarget_ = static_cast<float>(midiNote);

    const float glideT = glideSec(norm127(patch.glideAmount));
    if (!hadHistory || glideT <= 1.0e-4f)
    {
        pitch_ = pitchTarget_;
        glideRate_ = 0.0f;
    }
    else if (patch.glideMode < 0.5f)
    {
        glideRate_ = std::fabs(pitchTarget_ - pitch_) / glideT;
    }
    else
    {
        glideRate_ = 12.0f / glideT;
    }

    ampEnv_.gateOn(fromZero);
    filtEnv_.gateOn(fromZero);
}

void Pro008Voice::renderSample(const Pro008Patch& patch, const Pro008Calibration& cal,
                               const VoiceModInputs& mod, float& outL, float& outR) noexcept
{
    if (!isActive())
    {
        outL = 0.0f;
        outR = 0.0f;
        return;
    }

    float stealGain = 1.0f;
    if (stealSec_ > 0.0f)
    {
        stealSec_ -= dt_;
        stealGain = std::max(0.0f, stealSec_ / 0.005f);
        if (stealSec_ <= 0.0f)
        {
            const int n = pendNote_;
            const float v = pendVel_;
            const int us = pendUnisonSlot_;
            pendNote_ = -1;
            stealSec_ = 0.0f;
            if (n >= 0)
                startNote(n, v, pitch_, patch, age_, us, true);
            else
            {
                outL = 0.0f;
                outR = 0.0f;
                return;
            }
        }
    }

    timeOnSec_ += dt_;
    if (pitch_ != pitchTarget_)
    {
        const float step = glideRate_ * dt_;
        if (glideRate_ <= 0.0f || std::fabs(pitchTarget_ - pitch_) <= step)
            pitch_ = pitchTarget_;
        else
            pitch_ += (pitchTarget_ > pitch_) ? step : -step;
    }

    const bool aExp = patch.ampEnvShape >= 0.5f;
    const bool aSlow = patch.ampEnvSpeed >= 0.5f;
    const float aeRaw = ampEnv_.tick(
        dt_,
        envAttackSec(norm127(patch.ampAttack), aSlow) * cal.envTimeScale,
        envDecaySec(norm127(patch.ampDecay), aSlow) * cal.envTimeScale,
        sustainLevel(norm127(patch.ampSustain)),
        envReleaseSec(norm127(patch.ampRelease), aSlow) * cal.envTimeScale,
        aExp);
    vcaCvSmooth_ = flushDenorm(vcaCvSmooth_ + (aeRaw - vcaCvSmooth_) * rcCv_);

    const bool fExp = patch.filterEnvShape >= 0.5f;
    const bool fSlow = patch.filterEnvSpeed >= 0.5f;
    const float fe = filtEnv_.tick(
        dt_,
        envAttackSec(norm127(patch.filterAttack), fSlow) * 1.07f * cal.envTimeScale,
        envDecaySec(norm127(patch.filterDecay), fSlow) * 1.07f * cal.envTimeScale,
        norm127(patch.filterSustain),
        envReleaseSec(norm127(patch.filterRelease), fSlow) * 1.07f * cal.envTimeScale,
        fExp);

    const float mdSec = modDelaySec(norm127(patch.modDelay));
    float mdFactor = 1.0f;
    if (mdSec > 1.0e-4f)
        mdFactor = (timeOnSec_ < mdSec) ? 0.0f : std::min(1.0f, (timeOnSec_ - mdSec) / (0.43f * mdSec));

    const float lfoSignal = (static_cast<int>(patch.lfoShape) == 4) ? mod.lfoNoise : mod.lfo;
    const float lfoDepth = std::clamp(norm127(patch.lfoAmount) + norm127(patch.lfoAftertouch) * mod.aftertouch + mod.modWheel * 0.5f, 0.0f, 1.0f);
    const float lfoCents = 2889.26f * std::pow(lfoDepth, 0.989f) * lfoSignal * mdFactor;

    const VoiceTolerance tol = voiceTolerance(voiceIndex_);
    const float spreadAmt = (patch.voiceSpread >= 0.5f) ? cal.dispersionScale : 0.0f;
    if (spreadAmt > 0.0f)
        drift_.nextSample();

    const float pbSemis = (patch.pitchbendRange / 127.0f) * 12.0f;
    const int pc = ((static_cast<int>(std::lround(pitch_)) % 12) + 12) % 12;
    float commonCents = (pitch_ - 69.0f) * 100.0f + mod.vibratoCents + mod.pitchBendNorm * pbSemis * 100.0f;
    commonCents += patch.tunePerNoteCents[static_cast<std::size_t>(pc)];
    commonCents += (norm127(patch.masterTune) - 0.5f) * 100.0f;
    if (patch.unison >= 0.5f && unisonSlot_ >= 0)
        commonCents += unisonDetuneCents(unisonSlot_, norm127(patch.unisonDetune));

    const int lfoMask = static_cast<int>(std::round(patch.lfoDest));
    const bool lfoToFreq = (lfoMask & 1) != 0;
    const bool lfoToFilter = (lfoMask & 2) != 0;
    const bool lfoToPw = (lfoMask & 4) != 0;

    const float pwMod = lfoToPw ? (mod.lfoPw * mdFactor * lfoDepth * 0.42f) : 0.0f;
    const float dutyA = std::clamp(pulseDuty(norm127(patch.oscAPulseWidth)) + pwMod, 0.04f, 0.96f);
    const float dutyB = std::clamp(pulseDuty(norm127(patch.oscBPulseWidth)) + pwMod, 0.04f, 0.96f);

    float centsA = commonCents + coarseCents(norm127(patch.oscAFreq)) + spreadAmt * (tol.pitchCents + drift_.getOsc1PitchDrift() * 100.0f) + (lfoToFreq ? lfoCents : 0.0f);
    float centsB = commonCents + coarseCents(norm127(patch.oscBFreq)) + fineBCents(norm127(patch.oscBFineFreq)) + spreadAmt * (-0.7f * tol.pitchCents + drift_.getOsc2PitchDrift() * 100.0f) + (lfoToFreq ? lfoCents : 0.0f);

    // Audio-rate Poly-Mod source from Osc B + Filter Env
    const bool sawB = patch.oscBSaw >= 0.5f, triB = patch.oscBTri >= 0.5f, rectB = patch.oscBRect >= 0.5f;
    const bool sawA = patch.oscASaw >= 0.5f, triA = patch.oscATri >= 0.5f, rectA = patch.oscARect >= 0.5f;

    const float incB = std::clamp(440.0f * std::exp2(centsB / 1200.0f), 5.0f, 0.45f * sr_) * dt_;
    bool wrapB = false;
    float wrapFracB = 0.0f;
    const float phBs = phB_;
    const float oscB = oscSample(phB_, incB, sawB, triB, rectB, dutyB, wrapB, wrapFracB);

    const float fVelMod = 1.0f - norm127(patch.filterVelocity) * (1.0f - vel_);
    const float pmU = norm127(patch.polyModOscB);
    const float pmOscB = std::clamp(pmU * (-0.19816f + pmU * (5.89233f + pmU * (-11.62466f + pmU * (10.51813f - 3.57456f * pmU)))), 0.0f, 1.013f);
    const float pmFiltAmt = std::pow(pmU, 1.25f);
    const float pmEnvAmt = (norm127(patch.polyModFilterEnv) - 0.5f) * 2.0f;
    const float triCore = (phBs < 0.5f) ? (1.0f - 4.0f * phBs) : (-3.0f + 4.0f * phBs);
    float pmW = 0.0f, pmSumF = 0.0f, pmSumA = 0.0f;
    if (sawB) { pmSumF += 1.5f * (2.03f + 0.56f * triCore); pmSumA += 1.5f * (0.697f + 0.24f * triCore); pmW += 1.5f; }
    if (triB) { pmSumF += 1.5f * 1.03f * (2.03f + 0.56f * triCore); pmSumA += 1.5f * 1.03f * (0.697f + 0.24f * triCore); pmW += 1.5f; }
    if (rectB) { const float q = (phBs < dutyB) ? 0.0f : 2.0f; pmSumF += 0.69f * q; pmSumA += 0.241f * q; pmW += 1.0f; }
    const float pmInvW = (pmW > 0.0f) ? (1.0f / pmW) : 0.0f;
    const float pmFiltSrc = pmSumF * pmInvW;
    const float pmFreqSrc = 1200.0f * pmSumA * pmInvW;
    if (patch.polyModDestFreqA >= 0.5f)
    {
        centsA += pmEnvAmt * 5963.7f * fe * fVelMod;
        centsA += pmOscB * pmFreqSrc;
    }

    const float incA = std::clamp(440.0f * std::exp2(centsA / 1200.0f), 5.0f, 0.45f * sr_) * dt_;
    bool wrapA = false;
    float wrapFracA = 0.0f;
    float oscA = oscSample(phA_, incA, sawA, triA, rectA, dutyA, wrapA, wrapFracA);
    if (patch.oscASync >= 0.5f && wrapB)
    {
        phA_ = std::clamp(wrapFracB, 0.0f, 1.0f) * incA;
        oscA = 0.5f * (oscAPrev_ + oscA);
    }
    oscAPrev_ = oscA;

    const float nzRaw = nextNoise();
    noiseState_ = flushDenorm(noiseState_ + rcNoise_ * (nzRaw - noiseState_));
    const float mix = mixerGain(norm127(patch.oscALevel)) * oscA
                    + mixerGain(norm127(patch.oscBLevel)) * oscB
                    + noiseGain(norm127(patch.noiseAmount)) * noiseState_;

    // Filter cutoff in octaves around knob law
    const float envOct = (norm127(patch.filterEnvAmount) - 0.5f) * 2.0f * 11.04f * fe * fVelMod;
    const int ktMode = std::clamp(static_cast<int>(std::round(patch.filterKeyTrack)), 0, 2);
    const float ktFactor = (ktMode == 2) ? 0.945f : (ktMode == 1 ? 0.47f : 0.0f);
    float modOct = envOct + ktFactor * ((pitch_ - 60.0f) / 12.0f);
    if (lfoToFilter)
        modOct += 4.5f * lfoCents / 1200.0f;
    modOct += 2.5f * norm127(patch.vcfAftertouch) * mod.aftertouch;
    if (spreadAmt > 0.0f)
        modOct += spreadAmt * drift_.getVcfCutoffDrift() * 0.08f;
    if (patch.polyModDestFilter >= 0.5f)
        modOct += pmFiltAmt * pmFiltSrc;

    const float baseCut = cutoffHz(norm127(patch.filterCutoff), cal.cutoffScale);
    const float voiceCut = baseCut * std::exp2(modOct) * (1.0f + spreadAmt * (tol.cutoffFactor - 1.0f));
    const float res01 = std::clamp(norm127(patch.filterResonance) * cal.resonanceScale * (1.0f + spreadAmt * (tol.resFactor - 1.0f)), 0.0f, 1.0f);

    const float filtered = vcf_.processSample(mix, voiceCut, res01);

    const float aVelMod = 1.0f - norm127(patch.ampVelocity) * (1.0f - std::pow(vel_, 1.15f));
    float vca = vcaCvSmooth_ * aVelMod * stealGain;
    vca *= (1.0f + norm127(patch.vcaAftertouch) * mod.aftertouch);

    const float mono = filtered * vca * 0.22f;
    const float pan = spreadAmt * tol.panOffset;
    outL = mono * (1.0f - 0.5f * pan);
    outR = mono * (1.0f + 0.5f * pan);
}

} // namespace abd::pro008::dsp
