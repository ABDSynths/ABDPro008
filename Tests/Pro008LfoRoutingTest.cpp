#include "Dsp/Pro008Voice.h"
#include "Dsp/Pro008Curves.h"
#include "Dsp/Pro008MidiMap.h"
#include "Dsp/Pro008SysExCodec.h"
#include "Plugin/Pro008PluginAdapter.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>

namespace
{

bool lfoModulates(float lfoDest, float legacyTarget, bool oscB)
{
    using namespace abd::pro008::dsp;
    Pro008Patch p;
    p.oscALevel = oscB ? 0.0f : 127.0f; p.oscBLevel = oscB ? 127.0f : 0.0f;
    p.oscASaw = oscB ? 0.0f : 1.0f; p.oscBSaw = oscB ? 1.0f : 0.0f;
    p.noiseAmount = 0; p.filterCutoff = 127; p.filterResonance = 0; p.filterEnvAmount = 64; p.filterKeyTrack = 0;
    p.pitchbendRange = 127; p.bendTarget = 1; p.voiceSpread = 0;
    p.lfoDest = lfoDest; p.lfoOscTarget = legacyTarget; p.lfoAmount = 100.0f; p.lfoShape = 1.0f; p.lfoRange = 1.0f; p.modDelay = 0.0f;
    Pro008Calibration cal;
    auto run = [&](float lfoVal) {
        Pro008Voice v; v.prepare(48000.0, 0); v.startNote(60, 1.0f, -1.0f, p, 1, -1, true);
        std::vector<float> out(600);
        for (int s = 0; s < 600; ++s) { VoiceModInputs m; m.lfo = lfoVal; float l = 0.0f, r = 0.0f; v.renderSample(p, cal, m, l, r); out[static_cast<std::size_t>(s)] = l; }
        return out;
    };
    const auto pos = run(1.0f), neg = run(-1.0f);
    float diff = 0.0f;
    for (std::size_t s = 200; s < pos.size(); ++s) diff = std::max(diff, std::fabs(pos[s] - neg[s]));
    return diff > 1.0e-4f;
}

} // namespace

