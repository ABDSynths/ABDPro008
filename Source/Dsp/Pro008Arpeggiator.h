#pragma once
// Pro008Arpeggiator.h — Pro-800 clock divisions & mode-to-motif mapping for abd::synth::GrooveArpeggiator.

#include <algorithm>

namespace abd::pro008::dsp
{

struct Pro008ArpClock
{
    static constexpr double kBeats[10] = { 2.0, 1.0, 0.75, 0.5, 0.5, 1.0 / 3.0, 0.25, 0.25, 1.0 / 6.0, 0.125 };
    static constexpr bool kBuiltInSwing[10] = { false, false, false, false, true, false, false, true, false, false };
    static constexpr int kResolutionToDiv[16] = { 9, 9, 8, 6, 5, 3, 2, 1, 2, 0, 0, 0, 0, 0, 0, 0 };

    [[nodiscard]] static constexpr int divisionFromSyncIdx(int idx) noexcept
    {
        return kResolutionToDiv[std::clamp(idx, 0, 15)];
    }

    // Pro-800 manual + PRO8-main: 1=Up, 2=Down, 3=Up/Down(exc), 4=Up+Down(inc), 5=Random, 6=AsPlayed
    [[nodiscard]] static constexpr int motifFromPro008Mode(int mode) noexcept
    {
        switch (std::clamp(mode, 0, 6))
        {
        case 1: return 0; // Up
        case 2: return 1; // Down
        case 3: return 3; // Alt2Exclusive
        case 4: return 2; // Alt1Inclusive
        case 5: return 4; // Random
        case 6: return 6; // AsPlayed
        default: return 0;
        }
    }
};

} // namespace abd::pro008::dsp
