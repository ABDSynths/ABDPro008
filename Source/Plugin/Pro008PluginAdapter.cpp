#include "Pro008PluginAdapter.h"
#include "Dsp/Pro008FactoryPresets.h"

#include <algorithm>
#include <cmath>
#include <memory>

namespace abd::pro008::plugin
{

ABDPro008PluginEngine::ABDPro008PluginEngine()
{
    groups_.addGroup({ 1, "Oscillators", 0 });
    groups_.addGroup({ 2, "Filter", 0 });
    groups_.addGroup({ 3, "Envelopes", 0 });
    groups_.addGroup({ 4, "Modulation", 0 });
    groups_.addGroup({ 5, "LFO", 0 });
    groups_.addGroup({ 6, "Performance", 0 });
    groups_.addGroup({ 7, "Master", 0 });

    for (std::size_t i = 0; i < kSpecs.size(); ++i)
    {
        const auto& s = kSpecs[i];
        descriptors_[i] = { s.id, s.key, s.name, s.module, s.minVal, s.maxVal, s.defVal, s.flags };
        paramStore_.registerSlot(abd::synth::FlatParamSlotMeta{
            s.key, s.minVal, s.maxVal, s.defVal, (s.flags & (kParamStepped | kParamBoolean)) != 0u
        });
        groups_.assignParam(s.id, s.groupId);
    }

    (void)engine_.loadFactoryPreset(0);
    syncStoreFromEngine();
    engine_.prepare(48000.0, 512);
    fxRack_.prepare(48000.0);
    probe_.prepare(48000.0);
}

void ABDPro008PluginEngine::prepare(double sampleRate, int maxBlockSize) noexcept
{
    sampleRate_ = sampleRate > 1000.0 ? sampleRate : 48000.0;
    clockFollower_.prepare(sampleRate_);
    clockSamples_ = 0;
    engine_.prepare(sampleRate_, maxBlockSize);
    fxRack_.prepare(sampleRate_);
    probe_.prepare(sampleRate_);
}

void ABDPro008PluginEngine::reset() noexcept
{
    clockFollower_.reset(); clockSamples_ = 0;
    engine_.reset();
    fxRack_.reset();
    probe_.reset();
}

int ABDPro008PluginEngine::getFactoryPresetCount() const noexcept
{
    return static_cast<int>(dsp::getFactoryPresets().size());
}

const char* ABDPro008PluginEngine::getFactoryPresetName(int index) const noexcept
{
    const auto& list = dsp::getFactoryPresets();
    if (index < 0 || index >= static_cast<int>(list.size())) return "Init Saw";
    return list[static_cast<std::size_t>(index)].name;
}

int ABDPro008PluginEngine::getFactoryPresetCategory(int index) const noexcept
{
    const auto& list = dsp::getFactoryPresets();
    if (index < 0 || index >= static_cast<int>(list.size())) return 7;
    return list[static_cast<std::size_t>(index)].category;
}

bool ABDPro008PluginEngine::loadFactoryPreset(int index) noexcept
{
    const bool ok = engine_.loadFactoryPreset(index);
    if (ok) syncStoreFromEngine();
    return ok;
}

const char* ABDPro008PluginEngine::getCurrentPresetName() const noexcept
{
    return engine_.currentPresetName();
}

void ABDPro008PluginEngine::syncStoreFromEngine() noexcept
{
    const auto& p = engine_.patch();
    for (std::size_t i = 0; i < kSpecs.size(); ++i)
        paramStore_.setSlot(i, p.*(kSpecs[i].member));
}

bool ABDPro008PluginEngine::setParamByKey(std::string_view key, float value) noexcept
{
    if (!std::isfinite(value)) return false;
    for (std::size_t i = 0; i < kSpecs.size(); ++i)
    {
        if (key == kSpecs[i].key)
        {
            setParamByIndex(static_cast<std::uint32_t>(i), value);
            return true;
        }
    }
    return false;
}

bool ABDPro008PluginEngine::getParamByKey(std::string_view key, float& outValue) const noexcept
{
    for (std::size_t i = 0; i < kSpecs.size(); ++i)
    {
        if (key == kSpecs[i].key)
        {
            outValue = paramStore_.getSlot(i);
            return true;
        }
    }
    return false;
}

float ABDPro008PluginEngine::getParamByIndex(std::uint32_t index) const noexcept
{
    if (index >= descriptors_.size()) return 0.0f;
    return paramStore_.getSlot(index);
}

void ABDPro008PluginEngine::setParamByIndex(std::uint32_t index, float plainValue) noexcept
{
    if (index >= descriptors_.size() || !std::isfinite(plainValue)) return;
    const auto& d = descriptors_[index];
    float clamped = std::clamp(plainValue, d.minValue, d.maxValue);
    if ((d.flags & (kParamStepped | kParamBoolean)) != 0u)
        clamped = std::clamp(std::round(clamped), d.minValue, d.maxValue);
    paramStore_.setSlot(index, clamped);
    engine_.patch().*(kSpecs[index].member) = clamped;
    if (kSpecs[index].key == std::string_view("lfoDest")) engine_.patch().lfoOscTarget = (((static_cast<int>(clamped) & 24) == 8) ? 1.0f : (((static_cast<int>(clamped) & 24) == 16) ? 2.0f : 0.0f)); else if (kSpecs[index].key == std::string_view("lfoOscTarget")) engine_.patch().lfoDest = static_cast<float>(((static_cast<int>(engine_.patch().lfoDest) & ~24) | (clamped < 0.5f ? 24 : (clamped < 1.5f ? 8 : 16))));
}

void ABDPro008PluginEngine::noteOn(int midiNote, float velocity01, float /*accent01*/) noexcept
{
    PluginEngineBase::noteOn(midiNote, velocity01);
}

void ABDPro008PluginEngine::noteOff(int midiNote) noexcept
{
    PluginEngineBase::noteOff(midiNote);
}

void ABDPro008PluginEngine::allNotesOff() noexcept
{
    uiCmdQueue_.push({ 2, 0.0f, false });
}

void ABDPro008PluginEngine::setSustainPedal(bool down) noexcept
{
    PluginEngineBase::setSustainPedal(down);
}

void ABDPro008PluginEngine::handleRawMidi(const std::uint8_t* data, std::size_t size) noexcept
{
    if (!data || size == 0 || size > 3) return;
    if (size == 1 && clockFollower_.handleByte(data[0], clockSamples_)) return;
    const std::uint8_t status = data[0] & 0xF0u;
    if (status == 0x90u || status == 0x80u) return;
    if (status == 0xB0u && size >= 2)
    {
        const std::uint8_t cc = data[1] & 0x7Fu;
        if (cc == 64 || cc == 120 || cc == 123) return;
    }
    PluginEngineBase::handleRawMidi(data, size);
}

void ABDPro008PluginEngine::setTransportContext(const abd::engines::EngineTransportContext& ctx) noexcept
{
    hostBpm_ = (std::isfinite(ctx.bpm) && ctx.bpm > 10.0) ? std::clamp(ctx.bpm, 20.0, 300.0) : 0.0;
}

bool ABDPro008PluginEngine::renderBlock(float* outL, float* outR, int numSamples) noexcept
{
    if (!outL || numSamples <= 0) return true;
    float* right = outR ? outR : outL;

    UiCommand cmd{};
    while (uiCmdQueue_.pop(cmd))
    {
        if (cmd.type == 2) engine_.allNotesOff();
        else if (cmd.type == 3) engine_.setPitchBend(cmd.value);
        else if (cmd.type == 4) engine_.setModWheel(cmd.value);
        else if (cmd.type == 5) engine_.setSustainPedal(cmd.down);
        else if (cmd.type == 6) internalBpm_ = std::clamp(static_cast<double>(cmd.value), 20.0, 300.0);
    }

    abd::synth::MidiEvent evs[64];
    const std::size_t nEv = drainStagedMidi(evs);
    for (std::size_t i = 0; i < nEv; ++i)
    {
        const std::uint8_t status = evs[i].data[0] & 0xF0u;
        engine_.handleMidiMessage(evs[i].data, evs[i].size);
        if ((status == 0xB0u && evs[i].size >= 3) || (status == 0xC0u && evs[i].size >= 2))
            syncStoreFromEngine();
    }

    clockFollower_.advance(clockSamples_);
    double bpm = internalBpm_;
    const int sync = std::clamp(static_cast<int>(std::lround(engine_.patch().syncSource)), 0, 2);
    if (sync == 1 && hostBpm_ > 0.0) bpm = hostBpm_;
    else if (sync == 2 && clockFollower_.hasLock()) bpm = clockFollower_.estimatedBpm();
    engine_.setTempoBpm(bpm);
    engine_.renderBlock(outL, right, numSamples);
    clockSamples_ += static_cast<std::uint64_t>(numSamples);
    fxRack_.processStereo(outL, right, numSamples);
    if (probe_.isEnabled())
    {
        if (probe_.isInjectingAt(1))
            (void)probe_.injectStereoBuffer(1, outL, right, numSamples, false);
        else if (probe_.isInjectingAt(2))
            (void)probe_.injectStereoBuffer(2, outL, right, numSamples, true);
    }
    scopeTap_.writeStereo(outL, right, static_cast<std::size_t>(numSamples));
    return !engine_.isIdle() || probe_.isEnabled();
}

} // namespace abd::pro008::plugin

namespace abd::plugin
{

const PluginDescriptor& getPluginDescriptor()
{
    static const PluginDescriptor kDesc{
        "com.abdsynths.abdpro008",
        "ABDPro008",
        "ABD Synths",
        "https://abdsynths.com",
        "0.1.0",
        "ABDPro008 8-Voice Analog Polysynth",
        'PR08',
        1280,
        800,
        true,
        true,
        0u,
    };
    return kDesc;
}

std::unique_ptr<IPluginEngine> createPluginEngine()
{
    return std::make_unique<abd::pro008::plugin::ABDPro008PluginEngine>();
}

} // namespace abd::plugin
