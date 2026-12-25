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
    rcCv_ = 1.0f - std::exp(-static_cast<float>(kTwoPi) * 723.4f * dt_);
    vcaSmK_ = 1.0f - std::exp(-dt_ / 0.000665f);
    aslewK_ = 1.0f - std::exp(-dt_ / 0.03f);
    fslewK_ = 1.0f - std::exp(-dt_ / 0.015f);
    ringG_ = std::tan(static_cast<float>(kPi) * 1.2f * dt_);
    rcNoise_ = 1.0f - std::exp(-static_cast<float>(kTwoPi) * 11000.0f * dt_);
    rngState_ = 0x9E3779B97F4A7C15ULL * static_cast<uint64_t>(voiceIndex + 1);
    ampEnv_.setAttackStart(-0.02f);
    filtEnv_.setAttackStart(0.0f);
    vcf_.setSampleRate(sampleRate);
    drift_.setSampleRate(sr_);
    drift_.setDriftParams(0.22f, 0.18f, 0.15f);
    drift_.resetForNote(static_cast<float>(voiceIndex));
    reset();
}

void Pro008Voice::reset() noexcept
{
    note_ = -1; vel_ = 0.0f; velPow115_ = 0.0f; gate_ = false; age_ = 0; unisonSlot_ = -1;
    stealSec_ = 0.0f; pendNote_ = -1; pendVel_ = 0.0f; pendUnisonSlot_ = -1;
    pitch_ = 60.0f; pitchTarget_ = 60.0f; glideRate_ = 0.0f; timeOnSec_ = 0.0f; pitchCvInit_ = false;
    phA_ = 0.0f; phB_ = 0.25f; vcaCvSmooth_ = 0.0f; noiseState_ = 0.0f; oscAPrev_ = 0.0f;
    hpA_ = 0.0f; hpB_ = 0.0f;
    rngState_ = 0x9E3779B97F4A7C15ULL * static_cast<uint64_t>(voiceIndex_ + 1);
    cvF_ = cvFs_ = vcaSm_ = cvAs_ = rbp_ = rlp_ = 0.0f; cvFInit_ = false;
    ampEnv_.reset(); filtEnv_.reset(); vcf_.reset();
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
        cvFInit_ = false;
    }

    note_ = midiNote;
    vel_ = std::clamp(velocity01, 0.0f, 1.0f);
    velPow115_ = std::pow(vel_, 1.15f);
    gate_ = true;
    age_ = ageStamp;
    unisonSlot_ = unisonSlot;
    timeOnSec_ = 0.0f;
    pitchTarget_ = std::clamp(static_cast<float>(midiNote) + patch.transpose, 0.0f, 127.0f);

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

    const bool aExp = patch.ampEnvShape >= 0.5f, aSlow = patch.ampEnvSpeed >= 0.5f;
    const float aeRaw = ampEnv_.tick(
        dt_,
        mod.hasBlockCache ? mod.ampA : envAttackSec(norm127(patch.ampAttack), aSlow, aExp) * cal.envTimeScale,
        mod.hasBlockCache ? mod.ampD : envDecaySec(norm127(patch.ampDecay), aSlow, aExp) * cal.envTimeScale,
        mod.hasBlockCache ? mod.ampS : sustainLevel(norm127(patch.ampSustain)),
        mod.hasBlockCache ? mod.ampR : envReleaseSec(norm127(patch.ampRelease), aSlow, aExp) * cal.envTimeScale,
        aExp);
    const float aeCv = vcaCvChain(aeRaw, ampEnv_.stage() == Pro008Env::Stage::Attack);

    const bool fExp = patch.filterEnvShape >= 0.5f, fSlow = patch.filterEnvSpeed >= 0.5f;
    const float fe = filtEnv_.tick(
        dt_,
        mod.hasBlockCache ? mod.filtA : envAttackSec(norm127(patch.filterAttack), fSlow, fExp, true) * cal.envTimeScale,
        mod.hasBlockCache ? mod.filtD : envDecaySec(norm127(patch.filterDecay), fSlow, fExp, true) * cal.envTimeScale,
        mod.hasBlockCache ? mod.filtS : norm127(patch.filterSustain),
        mod.hasBlockCache ? mod.filtR : envReleaseSec(norm127(patch.filterRelease), fSlow, fExp, true) * cal.envTimeScale,
        fExp,
        false);

    const float mdSec = mod.hasBlockCache ? mod.mdSec : modDelaySec(norm127(patch.modDelay));
    float mdFactor = 1.0f;
    if (mdSec > 1.0e-4f)
        mdFactor = std::clamp((timeOnSec_ - 0.655f * mdSec) / (0.69f * mdSec), 0.0f, 1.0f);

    const float lfoSignal = (static_cast<int>(patch.lfoShape) == 4) ? mod.lfoNoise : mod.lfo;
    static constexpr float kMwAmt[4] = { 0.03f, 0.125f, 0.5f, 1.0f };
    const int mwAmtIdx = std::clamp(static_cast<int>(std::lround(patch.modWheelAmount)), 0, 3);
    const float mwLfo = (std::lround(patch.modWheelTarget) == 0) ? mod.modWheel * kMwAmt[mwAmtIdx] : 0.0f;
    const float lfoDepth = std::clamp(norm127(patch.lfoAmount) + norm127(patch.lfoAftertouch) * mod.aftertouch + mwLfo, 0.0f, 1.0f);
    const float lfoCents = lfoFreqCents(lfoDepth) * lfoSignal;

    const VoiceTolerance tol = voiceTolerance(voiceIndex_);
    const float spreadAmt = (patch.voiceSpread >= 0.5f) ? cal.dispersionScale : 0.0f;
    if (spreadAmt > 0.0f) drift_.nextSample();
    const float vintageAmt = norm127(patch.vintage);
    const float vintageXAmt = norm127(patch.vintageX);
    float vintageDetuneA = 0.0f, vintageDetuneB = 0.0f, vintageCutoff = 1.0f;
    vintageCharacter(rngState_, vintageAmt, vintageXAmt, vintageDetuneA, vintageDetuneB, vintageCutoff);

    const float pbSemis = (patch.pitchbendRange / 127.0f) * 12.0f;
    const int bt = std::clamp(static_cast<int>(std::lround(patch.bendTarget)), 0, 3);
    const int pc = ((static_cast<int>(std::lround(pitch_)) % 12) + 12) % 12;
    float commonCents = (pitch_ - 69.0f) * 100.0f + mod.vibratoCents * mdFactor + ((bt == 1) ? mod.pitchBendNorm * pbSemis * 100.0f : 0.0f);
    commonCents += patch.tunePerNoteCents[static_cast<std::size_t>(pc)] + (norm127(patch.masterTune) - 0.5f) * 100.0f;
    if (patch.unison >= 0.5f && unisonSlot_ >= 0)
        commonCents += unisonDetuneCents(unisonSlot_, norm127(patch.unisonDetune));

    // lfoDest 0..127: bits 1/2/4/8/16 enrutan; bit 64 (VCA) se conserva como dato sin ruta (fw 1.4.6, fixups8).
    const int lfoDestRaw = std::clamp(static_cast<int>(std::lround(patch.lfoDest)), 0, 127);
    const int lfoMask = lfoDestRaw & 31;
    const int oscT = std::clamp(static_cast<int>(std::lround(patch.lfoOscTarget)), 0, 2);
    // Bits 8/16 are authoritative. Legacy lfoOscTarget only fills them when both are unset (1=A, 2=B);
    // A+B (no target bits, as sent by CC74=64 with CC59=0) modulates both oscillators (fixups5/8).
    const int oscBits = (lfoMask & 24) != 0 ? (lfoMask & 24) : (oscT == 1 ? 8 : (oscT == 2 ? 16 : 24));
    const bool lf = (lfoMask & 1) != 0;
    const bool lfoToFreqA = lf && ((oscBits & 8) != 0), lfoToFreqB = lf && ((oscBits & 16) != 0);
    const bool lfoToFilter = (lfoMask & 2) != 0, lfoToPw = (lfoMask & 4) != 0;

    const float pwMod = lfoToPw ? (mod.lfoPw * lfoPwDepth(lfoDepth)) : 0.0f;
    const float dutyA = std::clamp((mod.hasBlockCache ? mod.baseDutyA : pulseDuty(norm127(patch.oscAPulseWidth))) + pwMod, 0.08f, 0.91f);
    const float dutyB = std::clamp((mod.hasBlockCache ? mod.baseDutyB : pulseDuty(norm127(patch.oscBPulseWidth), true)) + pwMod, 0.08f, 0.91f);

    float centsA = commonCents + (mod.hasBlockCache ? mod.oscACents : oscFreqCents(static_cast<int>(std::lround(patch.oscAFreqMode)), norm127(patch.oscAFreq))) + spreadAmt * (tol.pitchCents + drift_.getOsc1PitchDrift() * 100.0f) + (lfoToFreqA ? lfoCents : 0.0f) + vintageDetuneA;
    float centsB = commonCents + (mod.hasBlockCache ? mod.oscBCents : oscFreqCents(static_cast<int>(std::lround(patch.oscBFreqMode)), norm127(patch.oscBFreq)) + fineBCents(norm127(patch.oscBFineFreq))) + spreadAmt * (-0.7f * tol.pitchCents + drift_.getOsc2PitchDrift() * 100.0f) + (lfoToFreqB ? lfoCents : 0.0f) + vintageDetuneB;
    if (!pitchCvInit_) { pitchCvA_ = centsA; pitchCvB_ = centsB; pitchCvInit_ = true; }
    pitchCvA_ = flushDenorm(pitchCvA_ + rcCv_ * (centsA - pitchCvA_));
    pitchCvB_ = flushDenorm(pitchCvB_ + rcCv_ * (centsB - pitchCvB_));
    centsA = pitchCvA_; centsB = pitchCvB_;

    // Osc B first (its advanced phase feeds poly-mod, removing the 1-sample audio-rate lag).
    const bool sawB = patch.oscBSaw >= 0.5f, triB = patch.oscBTri >= 0.5f, rectB = patch.oscBRect >= 0.5f;
    const float incB = std::clamp(440.0f * std::exp2(centsB / 1200.0f), 5.0f, 0.45f * sr_) * dt_;
    const float fhzB = incB / dt_;
    bool wrapB = false; float wrapFracB = 0.0f;
    const float oscB = renderOscB(phB_, incB, fhzB, sawB, triB, rectB, dutyB, wrapB, wrapFracB);

    // Poly-mod from the advanced Osc B phase.
    const bool sawA = patch.oscASaw >= 0.5f, triA = patch.oscATri >= 0.5f, rectA = patch.oscARect >= 0.5f;
    const float fVelMod = 1.0f - norm127(patch.filterVelocity) * (1.0f - vel_);
    const float pmU = mod.hasBlockCache ? mod.pmU : norm127(patch.polyModOscB);
    const float pmOscB = mod.hasBlockCache ? mod.pmOscB : std::clamp(pmU * (-0.19816f + pmU * (5.89233f + pmU * (-11.62466f + pmU * (10.51813f - 3.57456f * pmU)))), 0.0f, 1.013f);
    const float pmFiltAmt = mod.hasBlockCache ? mod.pmFiltAmt : std::pow(pmU, 1.25f);
    const float pmEnvAmt = mod.hasBlockCache ? mod.pmEnvAmt : (norm127(patch.polyModFilterEnv) - 0.5f) * 2.0f;
    float pmFreqSrc = 0.0f, pmFiltSrc = 0.0f;
    polyModSources(phB_, sawB, triB, rectB, dutyB, pmU, pmFreqSrc, pmFiltSrc);
    if (patch.polyModDestFreqA >= 0.5f)
    {
        centsA += pmEnvAmt * 2880.0f * fe * fVelMod;
        centsA += pmOscB * pmFreqSrc;
    }

    // Osc A (with hard sync against Osc B wrap).
    const float incA = std::clamp(440.0f * std::exp2(centsA / 1200.0f), 5.0f, 0.45f * sr_) * dt_;
    const float fhzA = incA / dt_;
    const float oscA = renderOscA(phA_, incA, fhzA, sawA, triA, rectA, dutyA,
                                  patch.oscASync >= 0.5f, wrapB, wrapFracB, oscAPrev_);

    // Mix stage: per-VCO 6 Hz HP, single mixerGain, noise independent of vintage/spread.
    const float mix = mixStage(oscA, oscB,
                               norm127(patch.oscALevel), norm127(patch.oscBLevel),
                               norm127(patch.noiseAmount), hpA_, hpB_, noiseState_, rngState_, sr_);

    // Filter cutoff in octaves around knob law: bipolar Filter Env Amount, no dead zone.
    // Measured self-osc excursion: -4.83 oct (u=0) .. +5.15 oct (u=1), 0 at u=0.5.
    const float envOct = (mod.hasBlockCache ? mod.fenvScale : [&]() { const float u = norm127(patch.filterEnvAmount) - 0.5f; return u * 2.0f * (u < 0.0f ? 4.83f : 5.15f); }()) * fe * fVelMod;
    const float ktFactor = mod.hasBlockCache ? mod.ktFactor : [&]() { const int m = std::clamp(static_cast<int>(std::round(patch.filterKeyTrack)), 0, 2); return (m == 2) ? 0.981f : (m == 1 ? 0.498f : 0.0f); }();
    const float kbdRef = mod.hasBlockCache ? mod.kbdRef : (24.0f + 12.0f * std::clamp(std::round(patch.filterKeyTrackRef), 0.0f, 5.0f));
    float cvOct = envOct + ktFactor * ((pitch_ - kbdRef) / 12.0f);
    if (lfoToFilter) cvOct += lfoFilterOct(lfoDepth) * lfoSignal;
    if (bt == 2) cvOct += 0.93f * mod.pitchBendNorm * (pbSemis / 12.0f);
    const float vcfAtSign = (patch.vcfAftertouchPolarity >= 0.5f) ? -1.0f : 1.0f;
    cvOct += vcfAtSign * 11.938f * norm127(patch.vcfAftertouch) * mod.aftertouch;
    if (spreadAmt > 0.0f) cvOct += spreadAmt * drift_.getVcfCutoffDrift() * 0.08f;
    const float cvFiltered = filterCv(cvOct);
    // Review (Pro-800 fw 1.4.6): the Poly-Mod Filter destination reacts only to Osc B (campaign
    // lut_pm_fenv_vcf_* is flat for CC26 0..65535; lut_pm_oscb_vcf_* follows CC27). Filter Env
    // reaches the VCF only through filterEnvAmount, as in the Prophet-5 P-MOD FILT switch.
    const float pmOct = (patch.polyModDestFilter >= 0.5f) ? (pmFiltAmt * pmFiltSrc) : 0.0f;
    const float baseCut = mod.hasBlockCache ? mod.baseCut : cutoffHz(norm127(patch.filterCutoff), cal.cutoffScale);
    const float voiceCut = baseCut * std::exp2(cvFiltered + pmOct) * (1.0f + spreadAmt * (tol.cutoffFactor - 1.0f)) * vintageCutoff;
    const float res01 = std::clamp(norm127(patch.filterResonance) * cal.resonanceScale * (1.0f + spreadAmt * (tol.resFactor - 1.0f)), 0.0f, 1.0f);

    const float filtered = vcf_.processSample(mix, voiceCut, res01);

    const float aVelMod = 1.0f - norm127(patch.ampVelocity) * (1.0f - velPow115_);
    float vca = aeCv * aVelMod * stealGain;
    const float vcaAtAmt = norm127(patch.vcaAftertouch) * mod.aftertouch;
    vca *= (patch.vcaAftertouchPolarity >= 0.5f) ? std::max(0.0f, 1.0f - vcaAtAmt) : (1.0f + vcaAtAmt);
    if (bt == 3) vca *= std::max(0.0f, 1.0f + mod.pitchBendNorm);

    const float mono = filtered * vca * 0.22f;
    const float pan = spreadAmt * tol.panOffset;
    outL = mono * (1.0f - 0.5f * pan);
    outR = mono * (1.0f + 0.5f * pan);
}

} // namespace abd::pro008::dsp
