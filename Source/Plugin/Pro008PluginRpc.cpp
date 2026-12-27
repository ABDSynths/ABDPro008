#include "Pro008PluginAdapter.h"
#include "Pro008Base64.h"
#include "Pro008ChordRpc.h"
#include "Pro008TuningRpc.h"
#include "Dsp/Pro008FactoryPresets.h"
#include "Dsp/Pro008SysExCodec.h"

#include <choc/text/choc_JSON.h>

#include <algorithm>
#include <sstream>
#include <string>
#include <string_view>

namespace abd::pro008::plugin
{

namespace
{
[[nodiscard]] inline bool jsonBool(const choc::value::ValueView& v, const char* key, bool def) noexcept
{
    if (!v.hasObjectMember(key)) return def;
    const auto& m = v[key];
    if (m.isBool()) return m.getWithDefault<bool>(def);
    if (m.isInt() || m.isFloat()) return m.getWithDefault<double>(def ? 1.0 : 0.0) > 0.5;
    return def;
}

[[nodiscard]] inline int rateStrToSyncIdx(std::string_view rate) noexcept
{
    static constexpr const char* kRates[16] = {
        "1/48", "1/32", "1/24", "1/16", "1/12", "1/8", "1/6", "1/4",
        "1/4.", "1/2", "1/2.", "1/1", "3/2", "2/1", "3/1", "4/1"
    };
    if (rate == "1/8T") return 4;
    if (rate == "1/16T") return 2;
    for (int i = 0; i < 16; ++i) if (rate == kRates[i]) return i;
    return 3;
}

[[nodiscard]] inline int rateToDiv(std::string_view r) noexcept
{
    if (r == "HALF") return 0; if (r == "QTR" || r == "1/4") return 1;
    if (r == "8th D" || r == "1/4D" || r == "1/8 D") return 2;
    if (r == "8th" || r == "1/8") return 3; if (r == "8th S" || r == "1/8 S") return 4;
    if (r == "8th T" || r == "1/8T" || r == "1/8 T") return 5; if (r == "16th" || r == "1/16") return 6;
    if (r == "16th S" || r == "1/16 S") return 7; if (r == "16th T" || r == "1/16T" || r == "1/16 T") return 8;
    if (r == "32nd" || r == "1/32") return 9; return -1;
}

inline dsp::Pro008ArpConfig parseArpJson(const choc::value::ValueView& a, const dsp::Pro008ArpConfig& base) noexcept
{
    dsp::Pro008ArpConfig cfg = base;
    bool divSet = false;
    cfg.enabled = jsonBool(a, "enabled", cfg.enabled);
    if (a.hasObjectMember("mode")) {
        const int m = std::clamp(static_cast<int>(std::lround(a["mode"].getWithDefault<double>(0.0))), 0, 6);
        cfg.enabled = (m > 0);
        if (m > 0) cfg.motif = dsp::Pro008ArpClock::motifFromPro008Mode(m);
    }
    if (a.hasObjectMember("motif")) cfg.motif = static_cast<int>(a["motif"].getWithDefault<double>(cfg.motif));
    if (a.hasObjectMember("rate")) {
        const std::string rate = a["rate"].getWithDefault<std::string>("1/16");
        const int rd = rateToDiv(rate);
        if (rd >= 0) cfg.div = rd; else { cfg.syncIdx = rateStrToSyncIdx(rate); cfg.div = -1; }
        divSet = true;
    }
    if (a.hasObjectMember("syncIdx") && !divSet) { cfg.syncIdx = static_cast<int>(a["syncIdx"].getWithDefault<double>(cfg.syncIdx)); cfg.div = -1; }
    if (a.hasObjectMember("div")) cfg.div = static_cast<int>(a["div"].getWithDefault<double>(cfg.div));
    const char* octKey = a.hasObjectMember("octaves") ? "octaves" : (a.hasObjectMember("oct") ? "oct" : nullptr);
    if (octKey) cfg.octaves = static_cast<int>(a[octKey].getWithDefault<double>(cfg.octaves));
    if (a.hasObjectMember("gate")) {
        const double g = a["gate"].getWithDefault<double>(80.0);
        cfg.gate = static_cast<float>(g > 1.5 ? g / 100.0 : g);
    }
    if (a.hasObjectMember("swing")) {
        const double sw = a["swing"].getWithDefault<double>(50.0);
        cfg.swing = static_cast<float>(sw > 1.5 ? (sw - 50.0) * 2.0 : sw);
    }
    if (a.hasObjectMember("latch")) cfg.latch = static_cast<int>(a["latch"].getWithDefault<double>(cfg.latch));
    cfg.keySync = jsonBool(a, "keySync", cfg.keySync);
    cfg.maskEnabled = jsonBool(a, "maskEnabled", true);
    if (a.hasObjectMember("steps") && a["steps"].isArray()) {
        const auto& st = a["steps"];
        const auto cnt = std::min<std::uint32_t>(32u, st.size());
        for (std::uint32_t i = 0; i < cnt; ++i)
            cfg.steps[i] = st[i].getWithDefault<double>(1.0) > 0.5 ? 1u : 0u;
    }
    return cfg;
}
} // namespace

std::string ABDPro008PluginEngine::serializeStateJson() const
{
    std::string base = PluginEngineBase::serializeStateJson();
    const auto pos = base.rfind('}');
    if (pos == std::string::npos) return base;
    base.insert(pos, ",\"fxRack\":" + fxRack_.toJson() + ",\"chordNotes\":" + chordNotesToJson(engine_.patch()) + ",\"tunePerNoteCents\":" + tunePerNoteCentsToJson(engine_.patch()));
    return base;
}

bool ABDPro008PluginEngine::deserializeStateJson(std::string_view json)
{
    const bool ok = PluginEngineBase::deserializeStateJson(json);
    try {
        const auto parsed = choc::json::parse(json);
        if (parsed.isObject()) {
            if (parsed.hasObjectMember("arp") && parsed["arp"].isObject())
                engine_.setArpConfig(parseArpJson(parsed["arp"], engine_.arpConfig()));
            if (parsed.hasObjectMember("fxRack") && parsed["fxRack"].isObject())
                fxRack_.fromJson(parsed["fxRack"]);
            if (parsed.hasObjectMember("chordNotes")) parseChordNotes(parsed["chordNotes"], engine_.patch());
            if (parsed.hasObjectMember("tunePerNoteCents")) parseTunePerNoteCents(parsed["tunePerNoteCents"], engine_.patch());
            const auto& params = (parsed.hasObjectMember("params") && parsed["params"].isObject()) ? parsed["params"] : parsed;
            if (params.hasObjectMember("lfoDest")) {
                const auto& d = params["lfoDest"];
                if (d.isInt() || d.isFloat()) (void)setParamByKey("lfoDest", static_cast<float>(d.getWithDefault<double>(0.0)));
            }
        }
    } catch (...) {}
    return ok;
}

std::string ABDPro008PluginEngine::handleCustomBridgeCall(std::string_view method, std::string_view argsJson)
{
    choc::value::Value args;
    bool parsed = false;
    try { if (!argsJson.empty()) { args = choc::json::parse(argsJson); parsed = true; } } catch (...) { parsed = false; }
    if (const auto fxReply = handleFxBridgeCall(method, argsJson); !fxReply.empty()) return fxReply;

    if (method == "getParamGroups" && groups_.validate())
        return std::string("{\"groupCount\":") + std::to_string(groups_.groups().size()) + "}";

    if (method == "getFactoryPresets")
    {
        const auto& list = dsp::getFactoryPresets();
        std::ostringstream os;
        os << "{\"presets\":[";
        for (std::size_t i = 0; i < list.size(); ++i)
        {
            if (i > 0) os << ',';
            os << "{\"index\":" << i
               << ",\"name\":\"" << abd::plugin::jsonEscape(list[i].name) << "\""
               << ",\"category\":" << list[i].category << '}';
        }
        os << "]}";
        return os.str();
    }

    if (method == "loadFactoryPreset")
    {
        if (!parsed || !args.isObject()) return "{\"ok\":false}";
        const int idx = static_cast<int>(args["index"].getWithDefault<double>(0.0));
        return loadFactoryPreset(idx) ? serializeStateJson() : "{\"ok\":false}";
    }

    if (method == "setStateJson")
    {
        if (!parsed || !args.isObject()) return "{\"ok\":false}";
        const std::string sj = args["stateJson"].getWithDefault<std::string>("");
        return deserializeStateJson(sj) ? "{\"ok\":true}" : "{\"ok\":false}";
    }

    if (method == "getStateJson" || method == "getSynthState")
        return serializeStateJson();

    if (method == "allNotesOff")
    {
        uiCmdQueue_.push({ 2, 0.0f, false });
        return "{\"ok\":true}";
    }

    if (method == "setPitchBend")
    {
        if (!parsed || !args.isObject()) return "{\"ok\":false}";
        const float v = std::clamp(static_cast<float>(args["value"].getWithDefault<double>(0.0)), -1.0f, 1.0f);
        uiCmdQueue_.push({ 3, v, false });
        return "{\"ok\":true}";
    }

    if (method == "setModWheel")
    {
        if (!parsed || !args.isObject()) return "{\"ok\":false}";
        const float v = std::clamp(static_cast<float>(args["value"].getWithDefault<double>(0.0)), 0.0f, 1.0f);
        uiCmdQueue_.push({ 4, v, false });
        return "{\"ok\":true}";
    }

    if (method == "setSustainPedal")
    {
        if (!parsed || !args.isObject()) return "{\"ok\":false}";
        uiCmdQueue_.push({ 5, 0.0f, jsonBool(args, "down", false) });
        return "{\"ok\":true}";
    }

    if (method == "setTempoBPM")
    {
        if (!parsed || !args.isObject()) return "{\"ok\":false}";
        queueTempoBpm(args["bpm"].getWithDefault<double>(120.0));
        return "{\"ok\":true}";
    }

    if (method == "importSyxBase64")
    {
        if (!parsed || !args.isObject()) return "{\"ok\":false}";
        const std::string b64 = args["base64"].getWithDefault<std::string>("");
        const int reqIdx = static_cast<int>(args["slotIndex"].getWithDefault<double>(0.0));
        const auto bytes = base64Decode(b64);
        std::vector<dsp::SysExPatchEntry> entries;
        dsp::parseSyxStream(bytes.data(), bytes.size(), entries);
        if (entries.empty()) return "{\"ok\":false,\"error\":\"no_patches\"}";
        const int idx = std::clamp(reqIdx, 0, static_cast<int>(entries.size()) - 1);
        const auto& chosen = entries[static_cast<std::size_t>(idx)];
        engine_.setPatch(chosen.patch);
        engine_.setCustomPresetName(chosen.name.empty() ? "SysEx Patch" : chosen.name);
        syncStoreFromEngine();
        std::ostringstream os;
        os << "{\"ok\":true,\"count\":" << entries.size()
           << ",\"loadedIndex\":" << idx
           << ",\"presetName\":\"" << abd::plugin::jsonEscape(engine_.currentPresetName()) << "\""
           << ",\"state\":" << serializeStateJson() << '}';
        return os.str();
    }

    if (method == "exportPatchSyxBase64")
    {
        const int slot = parsed && args.isObject() ? std::clamp(static_cast<int>(args["slot"].getWithDefault<double>(0.0)), 0, 399) : 0;
        std::vector<std::uint8_t> msg;
        const std::string name = engine_.currentPresetName() ? engine_.currentPresetName() : "Init Saw";
        dsp::buildSyxMessage(engine_.patch(), name, slot, msg);
        std::ostringstream os;
        os << "{\"ok\":true,\"slot\":" << slot
           << ",\"presetName\":\"" << abd::plugin::jsonEscape(name) << "\""
           << ",\"base64\":\"" << base64Encode(msg.data(), msg.size()) << "\"}";
        return os.str();
    }

    if (method == "setDiagnosticProbe")
    {
        if (!parsed || !args.isObject()) return "{\"ok\":false}";
        const bool enabled = jsonBool(args, "enabled", false);
        const int pointId = static_cast<int>(args["pointId"].getWithDefault<double>(1.0));
        const float freqHz = static_cast<float>(args["freqHz"].getWithDefault<double>(440.0));
        const float level = static_cast<float>(args["level"].getWithDefault<double>(0.25));
        const int wf = static_cast<int>(args["waveform"].getWithDefault<double>(0.0));
        probe_.setFrequencyHz(freqHz);
        probe_.setLevel(level);
        probe_.setWaveform(static_cast<abd::synth::ProbeWaveform>(std::clamp(wf, 0, 3)));
        probe_.setInjectionPoint(enabled ? std::clamp(pointId, 1, 63) : 0);
        return "{\"ok\":true}";
    }

    if (method == "setScopeActive") { scopeTap_.setActive(parsed && args.isObject() && jsonBool(args, "active", false)); return "{\"ok\":true}"; }
    if (method == "getScopeFrame") { const auto f = scopeSerializer_.serializeActiveFrame(&scopeTap_, static_cast<float>(sampleRate_)); return f.empty() ? "{}" : f; }

    if (method == "setArpConfig" || method == "setArp")
    {
        if (!parsed || !args.isObject()) return "{\"ok\":false}";
        if (args.hasObjectMember("mode")) engine_.patch().arpMode = static_cast<float>(std::clamp(static_cast<int>(std::lround(args["mode"].getWithDefault<double>(0.0))), 0, 6));
        if (args.hasObjectMember("bpm")) queueTempoBpm(args["bpm"].getWithDefault<double>(120.0));
        if (args.hasObjectMember("lfos")) engine_.patch().lfoSync = (args["lfos"].getWithDefault<double>(0.0) > 0.5) ? 1.0f : 0.0f;
        if (args.hasObjectMember("lfod")) engine_.patch().lfoDiv = static_cast<float>(std::clamp(static_cast<int>(std::lround(args["lfod"].getWithDefault<double>(4.0))), 0, 10));
        if (args.hasObjectMember("lfos") || args.hasObjectMember("lfod")) syncStoreFromEngine();
        engine_.setArpConfig(parseArpJson(args, engine_.arpConfig()));
        return "{\"ok\":true}";
    }

    if (method == "setLfoSync" || method == "lfosync")
    {
        if (!parsed || !args.isObject()) return "{\"ok\":false}";
        const bool on = jsonBool(args, "on", jsonBool(args, "enabled", engine_.patch().lfoSync >= 0.5f));
        const int div = static_cast<int>(std::lround(args["div"].getWithDefault<double>(engine_.patch().lfoDiv)));
        engine_.patch().lfoSync = on ? 1.0f : 0.0f;
        engine_.patch().lfoDiv = static_cast<float>(std::clamp(div, 0, 10));
        syncStoreFromEngine();
        return "{\"ok\":true}";
    }

    if (method == "setChordMemory") return (parsed && parseChordNotes(args, engine_.patch())) ? "{\"ok\":true}" : "{\"ok\":false}";
    if (method == "setMicroTuning") return (parsed && parseTunePerNoteCents(args, engine_.patch())) ? "{\"ok\":true}" : "{\"ok\":false}";
    if (method == "setFxRack") { if (!parsed || !args.isObject()) return "{\"ok\":false}"; fxRack_.fromJson(args); return "{\"ok\":true}"; }

    return "{}";
}

std::string ABDPro008PluginEngine::getTelemetryJson() const
{
    const char* preset = getCurrentPresetName();
    std::ostringstream os;
    os << "{\"activeVoices\":" << engine_.activeVoices()
       << ",\"peakL\":" << engine_.peakL() << ",\"peakR\":" << engine_.peakR()
       << ",\"limiterGainReductionDb\":" << fxRack_.limiterGrDb()
       << ",\"syncSource\":" << currentSyncSource() << ",\"bpm\":" << engine_.tempoBpm() << ",\"bpmLocked\":" << (currentBpmLocked() ? "true" : "false") << ",\"midiClockRunning\":" << (currentMidiClockRunning() ? "true" : "false")
       << ",\"presetName\":\"" << abd::plugin::jsonEscape(preset ? preset : "") << "\"}";
    return os.str();
}

} // namespace abd::pro008::plugin
