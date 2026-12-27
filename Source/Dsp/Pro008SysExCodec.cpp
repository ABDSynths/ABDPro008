#include "Pro008SysExCodec.h"

#include <algorithm>
#include <cmath>
#include <cstring>

namespace abd::pro008::dsp
{

namespace
{
[[nodiscard]] inline float u16To127(const std::uint8_t* d, std::size_t offset) noexcept
{
    const std::uint16_t raw = static_cast<std::uint16_t>(d[offset]) |
                              (static_cast<std::uint16_t>(d[offset + 1]) << 8);
    return static_cast<float>(raw) * (127.0f / 65535.0f);
}

inline void writeU16From127(std::uint8_t* d, std::size_t offset, float v127) noexcept
{
    const float u = std::clamp(v127 / 127.0f, 0.0f, 1.0f);
    const auto raw = static_cast<std::uint16_t>(std::lround(u * 65535.0f));
    d[offset] = static_cast<std::uint8_t>(raw & 0xFFu);
    d[offset + 1] = static_cast<std::uint8_t>((raw >> 8) & 0xFFu);
}

[[nodiscard]] inline std::string extractName(const std::uint8_t* d, std::size_t len)
{
    if (len <= 150) return {};
    const std::size_t maxLen = std::min<std::size_t>(16, len - 150);
    std::string out;
    out.reserve(maxLen);
    for (std::size_t i = 0; i < maxLen; ++i)
    {
        const std::uint8_t ch = d[150 + i];
        if (ch == 0x00 || ch == 0x7F || ch == 0x80) break;
        if (ch >= 0x20 && ch <= 0x7E) out.push_back(static_cast<char>(ch));
    }
    while (!out.empty() && out.back() == ' ') out.pop_back();
    return out;
}

inline float readF32LE(const std::uint8_t* d, std::size_t offset) noexcept
{
    std::uint32_t bits = static_cast<std::uint32_t>(d[offset]) |
                         (static_cast<std::uint32_t>(d[offset + 1]) << 8) |
                         (static_cast<std::uint32_t>(d[offset + 2]) << 16) |
                         (static_cast<std::uint32_t>(d[offset + 3]) << 24);
    float f = 0.0f;
    std::memcpy(&f, &bits, sizeof(f));
    return std::isfinite(f) ? f : 0.0f;
}

inline void writeF32LE(std::uint8_t* d, std::size_t offset, float v) noexcept
{
    std::uint32_t bits = 0u;
    std::memcpy(&bits, &v, sizeof(bits));
    d[offset] = static_cast<std::uint8_t>(bits & 0xFFu);
    d[offset + 1] = static_cast<std::uint8_t>((bits >> 8) & 0xFFu);
    d[offset + 2] = static_cast<std::uint8_t>((bits >> 16) & 0xFFu);
    d[offset + 3] = static_cast<std::uint8_t>((bits >> 24) & 0xFFu);
}

[[nodiscard]] inline bool isPro800PatchMsg(const std::uint8_t* msg, std::size_t len) noexcept
{
    if (len < 12 || msg[0] != 0xF0 || msg[len - 1] != 0xF7) return false;
    for (std::size_t i = 0; i < kSysExHeader.size(); ++i)
    {
        if (msg[1 + i] != kSysExHeader[i]) return false;
    }
    return msg[8] == kCmdPatch;
}
} // namespace

bool decodePatchBlob(const std::uint8_t* d, std::size_t len,
                     Pro008Patch& outPatch, std::string& outName)
{
    if (!d || len < 150) return false;
    outPatch.setDefaultInit();
    const std::uint8_t ver = d[4];

    outPatch.oscAFreq = u16To127(d, 5);
    outPatch.oscALevel = u16To127(d, 7);
    outPatch.oscAPulseWidth = u16To127(d, 9);
    outPatch.oscBFreq = u16To127(d, 11);
    outPatch.oscBLevel = u16To127(d, 13);
    outPatch.oscBPulseWidth = u16To127(d, 15);
    outPatch.oscBFineFreq = u16To127(d, 17);
    outPatch.filterCutoff = u16To127(d, 19);
    outPatch.filterResonance = u16To127(d, 21);
    outPatch.filterEnvAmount = u16To127(d, 23);
    outPatch.filterRelease = u16To127(d, 25);
    outPatch.filterSustain = u16To127(d, 27);
    outPatch.filterDecay = u16To127(d, 29);
    outPatch.filterAttack = u16To127(d, 31);
    outPatch.ampRelease = u16To127(d, 33);
    outPatch.ampSustain = u16To127(d, 35);
    outPatch.ampDecay = u16To127(d, 37);
    outPatch.ampAttack = u16To127(d, 39);
    outPatch.polyModFilterEnv = u16To127(d, 41);
    outPatch.polyModOscB = u16To127(d, 43);
    outPatch.lfoFreq = u16To127(d, 45);
    outPatch.lfoAmount = u16To127(d, 47);
    outPatch.glideAmount = u16To127(d, 49);
    outPatch.ampVelocity = u16To127(d, 51);
    outPatch.filterVelocity = u16To127(d, 53);

    outPatch.oscASaw = d[55] ? 1.0f : 0.0f;
    outPatch.oscATri = d[56] ? 1.0f : 0.0f;
    outPatch.oscARect = d[57] ? 1.0f : 0.0f;
    outPatch.oscBSaw = d[58] ? 1.0f : 0.0f;
    outPatch.oscBTri = d[59] ? 1.0f : 0.0f;
    outPatch.oscBRect = d[60] ? 1.0f : 0.0f;
    outPatch.oscASync = d[61] ? 1.0f : 0.0f;
    outPatch.polyModDestFreqA = d[62] ? 1.0f : 0.0f;
    outPatch.polyModDestFilter = d[63] ? 1.0f : 0.0f;
    outPatch.lfoShape = static_cast<float>(std::min<int>(d[64], 5));
    outPatch.lfoRange = d[65] ? 1.0f : 0.0f;
    outPatch.lfoDest = static_cast<float>(d[66] & 0x7Fu);
    outPatch.lfoOscTarget = ((d[66] & 24u) == 8u) ? 1.0f : (((d[66] & 24u) == 16u) ? 2.0f : 0.0f);
    outPatch.filterKeyTrack = static_cast<float>(std::min<int>(d[67], 2));
    outPatch.filterEnvShape = d[68] ? 1.0f : 0.0f;
    outPatch.filterEnvSpeed = d[69] ? 1.0f : 0.0f;
    outPatch.ampEnvShape = d[70] ? 1.0f : 0.0f;
    outPatch.unison = d[71] ? 1.0f : 0.0f;
    outPatch.bendTarget = static_cast<float>(std::min<int>(d[72], 3));
    // 0=Free, 1=Semi, 2=Oct; FiHD (3) behaves as Free in PRO8-main.
    const auto decodeMode = [](std::uint8_t m) noexcept -> float
    {
        return static_cast<float>(m <= 2 ? m : 0u);
    };
    outPatch.oscAFreqMode = decodeMode(d[74]);
    outPatch.oscBFreqMode = decodeMode(d[75]);
    outPatch.modWheelAmount = static_cast<float>(std::min<int>(d[73], 3));
    outPatch.modWheelTarget = d[84] ? 1.0f : 0.0f;

    outPatch.modDelay = u16To127(d, 76);
    outPatch.vibratoSpeed = u16To127(d, 78);
    outPatch.vibratoAmount = u16To127(d, 80);
    outPatch.unisonDetune = u16To127(d, 82);
    for (std::size_t i = 0; i < 8; ++i) outPatch.chordNotes[i] = d[86 + i];
    for (std::size_t i = 0; i < 12; ++i)
        outPatch.tunePerNoteCents[i] = std::clamp(readF32LE(d, 94 + i * 4) * 100.0f, -100.0f, 100.0f);

    outPatch.noiseAmount = u16To127(d, 142);
    outPatch.vcaAftertouch = u16To127(d, 144);
    outPatch.vcfAftertouch = u16To127(d, 146);
    outPatch.ampEnvSpeed = d[148] ? 1.0f : 0.0f;
    outPatch.arpMode = static_cast<float>(std::min<int>(d[149], 6));

    outName = extractName(d, len);
    if (ver >= kVersion110 && len >= 168)
        outPatch.lfoAftertouch = u16To127(d, 166);
    if (ver >= kVersion111 && len >= kPatchBytesV111)
    {
        outPatch.voiceSpread = d[168] ? 1.0f : 0.0f;
        outPatch.filterKeyTrackRef = static_cast<float>(std::min<int>(d[169], 5));
        outPatch.glideMode = d[170] ? 1.0f : 0.0f;
        outPatch.pitchbendRange = std::min(127.0f, static_cast<float>(d[171] | (d[172] << 8)) * (127.0f / 24576.0f));
    }
    return true;
}

void encodePatchBlob(const Pro008Patch& patch, std::string_view name,
                     std::array<std::uint8_t, kPatchBytesV111>& out)
{
    out.fill(0);
    for (std::size_t i = 0; i < kStorageCode.size(); ++i) out[i] = kStorageCode[i];
    out[4] = kVersion111;

    writeU16From127(out.data(), 5, patch.oscAFreq);
    writeU16From127(out.data(), 7, patch.oscALevel);
    writeU16From127(out.data(), 9, patch.oscAPulseWidth);
    writeU16From127(out.data(), 11, patch.oscBFreq);
    writeU16From127(out.data(), 13, patch.oscBLevel);
    writeU16From127(out.data(), 15, patch.oscBPulseWidth);
    writeU16From127(out.data(), 17, patch.oscBFineFreq);
    writeU16From127(out.data(), 19, patch.filterCutoff);
    writeU16From127(out.data(), 21, patch.filterResonance);
    writeU16From127(out.data(), 23, patch.filterEnvAmount);
    writeU16From127(out.data(), 25, patch.filterRelease);
    writeU16From127(out.data(), 27, patch.filterSustain);
    writeU16From127(out.data(), 29, patch.filterDecay);
    writeU16From127(out.data(), 31, patch.filterAttack);
    writeU16From127(out.data(), 33, patch.ampRelease);
    writeU16From127(out.data(), 35, patch.ampSustain);
    writeU16From127(out.data(), 37, patch.ampDecay);
    writeU16From127(out.data(), 39, patch.ampAttack);
    writeU16From127(out.data(), 41, patch.polyModFilterEnv);
    writeU16From127(out.data(), 43, patch.polyModOscB);
    writeU16From127(out.data(), 45, patch.lfoFreq);
    writeU16From127(out.data(), 47, patch.lfoAmount);
    writeU16From127(out.data(), 49, patch.glideAmount);
    writeU16From127(out.data(), 51, patch.ampVelocity);
    writeU16From127(out.data(), 53, patch.filterVelocity);

    out[55] = patch.oscASaw >= 0.5f ? 1 : 0;
    out[56] = patch.oscATri >= 0.5f ? 1 : 0;
    out[57] = patch.oscARect >= 0.5f ? 1 : 0;
    out[58] = patch.oscBSaw >= 0.5f ? 1 : 0;
    out[59] = patch.oscBTri >= 0.5f ? 1 : 0;
    out[60] = patch.oscBRect >= 0.5f ? 1 : 0;
    out[61] = patch.oscASync >= 0.5f ? 1 : 0;
    out[62] = patch.polyModDestFreqA >= 0.5f ? 1 : 0;
    out[63] = patch.polyModDestFilter >= 0.5f ? 1 : 0;
    out[64] = static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(patch.lfoShape)), 0, 5));
    out[65] = patch.lfoRange >= 0.5f ? 1 : 0;
    const int lfoBits = std::clamp(static_cast<int>(std::lround(patch.lfoDest)), 0, 127);
    const int oscT = std::clamp(static_cast<int>(std::lround(patch.lfoOscTarget)), 0, 2);
    const int lfoMask = ((lfoBits & 24) == 0 && oscT != 0) ? ((lfoBits & ~24) | (oscT == 1 ? 8 : 16)) : lfoBits;
    out[66] = static_cast<std::uint8_t>(lfoMask & 0x7F);
    out[67] = static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(patch.filterKeyTrack)), 0, 2));
    out[68] = patch.filterEnvShape >= 0.5f ? 1 : 0;
    out[69] = patch.filterEnvSpeed >= 0.5f ? 1 : 0;
    out[70] = patch.ampEnvShape >= 0.5f ? 1 : 0;
    out[71] = patch.unison >= 0.5f ? 1 : 0;
    out[72] = static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(patch.bendTarget)), 0, 3));
    out[73] = static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(patch.modWheelAmount)), 0, 3));
    out[74] = static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(patch.oscAFreqMode)), 0, 2));
    out[75] = static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(patch.oscBFreqMode)), 0, 2));
    out[84] = patch.modWheelTarget >= 0.5f ? 1 : 0;

    writeU16From127(out.data(), 76, patch.modDelay);
    writeU16From127(out.data(), 78, patch.vibratoSpeed);
    writeU16From127(out.data(), 80, patch.vibratoAmount);
    writeU16From127(out.data(), 82, patch.unisonDetune);
    for (std::size_t i = 0; i < 8; ++i) out[86 + i] = patch.chordNotes[i];
    for (std::size_t i = 0; i < 12; ++i)
        writeF32LE(out.data(), 94 + i * 4, std::clamp(patch.tunePerNoteCents[i], -100.0f, 100.0f) / 100.0f);

    writeU16From127(out.data(), 142, patch.noiseAmount);
    writeU16From127(out.data(), 144, patch.vcaAftertouch);
    writeU16From127(out.data(), 146, patch.vcfAftertouch);
    out[148] = patch.ampEnvSpeed >= 0.5f ? 1 : 0;
    out[149] = static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(patch.arpMode)), 0, 6));

    const std::size_t nameLen = std::min<std::size_t>(16, name.size());
    for (std::size_t i = 0; i < nameLen; ++i) out[150 + i] = static_cast<std::uint8_t>(name[i]);

    writeU16From127(out.data(), 166, patch.lfoAftertouch);
    out[168] = patch.voiceSpread >= 0.5f ? 1 : 0;
    out[169] = static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(patch.filterKeyTrackRef)), 0, 5));
    out[170] = patch.glideMode >= 0.5f ? 1 : 0;
    const auto pbRaw = static_cast<std::uint16_t>(std::lround(std::clamp(patch.pitchbendRange / 127.0f, 0.0f, 1.0f) * 24576.0f));
    out[171] = static_cast<std::uint8_t>(pbRaw & 0xFFu); out[172] = static_cast<std::uint8_t>((pbRaw >> 8) & 0xFFu);
}

