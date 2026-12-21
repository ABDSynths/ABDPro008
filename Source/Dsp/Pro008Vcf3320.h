#pragma once
// Pro008Vcf3320.h — Shim over abd::dsp::Cem3320Vcf (ABDShared/DspCore) with the
// Pro-800 calibration profile (warp ~35 kHz n=3, KSLOPE 0.015, resonanceK Hermite,
// RHF 0.70 / RQ 0.30, soft OTA saturation). Kept for backwards compatibility;
// the canonical implementation lives in ABDShared/Code/DspCore/DspCem3320Vcf.h.
// Strictly < 300 lines.

#include <DspCore/DspCem3320Vcf.h>

namespace abd::pro008::dsp
{

using abd::dsp::Cem3320Profile;
using abd::dsp::Cem3320Vcf;

class Pro008Vcf3320 : public Cem3320Vcf
{
public:
    Pro008Vcf3320() noexcept : Cem3320Vcf(Cem3320Profile::pro800()) {}
};

} // namespace abd::pro008::dsp
