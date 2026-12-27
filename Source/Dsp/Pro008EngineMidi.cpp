#include "Pro008Engine.h"
#include "Pro008FactoryPresets.h"
#include "Pro008MidiMap.h"
#include "Pro008VoiceUtils.h"

#include <algorithm>
#include <cmath>

namespace abd::pro008::dsp
{

int Pro008Engine::allocVoice() noexcept
{
    return allocVoiceDsp(voices_.data(), kNumVoices, rrIndex_, patch_.voiceMask);
}


void Pro008Engine::setArpConfig(const Pro008ArpConfig& cfg) noexcept
{
    const bool wasEnabled = arp_.isEnabled();
    arpCfg_ = cfg;
    const int div = (cfg.div >= 0) ? std::clamp(cfg.div, 0, 9) : Pro008ArpClock::divisionFromSyncIdx(cfg.syncIdx);
    const int oct = std::clamp(cfg.octaves, 1, 3);
    const float gate = std::clamp(cfg.gate, 0.01f, 1.0f);
    const float swing = std::clamp(cfg.swing, -100.0f, 100.0f);
    const float effSwing = (std::fabs(swing) <= 1.0e-4f && Pro008ArpClock::kBuiltInSwing[div]) ? 66.666672f : swing;
    arp_.setTempoBPM(static_cast<float>(bpm_));
    arp_.setEnabled(cfg.enabled);
    arp_.setMotif(static_cast<abd::synth::GrooveArpMotif>(std::clamp(cfg.motif, 0, 15)));
    arp_.setStepBeats(static_cast<float>(Pro008ArpClock::kBeats[div]));
    arp_.setOctaveRange(oct);
    arp_.setGateTime(gate);
    arp_.setSwingPercent(effSwing);
    arp_.setLatchMode(static_cast<abd::synth::GrooveLatchMode>(std::clamp(cfg.latch, 0, 2)));
    arp_.setKeySync(cfg.keySync);
    arp_.setPatternMaskEnabled(cfg.maskEnabled);
    arp_.setPatternLength(32);
    for (int i = 0; i < 32; ++i) arp_.setStepActive(i, cfg.steps[static_cast<std::size_t>(i)] != 0);
    if (wasEnabled && !cfg.enabled) { arp_.allNotesOff(); for (auto& v : voices_) v.releaseNote(); }
    else if (!wasEnabled && cfg.enabled)
    {
        for (auto& v : voices_) v.releaseNote();
        for (int k = 0; k < 128; ++k) if (keysDown_[k]) arp_.noteOn(k, 0.85f);
    }
    arpWasEnabled_ = cfg.enabled;
    patch_.arpOctaves = static_cast<float>(oct); patch_.arpDiv = static_cast<float>(div);
    patch_.arpGate = gate * 100.0f; patch_.arpSwing = std::clamp(swing, 0.0f, 100.0f);
    lastPatchArpOct_ = oct; lastPatchArpDiv_ = div; lastPatchArpGate_ = gate;
    lastPatchArpSwing_ = std::clamp(swing, 0.0f, 100.0f);
}
void Pro008Engine::syncArpConfig() noexcept
{
    arp_.setTempoBPM(static_cast<float>(bpm_));
    const int mode = std::clamp(static_cast<int>(std::lround(patch_.arpMode)), 0, 6);
    const int oct = std::clamp(static_cast<int>(std::lround(patch_.arpOctaves)), 1, 3);
    const int div = std::clamp(static_cast<int>(std::lround(patch_.arpDiv)), 0, 9);
    const float gate = std::clamp(patch_.arpGate / 100.0f, 0.01f, 1.0f);
    const float swing = std::clamp(patch_.arpSwing, 0.0f, 100.0f);
    const bool modeChanged = (mode != lastPatchArpMode_);
    const bool paramsChanged = (oct != lastPatchArpOct_) || (div != lastPatchArpDiv_)
        || std::fabs(gate - lastPatchArpGate_) > 1.0e-4f || std::fabs(swing - lastPatchArpSwing_) > 1.0e-4f;
    if (!modeChanged && !paramsChanged) return;
    lastPatchArpMode_ = mode;
    Pro008ArpConfig cfg = arpCfg_;
    if (modeChanged)
    {
        cfg.enabled = (mode > 0);
        if (mode > 0) cfg.motif = Pro008ArpClock::motifFromPro008Mode(mode);
    }
    cfg.octaves = oct; cfg.div = div; cfg.gate = gate; cfg.swing = swing;
    setArpConfig(cfg);
}

void Pro008Engine::triggerVoiceNoteOn(int note, float velocity01) noexcept
{
    const int uniCount = 2 * (std::clamp(static_cast<int>(std::lround(patch_.unisonVoices)), 0, 3) + 1);
    if (patch_.unison >= 0.5f && patch_.polyUnison >= 0.5f)
    {
        for (auto& v : voices_)
            if (v.isGateOpen() && (v.note() == note || v.pendingNote() == note)) v.releaseNote();
        int stackCount = 0;
        std::array<int, 4> intervals{ 0, 0, 0, 0 };
        for (int i = 0; i < kNumVoices && stackCount < 4; ++i)
            if (patch_.chordNotes[static_cast<std::size_t>(i)] < 128u)
                intervals[static_cast<std::size_t>(stackCount++)] = static_cast<int>(patch_.chordNotes[static_cast<std::size_t>(i)]);
        if (stackCount < 2) { stackCount = std::min(uniCount, 4); intervals[0] = 0; intervals[1] = 0; intervals[2] = 0; intervals[3] = 0; }
        for (int k = 0; k < stackCount; ++k)
        {
            const int cn = std::clamp(note + intervals[static_cast<std::size_t>(k)], 0, 127);
            const int pick = allocVoice();
            if (voices_[pick].isGateOpen()) voices_[pick].scheduleSteal(cn, velocity01, k);
            else voices_[pick].startNote(cn, velocity01, lastPitch_, patch_, ++clockAge_, k, false);
        }
        lastPitch_ = static_cast<float>(note); return;
    }

    if (patch_.unison >= 0.5f)
    {
        int chordCount = 0;
        for (int i = 0; i < kNumVoices; ++i)
            if (patch_.chordNotes[static_cast<std::size_t>(i)] < 128u) ++chordCount;
        const uint32_t stamp = ++clockAge_;
        if (chordCount >= 2)
        {
            for (auto& v : voices_) v.releaseNote();
            int voiceIdx = 0;
            for (int i = 0; i < kNumVoices && voiceIdx < kNumVoices; ++i)
            {
                const std::uint8_t iv = patch_.chordNotes[static_cast<std::size_t>(i)];
                if (iv < 128u)
                {
                    const int cn = std::clamp(note + static_cast<int>(iv), 0, 127);
                    voices_[voiceIdx++].startNote(cn, velocity01, lastPitch_, patch_, stamp, i, false);
                }
            }
        }
        else
        {
            int vidx = 0;
            for (int i = 0; i < kNumVoices && vidx < uniCount; ++i)
                if (voiceMaskEnabled(patch_.voiceMask, i))
                {
                    voices_[i].startNote(note, velocity01, lastPitch_, patch_, stamp, vidx, false);
                    ++vidx;
                }
            for (int i = 0; i < kNumVoices; ++i)
                if (!voiceMaskEnabled(patch_.voiceMask, i) || i >= uniCount) voices_[i].releaseNote();
        }
        lastPitch_ = static_cast<float>(note); return;
    }

    if (patch_.monoMode >= 0.5f)
    {
        const float vm = patch_.voiceMask;
        int pick = -1;
        for (int i = 0; i < kNumVoices; ++i)
            if (voiceMaskEnabled(vm, i)) { pick = i; break; }
        if (pick >= 0) voices_[pick].startNote(note, velocity01, lastPitch_, patch_, ++clockAge_, -1, false);
        lastPitch_ = static_cast<float>(note); return;
    }

    for (int i = 0; i < kNumVoices; ++i)
    {
        if (voices_[i].note() == note && !voices_[i].isStealing())
        {
            voices_[i].startNote(note, velocity01, lastPitch_, patch_, ++clockAge_, -1, false);
            lastPitch_ = static_cast<float>(note); return;
        }
    }

    const int pick = allocVoice();
    if (voices_[pick].isGateOpen())
        voices_[pick].scheduleSteal(note, velocity01, -1);
    else
        voices_[pick].startNote(note, velocity01, lastPitch_, patch_, ++clockAge_, -1, false);
    lastPitch_ = static_cast<float>(note);
}
void Pro008Engine::triggerVoiceNoteOff(int note) noexcept
{
    if (patch_.unison >= 0.5f)
    {
        int chordCount = 0;
        for (int i = 0; i < kNumVoices; ++i)
            if (patch_.chordNotes[static_cast<std::size_t>(i)] < 128u) ++chordCount;
        if (chordCount >= 2)
        {
            for (int i = 0; i < kNumVoices; ++i)
            {
                const std::uint8_t iv = patch_.chordNotes[static_cast<std::size_t>(i)];
                if (iv >= 128u) continue;
                const int cn = std::clamp(note + static_cast<int>(iv), 0, 127);
                for (auto& v : voices_)
                    if (v.isGateOpen() && (v.note() == cn || v.pendingNote() == cn)) v.releaseNote();
            }
            return;
        }
    }

    for (auto& v : voices_)
        if (v.isGateOpen() && (v.note() == note || v.pendingNote() == note)) v.releaseNote();
}
void Pro008Engine::noteOn(int midiNote, float velocity01) noexcept
{
    const int note = std::clamp(midiNote, 0, 127);
    if (velocity01 <= 0.0f) { noteOff(note); return; }
    keysDown_[note] = true;
    syncArpConfig();
    if (arp_.isEnabled()) { arp_.noteOn(note, velocity01); return; }
    if (patch_.unison >= 0.5f && patch_.polyUnison < 0.5f) uniHeld_.push(note, velocity01);
    else if (patch_.monoMode >= 0.5f && patch_.unison < 0.5f) monoHeld_.push(note, velocity01);
    triggerVoiceNoteOn(note, velocity01);
}
void Pro008Engine::noteOff(int midiNote) noexcept
{
    const int note = std::clamp(midiNote, 0, 127);
    keysDown_[note] = false;
    if (arp_.isEnabled()) { if (!sustainDown_) arp_.noteOff(note); return; }
    if (patch_.unison >= 0.5f && patch_.polyUnison < 0.5f)
    {
        const bool top = !uniHeld_.empty() && uniHeld_.back().note == note;
        uniHeld_.erase(note);
        if (sustainDown_) return;
        if (top)
        {
            const int next = uniHeld_.empty() ? -1 : pickMonoNote(uniHeld_, patch_.voicePriority);
            if (next >= 0) triggerVoiceNoteOn(next, 0.8f); else triggerVoiceNoteOff(note);
        }
        return;
    }
    else if (patch_.monoMode >= 0.5f && patch_.unison < 0.5f)
    {
        const bool top = !monoHeld_.empty() && monoHeld_.back().note == note;
        monoHeld_.erase(note);
        if (sustainDown_) return;
        if (top)
        {
            const int next = monoHeld_.empty() ? -1 : pickMonoNote(monoHeld_, patch_.voicePriority);
            if (next >= 0) triggerVoiceNoteOn(next, 0.8f); else triggerVoiceNoteOff(note);
        }
        return;
    }
    if (sustainDown_) return;
    triggerVoiceNoteOff(note);
}
void Pro008Engine::allNotesOff() noexcept
{
    for (bool& k : keysDown_) k = false;
    sustainDown_ = false;
    monoHeld_.clear();
    uniHeld_.clear();
    arp_.allNotesOff();
    for (auto& v : voices_) v.releaseNote();
}

void Pro008Engine::setSustainPedal(bool down) noexcept
{
    const bool wasDown = sustainDown_;
    sustainDown_ = down;
    if (wasDown && !down)
    {
        if (arp_.isEnabled()) for (int k = 0; k < 128; ++k) if (!keysDown_[k]) arp_.noteOff(k);
        releaseSustainedKeys();
    }
}

void Pro008Engine::releaseSustainedKeys() noexcept
{
    for (auto& v : voices_)
        if (v.isGateOpen() && v.note() >= 0 && !keysDown_[v.note() & 127]) v.releaseNote();
}

void Pro008Engine::applyMidiCc(uint8_t cc, uint8_t value) noexcept
{
    if (cc == 64) { setSustainPedal(value >= 64); return; }
    if (cc == 120 || cc == 123) { allNotesOff(); return; }
    applyMidiCcOrNrpn(patch_, midiState_, cc, value);
}

void Pro008Engine::handleMidiMessage(const uint8_t* data, std::size_t size) noexcept
{
    if (!data || size == 0) return;
    const uint8_t st = data[0] & 0xF0u;
    if (st == 0x90u && size >= 3) noteOn(data[1] & 0x7Fu, static_cast<float>(data[2] & 0x7Fu) / 127.0f);
    else if (st == 0x80u && size >= 2) noteOff(data[1] & 0x7Fu);
    else if (st == 0xB0u && size >= 3) applyMidiCc(data[1] & 0x7Fu, data[2] & 0x7Fu);
    else if (st == 0xC0u && size >= 2) (void)loadFactoryPreset(data[1] & 0x7Fu);
    else if (st == 0xD0u && size >= 2) setAftertouch(static_cast<float>(data[1] & 0x7Fu) / 127.0f);
    else if (st == 0xE0u && size >= 3)
        setPitchBend(static_cast<float>(((static_cast<int>(data[2] & 0x7Fu) << 7) | (data[1] & 0x7Fu)) - 8192) / 8192.0f);
}

bool Pro008Engine::loadFactoryPreset(int index) noexcept
{
    const auto& presets = getFactoryPresets();
    if (index < 0 || index >= static_cast<int>(presets.size())) return false;
    presetIndex_ = index; hasCustomName_ = false;
    patch_ = presets[static_cast<std::size_t>(index)].patch;
    return true;
}

void Pro008Engine::setCustomPresetName(std::string_view name) noexcept
{
    const std::size_t n = std::min<std::size_t>(name.size(), sizeof(customName_) - 1);
    for (std::size_t i = 0; i < n; ++i) customName_[i] = name[i];
    customName_[n] = '\0'; hasCustomName_ = (n > 0);
}

const char* Pro008Engine::currentPresetName() const noexcept
{
    if (hasCustomName_) return customName_;
    const auto& presets = getFactoryPresets();
    return (presetIndex_ >= 0 && presetIndex_ < static_cast<int>(presets.size()))
        ? presets[static_cast<std::size_t>(presetIndex_)].name : "Init Saw";
}

} // namespace abd::pro008::dsp
