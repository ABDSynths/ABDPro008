#pragma once
// Pro008VoiceUtils.h — Utilidades de selección de voz (voiceMask, voicePriority).
// Strictly < 300 lines.

#include "Pro008Engine.h"
#include "Pro008Patch.h"

#include <algorithm>
#include <array>
#include <cstdint>

namespace abd::pro008::dsp
{

[[nodiscard]] inline bool voiceMaskEnabled(float voiceMask, int idx) noexcept
{
    const unsigned mask = static_cast<unsigned>(std::clamp(voiceMask, 0.0f, 255.0f));
    return (mask & (1u << static_cast<unsigned>(idx))) != 0u;
}

// Selecciona la nota ganadora de un stack de notas retenidas según voicePriority.
// 0=Last (última en el stack), 1=Low (nota MIDI más grave), 2=High (nota MIDI más aguda).
[[nodiscard]] inline int pickMonoNote(const Pro008Engine::HeldKeyStack& stack, float voicePriority) noexcept
{
    if (stack.empty()) return -1;
    const int vp = static_cast<int>(std::clamp(voicePriority, 0.0f, 2.0f));
    if (vp == 0) return stack.back().note; // Last: la más reciente (back)
    int bestIdx = 0;
    for (int i = 1; i < stack.count; ++i)
    {
        const int cur = stack.items[static_cast<std::size_t>(i)].note;
        const int best = stack.items[static_cast<std::size_t>(bestIdx)].note;
        if ((vp == 1 && cur < best) || (vp == 2 && cur > best)) bestIdx = i;
    }
    return stack.items[static_cast<std::size_t>(bestIdx)].note;
}

// Asigna una voz respetando voiceMask (bit i = 0 => voz i silenciada).
// Devuelve -1 si no hay voz disponible (todas matadas o sonando).
[[nodiscard]] inline int allocVoiceDsp(Pro008Voice* voices, int voiceCount, int& rrIndex, float voiceMask) noexcept
{
    for (int k = 1; k <= voiceCount; ++k)
    {
        const int idx = (rrIndex + k) % voiceCount;
        if (voiceMaskEnabled(voiceMask, idx) && !voices[idx].isGateOpen()) { rrIndex = idx; return idx; }
    }
    int newestIdx = -1; uint32_t newestAge = 0;
    for (int i = 0; i < voiceCount; ++i)
        if (voiceMaskEnabled(voiceMask, i) && voices[i].age() >= newestAge) { newestAge = voices[i].age(); newestIdx = i; }
    return newestIdx;
}

} // namespace abd::pro008::dsp
