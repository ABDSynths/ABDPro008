#pragma once
// Pro008SysExCodec.h — Behringer Pro-800 SysEx v109/v110/v111 codec (7->8 bit Korg-style).

#include "Pro008Patch.h"

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace abd::pro008::dsp
{

inline constexpr std::array<std::uint8_t, 7> kSysExHeader{{ 0x00, 0x20, 0x32, 0x00, 0x01, 0x24, 0x00 }};
inline constexpr std::array<std::uint8_t, 4> kStorageCode{{ 0xA5, 0x16, 0x61, 0x00 }};
inline constexpr std::uint8_t kCmdRequest = 0x77;
inline constexpr std::uint8_t kCmdPatch = 0x78;
inline constexpr std::uint8_t kVersion109 = 0x6D;
inline constexpr std::uint8_t kVersion110 = 0x6E;
inline constexpr std::uint8_t kVersion111 = 0x6F;
inline constexpr std::size_t kPatchBytesV111 = 173;

struct SysExPatchEntry
{
    int slot{0};
    std::uint8_t formatVersion{kVersion111};
    std::string name;
    Pro008Patch patch;
};

inline void unpack7to8(const std::uint8_t* packed, std::size_t len, std::vector<std::uint8_t>& out)
{
    out.clear();
    if (!packed || len == 0) return;
    out.reserve((len * 7) / 8 + 7);
    std::size_t src = 0;
    while (src < len)
    {
        const std::uint8_t collector = packed[src++];
        for (int i = 0; i < 7 && src < len; ++i)
        {
            const std::uint8_t msb = static_cast<std::uint8_t>(((collector >> i) & 1u) << 7);
            out.push_back(static_cast<std::uint8_t>((packed[src++] & 0x7Fu) | msb));
        }
    }
}

inline void pack8to7(const std::uint8_t* raw, std::size_t len, std::vector<std::uint8_t>& out)
{
    out.clear();
    if (!raw || len == 0) return;
    out.reserve(((len + 6) / 7) * 8);
    std::size_t src = 0;
    while (src < len)
    {
        const std::size_t colIdx = out.size();
        out.push_back(0);
        std::uint8_t collector = 0;
        for (int i = 0; i < 7 && src < len; ++i)
        {
            const std::uint8_t b = raw[src++];
            if (b & 0x80u) collector |= static_cast<std::uint8_t>(1u << i);
            out.push_back(static_cast<std::uint8_t>(b & 0x7Fu));
        }
        out[colIdx] = collector;
    }
}

[[nodiscard]] bool decodePatchBlob(const std::uint8_t* d, std::size_t len,
                                   Pro008Patch& outPatch, std::string& outName);
void encodePatchBlob(const Pro008Patch& patch, std::string_view name,
                     std::array<std::uint8_t, kPatchBytesV111>& out);

void parseSyxStream(const std::uint8_t* bytes, std::size_t len,
                    std::vector<SysExPatchEntry>& outEntries);
void buildSyxMessage(const Pro008Patch& patch, std::string_view name, int slot,
                     std::vector<std::uint8_t>& outMsg);

} // namespace abd::pro008::dsp
