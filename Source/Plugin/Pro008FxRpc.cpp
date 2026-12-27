#include "Pro008PluginAdapter.h"

#include <choc/text/choc_JSON.h>

#include <algorithm>
#include <cmath>
#include <string>
#include <string_view>

namespace abd::pro008::plugin
{

namespace
{
[[nodiscard]] int jsonInt(const choc::value::ValueView& v, const char* key, int def) noexcept
{
    if (!v.isObject() || !v.hasObjectMember(key)) return def;
    const auto& m = v[key];
    if (m.isInt() || m.isFloat()) return static_cast<int>(m.getWithDefault<double>(static_cast<double>(def)));
    if (m.isBool()) return m.getWithDefault<bool>(def) ? 1 : 0;
    return def;
}

[[nodiscard]] float jsonFloat(const choc::value::ValueView& v, const char* key, float def) noexcept
{
    if (!v.isObject() || !v.hasObjectMember(key)) return def;
    const auto& m = v[key];
    if (m.isInt() || m.isFloat()) return static_cast<float>(m.getWithDefault<double>(static_cast<double>(def)));
    return def;
}

[[nodiscard]] std::string jsonString(const choc::value::ValueView& v, const char* key)
{
    if (!v.isObject() || !v.hasObjectMember(key) || !v[key].isString()) return {};
    return v[key].get<std::string>();
}
} // namespace

std::string ABDPro008PluginEngine::handleFxBridgeCall(std::string_view method, std::string_view argsJson)
{
    static constexpr std::string_view kMethods[] = {
        "setFxSlotEngine", "setFxSlotParam", "setFxRackTopology", "getFxRackState",
        "setFxSlotBypass", "removeFxSlot", "setFxSlotPreset", "setFxSlotDucking",
        "setFxLimiter"
    };
    bool handled = false;
    for (const auto m : kMethods)
        if (method == m) { handled = true; break; }
    if (!handled) return {};

    choc::value::Value args;
    bool parsed = true;
    try
    {
        if (!argsJson.empty()) args = choc::json::parse(argsJson);
        else parsed = false;
    }
    catch (...)
    {
        parsed = false;
    }

    if (method == "getFxRackState")
        return fxRack_.toJson();

    if (method == "setFxRack")
    {
        if (!parsed || !args.isObject()) return "{\"ok\":false}";
        fxRack_.fromJson(args);
        return "{\"ok\":true}";
    }

    if (!parsed || !args.isObject()) return "{\"ok\":false}";

    int slot = jsonInt(args, "slot", jsonInt(args, "slotIdx", jsonInt(args, "bay", -1)));
    const int bayCount = fxRack_.getSlotCount();

    if (method == "setFxRackTopology")
    {
        const int topo = jsonInt(args, "topology", jsonInt(args, "topo", 0));
        fxRack_.setTopologyInt(topo);
        return "{\"ok\":true}";
    }

    if (method == "setFxLimiter")
    {
        if (args.hasObjectMember("enabled"))
            fxRack_.setLimiterEnabled(jsonInt(args, "enabled", 1) != 0);
        if (args.hasObjectMember("ceilingDb"))
            fxRack_.setLimiterCeilingDb(jsonFloat(args, "ceilingDb", -0.3f));
        return "{\"ok\":true}";
    }

    if (slot < 0 || slot >= bayCount) return "{\"ok\":false}";

    if (method == "setFxSlotEngine")
    {
        const std::string algoId = jsonString(args, "algoId").empty() ? jsonString(args, "id") : jsonString(args, "algoId");
        const int engine = jsonInt(args, "engine", jsonInt(args, "rackEngine", jsonInt(args, "fxId", 0)));
        const std::string name = jsonString(args, "name");
        if (algoId.empty() && engine <= 0)
        {
            fxRack_.removeSlotEngine(slot);
        }
        else
        {
            fxRack_.setSlotAlgorithm(slot, algoId, engine, name.empty() ? nullptr : name.c_str());
            if (engine > 0 && algoId.empty())
                fxRack_.setSlotEngine(slot, abd::dsp::normalizePolymorphicEngineType(engine), name.empty() ? nullptr : name.c_str());
        }
        return "{\"ok\":true}";
    }

    if (method == "setFxSlotParam")
    {
        const std::string key = jsonString(args, "key");
        const float value = jsonFloat(args, "value", 0.0f);
        if (key.empty() || !std::isfinite(value)) return "{\"ok\":false}";
        fxRack_.setSlotParamByKey(slot, key, value);
        return "{\"ok\":true}";
    }

    if (method == "setFxSlotBypass")
    {
        fxRack_.setSlotBypass(slot, jsonInt(args, "bypass", 0) != 0);
        return "{\"ok\":true}";
    }

    if (method == "removeFxSlot")
    {
        fxRack_.removeSlotEngine(slot);
        return "{\"ok\":true}";
    }

    if (method == "setFxSlotPreset")
    {
        fxRack_.setSlotPreset(slot, std::max(0, jsonInt(args, "preset", jsonInt(args, "index", 0))));
        return "{\"ok\":true}";
    }

    if (method == "setFxSlotDucking")
    {
        fxRack_.setSlotDucking(slot, jsonInt(args, "enabled", 0) != 0, jsonFloat(args, "amount", 0.6f));
        return "{\"ok\":true}";
    }

    return {};
}

} // namespace abd::pro008::plugin
