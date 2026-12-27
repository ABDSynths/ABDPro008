#pragma once
// Pro008FxRack.h — 4-bay polymorphic FX chassis for ABDPro008.
// State is stored only in JSON presets (never SysEx). DSP lives in ABDShared.

#include <DspEffects/PolymorphicFxChassis.h>

#include <choc/text/choc_JSON.h>

#include <string>
#include <string_view>

namespace abd::pro008::plugin
{

class Pro008FxRack final : public abd::dsp::PolymorphicFxChassis
{
public:
    Pro008FxRack() noexcept : abd::dsp::PolymorphicFxChassis(4) {}

    [[nodiscard]] std::string toJson() const
    {
        return toJsonString();
    }

    void fromJson(const choc::value::ValueView& v)
    {
        if (!v.isObject()) return;
        try
        {
            const std::string json = choc::json::toString(v);
            (void) fromJsonString(json);
        }
        catch (...)
        {
        }
    }
};

} // namespace abd::pro008::plugin
