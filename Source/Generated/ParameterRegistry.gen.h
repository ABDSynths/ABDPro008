// AUTO-GENERATED FILE — DO NOT EDIT MANUALLY.
// Source schema: ABDPro008
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string_view>

namespace ABDPro008 { namespace Registry {

struct ParamSpec {
    std::uint32_t index;
    const char* id;
    const char* name;
    const char* group;
    float minValue;
    float maxValue;
    float defaultValue;
    int cc;
    int sysexOffset;
    std::uint8_t valueType;
    bool isDiscrete;
};

inline constexpr std::size_t kParameterCount = 83;

inline constexpr std::array<ParamSpec, kParameterCount> kParameters {{
    { 0u, "oscAFreq", "Osc A Frequency", "Oscillators", 0.0f, 127.0f, 64.0f, 8, 0, 0u, false },
    { 1u, "oscALevel", "Osc A Level", "Oscillators", 0.0f, 127.0f, 100.0f, 9, 1, 0u, false },
    { 2u, "oscAPulseWidth", "Osc A Pulse Width", "Oscillators", 0.0f, 127.0f, 64.0f, 10, 2, 0u, false },
    { 3u, "oscBFreq", "Osc B Frequency", "Oscillators", 0.0f, 127.0f, 64.0f, 11, 3, 0u, false },
    { 4u, "oscBLevel", "Osc B Level", "Oscillators", 0.0f, 127.0f, 0.0f, 12, 4, 0u, false },
    { 5u, "oscBPulseWidth", "Osc B Pulse Width", "Oscillators", 0.0f, 127.0f, 64.0f, 13, 5, 0u, false },
    { 6u, "oscBFineFreq", "Osc B Fine Frequency", "Oscillators", 0.0f, 127.0f, 64.0f, 14, 6, 0u, false },
    { 7u, "unisonDetune", "Unison Detune", "Oscillators", 0.0f, 127.0f, 0.0f, 36, 7, 0u, false },
    { 8u, "noiseAmount", "Noise Amount", "Oscillators", 0.0f, 127.0f, 0.0f, 37, 8, 0u, false },
    { 9u, "oscASaw", "Osc A Saw", "Oscillators", 0.0f, 1.0f, 1.0f, 48, 9, 3u, true },
    { 10u, "oscATri", "Osc A Tri", "Oscillators", 0.0f, 1.0f, 0.0f, 49, 10, 3u, true },
    { 11u, "oscARect", "Osc A Rect", "Oscillators", 0.0f, 1.0f, 0.0f, 50, 11, 3u, true },
    { 12u, "oscBSaw", "Osc B Saw", "Oscillators", 0.0f, 1.0f, 0.0f, 51, 12, 3u, true },
    { 13u, "oscBTri", "Osc B Tri", "Oscillators", 0.0f, 1.0f, 0.0f, 52, 13, 3u, true },
    { 14u, "oscBRect", "Osc B Rect", "Oscillators", 0.0f, 1.0f, 1.0f, 53, 14, 3u, true },
    { 15u, "oscASync", "Osc A Sync", "Oscillators", 0.0f, 1.0f, 0.0f, 54, 15, 3u, true },
    { 16u, "unison", "Unison", "Oscillators", 0.0f, 1.0f, 0.0f, 65, 16, 3u, true },
    { 17u, "filterCutoff", "Filter Cutoff", "Filter", 0.0f, 127.0f, 112.0f, 15, 17, 0u, false },
    { 18u, "filterResonance", "Filter Resonance", "Filter", 0.0f, 127.0f, 0.0f, 16, 18, 0u, false },
    { 19u, "filterEnvAmount", "Filter Env Amount", "Filter", 0.0f, 127.0f, 64.0f, 17, 19, 0u, false },
    { 20u, "filterRelease", "Filter Release", "Filter", 0.0f, 127.0f, 24.0f, 18, 20, 0u, false },
    { 21u, "filterSustain", "Filter Sustain", "Filter", 0.0f, 127.0f, 96.0f, 19, 21, 0u, false },
    { 22u, "filterDecay", "Filter Decay", "Filter", 0.0f, 127.0f, 48.0f, 20, 22, 0u, false },
    { 23u, "filterAttack", "Filter Attack", "Filter", 0.0f, 127.0f, 0.0f, 21, 23, 0u, false },
    { 24u, "vcfAftertouch", "Filter Aftertouch", "Filter", 0.0f, 127.0f, 0.0f, 40, 24, 0u, false },
    { 25u, "filterKeyTrack", "Filter Key Track", "Filter", 0.0f, 2.0f, 1.0f, 60, 25, 2u, true },
    { 26u, "filterEnvShape", "Filter Env Shape", "Filter", 0.0f, 1.0f, 1.0f, 61, 26, 3u, true },
    { 27u, "filterEnvSpeed", "Filter Env Speed", "Filter", 0.0f, 1.0f, 0.0f, 62, 27, 3u, true },
    { 28u, "ampRelease", "Amp Release", "Envelopes", 0.0f, 127.0f, 24.0f, 22, 28, 0u, false },
    { 29u, "ampSustain", "Amp Sustain", "Envelopes", 0.0f, 127.0f, 127.0f, 23, 29, 0u, false },
    { 30u, "ampDecay", "Amp Decay", "Envelopes", 0.0f, 127.0f, 32.0f, 24, 30, 0u, false },
    { 31u, "ampAttack", "Amp Attack", "Envelopes", 0.0f, 127.0f, 0.0f, 25, 31, 0u, false },
    { 32u, "ampEnvShape", "Amp Env Shape", "Envelopes", 0.0f, 1.0f, 1.0f, 63, 32, 3u, true },
    { 33u, "ampEnvSpeed", "Amp Env Speed", "Envelopes", 0.0f, 1.0f, 0.0f, 72, 33, 3u, true },
    { 34u, "polyModFilterEnv", "PolyMod Filter Env", "Modulation", 0.0f, 127.0f, 64.0f, 26, 34, 0u, false },
    { 35u, "polyModOscB", "PolyMod Osc B", "Modulation", 0.0f, 127.0f, 0.0f, 27, 35, 0u, false },
    { 36u, "modDelay", "Modulation Delay", "Modulation", 0.0f, 127.0f, 0.0f, 33, 36, 0u, false },
    { 37u, "polyModDestFreqA", "PolyMod Dest Freq A", "Modulation", 0.0f, 1.0f, 0.0f, 55, 37, 3u, true },
    { 38u, "polyModDestFilter", "PolyMod Dest Filter", "Modulation", 0.0f, 1.0f, 0.0f, 56, 38, 3u, true },
    { 39u, "lfoFreq", "LFO Frequency", "LFO", 0.0f, 127.0f, 64.0f, 28, 39, 0u, false },
    { 40u, "lfoAmount", "LFO Amount", "LFO", 0.0f, 127.0f, 0.0f, 29, 40, 0u, false },
    { 41u, "vibratoSpeed", "Vibrato Speed", "LFO", 0.0f, 127.0f, 64.0f, 34, 41, 0u, false },
    { 42u, "vibratoAmount", "Vibrato Amount", "LFO", 0.0f, 127.0f, 0.0f, 35, 42, 0u, false },
    { 43u, "lfoAftertouch", "LFO Aftertouch", "LFO", 0.0f, 127.0f, 0.0f, 41, 43, 0u, false },
    { 44u, "lfoShape", "LFO Shape", "LFO", 0.0f, 5.0f, 1.0f, 57, 44, 2u, true },
    { 45u, "lfoRange", "LFO Range", "LFO", 0.0f, 1.0f, 1.0f, 58, 45, 3u, true },
    { 46u, "lfoDest", "LFO Destination", "LFO", 0.0f, 127.0f, 0.0f, 59, 46, 1u, true },
    { 47u, "glideAmount", "Glide Amount", "Performance", 0.0f, 127.0f, 0.0f, 30, 47, 0u, false },
    { 48u, "glideMode", "Glide Mode", "Performance", 0.0f, 1.0f, 0.0f, 79, 48, 3u, true },
    { 49u, "ampVelocity", "Amp Velocity", "Performance", 0.0f, 127.0f, 0.0f, 31, 49, 0u, false },
    { 50u, "filterVelocity", "Filter Velocity", "Performance", 0.0f, 127.0f, 0.0f, 32, 50, 0u, false },
    { 51u, "vcaAftertouch", "Amp Aftertouch", "Performance", 0.0f, 127.0f, 0.0f, 39, 51, 0u, false },
    { 52u, "pitchbendRange", "Pitchbend Range", "Performance", 0.0f, 127.0f, 24.0f, 42, 52, 0u, false },
    { 53u, "modWheel", "Modulation Wheel", "Performance", 0.0f, 127.0f, 0.0f, 1, 53, 0u, false },
    { 54u, "masterTune", "Master Tune", "Master", 0.0f, 127.0f, 64.0f, 3, 54, 0u, false },
    { 55u, "mainVolume", "Main Volume", "Master", 0.0f, 127.0f, 100.0f, 7, 55, 0u, false },
    { 56u, "arpMode", "Arpeggiator Mode", "Master", 0.0f, 6.0f, 0.0f, 73, 56, 2u, true },
    { 57u, "voiceSpread", "Voice Spread", "Master", 0.0f, 1.0f, 1.0f, 77, 57, 3u, true },
    { 58u, "masterPan", "Master Pan", "Master", 0.0f, 127.0f, 64.0f, -1, 58, 0u, false },
    { 59u, "oscAFreqMode", "Osc A Freq Mode", "Oscillators", 0.0f, 2.0f, 0.0f, 68, 59, 2u, true },
    { 60u, "oscBFreqMode", "Osc B Freq Mode", "Oscillators", 0.0f, 2.0f, 0.0f, 69, 60, 2u, true },
    { 61u, "modWheelAmount", "Mod Wheel Amount", "Performance", 0.0f, 3.0f, 0.0f, 67, 61, 2u, true },
    { 62u, "modWheelTarget", "Mod Wheel Target", "Performance", 0.0f, 1.0f, 0.0f, 70, 62, 2u, true },
    { 63u, "lfoSync", "LFO Tempo Sync", "LFO", 0.0f, 1.0f, 0.0f, -1, 63, 3u, true },
    { 64u, "lfoDiv", "LFO Sync Division", "LFO", 0.0f, 10.0f, 4.0f, -1, 64, 2u, true },
    { 65u, "arpOctaves", "Arpeggiator Octaves", "Master", 1.0f, 3.0f, 1.0f, -1, 65, 2u, true },
    { 66u, "arpDiv", "Arpeggiator Division", "Master", 0.0f, 9.0f, 1.0f, -1, 66, 2u, true },
    { 67u, "arpSwing", "Arpeggiator Swing", "Master", 0.0f, 100.0f, 0.0f, -1, 67, 0u, false },
    { 68u, "arpGate", "Arpeggiator Gate", "Master", 0.0f, 100.0f, 50.0f, -1, 68, 0u, false },
    { 69u, "bendTarget", "Pitchbend Target", "Performance", 0.0f, 3.0f, 1.0f, -1, 69, 2u, true },
    { 70u, "lfoOscTarget", "LFO Osc Target", "LFO", 0.0f, 2.0f, 0.0f, -1, 70, 2u, true },
    { 71u, "monoMode", "Voice Mode", "Performance", 0.0f, 1.0f, 0.0f, -1, 71, 2u, true },
    { 72u, "polyUnison", "Unison Mode", "Performance", 0.0f, 1.0f, 0.0f, -1, 72, 2u, true },
    { 73u, "unisonVoices", "Unison Voices", "Performance", 0.0f, 3.0f, 3.0f, -1, 73, 2u, true },
    { 74u, "filterKeyTrackRef", "Key Track Ref", "Filter", 0.0f, 5.0f, 3.0f, -1, 74, 2u, true },
    { 75u, "vintage", "Vintage", "Master", 0.0f, 1.0f, 0.0f, -1, 75, 3u, true },
    { 76u, "vintageX", "Vintage X", "Master", 0.0f, 1.0f, 0.0f, -1, 76, 3u, true },
    { 77u, "voicePriority", "Voice Priority", "Master", 0.0f, 2.0f, 0.0f, -1, 77, 2u, true },
    { 78u, "transpose", "Transpose", "Master", -35.0f, 35.0f, 0.0f, -1, 78, 0u, false },
    { 79u, "voiceMask", "Voice Mask", "Master", 0.0f, 255.0f, 255.0f, -1, 79, 0u, false },
    { 80u, "vcfAftertouchPolarity", "Filter Aftertouch Polarity", "Filter", 0.0f, 1.0f, 0.0f, -1, -1, 2u, true },
    { 81u, "vcaAftertouchPolarity", "Amp Aftertouch Polarity", "Performance", 0.0f, 1.0f, 0.0f, -1, -1, 2u, true },
    { 82u, "syncSource", "Sync Source", "Master", 0.0f, 2.0f, 1.0f, -1, -1, 2u, true }
}};

[[nodiscard]] inline const ParamSpec* findParameterById(std::string_view id) noexcept {
    for (const auto& entry : kParameters) {
        if (entry.id != nullptr && id == entry.id) return &entry;
    }
    return nullptr;
}

} } // namespace ABDPro008::Registry
