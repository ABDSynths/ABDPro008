#pragma once
// Pro008Output.h — Thin delegating shim over abd::dsp::OversampledOutput2x in ABDShared/DspCore.
// Kept for backwards compatibility; prefers the shared 2x output stage.
// Strictly < 300 lines.

#include <DspCore/OversampledOutput2x.h>

namespace abd::pro008::dsp
{

using abd::dsp::FirLowpass;
using abd::dsp::Lp1;
using abd::dsp::BiquadLp2;
using abd::dsp::OversampledOutput2x;

using OutputStage2x = OversampledOutput2x;

} // namespace abd::pro008::dsp
