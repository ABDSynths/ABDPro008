#pragma once
// Pro008Env.h — Thin shim delegating to canonical abd::synth::DualCurveAdsr in ABDShared::SynthCore.

#include <SynthCore/DualCurveAdsr.h>

namespace abd::pro008::dsp
{
using Pro008Env = abd::synth::DualCurveAdsr;
} // namespace abd::pro008::dsp
