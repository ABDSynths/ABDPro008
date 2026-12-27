#pragma once
// Pro008Patch.h — Canonical 83-parameter patch model for ABDPro008 (clean-room).
// Values use 0..127 MIDI-normalized plain ranges matching behringer_pro800_parameter_spec.json.

#include <algorithm>
#include <array>
#include <cstdint>

namespace abd::pro008::dsp
{

inline constexpr int kNumVoices = 8;
inline constexpr int kMaxPoly = 8;
inline constexpr int kParamCount = 83;

struct Pro008Patch
{
    // Oscillators (0..127 continuous, 0/1 switches)
    float oscAFreq{64.0f};
    float oscALevel{100.0f};
    float oscAPulseWidth{64.0f};
    float oscBFreq{64.0f};
    float oscBLevel{0.0f};
    float oscBPulseWidth{64.0f};
    float oscBFineFreq{64.0f};
    float oscAFreqMode{0.0f};      // 0=Free, 1=Semi, 2=Oct
    float oscBFreqMode{0.0f};      // 0=Free, 1=Semi, 2=Oct
    float unisonDetune{0.0f};
    float noiseAmount{0.0f};
    float oscASaw{1.0f};
    float oscATri{0.0f};
    float oscARect{0.0f};
    float oscBSaw{0.0f};
    float oscBTri{0.0f};
    float oscBRect{1.0f};
    float oscASync{0.0f};
    float unison{0.0f};

    // Filter CEM3320
    float filterCutoff{112.0f};
    float filterResonance{0.0f};
    float filterEnvAmount{64.0f};
    float filterRelease{24.0f};
    float filterSustain{96.0f};
    float filterDecay{48.0f};
    float filterAttack{0.0f};
    float vcfAftertouch{0.0f};
    float vcfAftertouchPolarity{0.0f}; // 0=High, 1=Low
    float filterKeyTrack{1.0f};     // 0=Off, 1=Half, 2=Full
    float filterKeyTrackRef{3.0f};  // 0=C1 .. 3=C4 .. 5=C6
    float filterEnvShape{1.0f};     // 0=Lin, 1=Exp
    float filterEnvSpeed{0.0f};     // 0=Fast, 1=Slow

    // Amp Envelope
    float ampRelease{24.0f};
    float ampSustain{127.0f};
    float ampDecay{32.0f};
    float ampAttack{0.0f};
    float ampEnvShape{1.0f};        // 0=Lin, 1=Exp
    float ampEnvSpeed{0.0f};        // 0=Fast, 1=Slow

    // Poly-Mod
    float polyModFilterEnv{64.0f};
    float polyModOscB{0.0f};
    float modDelay{0.0f};
    float polyModDestFreqA{0.0f};   // 0/1
    float polyModDestFilter{0.0f};  // 0/1

    // LFO & Vibrato
    float lfoFreq{64.0f};
    float lfoAmount{0.0f};
    float vibratoSpeed{64.0f};
    float vibratoAmount{0.0f};
    float lfoAftertouch{0.0f};
    float lfoShape{1.0f};           // 0=Pulse, 1=Tri, 2=Rand, 3=Sin, 4=Noise, 5=Saw
    float lfoRange{1.0f};           // 0=Slow, 1=Fast
    float lfoDest{0.0f};            // 0..127 mask: 1=Freq, 2=Filter, 4=PW, 8=Osc A, 16=Osc B, 64=VCA (d[66]; dato, sin ruta audible)
    float lfoOscTarget{0.0f};       // 0=A+B, 1=Osc A, 2=Osc B
    float lfoSync{0.0f};            // 0=Free, 1=Tempo sync
    float lfoDiv{4.0f};             // 0..10: 4 bars .. 32nd

    // Performance / Master
    float glideAmount{0.0f};
    float glideMode{0.0f};          // 0=Time, 1=Speed
    float ampVelocity{0.0f};
    float filterVelocity{0.0f};
    float vcaAftertouch{0.0f};
    float vcaAftertouchPolarity{0.0f}; // 0=High, 1=Low
    float pitchbendRange{24.0f};    // 0..127 (default ~2 semitones / scaled up to 12)
    float bendTarget{1.0f};         // 0=Off, 1=Pitch, 2=Filter, 3=Volume
    float monoMode{0.0f};           // 0=Poly, 1=Mono
    float polyUnison{0.0f};         // 0=Mono Unison, 1=Poly Unison
    float unisonVoices{3.0f};       // 0=2, 1=4, 2=6, 3=8 voices
    float modWheel{0.0f};
    float modWheelAmount{0.0f};     // 0=Min, 1=Low, 2=High, 3=Full
    float modWheelTarget{0.0f};     // 0=LFO, 1=Vibrato
    float masterTune{64.0f};        // 0..127 -> -50..+50 cents
    float mainVolume{100.0f};       // 0..127
    float masterPan{64.0f};         // 0..127 -> 64 = center (unity L/R)
    float arpMode{0.0f};            // 0..6: 1=Up, 2=Down, 3=Up/Down, 4=Up+Down, 5=Random, 6=AsPlayed
    float arpOctaves{1.0f};         // 1..3
    float arpDiv{1.0f};             // 0..9 PRO8 divisions (1=1/4, HW default)
    float arpSwing{0.0f};           // 0..100 % swing amount
    float arpGate{50.0f};           // 0..100 % gate length
    float voiceSpread{1.0f};        // 0/1 analog voice dispersion
    float vintage{0.0f};            // 0/1 analog character/dispersion (voiceTolerance, detune, DriftEngine)
    float vintageX{0.0f};           // 0/1 extra vintage (per-note detune sigma, cutoff scatter x3)
    float voicePriority{0.0f};      // 0=Last, 1=Low, 2=High (Mono / Mono Unison voice selection)
    float transpose{0.0f};          // -35..+35 semitones (0 = no transposition)
    float voiceMask{255.0f};        // bitmask 0..255, bit i = 0 kills voice i (default all active)
    float syncSource{1.0f};         // 0=Internal, 1=Host, 2=MIDI

    // Chord memory & per-note tuning (SysEx v111)
    std::array<std::uint8_t, 8> chordNotes{ 0, 255, 255, 255, 255, 255, 255, 255 };
    std::array<float, 12> tunePerNoteCents{};

    void setDefaultInit() noexcept
    {
        *this = Pro008Patch{};
    }
};

[[nodiscard]] inline float norm127(float v) noexcept
{
    return std::clamp(v / 127.0f, 0.0f, 1.0f);
}

} // namespace abd::pro008::dsp
