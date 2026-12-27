#pragma once
// Pro008Engine.h — 8-voice polyphonic clean-room synth engine for ABDPro008.

#include "Pro008Curves.h"
#include "Pro008MidiRouter.h"
#include "Pro008Output.h"
#include "Pro008Patch.h"
#include "Pro008Voice.h"

#include "Pro008Arpeggiator.h"
#include "SynthCore/GrooveArpeggiator.h"

#include <array>
#include <atomic>
#include <cstdint>
#include <string_view>

namespace abd::pro008::dsp
{

struct Pro008ArpConfig
{
    bool enabled{false};
    int motif{0};
    int syncIdx{3};
    int div{-1}; // PRO8 division 0..9; -1 derives from syncIdx
    int octaves{1};
    float gate{0.5f};
    float swing{0.0f};
    int latch{0};
    bool keySync{false};
    bool maskEnabled{true};
    std::array<uint8_t, 32> steps{
        1,1,1,1,1,1,1,1, 1,1,1,1,1,1,1,1, 1,1,1,1,1,1,1,1, 1,1,1,1,1,1,1,1
    };
};

class Pro008Engine
{
public:
    void prepare(double sampleRate, int maxBlockSize) noexcept;
    void reset() noexcept;

    void setPatch(const Pro008Patch& patch) noexcept { patch_ = patch; }
    [[nodiscard]] Pro008Patch& patch() noexcept { return patch_; }
    [[nodiscard]] const Pro008Patch& patch() const noexcept { return patch_; }
    [[nodiscard]] Pro008Calibration& calibration() noexcept { return cal_; }

    void noteOn(int midiNote, float velocity01) noexcept;
    void noteOff(int midiNote) noexcept;
    void allNotesOff() noexcept;
    void setSustainPedal(bool down) noexcept;
    void setPitchBend(float normMinus1To1) noexcept { pitchBend_ = std::clamp(normMinus1To1, -1.0f, 1.0f); }
    void setModWheel(float norm01) noexcept { patch_.modWheel = std::clamp(norm01, 0.0f, 1.0f) * 127.0f; }
    void setAftertouch(float norm01) noexcept { aftertouch_ = std::clamp(norm01, 0.0f, 1.0f); }
    void setTempoBpm(double bpm) noexcept
    {
        bpm_ = std::clamp(bpm, 20.0, 300.0);
        arp_.setTempoBPM(static_cast<float>(bpm_));
    }
    [[nodiscard]] double tempoBpm() const noexcept { return bpm_; }
    void setArpConfig(const Pro008ArpConfig& cfg) noexcept;
    [[nodiscard]] const Pro008ArpConfig& arpConfig() const noexcept { return arpCfg_; }
    [[nodiscard]] int arpHeldNoteCount() const noexcept { return arp_.getHeldCount(); }
    [[nodiscard]] int arpCurrentNote() const noexcept { return arp_.getLastSoundingNote(); }
    void setArpTransposeSemitones(int st) noexcept { arp_.setTransposeSemitones(st); }
    [[nodiscard]] int arpTransposeSemitones() const noexcept { return arp_.getTransposeSemitones(); }

    void handleMidiMessage(const uint8_t* data, std::size_t size) noexcept;
    void applyMidiCc(uint8_t cc, uint8_t value) noexcept;

    bool loadFactoryPreset(int index) noexcept;
    void setCustomPresetName(std::string_view name) noexcept;
    [[nodiscard]] int currentPresetIndex() const noexcept { return presetIndex_; }
    [[nodiscard]] const char* currentPresetName() const noexcept;

    void renderBlock(float* outL, float* outR, int numSamples) noexcept;

    void setOversample2x(bool on) noexcept { os2x_ = on; }
    [[nodiscard]] bool oversample2x() const noexcept { return os2x_; }

    [[nodiscard]] int activeVoices() const noexcept { return activeVoices_.load(std::memory_order_relaxed); }
    [[nodiscard]] float peakL() const noexcept { return peakL_.load(std::memory_order_relaxed); }
    [[nodiscard]] float peakR() const noexcept { return peakR_.load(std::memory_order_relaxed); }
    [[nodiscard]] bool isIdle() const noexcept;

    struct HeldKey { int note{-1}; float vel{0.0f}; };
    struct HeldKeyStack
    {
        std::array<HeldKey, 32> items{};
        int count{0};
        void clear() noexcept { count = 0; }
        [[nodiscard]] bool empty() const noexcept { return count <= 0; }
        [[nodiscard]] const HeldKey& back() const noexcept { return items[static_cast<std::size_t>(count - 1)]; }
        void erase(int note) noexcept
        {
            for (int i = 0; i < count; ++i)
            {
                if (items[static_cast<std::size_t>(i)].note == note)
                {
                    for (int j = i; j + 1 < count; ++j) items[static_cast<std::size_t>(j)] = items[static_cast<std::size_t>(j + 1)];
                    --count; --i;
                }
            }
        }
        void push(int note, float vel) noexcept
        {
            erase(note);
            if (count < 32) items[static_cast<std::size_t>(count++)] = { note, vel };
        }
    };

private:

    int allocVoice() noexcept;
    void triggerVoiceNoteOn(int note, float velocity01) noexcept;
    void triggerVoiceNoteOff(int note) noexcept;
    void syncArpConfig() noexcept;
    void releaseSustainedKeys() noexcept;
    void stepGlobalMod(float& outLfo, float& outLfoNoise, float& outLfoPw, float& outVibCents) noexcept;
    void renderSamples(float* outL, float* right, int start, int count, float vol, float& pkL, float& pkR) noexcept;
    float nextGlobalRng() noexcept;

    double sr_{48000.0};
    float dt_{1.0f / 48000.0f};
    Pro008Patch patch_{};
    Pro008Calibration cal_{};
    std::array<Pro008Voice, kNumVoices> voices_{};
    abd::synth::GrooveArpeggiator arp_{};
    Pro008ArpConfig arpCfg_{};
    int lastPatchArpMode_{0};
    int lastPatchArpOct_{1};
    int lastPatchArpDiv_{1};
    float lastPatchArpGate_{0.5f};
    float lastPatchArpSwing_{0.0f};
    bool arpWasEnabled_{false};
    bool keysDown_[128]{};
    bool sustainDown_{false};
    HeldKeyStack monoHeld_{};
    HeldKeyStack uniHeld_{};

    int rrIndex_{0};
    uint32_t clockAge_{0};
    float lastPitch_{-1.0f};
    int presetIndex_{0};
    bool hasCustomName_{false};
    char customName_[24]{};
    Pro008MidiRouterState midiState_{};

    float pitchBend_{0.0f};
    float aftertouch_{0.0f};
    double bpm_{120.0};

    float lfoPhase_{0.0f};
    float lfoRand_{0.0f};
    float lfoNoise_{0.0f};
    float lfoPwSmooth_{0.0f};
    float vibPhase_{0.0f};
    uint64_t globalRng_{0x123456789ABCDEF1ULL};

    float dcX1L_{0.0f}, dcY1L_{0.0f};
    float dcX1R_{0.0f}, dcY1R_{0.0f};
    float dcAlpha_{0.998f};
    float rcLfoPw_{0.002f};
    float rcLfoNoise_{0.005f};
    float lfoNoiseScale_{1.0f};

    bool os2x_{true};
    double osSr_{48000.0};
    float osDt_{1.0f / 48000.0f};
    OutputStage2x os_;

    std::atomic<int> activeVoices_{0};
    std::atomic<float> peakL_{0.0f};
    std::atomic<float> peakR_{0.0f};
};

} // namespace abd::pro008::dsp
