#pragma once
// Pro008MidiRouter.h — Unified bidirectional router: Registry <-> CC (7/14-bit) <-> NRPN <-> Pro008Patch.

#include "Generated/ParameterRegistry.gen.h"
#include "Pro008MidiMap.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace abd::pro008::dsp
{

struct Pro008MidiRouterState
{
    Pro008MidiCcState cc{};
    int nrpnMsb{-1};
    int nrpnLsb{-1};
    int dataMsb{-1};

    void reset() noexcept
    {
        cc.reset();
        nrpnMsb = -1;
        nrpnLsb = -1;
        dataMsb = -1;
    }
};

inline constexpr std::array<float Pro008Patch::*, ABDPro008::Registry::kParameterCount> kPatchMembers{{
    &Pro008Patch::oscAFreq, &Pro008Patch::oscALevel, &Pro008Patch::oscAPulseWidth,
    &Pro008Patch::oscBFreq, &Pro008Patch::oscBLevel, &Pro008Patch::oscBPulseWidth,
    &Pro008Patch::oscBFineFreq, &Pro008Patch::unisonDetune, &Pro008Patch::noiseAmount,
    &Pro008Patch::oscASaw, &Pro008Patch::oscATri, &Pro008Patch::oscARect,
    &Pro008Patch::oscBSaw, &Pro008Patch::oscBTri, &Pro008Patch::oscBRect,
    &Pro008Patch::oscASync, &Pro008Patch::unison,
    &Pro008Patch::filterCutoff, &Pro008Patch::filterResonance, &Pro008Patch::filterEnvAmount,
    &Pro008Patch::filterRelease, &Pro008Patch::filterSustain, &Pro008Patch::filterDecay,
    &Pro008Patch::filterAttack, &Pro008Patch::vcfAftertouch, &Pro008Patch::filterKeyTrack,
    &Pro008Patch::filterEnvShape, &Pro008Patch::filterEnvSpeed,
    &Pro008Patch::ampRelease, &Pro008Patch::ampSustain, &Pro008Patch::ampDecay,
    &Pro008Patch::ampAttack, &Pro008Patch::ampEnvShape, &Pro008Patch::ampEnvSpeed,
    &Pro008Patch::polyModFilterEnv, &Pro008Patch::polyModOscB, &Pro008Patch::modDelay,
    &Pro008Patch::polyModDestFreqA, &Pro008Patch::polyModDestFilter,
    &Pro008Patch::lfoFreq, &Pro008Patch::lfoAmount, &Pro008Patch::vibratoSpeed,
    &Pro008Patch::vibratoAmount, &Pro008Patch::lfoAftertouch, &Pro008Patch::lfoShape,
    &Pro008Patch::lfoRange, &Pro008Patch::lfoDest,
    &Pro008Patch::glideAmount, &Pro008Patch::glideMode, &Pro008Patch::ampVelocity,
    &Pro008Patch::filterVelocity, &Pro008Patch::vcaAftertouch, &Pro008Patch::pitchbendRange,
    &Pro008Patch::modWheel, &Pro008Patch::masterTune, &Pro008Patch::mainVolume,
    &Pro008Patch::arpMode, &Pro008Patch::voiceSpread, &Pro008Patch::masterPan,
    &Pro008Patch::oscAFreqMode, &Pro008Patch::oscBFreqMode,
    &Pro008Patch::modWheelAmount, &Pro008Patch::modWheelTarget,
    &Pro008Patch::lfoSync, &Pro008Patch::lfoDiv,
    &Pro008Patch::arpOctaves, &Pro008Patch::arpDiv, &Pro008Patch::arpSwing, &Pro008Patch::arpGate,
    &Pro008Patch::bendTarget, &Pro008Patch::lfoOscTarget, &Pro008Patch::monoMode, &Pro008Patch::polyUnison,
    &Pro008Patch::unisonVoices, &Pro008Patch::filterKeyTrackRef,
    &Pro008Patch::vintage, &Pro008Patch::vintageX, &Pro008Patch::voicePriority,
    &Pro008Patch::transpose, &Pro008Patch::voiceMask,
    &Pro008Patch::vcfAftertouchPolarity, &Pro008Patch::vcaAftertouchPolarity,
    &Pro008Patch::syncSource,
}};

static_assert(kPatchMembers.size() == ABDPro008::Registry::kParameterCount,
              "kPatchMembers must stay 1:1 with ABDPro008::Registry::kParameters");

inline bool setPatchParamByIndex(Pro008Patch& patch, std::size_t idx, float plain) noexcept
{
    if (idx >= ABDPro008::Registry::kParameterCount || !std::isfinite(plain)) return false;
    const auto& spec = ABDPro008::Registry::kParameters[idx];
    float v = std::clamp(plain, spec.minValue, spec.maxValue);
    if (spec.isDiscrete) v = std::clamp(std::round(v), spec.minValue, spec.maxValue);
    patch.*(kPatchMembers[idx]) = v;
    return true;
}

[[nodiscard]] inline float getPatchParamByIndex(const Pro008Patch& patch, std::size_t idx) noexcept
{
    if (idx >= ABDPro008::Registry::kParameterCount) return 0.0f;
    return patch.*(kPatchMembers[idx]);
}

[[nodiscard]] inline std::uint8_t coarseCcToFine(std::uint8_t cc) noexcept
{
    if (cc >= 8 && cc <= 23) return static_cast<std::uint8_t>(cc + 72);
    if (cc >= 24 && cc <= 37) return static_cast<std::uint8_t>(cc + 76);
    if (cc >= 39 && cc <= 42) return static_cast<std::uint8_t>(cc + 75);
    return 0;
}

inline void applyNrpnValue(Pro008Patch& patch, int nrpnIdx, int raw14) noexcept
{
    if (nrpnIdx < 0 || static_cast<std::size_t>(nrpnIdx) >= ABDPro008::Registry::kParameterCount) return;
    const auto& spec = ABDPro008::Registry::kParameters[static_cast<std::size_t>(nrpnIdx)];
    const float u = static_cast<float>(std::clamp(raw14, 0, 16383)) / 16383.0f;
    const float plain = spec.minValue + u * (spec.maxValue - spec.minValue);
    (void)setPatchParamByIndex(patch, static_cast<std::size_t>(nrpnIdx), plain);
}

inline void applyMidiCcOrNrpn(Pro008Patch& patch, Pro008MidiRouterState& state,
                                std::uint8_t cc, std::uint8_t value) noexcept
{
    const std::uint8_t val = value & 0x7Fu;
    if (cc == 99) { state.nrpnMsb = val; return; }
    if (cc == 98) { state.nrpnLsb = val; return; }
    if (cc == 6)
    {
        state.dataMsb = val;
        if (state.nrpnMsb >= 0 && state.nrpnLsb >= 0)
            applyNrpnValue(patch, (state.nrpnMsb << 7) | state.nrpnLsb, val << 7);
        return;
    }
    if (cc == 38)
    {
        if (state.nrpnMsb >= 0 && state.nrpnLsb >= 0 && state.dataMsb >= 0)
            applyNrpnValue(patch, (state.nrpnMsb << 7) | state.nrpnLsb, (state.dataMsb << 7) | val);
        return;
    }
    applyPatchMidiCc(patch, state.cc, cc, val);
}

inline std::size_t encodeParamToMidi(std::uint32_t idx, float plain, std::uint8_t ch0To15,
                                     bool preferNrpn, std::uint8_t outMsgs[][3], std::size_t maxMsgs) noexcept
{
    if (idx >= ABDPro008::Registry::kParameterCount || !outMsgs || maxMsgs == 0) return 0;
    const auto& spec = ABDPro008::Registry::kParameters[idx];
    const std::uint8_t st = static_cast<std::uint8_t>(0xB0u | (ch0To15 & 0x0Fu));
    const float span = std::max(1.0e-6f, spec.maxValue - spec.minValue);
    const float u = std::clamp((plain - spec.minValue) / span, 0.0f, 1.0f);

    if (preferNrpn || spec.cc < 0)
    {
        if (maxMsgs < 4) return 0;
        const int v14 = std::clamp(static_cast<int>(std::lround(u * 16383.0f)), 0, 16383);
        outMsgs[0][0] = st; outMsgs[0][1] = 99; outMsgs[0][2] = static_cast<std::uint8_t>((idx >> 7) & 0x7Fu);
        outMsgs[1][0] = st; outMsgs[1][1] = 98; outMsgs[1][2] = static_cast<std::uint8_t>(idx & 0x7Fu);
        outMsgs[2][0] = st; outMsgs[2][1] = 6;  outMsgs[2][2] = static_cast<std::uint8_t>((v14 >> 7) & 0x7Fu);
        outMsgs[3][0] = st; outMsgs[3][1] = 38; outMsgs[3][2] = static_cast<std::uint8_t>(v14 & 0x7Fu);
        return 4;
    }

    const std::uint8_t cc = static_cast<std::uint8_t>(spec.cc & 0x7F);
    if (spec.isDiscrete)
    {
        const int iv = std::clamp(static_cast<int>(std::lround(plain)), static_cast<int>(spec.minValue), static_cast<int>(spec.maxValue));
        std::uint8_t wireVal = static_cast<std::uint8_t>(iv >= 1 ? 64 : 0);
        if (cc == 57) wireVal = static_cast<std::uint8_t>(std::min(iv * 22 + 10, 127));
        else if (cc == 59) wireVal = static_cast<std::uint8_t>(iv & 7);
        else if (cc == 60) wireVal = static_cast<std::uint8_t>(iv == 2 ? 96 : (iv == 1 ? 48 : 0));
        else if (cc == 73) wireVal = static_cast<std::uint8_t>(std::min(iv * 18 + 8, 127));
        outMsgs[0][0] = st; outMsgs[0][1] = cc; outMsgs[0][2] = wireVal;
        return 1;
    }

    const int v14 = std::clamp(static_cast<int>(std::lround(u * 16383.0f)), 0, 16383);
    outMsgs[0][0] = st; outMsgs[0][1] = cc; outMsgs[0][2] = static_cast<std::uint8_t>((v14 >> 7) & 0x7Fu);
    const std::uint8_t fineCc = coarseCcToFine(cc);
    if (fineCc >= 80 && maxMsgs >= 2)
    {
        outMsgs[1][0] = st; outMsgs[1][1] = fineCc; outMsgs[1][2] = static_cast<std::uint8_t>(v14 & 0x7Fu);
        return 2;
    }
    return 1;
}

} // namespace abd::pro008::dsp
