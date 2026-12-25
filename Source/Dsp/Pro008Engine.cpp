#include "Pro008Engine.h"
#include "Pro008VoiceUtils.h"

#include <algorithm>
#include <cmath>

namespace abd::pro008::dsp
{

void Pro008Engine::prepare(double sampleRate, int /*maxBlockSize*/) noexcept
{
    sr_ = std::max(sampleRate, 8000.0);
    dt_ = static_cast<float>(1.0 / sr_);
    dcAlpha_ = 1.0f / (1.0f + static_cast<float>(kTwoPi) * 10.0f * dt_);
    rcLfoPw_ = 1.0f - std::exp(-static_cast<float>(kTwoPi) * 14.0f * dt_);
    rcLfoNoise_ = 1.0f - std::exp(-static_cast<float>(kTwoPi) * 40.0f * dt_);
    // One-pole noise LFO normalized to PRO8-main's target sd 0.36 at any sample rate.
    // Uniform [-1, 1] has sd 1/sqrt(3); the filtered output has sd sqrt(rc / (2 - rc)).
    static constexpr float kLfoNoiseSd = 0.36f;
    static constexpr float kUniformSd = 0.577350269f;
    lfoNoiseScale_ = kLfoNoiseSd / kUniformSd / std::sqrt(rcLfoNoise_ / (2.0f - rcLfoNoise_));
    osSr_ = os2x_ ? sr_ * 2.0 : sr_;
    osDt_ = static_cast<float>(1.0 / osSr_);
    for (int i = 0; i < kNumVoices; ++i)
        voices_[i].prepare(osSr_, i);
    os_.prepare(sr_);
    reset();
}

void Pro008Engine::reset() noexcept
{
    allNotesOff();
    rrIndex_ = 0;
    clockAge_ = 0;
    lastPitch_ = -1.0f;
    midiState_.reset();
    pitchBend_ = 0.0f;
    aftertouch_ = 0.0f;
    lfoPhase_ = 0.0f;
    lfoRand_ = 0.0f;
    vibPhase_ = 0.0f;
    lfoNoise_ = 0.0f;
    lfoPwSmooth_ = 0.0f;
    globalRng_ = 0x123456789ABCDEF1ULL;
    dcX1L_ = dcY1L_ = dcX1R_ = dcY1R_ = 0.0f;
    for (auto& v : voices_) v.reset();
    os_.reset();
    arp_.prepare(sr_);
    arp_.setRandomSeed(0x00800800u);
    // Keep custom arp mask/latch/keySync; force syncArpConfig() to re-apply patch fields.
    lastPatchArpMode_ = -1;
    lastPatchArpOct_ = -1; lastPatchArpDiv_ = -1; lastPatchArpGate_ = -1.0f; lastPatchArpSwing_ = -1.0f;
    arpWasEnabled_ = false;
    activeVoices_.store(0, std::memory_order_relaxed);
    peakL_.store(0.0f, std::memory_order_relaxed);
    peakR_.store(0.0f, std::memory_order_relaxed);
}

float Pro008Engine::nextGlobalRng() noexcept
{
    globalRng_ ^= globalRng_ >> 12;
    globalRng_ ^= globalRng_ << 25;
    globalRng_ ^= globalRng_ >> 27;
    const uint64_t v = globalRng_ * 2685821657736338717ULL;
    return static_cast<float>((v >> 11) & 0xFFFFFFFFFFFFULL) * (2.0f / 281474976710656.0f) - 1.0f;
}

void Pro008Engine::stepGlobalMod(float& outLfo, float& outLfoNoise, float& outLfoPw, float& outVibCents) noexcept
{
    static constexpr double kLfoBeats[11] = { 16.0, 8.0, 4.0, 2.0, 1.0, 0.75, 0.5, 1.0 / 3.0, 0.25, 1.0 / 6.0, 0.125 };
    const int lfoDiv = std::clamp(static_cast<int>(std::lround(patch_.lfoDiv)), 0, 10);
    const float fLfo = (patch_.lfoSync >= 0.5f)
        ? static_cast<float>(bpm_ / 60.0 / kLfoBeats[lfoDiv])
        : lfoHz(norm127(patch_.lfoFreq), patch_.lfoRange >= 0.5f);
    const int shape = std::clamp(static_cast<int>(std::round(patch_.lfoShape)), 0, 5);
    const float p = lfoPhase_;
    switch (shape)
    {
    case 0: outLfo = (p < 0.5f) ? 1.0f : -1.0f; break;
    case 1: outLfo = (p < 0.5f) ? (4.0f * p - 1.0f) : (3.0f - 4.0f * p); break;
    case 2: outLfo = lfoRand_; break;
    case 3: outLfo = std::sin(static_cast<float>(kTwoPi) * p); break;
    case 5: outLfo = 2.0f * p - 1.0f; break;
    default: outLfo = 0.0f; break;
    }

    const int prevHalf = static_cast<int>(lfoPhase_ * 2.0f);
    lfoPhase_ += fLfo * dt_;
    if (lfoPhase_ >= 1.0f) lfoPhase_ -= 1.0f;
    if (static_cast<int>(lfoPhase_ * 2.0f) != prevHalf)
        lfoRand_ = nextGlobalRng();

    lfoNoise_ = flushDenorm(lfoNoise_ + rcLfoNoise_ * (nextGlobalRng() * lfoNoiseScale_ - lfoNoise_));
    outLfoNoise = lfoNoise_;
    lfoPwSmooth_ = flushDenorm(lfoPwSmooth_ + rcLfoPw_ * (((shape == 4) ? lfoNoise_ : outLfo) - lfoPwSmooth_));
    outLfoPw = lfoPwSmooth_;

    const float fVib = vibHz(norm127(patch_.vibratoSpeed));
    const float vt = (vibPhase_ < 0.5f) ? (4.0f * vibPhase_ - 1.0f) : (3.0f - 4.0f * vibPhase_);
    vibPhase_ += fVib * dt_;
    if (vibPhase_ >= 1.0f) vibPhase_ -= 1.0f;
    const float wheel = norm127(patch_.modWheel);
    const bool wheelToVib = std::lround(patch_.modWheelTarget) == 1;
    outVibCents = vt * vibratoDepthCents(norm127(patch_.vibratoAmount)) * (wheelToVib ? wheel : 1.0f);
}

void Pro008Engine::renderSamples(float* outL, float* right, int start, int count, float vol, float& pkL, float& pkR) noexcept
{
    const float panNorm = std::clamp((patch_.masterPan - 64.0f) / 64.0f, -1.0f, 1.0f);
    const bool centerPan = std::fabs(panNorm) < 1.0e-5f;
    const float panAng = (panNorm + 1.0f) * 0.7853981633974483f;
    const float panL = centerPan ? 1.0f : std::cos(panAng) * 1.41421356237f;
    const float panR = centerPan ? 1.0f : std::sin(panAng) * 1.41421356237f;

    const int internalCount = os2x_ ? 2 * count : count;
    // Libera inmediatamente cualquier voz cuya bit de voiceMask esté en 0 mientras suena.
    const float voiceMask = patch_.voiceMask;
    for (auto& v : voices_)
        if (v.isGateOpen() && !voiceMaskEnabled(voiceMask, static_cast<int>(&v - &voices_[0]))) v.releaseNote();

    int outIdx = start;
    VoiceModInputs mod{};
    {
        const bool aExp = patch_.ampEnvShape >= 0.5f, aSlow = patch_.ampEnvSpeed >= 0.5f;
        const bool fExp = patch_.filterEnvShape >= 0.5f, fSlow = patch_.filterEnvSpeed >= 0.5f;
        mod.hasBlockCache = true;
        mod.ampA = envAttackSec(norm127(patch_.ampAttack), aSlow, aExp) * cal_.envTimeScale;
        mod.ampD = envDecaySec(norm127(patch_.ampDecay), aSlow, aExp) * cal_.envTimeScale;
        mod.ampS = sustainLevel(norm127(patch_.ampSustain));
        mod.ampR = envReleaseSec(norm127(patch_.ampRelease), aSlow, aExp) * cal_.envTimeScale;
        mod.filtA = envAttackSec(norm127(patch_.filterAttack), fSlow, fExp, true) * cal_.envTimeScale;
        mod.filtD = envDecaySec(norm127(patch_.filterDecay), fSlow, fExp, true) * cal_.envTimeScale;
        mod.filtS = norm127(patch_.filterSustain);
        mod.filtR = envReleaseSec(norm127(patch_.filterRelease), fSlow, fExp, true) * cal_.envTimeScale;
        mod.mdSec = modDelaySec(norm127(patch_.modDelay));
        mod.baseDutyA = pulseDuty(norm127(patch_.oscAPulseWidth));
        mod.baseDutyB = pulseDuty(norm127(patch_.oscBPulseWidth), true);
        mod.oscACents = oscFreqCents(static_cast<int>(std::lround(patch_.oscAFreqMode)), norm127(patch_.oscAFreq));
        mod.oscBCents = oscFreqCents(static_cast<int>(std::lround(patch_.oscBFreqMode)), norm127(patch_.oscBFreq)) + fineBCents(norm127(patch_.oscBFineFreq));
        mod.pmU = norm127(patch_.polyModOscB);
        mod.pmOscB = std::clamp(mod.pmU * (-0.19816f + mod.pmU * (5.89233f + mod.pmU * (-11.62466f + mod.pmU * (10.51813f - 3.57456f * mod.pmU)))), 0.0f, 1.013f);
        mod.pmFiltAmt = std::pow(mod.pmU, 1.25f);
        mod.pmEnvAmt = (norm127(patch_.polyModFilterEnv) - 0.5f) * 2.0f;
        mod.baseCut = cutoffHz(norm127(patch_.filterCutoff), cal_.cutoffScale);
        const float fenvU = norm127(patch_.filterEnvAmount) - 0.5f;
        mod.fenvScale = fenvU * 2.0f * (fenvU < 0.0f ? 4.83f : 5.15f);
        const int ktMode = std::clamp(static_cast<int>(std::round(patch_.filterKeyTrack)), 0, 2);
        mod.ktFactor = (ktMode == 2) ? 0.981f : (ktMode == 1 ? 0.498f : 0.0f);
        mod.kbdRef = 24.0f + 12.0f * std::clamp(std::round(patch_.filterKeyTrackRef), 0.0f, 5.0f);
    }
    for (int is = 0; is < internalCount; ++is)
    {
        if (!os2x_ || (is % 2 == 0))
        {
            stepGlobalMod(mod.lfo, mod.lfoNoise, mod.lfoPw, mod.vibratoCents);
            mod.pitchBendNorm = pitchBend_;
            mod.modWheel = norm127(patch_.modWheel);
            mod.aftertouch = aftertouch_;
        }

        float sumL = 0.0f, sumR = 0.0f;
        for (auto& v : voices_)
        {
            if (v.isActive())
            {
                float vL = 0.0f, vR = 0.0f;
                v.renderSample(patch_, cal_, mod, vL, vR);
                sumL += vL;
                sumR += vR;
            }
        }

        const float yL = sumL * panL * vol;
        const float yR = sumR * panR * vol;
        float oL = yL, oR = yR;
        bool emitted = true;
        if (os2x_)
        {
            emitted = os_.pushStereo(yL, yR, oL, oR);
            if (!emitted) continue; // wait for the second sample of the pair
        }

        const float y2L = flushDenorm(dcAlpha_ * (dcY1L_ + oL - dcX1L_));
        dcX1L_ = oL; dcY1L_ = y2L;
        const float y2R = flushDenorm(dcAlpha_ * (dcY1R_ + oR - dcX1R_));
        dcX1R_ = oR; dcY1R_ = y2R;

        const float finalL = fastTanh(y2L);
        const float finalR = fastTanh(y2R);
        outL[outIdx] = std::isfinite(finalL) ? finalL : 0.0f;
        right[outIdx] = std::isfinite(finalR) ? finalR : 0.0f;
        pkL = std::max(pkL, std::fabs(outL[outIdx]));
        pkR = std::max(pkR, std::fabs(right[outIdx]));
        ++outIdx;
    }
}

void Pro008Engine::renderBlock(float* outL, float* outR, int numSamples) noexcept
{
    if (!outL || numSamples <= 0) return;
    float* right = outR ? outR : outL;
    const float vol = norm127(patch_.mainVolume);
    float pkL = 0.0f;
    float pkR = 0.0f;

    syncArpConfig();

    abd::synth::GrooveArpeggiator::NoteEvent evs[64];
    int evCount = 0;
    if (arp_.isActive() || arp_.hasSoundingNotes() || arpWasEnabled_)
    {
        arp_.setTransposeSemitones(static_cast<int>(patch_.transpose));
        arp_.generate(numSamples, [&](const abd::synth::GrooveArpeggiator::NoteEvent& ev)
        {
            if (evCount < 64) evs[evCount++] = ev;
        });
    }

    if (evCount > 1)
    {
        std::sort(evs, evs + evCount, [](const auto& a, const auto& b)
        {
            return a.sampleOffset < b.sampleOffset;
        });
    }

    int cursor = 0;
    for (int i = 0; i < evCount; ++i)
    {
        const int target = std::clamp(evs[i].sampleOffset, cursor, numSamples);
        if (target > cursor)
        {
            renderSamples(outL, right, cursor, target - cursor, vol, pkL, pkR);
            cursor = target;
        }
        if (evs[i].isNoteOn) triggerVoiceNoteOn(evs[i].note, evs[i].velocity);
        else triggerVoiceNoteOff(evs[i].note);
    }

    if (cursor < numSamples)
        renderSamples(outL, right, cursor, numSamples - cursor, vol, pkL, pkR);

    int act = 0;
    for (const auto& v : voices_) if (v.isActive()) ++act;
    activeVoices_.store(act, std::memory_order_relaxed);
    peakL_.store(pkL, std::memory_order_relaxed);
    peakR_.store(pkR, std::memory_order_relaxed);
}

bool Pro008Engine::isIdle() const noexcept
{
    for (const auto& v : voices_) if (v.isActive()) return false;
    return true;
}

} // namespace abd::pro008::dsp
