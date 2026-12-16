#include "Pro008Engine.h"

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
    for (int i = 0; i < kNumVoices; ++i)
        voices_[i].prepare(sr_, i);
    arp_.prepare(sr_);
    arp_.setRandomSeed(0x00800800u);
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
    arp_.prepare(sr_);
    arp_.setRandomSeed(0x00800800u);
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
    const float fLfo = lfoHz(norm127(patch_.lfoFreq), patch_.lfoRange >= 0.5f);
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

    lfoNoise_ = flushDenorm(lfoNoise_ + rcLfoNoise_ * (nextGlobalRng() - lfoNoise_));
    outLfoNoise = lfoNoise_;
    lfoPwSmooth_ = flushDenorm(lfoPwSmooth_ + rcLfoPw_ * (((shape == 4) ? lfoNoise_ : outLfo) - lfoPwSmooth_));
    outLfoPw = lfoPwSmooth_;

    const float fVib = vibHz(norm127(patch_.vibratoSpeed));
    const float vt = (vibPhase_ < 0.5f) ? (4.0f * vibPhase_ - 1.0f) : (3.0f - 4.0f * vibPhase_);
    vibPhase_ += fVib * dt_;
    if (vibPhase_ >= 1.0f) vibPhase_ -= 1.0f;
    outVibCents = vt * 700.0f * norm127(patch_.vibratoAmount);
}

void Pro008Engine::renderSamples(float* outL, float* right, int start, int count, float vol, float& pkL, float& pkR) noexcept
{
    for (int s = start; s < start + count; ++s)
    {
        VoiceModInputs mod{};
        stepGlobalMod(mod.lfo, mod.lfoNoise, mod.lfoPw, mod.vibratoCents);
        mod.pitchBendNorm = pitchBend_;
        mod.modWheel = norm127(patch_.modWheel);
        mod.aftertouch = aftertouch_;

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

        const float yL = flushDenorm(dcAlpha_ * (dcY1L_ + sumL - dcX1L_));
        dcX1L_ = sumL; dcY1L_ = yL;
        const float yR = flushDenorm(dcAlpha_ * (dcY1R_ + sumR - dcX1R_));
        dcX1R_ = sumR; dcY1R_ = yR;

        const float finalL = fastTanh(yL * vol);
        const float finalR = fastTanh(yR * vol);
        outL[s] = std::isfinite(finalL) ? finalL : 0.0f;
        right[s] = std::isfinite(finalR) ? finalR : 0.0f;
        pkL = std::max(pkL, std::fabs(outL[s]));
        pkR = std::max(pkR, std::fabs(right[s]));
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

    abd::synth::Arpeggiator::NoteEvent evs[64];
    int evCount = 0;
    if (arp_.isActive() || arpWasEnabled_)
    {
        arp_.generate(numSamples, [&](const abd::synth::Arpeggiator::NoteEvent& ev)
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