void parseSyxStream(const std::uint8_t* bytes, std::size_t len, std::vector<SysExPatchEntry>& outEntries)
{
    outEntries.clear();
    if (!bytes || len < 12) return;
    std::vector<std::uint8_t> decoded;
    std::size_t pos = 0;
    while (pos < len)
    {
        if (bytes[pos] != 0xF0) { ++pos; continue; }
        std::size_t end = pos + 1;
        while (end < len && bytes[end] != 0xF7) ++end;
        if (end >= len) break;
        const std::size_t msgLen = end - pos + 1;
        if (isPro800PatchMsg(bytes + pos, msgLen) && msgLen > 12)
        {
            const int slot = static_cast<int>(bytes[pos + 9] & 0x7Fu) +
                             static_cast<int>(bytes[pos + 10] & 0x7Fu) * 128;
            unpack7to8(bytes + pos + 11, msgLen - 12, decoded);
            SysExPatchEntry entry;
            entry.slot = slot;
            entry.formatVersion = decoded.size() > 4 ? decoded[4] : kVersion111;
            if (decodePatchBlob(decoded.data(), decoded.size(), entry.patch, entry.name))
                outEntries.push_back(std::move(entry));
        }
        pos = end + 1;
    }
}

void buildSyxMessage(const Pro008Patch& patch, std::string_view name, int slot, std::vector<std::uint8_t>& outMsg)
{
    const int clampedSlot = std::clamp(slot, 0, 399);
    std::array<std::uint8_t, kPatchBytesV111> raw{};
    encodePatchBlob(patch, name, raw);
    std::vector<std::uint8_t> packed;
    pack8to7(raw.data(), raw.size(), packed);

    outMsg.clear();
    outMsg.reserve(12 + packed.size());
    outMsg.push_back(0xF0);
    for (std::uint8_t b : kSysExHeader) outMsg.push_back(b);
    outMsg.push_back(kCmdPatch);
    outMsg.push_back(static_cast<std::uint8_t>(clampedSlot % 128));
    outMsg.push_back(static_cast<std::uint8_t>(clampedSlot / 128));
    outMsg.insert(outMsg.end(), packed.begin(), packed.end());
    outMsg.push_back(0xF7);
}

} // namespace abd::pro008::dsp
