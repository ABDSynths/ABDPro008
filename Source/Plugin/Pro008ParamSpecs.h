#pragma once
// Pro008ParamSpecs.h — Single-source-of-truth parameter descriptors (83 params) for ABDPro008.

#include "Dsp/Pro008Patch.h"
#include "Generated/ParameterRegistry.gen.h"
#include "PluginWrapper/IPluginEngine.h"

#include <array>
#include <cstdint>

namespace abd::pro008::plugin
{

using abd::plugin::kParamAutomatable;
using abd::plugin::kParamBoolean;
using abd::plugin::kParamStepped;

struct ParamSpec
{
    std::uint32_t id;
    const char* key;
    const char* name;
    const char* module;
    float minVal;
    float maxVal;
    float defVal;
    std::uint32_t flags;
    std::uint32_t groupId;
    float dsp::Pro008Patch::* member;
};

inline constexpr std::uint32_t kCont = kParamAutomatable;
inline constexpr std::uint32_t kBool = kParamAutomatable | kParamBoolean | kParamStepped;
inline constexpr std::uint32_t kStep = kParamAutomatable | kParamStepped;

inline constexpr std::array<ParamSpec, 83> kSpecs{{
    // 1: Oscillators (17)
    {  0, "oscAFreq",          "Osc A Frequency",       "Oscillators",   0.0f, 127.0f,  64.0f, kCont, 1, &dsp::Pro008Patch::oscAFreq },
    {  1, "oscALevel",         "Osc A Level",           "Oscillators",   0.0f, 127.0f, 100.0f, kCont, 1, &dsp::Pro008Patch::oscALevel },
    {  2, "oscAPulseWidth",    "Osc A Pulse Width",     "Oscillators",   0.0f, 127.0f,  64.0f, kCont, 1, &dsp::Pro008Patch::oscAPulseWidth },
    {  3, "oscBFreq",          "Osc B Frequency",       "Oscillators",   0.0f, 127.0f,  64.0f, kCont, 1, &dsp::Pro008Patch::oscBFreq },
    {  4, "oscBLevel",         "Osc B Level",           "Oscillators",   0.0f, 127.0f,   0.0f, kCont, 1, &dsp::Pro008Patch::oscBLevel },
    {  5, "oscBPulseWidth",    "Osc B Pulse Width",     "Oscillators",   0.0f, 127.0f,  64.0f, kCont, 1, &dsp::Pro008Patch::oscBPulseWidth },
    {  6, "oscBFineFreq",      "Osc B Fine Frequency",  "Oscillators",   0.0f, 127.0f,  64.0f, kCont, 1, &dsp::Pro008Patch::oscBFineFreq },
    {  7, "unisonDetune",      "Unison Detune",         "Oscillators",   0.0f, 127.0f,   0.0f, kCont, 1, &dsp::Pro008Patch::unisonDetune },
    {  8, "noiseAmount",       "Noise Amount",          "Oscillators",   0.0f, 127.0f,   0.0f, kCont, 1, &dsp::Pro008Patch::noiseAmount },
    {  9, "oscASaw",           "Osc A Saw",             "Oscillators",   0.0f,   1.0f,   1.0f, kBool, 1, &dsp::Pro008Patch::oscASaw },
    { 10, "oscATri",           "Osc A Tri",             "Oscillators",   0.0f,   1.0f,   0.0f, kBool, 1, &dsp::Pro008Patch::oscATri },
    { 11, "oscARect",          "Osc A Rect",            "Oscillators",   0.0f,   1.0f,   0.0f, kBool, 1, &dsp::Pro008Patch::oscARect },
    { 12, "oscBSaw",           "Osc B Saw",             "Oscillators",   0.0f,   1.0f,   0.0f, kBool, 1, &dsp::Pro008Patch::oscBSaw },
    { 13, "oscBTri",           "Osc B Tri",             "Oscillators",   0.0f,   1.0f,   0.0f, kBool, 1, &dsp::Pro008Patch::oscBTri },
    { 14, "oscBRect",          "Osc B Rect",            "Oscillators",   0.0f,   1.0f,   1.0f, kBool, 1, &dsp::Pro008Patch::oscBRect },
    { 15, "oscASync",          "Osc A Sync",            "Oscillators",   0.0f,   1.0f,   0.0f, kBool, 1, &dsp::Pro008Patch::oscASync },
    { 16, "unison",            "Unison",                "Oscillators",   0.0f,   1.0f,   0.0f, kBool, 1, &dsp::Pro008Patch::unison },

    // 2: Filter (11)
    { 17, "filterCutoff",      "Filter Cutoff",         "Filter",        0.0f, 127.0f, 112.0f, kCont, 2, &dsp::Pro008Patch::filterCutoff },
    { 18, "filterResonance",   "Filter Resonance",      "Filter",        0.0f, 127.0f,   0.0f, kCont, 2, &dsp::Pro008Patch::filterResonance },
    { 19, "filterEnvAmount",   "Filter Env Amount",     "Filter",        0.0f, 127.0f,  64.0f, kCont, 2, &dsp::Pro008Patch::filterEnvAmount },
    { 20, "filterRelease",     "Filter Release",        "Filter",        0.0f, 127.0f,  24.0f, kCont, 2, &dsp::Pro008Patch::filterRelease },
    { 21, "filterSustain",     "Filter Sustain",        "Filter",        0.0f, 127.0f,  96.0f, kCont, 2, &dsp::Pro008Patch::filterSustain },
    { 22, "filterDecay",       "Filter Decay",          "Filter",        0.0f, 127.0f,  48.0f, kCont, 2, &dsp::Pro008Patch::filterDecay },
    { 23, "filterAttack",      "Filter Attack",         "Filter",        0.0f, 127.0f,   0.0f, kCont, 2, &dsp::Pro008Patch::filterAttack },
    { 24, "vcfAftertouch",     "Filter Aftertouch",     "Filter",        0.0f, 127.0f,   0.0f, kCont, 2, &dsp::Pro008Patch::vcfAftertouch },
    { 25, "filterKeyTrack",    "Filter Key Track",      "Filter",        0.0f,   2.0f,   1.0f, kStep, 2, &dsp::Pro008Patch::filterKeyTrack },
    { 26, "filterEnvShape",    "Filter Env Shape",      "Filter",        0.0f,   1.0f,   1.0f, kBool, 2, &dsp::Pro008Patch::filterEnvShape },
    { 27, "filterEnvSpeed",    "Filter Env Speed",      "Filter",        0.0f,   1.0f,   0.0f, kBool, 2, &dsp::Pro008Patch::filterEnvSpeed },

    // 3: Amp Envelope (6)
    { 28, "ampRelease",        "Amp Release",           "Envelopes",     0.0f, 127.0f,  24.0f, kCont, 3, &dsp::Pro008Patch::ampRelease },
    { 29, "ampSustain",        "Amp Sustain",           "Envelopes",     0.0f, 127.0f, 127.0f, kCont, 3, &dsp::Pro008Patch::ampSustain },
    { 30, "ampDecay",          "Amp Decay",             "Envelopes",     0.0f, 127.0f,  32.0f, kCont, 3, &dsp::Pro008Patch::ampDecay },
    { 31, "ampAttack",         "Amp Attack",            "Envelopes",     0.0f, 127.0f,   0.0f, kCont, 3, &dsp::Pro008Patch::ampAttack },
    { 32, "ampEnvShape",       "Amp Env Shape",         "Envelopes",     0.0f,   1.0f,   1.0f, kBool, 3, &dsp::Pro008Patch::ampEnvShape },
    { 33, "ampEnvSpeed",       "Amp Env Speed",         "Envelopes",     0.0f,   1.0f,   0.0f, kBool, 3, &dsp::Pro008Patch::ampEnvSpeed },

    // 4: Poly-Mod (5)
    { 34, "polyModFilterEnv",  "PolyMod Filter Env",    "Modulation",    0.0f, 127.0f,  64.0f, kCont, 4, &dsp::Pro008Patch::polyModFilterEnv },
    { 35, "polyModOscB",       "PolyMod Osc B",         "Modulation",    0.0f, 127.0f,   0.0f, kCont, 4, &dsp::Pro008Patch::polyModOscB },
    { 36, "modDelay",          "Modulation Delay",      "Modulation",    0.0f, 127.0f,   0.0f, kCont, 4, &dsp::Pro008Patch::modDelay },
    { 37, "polyModDestFreqA",  "PolyMod Dest Freq A",   "Modulation",    0.0f,   1.0f,   0.0f, kBool, 4, &dsp::Pro008Patch::polyModDestFreqA },
    { 38, "polyModDestFilter", "PolyMod Dest Filter",   "Modulation",    0.0f,   1.0f,   0.0f, kBool, 4, &dsp::Pro008Patch::polyModDestFilter },

    // 5: LFO & Vibrato (8)
    { 39, "lfoFreq",           "LFO Frequency",         "LFO",           0.0f, 127.0f,  64.0f, kCont, 5, &dsp::Pro008Patch::lfoFreq },
    { 40, "lfoAmount",         "LFO Amount",            "LFO",           0.0f, 127.0f,   0.0f, kCont, 5, &dsp::Pro008Patch::lfoAmount },
    { 41, "vibratoSpeed",      "Vibrato Speed",         "LFO",           0.0f, 127.0f,  64.0f, kCont, 5, &dsp::Pro008Patch::vibratoSpeed },
    { 42, "vibratoAmount",     "Vibrato Amount",        "LFO",           0.0f, 127.0f,   0.0f, kCont, 5, &dsp::Pro008Patch::vibratoAmount },
    { 43, "lfoAftertouch",     "LFO Aftertouch",        "LFO",           0.0f, 127.0f,   0.0f, kCont, 5, &dsp::Pro008Patch::lfoAftertouch },
    { 44, "lfoShape",          "LFO Shape",             "LFO",           0.0f,   5.0f,   1.0f, kStep, 5, &dsp::Pro008Patch::lfoShape },
    { 45, "lfoRange",          "LFO Range",             "LFO",           0.0f,   1.0f,   1.0f, kBool, 5, &dsp::Pro008Patch::lfoRange },
    { 46, "lfoDest",           "LFO Destination",       "LFO",           0.0f, 127.0f,   0.0f, kStep, 5, &dsp::Pro008Patch::lfoDest },

    // 6: Performance (7)
    { 47, "glideAmount",       "Glide Amount",          "Performance",   0.0f, 127.0f,   0.0f, kCont, 6, &dsp::Pro008Patch::glideAmount },
    { 48, "glideMode",         "Glide Mode",            "Performance",   0.0f,   1.0f,   0.0f, kBool, 6, &dsp::Pro008Patch::glideMode },
    { 49, "ampVelocity",       "Amp Velocity",          "Performance",   0.0f, 127.0f,   0.0f, kCont, 6, &dsp::Pro008Patch::ampVelocity },
    { 50, "filterVelocity",    "Filter Velocity",       "Performance",   0.0f, 127.0f,   0.0f, kCont, 6, &dsp::Pro008Patch::filterVelocity },
    { 51, "vcaAftertouch",     "Amp Aftertouch",        "Performance",   0.0f, 127.0f,   0.0f, kCont, 6, &dsp::Pro008Patch::vcaAftertouch },
    { 52, "pitchbendRange",    "Pitchbend Range",       "Performance",   0.0f, 127.0f,  24.0f, kCont, 6, &dsp::Pro008Patch::pitchbendRange },
    { 53, "modWheel",          "Modulation Wheel",      "Performance",   0.0f, 127.0f,   0.0f, kCont, 6, &dsp::Pro008Patch::modWheel },

    // 7: Master (5)
    { 54, "masterTune",        "Master Tune",           "Master",        0.0f, 127.0f,  64.0f, kCont, 7, &dsp::Pro008Patch::masterTune },
    { 55, "mainVolume",        "Main Volume",           "Master",        0.0f, 127.0f, 100.0f, kCont, 7, &dsp::Pro008Patch::mainVolume },
    { 56, "arpMode",           "Arpeggiator Mode",      "Master",        0.0f,   6.0f,   0.0f, kStep, 7, &dsp::Pro008Patch::arpMode },
    { 57, "voiceSpread",       "Voice Spread",          "Master",        0.0f,   1.0f,   1.0f, kBool, 7, &dsp::Pro008Patch::voiceSpread },
    { 58, "masterPan",         "Master Pan",            "Master",        0.0f, 127.0f,  64.0f, kCont, 7, &dsp::Pro008Patch::masterPan },
    { 59, "oscAFreqMode",      "Osc A Freq Mode",       "Oscillators",   0.0f,   2.0f,   0.0f, kStep, 1, &dsp::Pro008Patch::oscAFreqMode },
    { 60, "oscBFreqMode",      "Osc B Freq Mode",       "Oscillators",   0.0f,   2.0f,   0.0f, kStep, 1, &dsp::Pro008Patch::oscBFreqMode },
    { 61, "modWheelAmount",    "Mod Wheel Amount",      "Performance",   0.0f,   3.0f,   0.0f, kStep, 6, &dsp::Pro008Patch::modWheelAmount },
    { 62, "modWheelTarget",    "Mod Wheel Target",      "Performance",   0.0f,   1.0f,   0.0f, kStep, 6, &dsp::Pro008Patch::modWheelTarget },
    { 63, "lfoSync",           "LFO Tempo Sync",        "LFO",           0.0f,   1.0f,   0.0f, kBool, 5, &dsp::Pro008Patch::lfoSync },
    { 64, "lfoDiv",            "LFO Sync Division",     "LFO",           0.0f,  10.0f,   4.0f, kStep, 5, &dsp::Pro008Patch::lfoDiv },
    { 65, "arpOctaves",        "Arpeggiator Octaves",   "Master",        1.0f,   3.0f,   1.0f, kStep, 7, &dsp::Pro008Patch::arpOctaves },
    { 66, "arpDiv",            "Arpeggiator Division",  "Master",        0.0f,   9.0f,   1.0f, kStep, 7, &dsp::Pro008Patch::arpDiv },
    { 67, "arpSwing",          "Arpeggiator Swing",     "Master",        0.0f, 100.0f,   0.0f, kCont, 7, &dsp::Pro008Patch::arpSwing },
    { 68, "arpGate",           "Arpeggiator Gate",      "Master",        0.0f, 100.0f,  50.0f, kCont, 7, &dsp::Pro008Patch::arpGate },
    { 69, "bendTarget",        "Pitchbend Target",      "Performance",   0.0f,   3.0f,   1.0f, kStep, 6, &dsp::Pro008Patch::bendTarget },
    { 70, "lfoOscTarget",      "LFO Osc Target",        "LFO",           0.0f,   2.0f,   0.0f, kStep, 5, &dsp::Pro008Patch::lfoOscTarget },
    { 71, "monoMode",          "Voice Mode",            "Performance",   0.0f,   1.0f,   0.0f, kBool, 6, &dsp::Pro008Patch::monoMode },
    { 72, "polyUnison",        "Unison Mode",           "Performance",   0.0f,   1.0f,   0.0f, kBool, 6, &dsp::Pro008Patch::polyUnison },
    { 73, "unisonVoices",      "Unison Voices",         "Performance",   0.0f,   3.0f,   3.0f, kStep, 6, &dsp::Pro008Patch::unisonVoices },
    { 74, "filterKeyTrackRef", "Key Track Ref",         "Filter",        0.0f,   5.0f,   3.0f, kStep, 2, &dsp::Pro008Patch::filterKeyTrackRef },
    { 75, "vintage",           "Vintage",               "Master",        0.0f,   1.0f,   0.0f, kBool,  7, &dsp::Pro008Patch::vintage },
    { 76, "vintageX",          "Vintage X",             "Master",        0.0f,   1.0f,   0.0f, kBool,  7, &dsp::Pro008Patch::vintageX },
    { 77, "voicePriority",     "Voice Priority",        "Master",        0.0f,   2.0f,   0.0f, kStep,  7, &dsp::Pro008Patch::voicePriority },
    { 78, "transpose",         "Transpose",             "Master",      -35.0f,  35.0f,   0.0f, kCont,  7, &dsp::Pro008Patch::transpose },
    { 79, "voiceMask",         "Voice Mask",            "Master",        0.0,  255.0, 255.0, kCont,  7, &dsp::Pro008Patch::voiceMask },
    { 80, "vcfAftertouchPolarity", "Filter Aftertouch Polarity", "Filter", 0.0f, 1.0f, 0.0f, kStep, 2, &dsp::Pro008Patch::vcfAftertouchPolarity },
    { 81, "vcaAftertouchPolarity", "Amp Aftertouch Polarity", "Performance", 0.0f, 1.0f, 0.0f, kStep, 6, &dsp::Pro008Patch::vcaAftertouchPolarity },
    { 82, "syncSource", "Sync Source", "Master", 0.0f, 2.0f, 1.0f, kStep, 7, &dsp::Pro008Patch::syncSource },
}};

static_assert(kSpecs.size() == ABDPro008::Registry::kParameterCount,
              "kSpecs must stay 1:1 with ABDPro008::Registry::kParameterCount");

[[nodiscard]] inline const char* ccToParamKey(std::uint8_t cc) noexcept
{
    switch (cc)
    {
    case 1:  return "modWheel";
    case 3:  return "masterTune";
    case 7:  return "mainVolume";
    case 8:  return "oscAFreq";
    case 9:  return "oscALevel";
    case 10: return "oscAPulseWidth";
    case 11: return "oscBFreq";
    case 12: return "oscBLevel";
    case 13: return "oscBPulseWidth";
    case 14: return "oscBFineFreq";
    case 67: return "modWheelAmount";
    case 68: return "oscAFreqMode";
    case 69: return "oscBFreqMode";
    case 70: return "modWheelTarget";
    case 15: return "filterCutoff";
    case 16: return "filterResonance";
    case 17: return "filterEnvAmount";
    case 18: return "filterRelease";
    case 19: return "filterSustain";
    case 20: return "filterDecay";
    case 21: return "filterAttack";
    case 22: return "ampRelease";
    case 23: return "ampSustain";
    case 24: return "ampDecay";
    case 25: return "ampAttack";
    case 26: return "polyModFilterEnv";
    case 27: return "polyModOscB";
    case 28: return "lfoFreq";
    case 29: return "lfoAmount";
    case 30: return "glideAmount";
    case 31: return "ampVelocity";
    case 32: return "filterVelocity";
    case 33: return "modDelay";
    case 34: return "vibratoSpeed";
    case 35: return "vibratoAmount";
    case 36: return "unisonDetune";
    case 37: return "noiseAmount";
    case 39: return "vcaAftertouch";
    case 40: return "vcfAftertouch";
    case 41: return "lfoAftertouch";
    case 42: return "pitchbendRange";
    default: return nullptr;
    }
}

} // namespace abd::pro008::plugin
