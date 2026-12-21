// Offline oracle renderer for calibration only (links the out-of-tree PRO8 reference core).
#include "basic_patch.h"
#include "p800_engine.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>

namespace {
struct Field { const char* name; int off; bool cont; };
const Field FIELDS[] = {
    {"freq_a",5,true},{"vol_a",7,true},{"pw_a",9,true},{"freq_b",11,true},{"vol_b",13,true},
    {"pw_b",15,true},{"fine_b",17,true},{"cutoff",19,true},{"res",21,true},{"fenv_amt",23,true},
    {"fe_r",25,true},{"fe_s",27,true},{"fe_d",29,true},{"fe_a",31,true},
    {"ae_r",33,true},{"ae_s",35,true},{"ae_d",37,true},{"ae_a",39,true},
    {"pm_env",41,true},{"pm_oscb",43,true},{"lfo_freq",45,true},{"lfo_amt",47,true},
    {"glide",49,true},{"amp_vel",51,true},{"filt_vel",53,true},{"mod_delay",76,true},
    {"vib_speed",78,true},{"vib_amt",80,true},{"detune",82,true},{"noise",142,true},
    {"vca_at",144,true},{"vcf_at",146,true},{"lfo_at",166,true},{"pitch_range",171,true},
    {"saw_a",55,false},{"tri_a",56,false},{"sqr_a",57,false},{"saw_b",58,false},
    {"tri_b",59,false},{"sqr_b",60,false},{"sync",61,false},{"pm_freq",62,false},
    {"pm_filt",63,false},{"lfo_shape",64,false},{"lfo_range",65,false},{"lfo_target",66,false},
    {"keytrk",67,false},{"fe_shape",68,false},{"fe_speed",69,false},{"ae_shape",70,false},
    {"unison",71,false},{"bend_target",72,false},{"mw_amt",73,false},{"freqmode_a",74,false},
    {"freqmode_b",75,false},{"mw_target",84,false},{"ae_speed",148,false},{"arp",149,false},
    {"voice_spread",168,false},{"kbd_ref",169,false},{"glide_mode",170,false},
};

void put16(std::vector<unsigned char>& b, int off, int v) { b[off] = v & 255; b[off + 1] = (v >> 8) & 255; }
void writeWav(const char* path, const std::vector<float>& L) {
    FILE* f = std::fopen(path, "wb");
    if (!f) return;
    const unsigned n = (unsigned)L.size();
    const unsigned dataBytes = n * 2 * 4;
    auto u32 = [&](unsigned v) { std::fwrite(&v, 4, 1, f); };
    auto u16 = [&](unsigned short v) { std::fwrite(&v, 2, 1, f); };
    std::fwrite("RIFF", 1, 4, f); u32(36 + dataBytes); std::fwrite("WAVE", 1, 4, f);
    std::fwrite("fmt ", 1, 4, f); u32(16); u16(3); u16(2); u32(48000); u32(48000 * 8); u16(8); u16(32);
    std::fwrite("data", 1, 4, f); u32(dataBytes);
    for (unsigned i = 0; i < n; ++i) { float s = L[i]; std::fwrite(&s, 4, 1, f); std::fwrite(&s, 4, 1, f); }
    std::fclose(f);
}
}

int main(int argc, char** argv) {
    if (argc < 5) {
        std::fprintf(stderr, "usage: PRO8_Oracle out.wav note dur_sec noteoff_sec [field=value ...]\n");
        return 1;
    }
    const char* out = argv[1];
    int note = std::atoi(argv[2]);
    double dur = std::atof(argv[3]);
    double off = std::atof(argv[4]);
    std::vector<unsigned char> patch(std::begin(PRO8_BASIC_PATCH), std::end(PRO8_BASIC_PATCH));
    double bpm = 120.0;
    int lfoSync = -1, lfoDiv = 4, wheel = -1, pressure = -1;
    for (int a = 5; a < argc; ++a) {
        const char* eq = std::strchr(argv[a], '=');
        if (!eq) continue;
        std::string key(argv[a], eq - argv[a]);
        double val = std::atof(eq + 1);
        if (key == "_bpm") { bpm = val; continue; }
        if (key == "_lfosync") { lfoSync = (int)std::lround(val); continue; }
        if (key == "_lfod") { lfoDiv = (int)std::lround(val); continue; }
        if (key == "_wheel") { wheel = (int)std::lround(val); continue; }
        if (key == "_pressure") { pressure = (int)std::lround(val); continue; }
        for (const auto& f : FIELDS) {
            if (key != f.name) continue;
            if (f.cont) put16(patch, f.off, (int)std::lround(val * 65535.0));
            else patch[f.off] = (unsigned char)val;
            break;
        }
    }
    const double sr = 48000.0;
    void* e = p800_create(sr);
    p800_set_seed(e, 1);
    if (lfoSync >= 0) p800_set_lfo_sync(e, lfoSync, lfoDiv);
    p800_set_tempo(e, bpm);
    p800_set_patch(e, patch.data(), (int)patch.size());
    if (wheel >= 0) p800_midi(e, 0xB0, 1, wheel);
    if (pressure >= 0) p800_midi(e, 0xD0, pressure, 0);
    const int total = (int)std::lround(dur * sr);
    const int offS = (int)std::lround(off * sr);
    p800_midi(e, 0x90, note, 100);
    std::vector<float> buf(total, 0.0f);
    int pos = 0;
    bool released = false;
    while (pos < total) {
        if (!released && pos >= offS) { p800_midi(e, 0x80, note, 0); released = true; }
        int step = 64;
        if (!released && pos + step > offS) step = offS - pos;
        if (pos + step > total) step = total - pos;
        if (step <= 0) { released = true; continue; }
        p800_render(e, buf.data() + pos, step);
        pos += step;
    }
    writeWav(out, buf);
    p800_destroy(e);
    return 0;
}
