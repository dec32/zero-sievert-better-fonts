// Test-only boot hooks, reusing the outline probe's skip-video sequence.
string probePath = Environment.GetEnvironmentVariable("ZS_OUTLINE_PROBE_GML");
if (String.IsNullOrWhiteSpace(probePath)) throw new InvalidOperationException("Set ZS_OUTLINE_PROBE_GML");
var probeContext = new GlobalDecompileContext(Data);
var probeGroup = new CodeImportGroup(Data, null, defaultDecompSettings);
foreach (string name in new[] { "gml_Object_obj_logo_screen_Create_0",
    "gml_Object_obj_logo_screen_Step_0", "gml_Object_obj_main_menu_Draw_64" }) {
    var code = Data.Code.Single(c => c.ParentEntry == null && c.Name.Content == name);
    string source = new Underanalyzer.Decompiler.DecompileContext(probeContext, code,
        defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
    if (name.EndsWith("Create_0"))
        source = new Regex(@"if\s*\(1\s*&&\s*gpu_pref_boot\(\)\)").Replace(source, "if (false)", 1);
    else if (name.EndsWith("Step_0"))
        source += "\nif (phase == 3 && !loading_works) phase++;\n"
            + "if (phase == 16) { video_close(); show_prompt = false; fade_out = true; phase++; }\n";
    else source = "global.bf_bitmap_menu_start = get_timer();\n"
        + "if (!variable_global_exists(\"bf_bitmap_frame\") || global.bf_bitmap_frame < 30"
        + " || global.bf_bitmap_frame >= 110) {\n" + source + "\n}\nbf_outline_probe_tick();\n";
    probeGroup.QueueReplace(code, source);
}
probeGroup.QueueReplace("gml_GlobalScript_bf_bitmap_probe", File.ReadAllText(probePath));
probeGroup.Import(true);
Log.Information("[bitmap-probe] sampling and menu performance hooks installed");
