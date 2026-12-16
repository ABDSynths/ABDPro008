// Headless GUI & embedded-bank stub for out-of-tree PRO8_Ref VST3 measurement build.
#include "gui.h"
#include "pro8_embedded.h"

#include <filesystem>
#include <fstream>
#include <iterator>

namespace pro8gui
{

struct View { int dummy{0}; };

const char* window_api() { return CLAP_WINDOW_API_WIN32; }
View* create(pro8::Core*, const std::string&, uint32_t, uint32_t) { return new View{}; }
void destroy(View* v) { delete v; }
bool set_parent(View*, const clap_window_t*) { return true; }
void set_size(View*, uint32_t, uint32_t) {}
void set_visible(View*, bool) {}
void deinit() {}

} // namespace pro8gui

const std::string& pro8_embedded_ui_html()
{
    static const std::string kEmpty;
    return kEmpty;
}

bool pro8_embedded_bank(int bank, std::vector<uint8_t>& data)
{
    if (bank < 0 || bank >= 26) return false;
#ifdef PRO8_REF_BANKS_DIR
    const std::filesystem::path p = std::filesystem::path(PRO8_REF_BANKS_DIR) /
                                    (std::string(1, static_cast<char>('A' + bank)) + ".syx");
    std::ifstream f(p, std::ios::binary);
    if (!f) return false;
    data.assign(std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>());
    return true;
#else
    (void)data;
    return false;
#endif
}
