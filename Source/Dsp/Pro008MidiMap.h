#pragma once
// Pro008MidiMap.h — MIDI CC (14-bit MSB/LSB + fw 1.4.6 switches) to Pro008Patch mapping.

#include "Pro008Patch.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace abd::pro008::dsp
{

struct Pro008MidiCcState
{
    std::array<std::uint8_t, 43> msbCache{};
    void reset() noexcept { msbCache.fill(0); }
};

[[nodiscard]] inline float* coarseCcTarget(Pro008Patch& p, std::uint8_t cc) noexcept
{
    switch (cc)
    {
    case 8:  return &p.oscAFreq;
    case 9:  return &p.oscALevel;
    case 10: return &p.oscAPulseWidth;
    case 11: return &p.oscBFreq;
    case 12: return &p.oscBLevel;
    case 13: return &p.oscBPulseWidth;
    case 14: return &p.oscBFineFreq;
    case 15: return &p.filterCutoff;
    case 16: return &p.filterResonance;
    case 17: return &p.filterEnvAmount;
    case 18: return &p.filterRelease;
    case 19: return &p.filterSustain;
    case 20: return &p.filterDecay;
    case 21: return &p.filterAttack;
    case 22: return &p.ampRelease;
    case 23: return &p.ampSustain;
    case 24: return &p.ampDecay;
    case 25: return &p.ampAttack;
    case 26: return &p.polyModFilterEnv;
    case 27: return &p.polyModOscB;
    case 28: return &p.lfoFreq;
    case 29: return &p.lfoAmount;
    case 30: return &p.glideAmount;
    case 31: return &p.ampVelocity;
    case 32: return &p.filterVelocity;
    case 33: return &p.modDelay;
    case 34: return &p.vibratoSpeed;
    case 35: return &p.vibratoAmount;
    case 36: return &p.unisonDetune;
    case 37: return &p.noiseAmount;
    case 39: return &p.vcaAftertouch;
    case 40: return &p.vcfAftertouch;
    case 41: return &p.lfoAftertouch;
    case 42: return &p.pitchbendRange;
    default: return nullptr;
    }
}

[[nodiscard]] inline std::uint8_t fineCcToCoarse(std::uint8_t cc) noexcept
{
    if (cc >= 80 && cc <= 95) return static_cast<std::uint8_t>(cc - 72);
    if (cc >= 100 && cc <= 113) return static_cast<std::uint8_t>(cc - 76);
    if (cc >= 114 && cc <= 117) return static_cast<std::uint8_t>(cc - 75);
    return 0;
}

inline void syncLfoOscTargetMirror(Pro008Patch& patch) noexcept
{
    const int mask = static_cast<int>(std::lround(patch.lfoDest)) & 24;
    patch.lfoOscTarget = static_cast<float>((mask == 8) ? 1 : ((mask == 16) ? 2 : 0));
}

inline void applyPatchMidiCc(Pro008Patch& patch, Pro008MidiCcState& state,
                             std::uint8_t cc, std::uint8_t value) noexcept
{
    const std::uint8_t val = value & 0x7Fu;
    const float v = static_cast<float>(val);
    const float sw = (val >= 64) ? 1.0f : 0.0f;

    if (cc == 1) { patch.modWheel = v; return; }
    if (cc == 3) { patch.masterTune = v; return; }
    if (cc == 7) { patch.mainVolume = v; return; }

    if (cc >= 8 && cc <= 42)
    {
        if (float* dst = coarseCcTarget(patch, cc))
        {
            state.msbCache[cc] = val;
            *dst = v;
        }
        return;
    }

    if (cc >= 80 && cc <= 117)
    {
        const std::uint8_t coarse = fineCcToCoarse(cc);
        if (coarse >= 8 && coarse <= 42)
        {
            if (float* dst = coarseCcTarget(patch, coarse))
            {
                const int val14 = (static_cast<int>(state.msbCache[coarse]) << 7) | static_cast<int>(val);
                *dst = static_cast<float>(val14) * (127.0f / 16383.0f);
            }
        }
        return;
    }

    switch (cc)
    {
    case 48: patch.oscASaw = sw; break;
    case 49: patch.oscATri = sw; break;
    case 50: patch.oscARect = sw; break;
    case 51: patch.oscBSaw = sw; break;
    case 52: patch.oscBTri = sw; break;
    case 53: patch.oscBRect = sw; break;
    case 54: patch.oscASync = sw; break;
    case 55: patch.polyModDestFreqA = sw; break;
    case 56: patch.polyModDestFilter = sw; break;
    case 57: patch.lfoShape = static_cast<float>(std::min<int>(val / 22, 5)); break;
    case 58: patch.lfoRange = sw; break;
    // CC59 (LFO Targets AB/A/B/VCA) no altera el enrutado audible en fw 1.4.6: solo los switches
    // CC74/75/76 (bits 1/2/4) y el bitmask SysEx d[66] enrutan LFO->Freq/Filter/PW (fixups8).
    case 59: break;
    case 60: patch.filterKeyTrack = static_cast<float>(std::min<int>(val / 43, 2)); break;
    case 61: patch.filterEnvShape = sw; break;
    case 62: patch.filterEnvSpeed = sw; break;
    case 63: patch.ampEnvShape = sw; break;
    case 65: patch.unison = sw; break;
    case 68: patch.oscAFreqMode = (val < 16 || val >= 80) ? 0.0f : (val < 48 ? 1.0f : 2.0f); break;
    case 69: patch.oscBFreqMode = (val < 16 || val >= 80) ? 0.0f : (val < 48 ? 1.0f : 2.0f); break;
    case 67: patch.modWheelAmount = static_cast<float>(std::min<int>(3, val / 32)); break;
    case 70: patch.modWheelTarget = val >= 64 ? 1.0f : 0.0f; break; // 0=LFO, 1=Vibrato
    case 72: patch.ampEnvSpeed = sw; break;
    case 73: patch.arpMode = static_cast<float>(std::min<int>(val / 18, 6)); break;
    case 74: patch.lfoDest = static_cast<float>((static_cast<int>(patch.lfoDest) & ~1) | (val >= 64 ? 1 : 0)); syncLfoOscTargetMirror(patch); break;
    case 75: patch.lfoDest = static_cast<float>((static_cast<int>(patch.lfoDest) & ~2) | (val >= 64 ? 2 : 0)); syncLfoOscTargetMirror(patch); break;
    case 76: patch.lfoDest = static_cast<float>((static_cast<int>(patch.lfoDest) & ~4) | (val >= 64 ? 4 : 0)); syncLfoOscTargetMirror(patch); break;
    case 77: patch.voiceSpread = sw; break;
    case 79: patch.glideMode = sw; break;
    default: break;
    }
}

} // namespace abd::pro008::dsp
