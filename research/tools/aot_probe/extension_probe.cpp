// Research-only: capture the official interface passed to a real extension.
// Resolve names without using YYToolkit's executable-scanning bootstrap.
#include <YYToolkit/YYTK_Shared_Types.hpp>
#include <fstream>
#include <algorithm>

using namespace Aurie;
using namespace YYTK;
static fs::path log_path;
static YYRunnerInterface runner;
using Initialize = void(*)(const YYRunnerInterface*, size_t);
static Initialize original = nullptr;

static void Resolve() {
    if (!runner.Code_Function_Find) return;
    for (const char* name : {
        "font_add", "font_enable_sdf", "draw_set_font", "draw_text_ext",
        "string_width_ext", "string_height_ext", "shader_set",
        "gml_Script_gamedata_build_languages", "gml_Script_language_set_new_language",
        "gml_Script_scr_draw_text_outlined", "gml_Script_class_ui_text",
        "gml_Script_uiClassScrollBox", "gamedata_build_languages", "language_set_new_language",
        "scr_draw_text_outlined", "class_ui_text", "uiClassScrollBox"
    }) {
        int index = -1;
        bool found = runner.Code_Function_Find(name, &index);
        std::ofstream(log_path, std::ios::app) << name << " found=" << found << " index=" << index << '\n';
        if (runner.Script_Find_Id)
            std::ofstream(log_path, std::ios::app) << name << " script_id=" << runner.Script_Find_Id(name) << '\n';
    }
    std::ofstream(log_path, std::ios::app) << "named_routines_resolved\n";
}

static void Capture(const YYRunnerInterface* interface_pointer, size_t bytes) {
    std::ofstream(log_path, std::ios::app) << "runner_interface_captured bytes=" << bytes
        << " sdk_bytes=" << sizeof(runner) << '\n';
    std::memcpy(&runner, interface_pointer, (std::min)(bytes, sizeof(runner)));
    std::ofstream(log_path, std::ios::app) << "Code_Function_Find="
        << reinterpret_cast<void*>(runner.Code_Function_Find) << '\n';
    original(interface_pointer, bytes);
    Resolve();
}

EXPORTED AurieStatus ModuleEntrypoint(AurieModule* module, const fs::path& path) {
    log_path = path.parent_path().parent_path().parent_path() / "bf-aot-probe.log";
    std::ofstream(log_path, std::ios::app) << "extension_entrypoint\n";
    auto extension_path = log_path.parent_path() / "Steamworks_x64.dll";
    HMODULE extension = LoadLibraryW(extension_path.c_str());
    if (!extension) return AURIE_MODULE_INITIALIZATION_FAILED;
    auto address = GetProcAddress(extension, "?YYExtensionInitialise@@YAXPEBUYYRunnerInterface@@_K@Z");
    if (!address) return AURIE_OBJECT_NOT_FOUND;
    auto status = MmCreateHook(module, "BetterFontsInterfaceCapture", address,
                               reinterpret_cast<void*>(Capture), reinterpret_cast<void**>(&original));
    std::ofstream(log_path, std::ios::app) << "extension_hook=" << AurieStatusToString(status) << '\n';
    return status;
}

EXPORTED AurieStatus ModuleInitialize(AurieModule*, const fs::path&) {
    std::ofstream(log_path, std::ios::app) << "extension_module_initialize\n";
    Resolve();
    std::ofstream(log_path, std::ios::app) << "late_resolution_complete\n";
    return AURIE_SUCCESS;
}
