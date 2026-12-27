#pragma once
// Pro008FactoryPresets.h — 8 musical clean-room starter presets for ABDPro008.

#include "Pro008Patch.h"

#include <array>

namespace abd::pro008::dsp
{

struct FactoryPreset
{
    const char* name;
    int category; // 0=Bass, 1=Lead, 2=Pad, 3=Brass, 4=Strings, 5=FX, 6=Keys, 7=Other
    Pro008Patch patch;
};

[[nodiscard]] inline const std::array<FactoryPreset, 8>& getFactoryPresets() noexcept
{
    static const auto kPresets = []() {
        std::array<FactoryPreset, 8> list{};

        // 0: Init Saw
        {
            Pro008Patch p;
            p.setDefaultInit();
            list[0] = { "Init Saw", 7, p };
        }
        // 1: Prophet Brass
        {
            Pro008Patch p;
            p.oscASaw = 1.0f; p.oscARect = 0.0f; p.oscALevel = 108.0f;
            p.oscBSaw = 1.0f; p.oscBRect = 0.0f; p.oscBLevel = 102.0f; p.oscBFineFreq = 72.0f;
            p.filterCutoff = 54.0f; p.filterResonance = 28.0f; p.filterEnvAmount = 104.0f;
            p.filterAttack = 18.0f; p.filterDecay = 64.0f; p.filterSustain = 42.0f; p.filterRelease = 38.0f;
            p.ampAttack = 14.0f; p.ampDecay = 40.0f; p.ampSustain = 108.0f; p.ampRelease = 32.0f;
            list[1] = { "Prophet Brass", 3, p };
        }
        // 2: Warm Poly Strings
        {
            Pro008Patch p;
            p.oscASaw = 1.0f; p.oscARect = 1.0f; p.oscAPulseWidth = 42.0f; p.oscALevel = 96.0f;
            p.oscBSaw = 1.0f; p.oscBRect = 0.0f; p.oscBLevel = 92.0f; p.oscBFineFreq = 75.0f;
            p.filterCutoff = 76.0f; p.filterResonance = 18.0f; p.filterEnvAmount = 74.0f;
            p.filterAttack = 58.0f; p.filterDecay = 74.0f; p.filterSustain = 88.0f; p.filterRelease = 68.0f;
            p.ampAttack = 52.0f; p.ampDecay = 60.0f; p.ampSustain = 114.0f; p.ampRelease = 64.0f;
            p.lfoFreq = 58.0f; p.lfoAmount = 18.0f; p.lfoDest = 4.0f; // PWM
            list[2] = { "Warm Poly Strings", 4, p };
        }
        // 3: Sync Lead
        {
            Pro008Patch p;
            p.oscASaw = 1.0f; p.oscARect = 1.0f; p.oscASync = 1.0f; p.oscALevel = 116.0f;
            p.oscAFreq = 82.0f; p.oscBSaw = 1.0f; p.oscBLevel = 42.0f;
            p.polyModDestFreqA = 1.0f; p.polyModFilterEnv = 96.0f;
            p.filterCutoff = 84.0f; p.filterResonance = 44.0f; p.filterEnvAmount = 88.0f;
            p.filterAttack = 0.0f; p.filterDecay = 54.0f; p.filterSustain = 34.0f; p.filterRelease = 24.0f;
            p.glideAmount = 22.0f;
            list[3] = { "Sync Lead", 1, p };
        }
        // 4: Acid Sub Bass
        {
            Pro008Patch p;
            p.oscASaw = 1.0f; p.oscALevel = 120.0f; p.oscAFreq = 32.0f;
            p.oscBRect = 1.0f; p.oscBLevel = 84.0f; p.oscBFreq = 32.0f; p.oscBFineFreq = 60.0f;
            p.filterCutoff = 38.0f; p.filterResonance = 82.0f; p.filterEnvAmount = 110.0f;
            p.filterAttack = 0.0f; p.filterDecay = 42.0f; p.filterSustain = 14.0f; p.filterRelease = 20.0f;
            p.ampAttack = 0.0f; p.ampDecay = 44.0f; p.ampSustain = 80.0f; p.ampRelease = 18.0f;
            list[4] = { "Acid Sub Bass", 0, p };
        }
        // 5: Unison Detune Pad
        {
            Pro008Patch p;
            p.oscASaw = 1.0f; p.oscALevel = 96.0f;
            p.oscBSaw = 1.0f; p.oscBRect = 1.0f; p.oscBLevel = 92.0f;
            p.unison = 1.0f; p.unisonDetune = 36.0f;
            p.filterCutoff = 68.0f; p.filterResonance = 34.0f; p.filterEnvAmount = 82.0f;
            p.filterAttack = 44.0f; p.filterDecay = 72.0f; p.filterSustain = 78.0f; p.filterRelease = 74.0f;
            p.ampAttack = 40.0f; p.ampDecay = 64.0f; p.ampSustain = 110.0f; p.ampRelease = 70.0f;
            list[5] = { "Unison Detune Pad", 2, p };
        }
        // 6: Poly-Mod Bell
        {
            Pro008Patch p;
            p.oscATri = 1.0f; p.oscASaw = 0.0f; p.oscALevel = 112.0f;
            p.oscBTri = 1.0f; p.oscBRect = 0.0f; p.oscBLevel = 40.0f; p.oscBFreq = 96.0f;
            p.polyModDestFreqA = 1.0f; p.polyModOscB = 78.0f;
            p.filterCutoff = 92.0f; p.filterResonance = 22.0f; p.filterEnvAmount = 78.0f;
            p.filterAttack = 0.0f; p.filterDecay = 66.0f; p.filterSustain = 0.0f; p.filterRelease = 62.0f;
            p.ampAttack = 0.0f; p.ampDecay = 68.0f; p.ampSustain = 0.0f; p.ampRelease = 64.0f;
            list[6] = { "Poly-Mod Bell", 6, p };
        }
        // 7: Soft Analog Keys
        {
            Pro008Patch p;
            p.oscATri = 1.0f; p.oscARect = 1.0f; p.oscASaw = 0.0f; p.oscAPulseWidth = 34.0f; p.oscALevel = 104.0f;
            p.oscBTri = 1.0f; p.oscBRect = 0.0f; p.oscBLevel = 76.0f; p.oscBFreq = 96.0f;
            p.filterCutoff = 64.0f; p.filterResonance = 16.0f; p.filterEnvAmount = 80.0f;
            p.filterAttack = 2.0f; p.filterDecay = 54.0f; p.filterSustain = 28.0f; p.filterRelease = 38.0f;
            p.ampAttack = 2.0f; p.ampDecay = 62.0f; p.ampSustain = 68.0f; p.ampRelease = 42.0f;
            p.ampVelocity = 64.0f; p.filterVelocity = 56.0f;
            list[7] = { "Soft Analog Keys", 6, p };
        }
        return list;
    }();
    return kPresets;
}

} // namespace abd::pro008::dsp
