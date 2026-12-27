#include "Plugin/Pro008PluginAdapter.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>
int main() {
    using namespace abd::pro008::plugin;
    namespace dsp = abd::pro008::dsp;
    auto engine = abd::plugin::createPluginEngine();
    if (!engine) { std::fprintf(stderr, "FAIL: createPluginEngine returned null\n"); return 1; }
    const std::size_t count = engine->getParamCount();
    if (count != 83) { std::fprintf(stderr, "FAIL: expected 83 params, got %zu\n", count); return 1; }
    const auto* descs = engine->getParamDescriptors();
    for (std::size_t i = 0; i < count; ++i) if (!(descs[i].minValue <= descs[i].defaultValue && descs[i].defaultValue <= descs[i].maxValue)) { std::fprintf(stderr, "FAIL: invalid range for param %s\n", descs[i].key); return 1; }
    engine->prepare(48000.0, 512);
    for (int p = 0; p < engine->getFactoryPresetCount(); ++p) if (!engine->loadFactoryPreset(p)) { std::fprintf(stderr, "FAIL: loadFactoryPreset(%d) failed\n", p); return 1; }
    (void)engine->loadFactoryPreset(1); // Prophet Brass
    constexpr int kBlock = 512;
    constexpr int kBlocks = 8; // 4096 samples
    std::vector<float> bufL(kBlock, 0.0f), bufR(kBlock, 0.0f);
    engine->noteOn(60, 0.9f);
    double sumSq = 0.0; float maxPeak = 0.0f;
    for (int b = 0; b < kBlocks; ++b) {
        (void)engine->renderBlock(bufL.data(), bufR.data(), kBlock);
        for (int s = 0; s < kBlock; ++s) { if (!std::isfinite(bufL[s]) || !std::isfinite(bufR[s])) { std::fprintf(stderr, "FAIL: NaN/Inf in audio output\n"); return 1; } sumSq += static_cast<double>(bufL[s]) * bufL[s]; maxPeak = std::max(maxPeak, std::max(std::fabs(bufL[s]), std::fabs(bufR[s]))); }
    }
    const double rms = std::sqrt(sumSq / static_cast<double>(kBlock * kBlocks));
    if (rms <= 0.01 || maxPeak > 1.5f) { std::fprintf(stderr, "FAIL: unexpected audio level rms=%.6f peak=%.6f\n", rms, maxPeak); return 1; }
    engine->noteOff(60);
    for (int b = 0; b < 64; ++b) (void)engine->renderBlock(bufL.data(), bufR.data(), kBlock);
    (void)engine->loadFactoryPreset(2);
    const std::string savedState = engine->serializeStateJson(); auto engine2 = abd::plugin::createPluginEngine(); engine2->prepare(48000.0, 512);
    if (!engine2->deserializeStateJson(savedState)) { std::fprintf(stderr, "FAIL: deserializeStateJson failed\n"); return 1; }
    for (std::size_t i = 0; i < count; ++i) if (std::fabs(engine->getParamByIndex(static_cast<std::uint32_t>(i)) - engine2->getParamByIndex(static_cast<std::uint32_t>(i))) > 1.0e-4f) { std::fprintf(stderr, "FAIL: param %zu mismatch after deserialize\n", i); return 1; }
    engine->reset(); engine2->reset(); engine->noteOn(64, 0.8f); engine2->noteOn(64, 0.8f);
    std::vector<float> bufL2(kBlock, 0.0f), bufR2(kBlock, 0.0f);
    (void)engine->renderBlock(bufL.data(), bufR.data(), kBlock); (void)engine2->renderBlock(bufL2.data(), bufR2.data(), kBlock);
    float maxDiff = 0.0f; for (int s = 0; s < kBlock; ++s) maxDiff = std::max(maxDiff, std::fabs(bufL[s] - bufL2[s]));
    if (maxDiff > 0.0f) { std::fprintf(stderr, "FAIL: determinism maxAbsDiff=%.8f\n", maxDiff); return 1; }
    engine->reset(); (void)engine->setParamByKey("arpMode", 1.0f);
    engine->noteOn(60, 0.85f); engine->noteOn(64, 0.85f); engine->noteOn(67, 0.85f);
    double arpSq = 0.0;
    for (int b = 0; b < 12; ++b) { (void)engine->renderBlock(bufL.data(), bufR.data(), kBlock);
        for (int s = 0; s < kBlock; ++s) { if (!std::isfinite(bufL[s]) || !std::isfinite(bufR[s])) return 1; arpSq += static_cast<double>(bufL[s]) * bufL[s]; } }
    if (std::sqrt(arpSq / static_cast<double>(12 * kBlock)) <= 0.005) { std::fprintf(stderr, "FAIL: arpeggiator produced silence\n"); return 1; }
    (void)engine->setParamByKey("arpMode", 0.0f); engine->allNotesOff();
    using abd::synth::GrooveArpMotif; using abd::synth::GrooveArpeggiator; using abd::synth::GrooveLatchMode; using dsp::Pro008ArpClock;
    auto arpSeq = [](int mode, int oct = 1) {
        GrooveArpeggiator a; a.prepare(48000.0); a.setRandomSeed(12345u); a.setEnabled(true);
        a.setMotif(static_cast<GrooveArpMotif>(Pro008ArpClock::motifFromPro008Mode(mode))); a.setStepBeats(static_cast<float>(Pro008ArpClock::kBeats[6])); a.setOctaveRange(oct); a.setGateTime(0.5f); a.setTempoBPM(120.0f);
        a.noteOn(64, 0.8f); a.noteOn(60, 0.8f); a.noteOn(67, 0.8f); std::vector<int> out; int guard = 0; while (out.size() < 9 && guard++ < 200) a.generate(512, [&](const GrooveArpeggiator::NoteEvent& e) { if (e.isNoteOn) out.push_back(e.note); }); return out;
    };
    auto same = [](const std::vector<int>& v, std::size_t n, std::initializer_list<int> e) { return v.size() >= n && std::equal(e.begin(), e.end(), v.begin()); };
    if (static_cast<GrooveArpMotif>(Pro008ArpClock::motifFromPro008Mode(5)) != GrooveArpMotif::Random || static_cast<GrooveArpMotif>(Pro008ArpClock::motifFromPro008Mode(6)) != GrooveArpMotif::AsPlayed) { std::fprintf(stderr, "FAIL: arpeggiator contract expects 5=Random, 6=AsPlayed\n"); return 1; }
    auto s1 = arpSeq(1), s2 = arpSeq(2), s3 = arpSeq(3), s4 = arpSeq(4), s5 = arpSeq(5), s6 = arpSeq(6);
    if (!same(s1, 5, { 60, 64, 67, 60, 64 }) || !same(s2, 4, { 67, 64, 60, 67 }) || !same(s3, 5, { 60, 64, 67, 64, 60 }) || !same(s4, 6, { 60, 64, 67, 67, 64, 60 })
        || s5.size() < 6 || same(s5, 6, { 64, 60, 67, 64, 60, 67 }) || std::any_of(s5.begin(), s5.end(), [](int n) { return n != 60 && n != 64 && n != 67; }) || !same(s6, 6, { 64, 60, 67, 64, 60, 67 }))
        { std::fprintf(stderr, "FAIL: arpeggiator mode sequence mismatch\n"); return 1; }
    auto oct2 = arpSeq(1, 2), oct2Played = arpSeq(6, 2);
    if (!same(oct2, 6, { 60, 64, 67, 72, 76, 79 }) || !same(oct2Played, 6, { 64, 60, 67, 76, 72, 79 })) { std::fprintf(stderr, "FAIL: arpeggiator octave range\n"); return 1; }
    std::vector<int> engSeq[2]; bool engCfg[2] = { false, false };
    for (int mi = 0; mi < 2; ++mi) {
        const int mode = mi == 0 ? 5 : 6; dsp::Pro008Engine e; e.prepare(48000.0, kBlock);
        e.patch().arpMode = static_cast<float>(mode); e.patch().arpDiv = 6.0f; e.patch().arpOctaves = 1.0f; e.patch().arpGate = 50.0f;
        e.noteOn(64, 0.8f); e.noteOn(60, 0.8f); e.noteOn(67, 0.8f);
        engCfg[mi] = e.arpConfig().enabled && e.arpConfig().motif == (mi == 0 ? 4 : 6);
        for (int b = 0, total = 0; b < 80 && engSeq[mi].size() < 6; ++b) { e.renderBlock(bufL.data(), bufR.data(), kBlock); total += kBlock;
            while (engSeq[mi].size() < 6 && total > static_cast<int>(engSeq[mi].size()) * 6000) engSeq[mi].push_back(e.arpCurrentNote()); }
    }
    const auto chordOnly = [](const std::vector<int>& v) { return std::all_of(v.begin(), v.end(), [](int n) { return n == 60 || n == 64 || n == 67; }); };
    if (!engCfg[0] || !engCfg[1] || !same(engSeq[1], 6, { 64, 60, 67, 64, 60, 67 }) || engSeq[0].size() < 6 || !chordOnly(engSeq[0]) || same(engSeq[0], 6, { 64, 60, 67, 64, 60, 67 })) { std::fprintf(stderr, "FAIL: Pro008Engine arpMode 5/6 contract\n"); return 1; }
    auto rpcArp = [&](int mode) {
        auto e = abd::plugin::createPluginEngine(); e->prepare(48000.0, kBlock);
        const char* ks[] = { "oscASaw", "oscALevel", "oscBLevel", "voiceSpread", "filterCutoff", "ampRelease" };
        const float vs[] = { 1.0f, 127.0f, 0.0f, 0.0f, 127.0f, 0.0f }; for (std::size_t i = 0; i < 6; ++i) e->setParamByKey(ks[i], vs[i]);
        (void)e->handleCustomBridgeCall("setArpConfig", "{\"mode\":" + std::to_string(mode) + ",\"rate\":\"1/16\",\"octaves\":1,\"gate\":50}");
        e->noteOn(64, 0.8f); e->noteOn(60, 0.8f); e->noteOn(67, 0.8f);
        std::vector<float> audio(72 * kBlock, 0.0f);
        for (int b = 0; b < 72; ++b) (void)e->renderBlock(audio.data() + b * kBlock, bufR.data(), kBlock);
        std::vector<int> ups(6);
        for (int k = 0; k < 6; ++k) { int up = 0; float prev = audio[k * 6000 + 199];
            for (int s = k * 6000 + 200; s < k * 6000 + 2800; ++s) { const float v = audio[s]; if (prev <= 0.0f && v > 0.0f) ++up; prev = v; }
            ups[k] = up; }
        // Rank by zero-crossing count: higher note -> higher frequency -> more crossings (robust to output filtering).
        std::vector<int> order(6); for (int k = 0; k < 6; ++k) order[k] = k;
        std::sort(order.begin(), order.end(), [&](int a, int b) { return ups[a] < ups[b]; });
        std::vector<int> out(6);
        for (int r = 0; r < 6; ++r) { int k = order[r]; out[k] = (r < 2) ? 60 : (r < 4 ? 64 : 67); }
        return out;
    };
    const auto rpc5 = rpcArp(5), rpc6 = rpcArp(6);
    if (!same(rpc6, 6, { 64, 60, 67, 64, 60, 67 }) || same(rpc5, 6, { 64, 60, 67, 64, 60, 67 }) || rpc5.size() < 6 || !chordOnly(rpc5)) { std::fprintf(stderr, "FAIL: RPC setArpConfig arpMode 5/6 contract\n"); return 1; }
    auto capture = [](int div, float swing, float gate, std::vector<int>& ons, std::vector<int>& offs) {
        GrooveArpeggiator a; a.prepare(48000.0); a.setEnabled(true); a.setMotif(GrooveArpMotif::Up);
        a.setStepBeats(static_cast<float>(Pro008ArpClock::kBeats[div])); a.setOctaveRange(1);
        const float effSwing = (std::fabs(swing) <= 1.0e-4f && Pro008ArpClock::kBuiltInSwing[div]) ? 66.666672f : swing;
        a.setSwingPercent(effSwing); a.setGateTime(gate); a.setTempoBPM(120.0f); a.noteOn(60, 0.8f);
        a.generate(48000, [&](const GrooveArpeggiator::NoteEvent& e) { (e.isNoteOn ? ons : offs).push_back(e.sampleOffset); });
    };
    std::vector<int> ons, offs; capture(6, 0.0f, 0.5f, ons, offs);
    if (ons.size() < 3 || offs.size() < 2 || ons[0] != 0 || offs[0] != 3000 || ons[1] != 6000 || ons[2] != 12000) { std::fprintf(stderr, "FAIL: arpeggiator division/gate timing\n"); return 1; }
    ons.clear(); offs.clear(); capture(4, 0.0f, 0.5f, ons, offs);
    if (ons.size() < 3 || ons[0] != 0 || ons[1] != 16000 || ons[2] != 24000 || offs[0] != 8000) { std::fprintf(stderr, "FAIL: arpeggiator built-in swing division\n"); return 1; }
    ons.clear(); offs.clear(); capture(6, 50.0f, 0.25f, ons, offs);
    if (ons.size() < 3 || ons[0] != 0 || ons[1] != 7500 || ons[2] != 12000 || offs[0] != 1875) { std::fprintf(stderr, "FAIL: arpeggiator variable swing/gate\n"); return 1; }
    dsp::Pro008Engine arpEng; arpEng.prepare(48000.0, kBlock);
    arpEng.patch().arpMode = 1.0f; arpEng.patch().arpDiv = 6.0f; arpEng.patch().arpOctaves = 1.0f; arpEng.patch().arpGate = 50.0f;
    arpEng.noteOn(60, 0.8f); arpEng.noteOn(64, 0.8f); arpEng.renderBlock(bufL.data(), bufR.data(), kBlock);
    arpEng.setSustainPedal(true); arpEng.noteOff(60); arpEng.noteOff(64); arpEng.renderBlock(bufL.data(), bufR.data(), kBlock);
    const int heldDown = arpEng.arpHeldNoteCount(); arpEng.setSustainPedal(false); arpEng.renderBlock(bufL.data(), bufR.data(), kBlock);
    if (heldDown != 2 || arpEng.arpHeldNoteCount() != 0) { std::fprintf(stderr, "FAIL: arpeggiator sustain hold/release held=%d after=%d\n", heldDown, arpEng.arpHeldNoteCount()); return 1; }
    auto latchCfg = arpEng.arpConfig(); latchCfg.enabled = true; latchCfg.latch = 1; arpEng.setArpConfig(latchCfg);
    arpEng.noteOn(60, 0.8f); arpEng.noteOn(64, 0.8f); arpEng.noteOff(60); arpEng.noteOff(64);
    if (arpEng.arpHeldNoteCount() != 2) { std::fprintf(stderr, "FAIL: arp latch Hold did not retain notes\n"); return 1; }
    latchCfg.latch = 2; arpEng.setArpConfig(latchCfg); arpEng.noteOn(67, 0.8f); arpEng.noteOff(67);
    if (arpEng.arpHeldNoteCount() != 1) { std::fprintf(stderr, "FAIL: arp LatchReArm did not replace chord\n"); return 1; }
    latchCfg.latch = 0; arpEng.setArpConfig(latchCfg); arpEng.renderBlock(bufL.data(), bufR.data(), kBlock);
    if (arpEng.arpHeldNoteCount() != 0) { std::fprintf(stderr, "FAIL: arp latch Off did not clear held notes\n"); return 1; }
    dsp::Pro008Engine rEng; rEng.prepare(48000.0, kBlock);
    auto rCfg = rEng.arpConfig(); rCfg.enabled = true; rCfg.steps.fill(0); for (int i = 0; i < 32; i += 2) rCfg.steps[static_cast<std::size_t>(i)] = 1;
    rCfg.maskEnabled = false; rCfg.latch = 2; rCfg.keySync = true; rEng.setArpConfig(rCfg);
    rEng.patch().arpMode = 2.0f; rEng.patch().arpOctaves = 2.0f; rEng.patch().arpDiv = 8.0f; rEng.patch().arpGate = 25.0f; rEng.patch().arpSwing = 30.0f;
    const auto rExpect = rCfg; rEng.reset(); rEng.renderBlock(bufL.data(), bufR.data(), kBlock);
    const auto& rGot = rEng.arpConfig();
    if (rGot.steps != rExpect.steps || rGot.maskEnabled || !rGot.keySync || rGot.latch != 2 || !rGot.enabled || rGot.motif != 1
        || rGot.octaves != 2 || rGot.div != 8 || std::fabs(rGot.gate - 0.25f) > 1e-4f || std::fabs(rGot.swing - 30.0f) > 1e-4f)
        { std::fprintf(stderr, "FAIL: reset arp preserves custom mask/latch/keySync and reapplies patch fields\n"); return 1; }
    dsp::Pro008Engine vmEng; vmEng.prepare(48000.0, kBlock); vmEng.patch().monoMode = 1.0f;
    vmEng.noteOn(60, 0.8f); vmEng.noteOn(64, 0.8f); vmEng.renderBlock(bufL.data(), bufR.data(), kBlock); vmEng.noteOff(64);
    if (vmEng.activeVoices() != 1) { std::fprintf(stderr, "FAIL: mono last-note priority active=%d\n", vmEng.activeVoices()); return 1; }
    vmEng.allNotesOff(); vmEng.patch().monoMode = 0.0f; vmEng.patch().unison = 1.0f; vmEng.patch().polyUnison = 0.0f; vmEng.patch().unisonVoices = 0.0f;
    vmEng.noteOn(60, 0.8f); vmEng.renderBlock(bufL.data(), bufR.data(), kBlock);
    if (vmEng.activeVoices() != 2) { std::fprintf(stderr, "FAIL: unisonVoices=2 active=%d\n", vmEng.activeVoices()); return 1; }
    vmEng.allNotesOff(); vmEng.patch().unisonVoices = 3.0f; vmEng.patch().polyUnison = 1.0f; vmEng.noteOn(60, 0.8f); vmEng.noteOn(67, 0.8f);
    vmEng.renderBlock(bufL.data(), bufR.data(), kBlock);
    if (vmEng.activeVoices() < 4) { std::fprintf(stderr, "FAIL: poly-unison active=%d\n", vmEng.activeVoices()); return 1; }
    vmEng.allNotesOff(); vmEng.patch().unison = 0.0f; vmEng.patch().polyUnison = 0.0f; for (int n = 48; n < 56; ++n) vmEng.noteOn(n, 0.8f);
    vmEng.renderBlock(bufL.data(), bufR.data(), kBlock); vmEng.noteOn(64, 0.8f); vmEng.renderBlock(bufL.data(), bufR.data(), kBlock); vmEng.allNotesOff();
    vmEng.patch().filterKeyTrack = 2.0f; vmEng.patch().filterKeyTrackRef = 1.0f; vmEng.patch().filterCutoff = 60.0f; vmEng.patch().bendTarget = 2.0f; vmEng.setPitchBend(1.0f);
    vmEng.noteOn(60, 0.8f); vmEng.renderBlock(bufL.data(), bufR.data(), kBlock);
    const std::uint8_t nrpnMsgs[4][3] = { { 0xB0u, 99u, 0u }, { 0xB0u, 98u, 17u }, { 0xB0u, 6u, 64u }, { 0xB0u, 38u, 0u } };
    for (const auto& m : nrpnMsgs) engine->handleRawMidi(m, 3);
    (void)engine->renderBlock(bufL.data(), bufR.data(), kBlock); float nrpnCut = 0.0f;
    if (!engine->getParamByKey("filterCutoff", nrpnCut) || std::fabs(nrpnCut - 63.5f) > 0.6f) { std::fprintf(stderr, "FAIL: NRPN filterCutoff expected ~63.5, got %.3f\n", nrpnCut); return 1; }
    engine->reset(); (void)engine->handleCustomBridgeCall("setDiagnosticProbe", "{\"enabled\":true,\"pointId\":2,\"freqHz\":440,\"level\":0.5,\"waveform\":0}");
    double probeSq = 0.0; (void)engine->renderBlock(bufL.data(), bufR.data(), kBlock);
    for (int s = 0; s < kBlock; ++s) probeSq += static_cast<double>(bufL[s]) * bufL[s];
    const double probeRms = std::sqrt(probeSq / static_cast<double>(kBlock));
    if (probeRms < 0.25) { std::fprintf(stderr, "FAIL: diagnostic probe rms=%.5f\n", probeRms); return 1; }
    (void)engine->handleCustomBridgeCall("setDiagnosticProbe", "{\"enabled\":false}");
    auto lfoRate = [&](bool viaRpc, double bpm)
    {
        auto e = abd::plugin::createPluginEngine(); e->prepare(48000.0, kBlock);
        const char* keys[] = { "oscASaw", "oscATri", "oscARect", "oscBSaw", "oscBTri", "oscBRect", "oscALevel", "oscBLevel", "noiseAmount", "filterCutoff", "filterEnvAmount", "masterVolume", "lfoSync", "lfoDiv", "lfoAmount", "lfoShape", "lfoDest" };
        const float vals[] = { 1, 0, 0, 0, 0, 0, 127, 0, 0, 127, 0, 100, 1, 4, 45, 1, 9 };
        for (std::size_t i = 0; i < sizeof(vals) / sizeof(vals[0]); ++i) e->setParamByKey(keys[i], vals[i]);
        if (viaRpc) (void)e->handleCustomBridgeCall("setTempoBPM", "{\"bpm\":" + std::to_string(bpm) + "}"); else { abd::engines::EngineTransportContext ctx; ctx.bpm = bpm; e->setTransportContext(ctx); }
        e->noteOn(60, 0.9f); const int nBlocks = 375; // 4 s at 48 kHz / 512
        std::vector<double> zc(static_cast<std::size_t>(nBlocks));
        for (int b = 0; b < nBlocks; ++b)
        {
            (void)e->renderBlock(bufL.data(), bufR.data(), kBlock); int up = 0;
            for (int s = 1; s < kBlock; ++s) if (bufL[s - 1] <= 0.0f && bufL[s] > 0.0f) ++up;
            zc[static_cast<std::size_t>(b)] = static_cast<double>(up);
        }
        double mean = 0.0; for (double c : zc) mean += c; mean /= static_cast<double>(nBlocks); int crossings = 0; double prevSide = 0.0;
        for (int b = 1; b + 1 < nBlocks; ++b)
        {
            const double sm = (zc[b - 1] + zc[b] + zc[b + 1]) / 3.0 - mean, side = (sm >= 0.0) ? 1.0 : -1.0;
            if (prevSide != 0.0 && side != prevSide) ++crossings;
            prevSide = side;
        }
        return static_cast<double>(crossings) / (2.0 * (nBlocks * kBlock / 48000.0)); // ~Hz
    };
    const double lfo120 = lfoRate(false, 120.0), lfo240 = lfoRate(true, 240.0);
    if (std::fabs(lfo120 - 2.0) > 0.5 || std::fabs(lfo240 - 4.0) > 1.0 || lfo240 < 1.6 * lfo120) { std::fprintf(stderr, "FAIL: LFO sync rate bpm120=%.2fHz bpm240=%.2fHz\n", lfo120, lfo240); return 1; }
    engine->reset(); (void)engine->setParamByKey("lfoSync", 1.0f); (void)engine->setParamByKey("lfoDiv", 8.0f);
    auto engine3 = abd::plugin::createPluginEngine(); float rs = 0.0f, rd = 0.0f;
    if (!engine3->deserializeStateJson(engine->serializeStateJson()) || !engine3->getParamByKey("lfoSync", rs) || !engine3->getParamByKey("lfoDiv", rd)
        || std::fabs(rs - 1.0f) > 1.0e-4f || std::fabs(rd - 8.0f) > 1.0e-4f) { std::fprintf(stderr, "FAIL: lfoSync/lfoDiv not preserved sync=%.3f div=%.3f\n", rs, rd); return 1; }
    dsp::Pro008Patch pc; pc.oscALevel = 127.0f; pc.oscBLevel = 0.0f; pc.noiseAmount = 0; pc.lfoOscTarget = 1.0f;
    pc.filterCutoff = 127; pc.filterResonance = 0; pc.filterEnvAmount = 64; pc.filterKeyTrack = 0;
    pc.pitchbendRange = 127; pc.bendTarget = 1; pc.voiceSpread = 0;
    dsp::Pro008Calibration cal;
    auto centsOf = [](double f, double ref) { return 1200.0 * std::log2(f / ref); };
    auto track = [&](dsp::Pro008Voice& v, int n, auto&& modFn, std::vector<double>& ts, std::vector<double>& fs)
    {
        float prev = 0.0f;
        for (int s = 0; s < n; ++s)
        {
            dsp::VoiceModInputs m = modFn(s); float l = 0.0f, r = 0.0f; v.renderSample(pc, cal, m, l, r);
            if (s > 0 && prev <= 0.0f && l > 0.0f)
            {
                const double t = (s - 1.0 + (-prev) / (l - prev)) / 48000.0;
                if (!ts.empty() && t > ts.back()) fs.push_back(1.0 / (t - ts.back()));
                ts.push_back(t);
            }
            prev = l;
        }
    };
    auto noMod = [](int) { return dsp::VoiceModInputs{}; }; dsp::Pro008Voice vb; vb.prepare(48000.0, 0); vb.startNote(108, 1.0f, -1.0f, pc, 1, -1, true);
    std::vector<double> bt, bf; const int sb = 2400;
    track(vb, sb + 240, [sb](int s) { dsp::VoiceModInputs m; if (s >= sb) m.pitchBendNorm = 1.0f; return m; }, bt, bf);
    const double tb = sb / 48000.0; double pre = 0.0, post = 0.0; int np = 0, nq = 0;
    for (std::size_t i = 0; i < bf.size(); ++i) { const double mid = 0.5 * (bt[i] + bt[i + 1]); if (mid < tb - 0.002) { pre += bf[i]; ++np; } else if (mid > tb + 0.003) { post += bf[i]; ++nq; } }
    pre /= np; post /= nq; const double bendCents = centsOf(post, pre); double t50 = -1.0;
    for (std::size_t i = 0; i < bf.size(); ++i) { const double mid = 0.5 * (bt[i] + bt[i + 1]); if (mid >= tb && mid <= tb + 0.003 && centsOf(bf[i], pre) >= 600.0) { t50 = mid - tb; break; } }
    if (std::fabs(bendCents - 1200.0) > 12.0 || t50 < 8.0e-5 || t50 > 4.5e-4) { std::fprintf(stderr, "FAIL: pitch bend RC cents=%.2f t50=%.6fs\n", bendCents, t50); return 1; }
    pc.glideAmount = 44.45f; dsp::Pro008Voice vg; vg.prepare(48000.0, 0); vg.startNote(60, 1.0f, -1.0f, pc, 1, -1, true);
    std::vector<double> gt0, gf0, gt, gf; track(vg, 4800, noMod, gt0, gf0);
    vg.startNote(72, 1.0f, 60.0f, pc, 2, -1, false); track(vg, 24000, noMod, gt, gf);
    double gPre = 0.0, gPost = 0.0, t10 = -1.0, t90 = -1.0;
    for (std::size_t i = gf0.size() - 8; i < gf0.size(); ++i) gPre += gf0[i]; for (std::size_t i = gf.size() - 16; i < gf.size(); ++i) gPost += gf[i];
    gPre /= 8.0; gPost /= 16.0; const double gd = centsOf(gPost, gPre), gLaw = 0.8 * dsp::glideSec(0.35f);
    for (std::size_t i = 0; i < gf.size(); ++i) { const double mid = 0.5 * (gt[i] + gt[i + 1]), c = centsOf(gf[i], gPre); if (t10 < 0.0 && c >= 0.1 * gd) t10 = mid; if (t90 < 0.0 && c >= 0.9 * gd) { t90 = mid; break; } }
    if (std::fabs(gd - 1200.0) > 12.0 || std::fabs((t90 - t10) - gLaw) > 0.025) { std::fprintf(stderr, "FAIL: glide CV cents=%.2f t10-t90=%.4fs law=%.4fs\n", gd, t90 - t10, gLaw); return 1; }
    pc.glideAmount = 0.0f; pc.lfoAmount = 44.45f; pc.lfoDest = 1.0f; pc.lfoShape = 1.0f; pc.lfoRange = 1.0f; pc.modDelay = 0.0f;
    dsp::Pro008Voice vl; vl.prepare(48000.0, 0); vl.startNote(60, 1.0f, -1.0f, pc, 1, -1, true);
    std::vector<double> lt, lf;
    track(vl, 288000, [](int s) { const double ph = std::fmod(s * 2.0 / 48000.0, 1.0); dsp::VoiceModInputs m; m.lfo = static_cast<float>(ph < 0.5 ? 4.0 * ph - 1.0 : 3.0 - 4.0 * ph); return m; }, lt, lf);
    std::size_t k0 = 0; while (k0 < lt.size() && lt[k0] < 0.05) ++k0; double lmean = 0.0, lvar = 0.0;
    for (std::size_t i = k0; i < lf.size(); ++i) lmean += lf[i]; lmean /= static_cast<double>(lf.size() - k0);
    for (std::size_t i = k0; i < lf.size(); ++i) { const double c = centsOf(lf[i], lmean); lvar += c * c; }
    const double lstd = std::sqrt(lvar / static_cast<double>(lf.size() - k0));
    // Ley nueva (fixups5/8): lfoFreqCents(u)=3049.2*u^1.1225 c de pico; triangulo -> std = pico/sqrt(3).
    const double lfoExpected = dsp::lfoFreqCents(44.45f / 127.0f) / std::sqrt(3.0);
    if (std::fabs(lstd - lfoExpected) > 30.0) { std::fprintf(stderr, "FAIL: LFO pitch CV depth=%.2fc expected=%.2fc\n", lstd, lfoExpected); return 1; }
    auto pwDepth = [&](float shape) { dsp::Pro008Engine e; e.prepare(48000.0, kBlock); auto& p = e.patch();
        p.oscASaw = 0; p.oscARect = 1; p.oscALevel = 127; p.oscBLevel = 0; p.noiseAmount = 0; p.filterCutoff = 127; p.filterResonance = 0; p.filterEnvAmount = 64; p.filterKeyTrack = 0;
        p.voiceSpread = 0; p.lfoDest = 4; p.lfoAmount = 44.45f; p.lfoShape = shape; p.lfoRange = 1; p.lfoFreq = 63.5f; p.modDelay = 0; e.noteOn(60, 1.0f);
        std::vector<int> rises, falls; int prev = 0, smp = 0;
        for (int b = 0; b < 150; ++b) { e.renderBlock(bufL.data(), bufR.data(), kBlock); for (int i = 0; i < kBlock; ++i, ++smp) { const float v = bufL[static_cast<std::size_t>(i)]; if (v == 0.0f) continue; if (prev < 0 && v > 0.0f) rises.push_back(smp); else if (prev > 0 && v < 0.0f) falls.push_back(smp); prev = v > 0.0f ? 1 : -1; } }
        std::vector<double> ds; double mean = 0.0, var = 0.0; std::size_t j = 0;
        for (std::size_t i = 1; i < rises.size(); ++i) { if (rises[i - 1] < 4800) continue; while (j < falls.size() && falls[j] <= rises[i - 1]) ++j; if (j < falls.size() && falls[j] < rises[i]) ds.push_back(double(falls[j] - rises[i - 1]) / double(rises[i] - rises[i - 1])); }
        for (double d : ds) mean += d; mean /= double(ds.size()); for (double d : ds) var += (d - mean) * (d - mean);
        return std::sqrt(var / double(ds.size()));
    };
    const double pwTri = pwDepth(1.0f), pwNoise = pwDepth(4.0f);
    if (std::fabs(pwTri - 0.083) > 0.03 || std::fabs(pwNoise - 0.024) > 0.03) { std::fprintf(stderr, "FAIL: LFO->PW depth tri=%.4f noise=%.4f\n", pwTri, pwNoise); return 1; }
    if (engine->handleCustomBridgeCall("setChordMemory", "{\"chordNotes\":[0,4,7,12,255,255,255,255]}").find("\"ok\":true") == std::string::npos) { std::fprintf(stderr, "FAIL: setChordMemory RPC\n"); return 1; }
    if (engine->handleCustomBridgeCall("setMicroTuning", "{\"tunePerNoteCents\":[0,-24.7,-7.7,10.5,-13.2,3.2,-21.7,-3.2,-27.7,-10.5,7.7,-17.7]}").find("\"ok\":true") == std::string::npos) { std::fprintf(stderr, "FAIL: setMicroTuning RPC\n"); return 1; }
    if (auto tuneEng = abd::plugin::createPluginEngine(); !tuneEng->deserializeStateJson(engine->serializeStateJson()) || tuneEng->serializeStateJson().find("\"tunePerNoteCents\":[0,-24.7,-7.7,10.5,-13.2,3.2,-21.7,-3.2,-27.7,-10.5,7.7,-17.7]") == std::string::npos) { std::fprintf(stderr, "FAIL: tunePerNoteCents JSON round-trip\n"); return 1; }
    if (auto chordEng = abd::plugin::createPluginEngine(); !chordEng->deserializeStateJson(engine->serializeStateJson()) || chordEng->serializeStateJson().find("\"chordNotes\":[0,4,7,12,255,255,255,255]") == std::string::npos) { std::fprintf(stderr, "FAIL: chordNotes JSON round-trip\n"); return 1; }
    (void)engine->handleCustomBridgeCall("setFxRack", "{\"topology\":0,\"busMutes\":[false,true,true,true],\"algoIds\":[\"zita\",\"stereo_chorus\",\"stereo_delay\",\"saturation\"]}");
    const std::string fxJson = engine->serializeStateJson();
    if (fxJson.find("\"fxRack\"") == std::string::npos || !engine3->deserializeStateJson(fxJson)) { std::fprintf(stderr, "FAIL: fxRack JSON round-trip\n"); return 1; }
    engine->noteOn(60, 0.8f); (void)engine->renderBlock(bufL.data(), bufR.data(), kBlock);
    if (!std::isfinite(bufL[0]) || !std::isfinite(bufR[0])) { std::fprintf(stderr, "FAIL: fxRack non-finite\n"); return 1; }
    { // Voice Priority & Voice Mask
        dsp::Pro008Engine ve; ve.prepare(48000.0, kBlock); ve.patch().monoMode = 1.0f; ve.patch().unison = 0.0f;
        ve.patch().voicePriority = 1.0f; ve.noteOn(60, 0.8f); ve.noteOn(64, 0.8f);
        (void)ve.renderBlock(bufL.data(), bufR.data(), kBlock);
        if (ve.activeVoices() != 1) { std::fprintf(stderr, "FAIL: voicePriority Low active=%d\n", ve.activeVoices()); return 1; }
        ve.patch().voicePriority = 2.0f; ve.noteOn(60, 0.8f); ve.noteOn(64, 0.8f);
        (void)ve.renderBlock(bufL.data(), bufR.data(), kBlock);
        if (ve.activeVoices() != 1) { std::fprintf(stderr, "FAIL: voicePriority High active=%d\n", ve.activeVoices()); return 1; }
        ve.reset(); ve.patch().voiceMask = 0x0F;
        ve.noteOn(60, 0.8f); ve.noteOn(62, 0.8f); ve.noteOn(64, 0.8f);
        ve.noteOn(65, 0.8f); ve.noteOn(67, 0.8f); ve.noteOn(69, 0.8f);
        (void)ve.renderBlock(bufL.data(), bufR.data(), kBlock);
        if (ve.activeVoices() > 4) { std::fprintf(stderr, "FAIL: voiceMask active=%d > 4\n", ve.activeVoices()); return 1; }
    }
    { engine->reset(); engine->setParamByKey("transpose", 12.0f); // Transpose +12 st
        float tr = 0.0f; if (!engine->getParamByKey("transpose", tr) || std::fabs(tr - 12.0f) > 0.01f) { std::fprintf(stderr, "FAIL: transpose get=%.2f\n", tr); return 1; }
        engine->noteOn(60, 0.8f); (void)engine->renderBlock(bufL.data(), bufR.data(), kBlock);
        if (!std::isfinite(bufL[0])) { std::fprintf(stderr, "FAIL: transpose non-finite\n"); return 1; }
    }
    { // Aftertouch polarity
        dsp::Pro008Engine ate; ate.prepare(48000.0, kBlock); ate.patch().vcaAftertouch = 127.0f;
        auto atPeak = [&](float pol) {
            ate.reset(); ate.patch().vcaAftertouchPolarity = pol; ate.setAftertouch(1.0f); ate.noteOn(60, 0.8f); float pk = 0.0f;
            for (int b = 0; b < 8; ++b) { (void)ate.renderBlock(bufL.data(), bufR.data(), kBlock); for (int s = 0; s < kBlock; ++s) pk = std::max(pk, std::fabs(bufL[s])); }
            return pk; };
        const float atHi = atPeak(0.0f), atLo = atPeak(1.0f);
        if (atHi <= 0.005f || !(atLo < atHi * 0.5f)) { std::fprintf(stderr, "FAIL: VCA aftertouch polarities high=%.5f low=%.5f\n", atHi, atLo); return 1; }
    }
    engine->reset(); (void)engine->setParamByKey("vcfAftertouchPolarity", 1.0f); (void)engine->setParamByKey("vcaAftertouchPolarity", 1.0f); (void)engine->setParamByKey("syncSource", 2.0f);
    auto polEng = abd::plugin::createPluginEngine(); float polV = 0.0f, polA = 0.0f, polS = 0.0f;
    if (!polEng->deserializeStateJson(engine->serializeStateJson()) || !polEng->getParamByKey("vcfAftertouchPolarity", polV) || !polEng->getParamByKey("vcaAftertouchPolarity", polA) || !polEng->getParamByKey("syncSource", polS) || std::fabs(polV - 1.0f) > 1.0e-4f || std::fabs(polA - 1.0f) > 1.0e-4f || std::fabs(polS - 2.0f) > 1.0e-4f) { std::fprintf(stderr, "FAIL: polarity/syncSource JSON round-trip v=%.3f a=%.3f s=%.3f\n", polV, polA, polS); return 1; }
    { ABDPro008PluginEngine ce; ce.prepare(48000.0, 512); (void)ce.setParamByKey("syncSource", 2.0f);
        const std::uint8_t f8 = 0xF8; float cL[100]{}, cR[100]{}; ce.handleRawMidi(&f8, 1);
        for (int i = 0; i < 24; ++i) { for (int b = 0; b < 8; ++b) (void)ce.renderBlock(cL, cR, 100); ce.handleRawMidi(&f8, 1); }
        (void)ce.renderBlock(cL, cR, 100); const double cb = ce.currentTempoBpm();
        if (std::fabs(cb - 150.0) > 3.0) { std::fprintf(stderr, "FAIL: MIDI clock sync tempo=%.2f\n", cb); return 1; }
    }
    { using abd::synth::MidiClockFollower; MidiClockFollower f; f.prepare(48000.0);
        if (f.isRunning() || !f.handleByte(0xFA, 0) || !f.isRunning() || !f.handleByte(0xFC, 0) || f.isRunning() || !f.handleByte(0xFB, 0) || !f.isRunning()) { std::fprintf(stderr, "FAIL: clock start/continue/stop\n"); return 1; } f.reset();
        auto feed = [&](int count, std::uint64_t step, int jitter = 0) { std::uint64_t t = 0; for (int i = 0; i < count; ++i) { f.onClock(t); t += step + static_cast<std::uint64_t>((i % 2 == 0) ? -jitter : jitter); } return t; }; const std::uint64_t endT = feed(6, 800); if (!f.hasLock() || std::fabs(f.estimatedBpm() - 150.0) > 0.5) { std::fprintf(stderr, "FAIL: clock bpm=%.2f\n", f.estimatedBpm()); return 1; }
        f.advance(endT + 25000); if (f.hasLock()) { std::fprintf(stderr, "FAIL: clock timeout lock\n"); return 1; }
        f.reset(); (void)feed(5, 800, 20); if (!f.hasLock() || std::fabs(f.estimatedBpm() - 150.0) > 3.0) { std::fprintf(stderr, "FAIL: clock jitter bpm=%.2f\n", f.estimatedBpm()); return 1; }
        f.reset(); (void)feed(5, 100); if (!f.hasLock() || std::fabs(f.estimatedBpm() - 300.0) > 0.01) { std::fprintf(stderr, "FAIL: clock clamp high bpm=%.2f\n", f.estimatedBpm()); return 1; }
        f.reset(); (void)feed(5, 12000); if (!f.hasLock() || std::fabs(f.estimatedBpm() - 20.0) > 0.01) { std::fprintf(stderr, "FAIL: clock clamp low bpm=%.2f\n", f.estimatedBpm()); return 1; }
    }
    { abd::synth::GrooveArpeggiator arp; arp.prepare(48000.0); arp.setTransposeSemitones(12); if (arp.getTransposeSemitones() != 12) { std::fprintf(stderr, "FAIL: arp transpose semitones\n"); return 1; } }
    std::printf("PASS ABDPro008_DrySmoke: params=%zu rms=%.5f peak=%.5f maxAbsDiff=%.1f probeRms=%.4f lfoRate=%.2f/%.2f ALIVE=True\n", count, rms, maxPeak, maxDiff, probeRms, lfo120, lfo240);
    return 0;
}
