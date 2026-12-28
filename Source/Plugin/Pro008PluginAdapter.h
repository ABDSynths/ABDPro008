#pragma once
// Pro008PluginAdapter.h — PluginWrapper IPluginEngine adapter for ABDPro008.

#include "Dsp/Pro008Engine.h"
#include "PluginWrapper/IPluginEngine.h"
#include "PluginWrapper/ParamGrouping.h"
#include "PluginWrapper/PluginBridgeJson.h"
#include "PluginWrapper/PluginEngineBase.h"
#include "PluginWrapper/SpscQueue.h"
#include "Pro008FxRack.h"
#include "Pro008ParamSpecs.h"

#include <Core/ScopeFrameSerializer.h>
#include <Core/ScopeTap.h>
#include <DiagnosticProbe/DiagnosticSignalProbe.h>
#include <SynthCore/FlatParamStore.h>
#include <SynthCore/MidiClockFollower.h>

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>

namespace abd::pro008::plugin
{

struct UiCommand
{
    int type{0}; // 2=allNotesOff, 3=pitchBend, 4=modWheel, 5=sustainPedal, 6=tempoBpm
    float value{0.0f};
    bool down{false};
};
static_assert(std::is_trivially_copyable_v<UiCommand>, "UiCommand must be trivially copyable");

class ABDPro008PluginEngine final : public abd::plugin::PluginEngineBase
{
public:
    ABDPro008PluginEngine();
    ~ABDPro008PluginEngine() override = default;

    void prepare(double sampleRate, int maxBlockSize) noexcept override;
    void reset() noexcept override;

    [[nodiscard]] const char* getEngineTypeId() const noexcept override { return "pro800_synth"; }
    [[nodiscard]] const char* getEngineDisplayName() const noexcept override { return "ABDPro008"; }

    [[nodiscard]] int getFactoryPresetCount() const noexcept override;
    [[nodiscard]] const char* getFactoryPresetName(int index) const noexcept override;
    [[nodiscard]] int getFactoryPresetCategory(int index) const noexcept override;
    bool loadFactoryPreset(int index) noexcept override;
    [[nodiscard]] const char* getCurrentPresetName() const noexcept override;

    [[nodiscard]] bool setParamByKey(std::string_view key, float value) noexcept override;
    [[nodiscard]] bool getParamByKey(std::string_view key, float& outValue) const noexcept override;

    void noteOn(int midiNote, float velocity01, float accent01 = 0.0f) noexcept override;
    void noteOff(int midiNote) noexcept override;
    void allNotesOff() noexcept override;
    void setSustainPedal(bool down) noexcept override;
    void handleRawMidi(const std::uint8_t* data, std::size_t size) noexcept override;
    void setTransportContext(const abd::engines::EngineTransportContext& ctx) noexcept override;

    [[nodiscard]] bool renderBlock(float* outL, float* outR, int numSamples) noexcept override;

    [[nodiscard]] double currentTempoBpm() const noexcept { return engine_.tempoBpm(); }
    [[nodiscard]] int currentSyncSource() const noexcept { return std::clamp(static_cast<int>(engine_.patch().syncSource + 0.5f), 0, 2); }
    [[nodiscard]] bool currentBpmLocked() const noexcept { const int s = currentSyncSource(); return s == 0 || (s == 1 && hostBpm_ > 0.0) || (s == 2 && clockFollower_.hasLock()); }
    [[nodiscard]] bool currentMidiClockRunning() const noexcept { return clockFollower_.isRunning(); }
    [[nodiscard]] std::size_t getParamCount() const noexcept override { return descriptors_.size(); }
    [[nodiscard]] const abd::plugin::ParamDescriptor* getParamDescriptors() const noexcept override { return descriptors_.data(); }
    [[nodiscard]] float getParamByIndex(std::uint32_t index) const noexcept override;
    void setParamByIndex(std::uint32_t index, float plainValue) noexcept override;

    [[nodiscard]] std::uint32_t getLatencySamples() const noexcept override { return 0u; }
    [[nodiscard]] std::uint32_t getTailSamples() const noexcept override { return static_cast<std::uint32_t>(sampleRate_ * 2.0); }

    std::string handleCustomBridgeCall(std::string_view method, std::string_view argsJson) override;
    std::string handleFxBridgeCall(std::string_view method, std::string_view argsJson);
    [[nodiscard]] std::string serializeStateJson() const override;
    bool deserializeStateJson(std::string_view json) override;
    [[nodiscard]] std::string getTelemetryJson() const override;

private:
    void syncStoreFromEngine() noexcept;
    void queueTempoBpm(double bpm) noexcept { if (bpm > 10.0) uiCmdQueue_.push({ 6, static_cast<float>(bpm), false }); }

    double sampleRate_{48000.0};
    dsp::Pro008Engine engine_{};
    Pro008FxRack fxRack_{};
    abd::synth::DiagnosticSignalProbe probe_{};
    abd::scope::ScopeTap scopeTap_{ "Master Out", abd::scope::ScopeTapType::StereoAudio, 4096, "master_out" };
    abd::scope::ScopeFrameSerializer scopeSerializer_{ 512 };
    std::array<abd::plugin::ParamDescriptor, kSpecs.size()> descriptors_{};
    abd::synth::FlatParamStore<kSpecs.size()> paramStore_{};
    abd::plugin::ParamGroupRegistry groups_{};
    abd::plugin::SpscQueue<UiCommand, 256> uiCmdQueue_{};
    abd::synth::MidiClockFollower clockFollower_{};
    std::uint64_t clockSamples_{0};
    double internalBpm_{120.0};
    double hostBpm_{0.0};
};

} // namespace abd::pro008::plugin
