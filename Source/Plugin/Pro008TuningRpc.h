#pragma once
// Pro008TuningRpc.h — Thin Pro-800 RPC adapter delegating to abd::synth::MicroTuningTable.

#include "Dsp/Pro008Patch.h"

#include <SynthCore/MicroTuningTable.h>
#include <choc/text/choc_JSON.h>

#include <algorithm>
#include <array>
#include <string>

namespace abd::pro008::plugin
{

[[nodiscard]] inline std::string tunePerNoteCentsToJson(const dsp::Pro008Patch& patch)
{
    return abd::synth::MicroTuningTable::arrayToJson(patch.tunePerNoteCents);
}

inline bool parseTuneArray(const choc::value::ValueView& arr, dsp::Pro008Patch& patch)
{
    if (!arr.isArray()) return false;
    std::array<float, 12> cents{};
    const auto count = std::min<std::uint32_t>(12u, arr.size());
    for (std::uint32_t i = 0; i < count; ++i)
        cents[i] = static_cast<float>(arr[i].getWithDefault<double>(0.0));
    abd::synth::MicroTuningTable::clampArray(cents);
    patch.tunePerNoteCents = cents;
    return true;
}

inline bool parseTunePerNoteCents(const choc::value::ValueView& v, dsp::Pro008Patch& patch)
{
    if (v.isArray()) return parseTuneArray(v, patch);
    if (!v.isObject()) return false;
    if (v.hasObjectMember("tunePerNoteCents") && parseTunePerNoteCents(v["tunePerNoteCents"], patch)) return true;
    if (v.hasObjectMember("cents") && parseTunePerNoteCents(v["cents"], patch)) return true;
    if (v.hasObjectMember("params") && parseTunePerNoteCents(v["params"], patch)) return true;
    return false;
}

} // namespace abd::pro008::plugin
