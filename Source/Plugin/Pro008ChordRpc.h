#pragma once
// Pro008ChordRpc.h — Chord Memory chordNotes JSON helpers for Pro-800 adapter RPC.

#include "Dsp/Pro008Patch.h"

#include <choc/text/choc_JSON.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>

namespace abd::pro008::plugin
{

[[nodiscard]] inline std::string chordNotesToJson(const dsp::Pro008Patch& patch)
{
    std::string out = "[";
    for (std::size_t i = 0; i < patch.chordNotes.size(); ++i)
    {
        if (i > 0) out += ',';
        out += std::to_string(static_cast<int>(patch.chordNotes[i]));
    }
    out += ']';
    return out;
}

inline bool parseChordNotesArray(const choc::value::ValueView& arr, dsp::Pro008Patch& patch)
{
    if (!arr.isArray()) return false;
    std::array<std::uint8_t, 8> notes{};
    notes.fill(255);
    const auto count = std::min<std::uint32_t>(8u, arr.size());
    for (std::uint32_t i = 0; i < count; ++i)
    {
        const double raw = arr[i].getWithDefault<double>(255.0);
        const int iv = static_cast<int>(std::lround(raw));
        notes[i] = (iv >= 0 && iv <= 127) ? static_cast<std::uint8_t>(iv) : 255u;
    }
    patch.chordNotes = notes;
    return true;
}

inline bool parseChordNotes(const choc::value::ValueView& v, dsp::Pro008Patch& patch)
{
    if (v.isArray()) return parseChordNotesArray(v, patch);
    if (!v.isObject()) return false;
    if (v.hasObjectMember("chordNotes") && parseChordNotes(v["chordNotes"], patch)) return true;
    if (v.hasObjectMember("notes") && parseChordNotes(v["notes"], patch)) return true;
    if (v.hasObjectMember("params") && parseChordNotes(v["params"], patch)) return true;
    return false;
}

} // namespace abd::pro008::plugin