int main()
{
    using namespace abd::pro008::dsp;
    // LFO->VCF LUT (PCHIP monótona): valores clave fijados contra regresiones.
    const float lutU[4] = { 0.125f, 0.5f, 0.756f, 1.0f };
    const float lutOct[4] = { 0.49f, 2.48f, 4.40f, 4.96f };
    for (int i = 0; i < 4; ++i) {
        if (std::fabs(lfoFilterOct(lutU[i]) - lutOct[i]) > 1.0e-4f) {
            std::fprintf(stderr, "FAIL: lfoFilterOct(%.3f)=%.4f expected %.4f\n", lutU[i], lfoFilterOct(lutU[i]), lutOct[i]);
            return 1;
        }
    }
    // Bits 8/16 directly route LFO to oscillators; sin bits 8/16 ni target legacy, Freq va a A+B (fixups5/8).
    if (!lfoModulates(1.0f, 0.0f, false) || !lfoModulates(1.0f, 0.0f, true)) { std::fprintf(stderr, "FAIL: LFO Freq-only no modula A+B\n"); return 1; }
    if (!lfoModulates(9.0f, 0.0f, false) || lfoModulates(9.0f, 0.0f, true)) { std::fprintf(stderr, "FAIL: LFO bit 8 routing\n"); return 1; }
    if (lfoModulates(17.0f, 0.0f, false) || !lfoModulates(17.0f, 0.0f, true)) { std::fprintf(stderr, "FAIL: LFO bit 16 routing\n"); return 1; }
    if (!lfoModulates(25.0f, 0.0f, false) || !lfoModulates(25.0f, 0.0f, true)) { std::fprintf(stderr, "FAIL: LFO A+B routing\n"); return 1; }
    // Legacy lfoOscTarget still maps 1=A and 2=B when bits are unset.
    if (!lfoModulates(1.0f, 1.0f, false) || lfoModulates(1.0f, 1.0f, true)) { std::fprintf(stderr, "FAIL: legacy lfoOscTarget=A\n"); return 1; }
    if (lfoModulates(1.0f, 2.0f, false) || !lfoModulates(1.0f, 2.0f, true)) { std::fprintf(stderr, "FAIL: legacy lfoOscTarget=B\n"); return 1; }
    // Bit 64 (VCA) se conserva como dato (0..127) y no enruta modulacion audible.
    if (lfoModulates(64.0f, 0.0f, false) || lfoModulates(64.0f, 0.0f, true)) { std::fprintf(stderr, "FAIL: lfoDest bit64 no debe modular\n"); return 1; }
    if (!lfoModulates(65.0f, 0.0f, false) || !lfoModulates(65.0f, 0.0f, true)) { std::fprintf(stderr, "FAIL: lfoDest 65 (Freq+VCA) debe modular Freq A+B\n"); return 1; }
    if (lfoModulates(81.0f, 0.0f, false) || !lfoModulates(81.0f, 0.0f, true)) { std::fprintf(stderr, "FAIL: lfoDest 81 (Freq+Osc B+VCA) routing\n"); return 1; }

    // FW 1.4.6: CC59 no enruta nada audible (fixups8); solo los switches CC74/75/76 fijan bits 1/2/4.
    Pro008Patch mp; Pro008MidiCcState mcs;
    applyPatchMidiCc(mp, mcs, 59, 9);
    if (mp.lfoDest != 0.0f || mp.lfoOscTarget != 0.0f) { std::fprintf(stderr, "FAIL: CC59 no-op dest=%.0f target=%.0f\n", mp.lfoDest, mp.lfoOscTarget); return 1; }
    applyPatchMidiCc(mp, mcs, 59, 1);
    if (mp.lfoDest != 0.0f || mp.lfoOscTarget != 0.0f) { std::fprintf(stderr, "FAIL: CC59 no-op (val=1) dest=%.0f target=%.0f\n", mp.lfoDest, mp.lfoOscTarget); return 1; }
    applyPatchMidiCc(mp, mcs, 74, 64);
    applyPatchMidiCc(mp, mcs, 75, 64);
    applyPatchMidiCc(mp, mcs, 76, 64);
    if (mp.lfoDest != 7.0f) { std::fprintf(stderr, "FAIL: CC74/75/76 ON dest=%.0f\n", mp.lfoDest); return 1; }
    applyPatchMidiCc(mp, mcs, 74, 0);
    if (mp.lfoDest != 6.0f) { std::fprintf(stderr, "FAIL: CC74 OFF dest=%.0f\n", mp.lfoDest); return 1; }

    // SysEx legacy build maps lfoOscTarget 1/2 to bits and keeps Freq-only clear.
    Pro008Patch sp; sp.lfoDest = 1.0f; sp.lfoOscTarget = 0.0f;
    std::vector<std::uint8_t> msg; buildSyxMessage(sp, "FreqOnly", 0, msg);
    std::vector<SysExPatchEntry> entries; parseSyxStream(msg.data(), msg.size(), entries);
    if (entries.size() != 1 || entries[0].patch.lfoDest != 1.0f || entries[0].patch.lfoOscTarget != 0.0f) { std::fprintf(stderr, "FAIL: SysEx Freq-only roundtrip\n"); return 1; }
    Pro008Patch spLegacy; spLegacy.lfoDest = 0.0f; spLegacy.lfoOscTarget = 1.0f;
    buildSyxMessage(spLegacy, "LegacyA", 1, msg);
    parseSyxStream(msg.data(), msg.size(), entries);
    if (entries.size() != 1 || entries[0].patch.lfoDest != 8.0f || entries[0].patch.lfoOscTarget != 1.0f) { std::fprintf(stderr, "FAIL: SysEx legacy lfoOscTarget=A\n"); return 1; }

    // Plugin state JSON roundtrip keeps Freq-only (lfoDest=1) without clobbering it to A+B.
    auto be = abd::plugin::createPluginEngine(); be->prepare(48000.0, 512);
    (void)be->setParamByKey("lfoDest", 9.0f); (void)be->setParamByKey("lfoDest", 1.0f);
    float rd = -1.0f, rt = -1.0f;
    auto be2 = abd::plugin::createPluginEngine();
    if (!be2->deserializeStateJson(be->serializeStateJson()) || !be2->getParamByKey("lfoDest", rd) || !be2->getParamByKey("lfoOscTarget", rt)
        || std::fabs(rd - 1.0f) > 1.0e-4f || std::fabs(rt) > 1.0e-4f) { std::fprintf(stderr, "FAIL: lfoDest JSON roundtrip dest=%.1f target=%.1f\n", rd, rt); return 1; }

    // Esquema/params a 0..127: bit 64 (VCA) sobrevive como dato en los 83 parametros.
    auto bv = abd::plugin::createPluginEngine(); bv->prepare(48000.0, 512);
    (void)bv->setParamByKey("lfoDest", 65.0f);
    if (!bv->getParamByKey("lfoDest", rd) || !bv->getParamByKey("lfoOscTarget", rt)
        || std::fabs(rd - 65.0f) > 1.0e-4f || std::fabs(rt) > 1.0e-4f) { std::fprintf(stderr, "FAIL: lfoDest bit64 param dest=%.1f target=%.1f\n", rd, rt); return 1; }
    (void)bv->setParamByKey("lfoDest", 200.0f);
    if (!bv->getParamByKey("lfoDest", rd) || std::fabs(rd - 127.0f) > 1.0e-4f) { std::fprintf(stderr, "FAIL: lfoDest max 127 dest=%.1f\n", rd); return 1; }
    (void)bv->setParamByKey("lfoDest", 65.0f);
    auto bv2 = abd::plugin::createPluginEngine();
    if (!bv2->deserializeStateJson(bv->serializeStateJson()) || !bv2->getParamByKey("lfoDest", rd) || !bv2->getParamByKey("lfoOscTarget", rt)
        || std::fabs(rd - 65.0f) > 1.0e-4f || std::fabs(rt) > 1.0e-4f) { std::fprintf(stderr, "FAIL: lfoDest bit64 JSON dest=%.1f target=%.1f\n", rd, rt); return 1; }

    // Telemetry exposes active sync source, BPM lock and MIDI clock running state.
    auto te = abd::plugin::createPluginEngine(); te->prepare(48000.0, 512); (void)te->setParamByKey("syncSource", 0.0f);
    const std::string tInternal = te->getTelemetryJson();
    if (tInternal.find("\"syncSource\":0") == std::string::npos || tInternal.find("\"bpmLocked\":true") == std::string::npos || tInternal.find("\"midiClockRunning\":false") == std::string::npos) { std::fprintf(stderr, "FAIL: internal sync telemetry %s\n", tInternal.c_str()); return 1; }
    (void)te->setParamByKey("syncSource", 2.0f); const std::uint8_t start = 0xFA; te->handleRawMidi(&start, 1);
    const std::string tMidi = te->getTelemetryJson();
    if (tMidi.find("\"syncSource\":2") == std::string::npos || tMidi.find("\"bpmLocked\":false") == std::string::npos || tMidi.find("\"midiClockRunning\":true") == std::string::npos) { std::fprintf(stderr, "FAIL: MIDI clock telemetry %s\n", tMidi.c_str()); return 1; }

    std::printf("PASS ABDPro008_LfoRoutingTest: bits 8/16 direct, CC/SysEx/JSON legacy compatibility OK\n");
    return 0;
}
