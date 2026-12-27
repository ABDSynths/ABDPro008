#include "Dsp/Pro008Engine.h"
#include "Dsp/Pro008SysExCodec.h"

#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <vector>

namespace
{
std::vector<std::uint8_t> readBinaryFile(const std::filesystem::path& p)
{
    std::ifstream ifs(p, std::ios::binary);
    if (!ifs) return {};
    return { std::istreambuf_iterator<char>(ifs), std::istreambuf_iterator<char>() };
}
} // namespace

int main()
{
    using namespace abd::pro008::dsp;
    const std::filesystem::path docsDir{ PRO008_DOCS_DIR };

    // 1. Parse real v1.4.4 bank (100 patches, format 0x6F)
    const auto v144Bytes = readBinaryFile(docsDir / "PRO-800_Presets_v1-4-4.syx" / "PRO-800_Presets_v1.4.4.syx");
    if (v144Bytes.empty()) { std::fprintf(stderr, "FAIL: missing v1.4.4 syx\n"); return 1; }
    std::vector<SysExPatchEntry> v144;
    parseSyxStream(v144Bytes.data(), v144Bytes.size(), v144);
    if (v144.size() != 100) { std::fprintf(stderr, "FAIL: expected 100 v1.4.4 patches, got %zu\n", v144.size()); return 1; }
    if (v144[0].name != "Organ I" || v144[4].name != "Metallic I" || v144[99].name != "Alien")
    {
        std::fprintf(stderr, "FAIL: unexpected names '%s', '%s', '%s'\n",
                     v144[0].name.c_str(), v144[4].name.c_str(), v144[99].name.c_str());
        return 1;
    }

    // 2. Parse real Factory bank (0x6D + 0x6E mixed)
    const auto facBytes = readBinaryFile(docsDir / "Behringer_Pro-800_Factory_Presets.syx");
    if (facBytes.empty()) { std::fprintf(stderr, "FAIL: missing factory syx\n"); return 1; }
    std::vector<SysExPatchEntry> fac;
    parseSyxStream(facBytes.data(), facBytes.size(), fac);
    if (fac.size() < 100 || fac[4].name != "Metallic I")
    {
        std::fprintf(stderr, "FAIL: factory parse count=%zu slot4='%s'\n", fac.size(), fac.size() > 4 ? fac[4].name.c_str() : "");
        return 1;
    }

    // 3. Roundtrip buildSyxMessage -> parseSyxStream
    std::vector<std::uint8_t> encoded;
    buildSyxMessage(v144[1].patch, v144[1].name, 42, encoded);
    if (encoded.size() != 210) { std::fprintf(stderr, "FAIL: expected 210B syx msg, got %zu\n", encoded.size()); return 1; }
    std::vector<SysExPatchEntry> rt;
    parseSyxStream(encoded.data(), encoded.size(), rt);
    if (rt.size() != 1 || rt[0].slot != 42 || rt[0].name != v144[1].name)
    {
        std::fprintf(stderr, "FAIL: roundtrip header/name mismatch\n");
        return 1;
    }
    if (std::fabs(rt[0].patch.filterCutoff - v144[1].patch.filterCutoff) > 0.02f ||
        std::fabs(rt[0].patch.ampDecay - v144[1].patch.ampDecay) > 0.02f)
    {
        std::fprintf(stderr, "FAIL: roundtrip continuous param mismatch\n");
        return 1;
    }

    // 4. 14-bit CC + fw 1.4.6 switches
    Pro008Engine eng;
    eng.prepare(48000.0, 512);
    eng.applyMidiCc(15, 64);  // Filter Cutoff MSB
    eng.applyMidiCc(87, 64);  // Filter Cutoff LSB
    if (std::fabs(eng.patch().filterCutoff - (8256.0f * 127.0f / 16383.0f)) > 0.01f)
    {
        std::fprintf(stderr, "FAIL: 14-bit CC cutoff=%f\n", eng.patch().filterCutoff);
        return 1;
    }
    eng.applyMidiCc(63, 0x40);
    eng.applyMidiCc(72, 0x40);
    eng.applyMidiCc(79, 0x40);
    if (eng.patch().ampEnvShape < 0.5f || eng.patch().ampEnvSpeed < 0.5f || eng.patch().glideMode < 0.5f)
    {
        std::fprintf(stderr, "FAIL: fw 1.4.6 switch CCs not applied\n");
        return 1;
    }

    // 4b. Oscillator Free/Semi/Oct range via MIDI CC 68/69 and SysEx bytes 74/75
    eng.applyMidiCc(68, 0);
    if (eng.patch().oscAFreqMode != 0.0f) { std::fprintf(stderr, "FAIL: CC68 Free\n"); return 1; }
    eng.applyMidiCc(68, 32);
    eng.applyMidiCc(69, 64);
    if (eng.patch().oscAFreqMode != 1.0f || eng.patch().oscBFreqMode != 2.0f)
    {
        std::fprintf(stderr, "FAIL: CC68/69 Semi/Oct a=%f b=%f\n", eng.patch().oscAFreqMode, eng.patch().oscBFreqMode);
        return 1;
    }
    Pro008Patch modePatch = v144[1].patch;
    modePatch.oscAFreqMode = 2.0f;
    modePatch.oscBFreqMode = 1.0f;
    modePatch.bendTarget = 2.0f;
    modePatch.lfoOscTarget = 1.0f;
    modePatch.modWheelAmount = 3.0f;
    modePatch.modWheelTarget = 1.0f;
    modePatch.filterKeyTrackRef = 4.0f;
    std::vector<std::uint8_t> modeSyx;
    buildSyxMessage(modePatch, "ModeTest", 7, modeSyx);
    std::vector<SysExPatchEntry> modeRt;
    parseSyxStream(modeSyx.data(), modeSyx.size(), modeRt);
    if (modeRt.size() != 1 || modeRt[0].patch.oscAFreqMode != 2.0f || modeRt[0].patch.oscBFreqMode != 1.0f
        || modeRt[0].patch.bendTarget != 2.0f || modeRt[0].patch.lfoOscTarget != 1.0f
        || modeRt[0].patch.modWheelAmount != 3.0f || modeRt[0].patch.modWheelTarget != 1.0f
        || modeRt[0].patch.filterKeyTrackRef != 4.0f)
    {
        std::fprintf(stderr, "FAIL: SysEx extended mode roundtrip\n");
        return 1;
    }
    Pro008Patch bitsPatch = v144[1].patch;
    bitsPatch.lfoDest = 29.0f;
    bitsPatch.lfoOscTarget = 0.0f;
    std::vector<std::uint8_t> bitsSyx;
    buildSyxMessage(bitsPatch, "LfoBits", 8, bitsSyx);
    std::vector<SysExPatchEntry> bitsRt;
    parseSyxStream(bitsSyx.data(), bitsSyx.size(), bitsRt);
    if (bitsRt.size() != 1 || bitsRt[0].patch.lfoDest != 29.0f || bitsRt[0].patch.lfoOscTarget != 0.0f)
    {
        std::fprintf(stderr, "FAIL: SysEx lfoDest 5-bit roundtrip\n");
        return 1;
    }
    bitsPatch.lfoDest = 65.0f;
    buildSyxMessage(bitsPatch, "LfoVca", 8, bitsSyx);
    parseSyxStream(bitsSyx.data(), bitsSyx.size(), bitsRt);
    if (bitsRt.size() != 1 || bitsRt[0].patch.lfoDest != 65.0f)
    {
        std::fprintf(stderr, "FAIL: SysEx lfoDest VCA bit64 roundtrip\n");
        return 1;
    }

    // 4c. Chord Memory SysEx d[86..93] round-trip.
    Pro008Patch chordPatch = v144[1].patch;
    chordPatch.chordNotes = { 0, 4, 7, 12, 255, 255, 255, 255 };
    std::vector<std::uint8_t> chordSyx;
    buildSyxMessage(chordPatch, "ChordTest", 9, chordSyx);
    std::vector<SysExPatchEntry> chordRt;
    parseSyxStream(chordSyx.data(), chordSyx.size(), chordRt);
    if (chordRt.size() != 1 || chordRt[0].patch.chordNotes != chordPatch.chordNotes)
    {
        std::fprintf(stderr, "FAIL: SysEx chordNotes d[86..93] roundtrip\n");
        return 1;
    }

    // 4d. Micro-tuning SysEx d[94..141] round-trip + real Meantone patch.
    Pro008Patch tunePatch = v144[1].patch;
    tunePatch.tunePerNoteCents = { 0.0f, -24.7f, -7.7f, 10.5f, -13.2f, 3.2f, -21.7f, -3.2f, -27.7f, -10.5f, 7.7f, -17.7f };
    std::vector<std::uint8_t> tuneSyx;
    buildSyxMessage(tunePatch, "TuneTest", 10, tuneSyx);
    std::vector<SysExPatchEntry> tuneRt;
    parseSyxStream(tuneSyx.data(), tuneSyx.size(), tuneRt);
    bool tuneOk = tuneRt.size() == 1;
    for (std::size_t i = 0; tuneOk && i < 12; ++i)
        tuneOk = std::fabs(tuneRt[0].patch.tunePerNoteCents[i] - tunePatch.tunePerNoteCents[i]) < 0.05f;
    if (!tuneOk) { std::fprintf(stderr, "FAIL: SysEx tunePerNoteCents d[94..141] roundtrip\n"); return 1; }
    const auto meantoneBytes = readBinaryFile(docsDir / "pro800-main" / "patches" / "pro800-101-Meantone.syx");
    std::vector<SysExPatchEntry> meantone;
    parseSyxStream(meantoneBytes.data(), meantoneBytes.size(), meantone);
    if (meantone.empty() || std::fabs(meantone[0].patch.tunePerNoteCents[1] + 24.71f) > 0.1f
        || std::fabs(meantone[0].patch.tunePerNoteCents[9] + 10.5f) > 0.1f)
    {
        std::fprintf(stderr, "FAIL: pro800-101-Meantone.syx tuning parse\n");
        return 1;
    }

    // 4e. Pitch bend range: SysEx 0x6000 (HW default) = 12 st; 0x0800 = 1 st.
    if (std::fabs(v144[0].patch.pitchbendRange - 127.0f) > 0.05f)
    {
        std::fprintf(stderr, "FAIL: SysEx pitchbendRange 0x6000 = %.3f (esperado 127=12 st)\n", v144[0].patch.pitchbendRange);
        return 1;
    }
    std::array<std::uint8_t, kPatchBytesV111> pbBlob{};
    encodePatchBlob(v144[0].patch, "PB", pbBlob);
    if (pbBlob[171] != 0x00 || pbBlob[172] != 0x60) { std::fprintf(stderr, "FAIL: encode pb 0x6000\n"); return 1; }
    pbBlob[171] = 0x00; pbBlob[172] = 0x08;
    Pro008Patch pbPatch{}; std::string pbName;
    if (!decodePatchBlob(pbBlob.data(), pbBlob.size(), pbPatch, pbName)
        || std::fabs(pbPatch.pitchbendRange / 127.0f * 12.0f - 1.0f) > 0.01f)
    {
        std::fprintf(stderr, "FAIL: SysEx 0x0800 debe ser 1 st\n"); return 1;
    }

    // 5. Render real SysEx patches ("Organ I" & "Classical Brass")
    for (int idx : { 0, 1 })
    {
        eng.reset();
        eng.setPatch(v144[static_cast<std::size_t>(idx)].patch);
        eng.noteOn(60, 0.9f);
        std::vector<float> L(512, 0.0f), R(512, 0.0f);
        double sq = 0.0;
        for (int b = 0; b < 8; ++b)
        {
            eng.renderBlock(L.data(), R.data(), 512);
            for (float s : L)
            {
                if (!std::isfinite(s)) { std::fprintf(stderr, "FAIL: NaN/Inf on SysEx render\n"); return 1; }
                sq += static_cast<double>(s) * s;
            }
        }
        const double rms = std::sqrt(sq / 4096.0);
        if (rms <= 0.005) { std::fprintf(stderr, "FAIL: silent SysEx patch %d rms=%.6f\n", idx, rms); return 1; }
    }

    std::printf("PASS ABDPro008_SysExTest: v144=%zu factory=%zu rtSlot=%d\n",
                v144.size(), fac.size(), rt[0].slot);
    return 0;
}
