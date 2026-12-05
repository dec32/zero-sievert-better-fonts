// Test-only post script: copy as zz_outline_probe.csx into an isolated game.
// Set ZS_OUTLINE_PROBE_GML to this directory's outline_probe.gml. Never package.
string probePath = Environment.GetEnvironmentVariable("ZS_OUTLINE_PROBE_GML");
if (String.IsNullOrWhiteSpace(probePath) || !File.Exists(probePath))
    throw new InvalidOperationException("Set ZS_OUTLINE_PROBE_GML to outline_probe.gml");
var context = new GlobalDecompileContext(Data);
var group = new CodeImportGroup(Data, null, defaultDecompSettings);
bool bunker = Environment.GetEnvironmentVariable("ZS_OUTLINE_PROBE_BUNKER") == "1";
foreach (string name in new[] { "gml_Object_obj_logo_screen_Create_0",
    "gml_Object_obj_logo_screen_Step_0", "gml_Object_obj_main_menu_Draw_64" })
{
    var code = Data.Code.Single(c => c.ParentEntry == null && c.Name.Content == name);
    string source = new Underanalyzer.Decompiler.DecompileContext(context, code,
        defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
    if (name.EndsWith("Create_0"))
        source = new Regex(@"if\s*\(1\s*&&\s*gpu_pref_boot\(\)\)").Replace(source, "if (false)", 1);
    else if (name.EndsWith("Step_0"))
        source += "\nif (phase == 3 && !loading_works) phase++;\n"
            + "if (phase == 16) { video_close(); show_prompt = false; fade_out = true; phase++; }\n";
    else source += "\nbf_outline_probe_tick();\n";
    group.QueueReplace(code, source);
}
if (bunker)
{
    var code = Data.Code.Single(c => c.ParentEntry == null && c.Name.Content == "gml_Object_obj_controller_Draw_64");
    string source = new Underanalyzer.Decompiler.DecompileContext(context, code,
        defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
    group.QueueReplace(code, source + "\ntry { bf_outline_probe_bunker_tick(); } "
        + "catch (_bf_probe_error) { bf_outline_probe_write(\"bf-outline-bunker-error.json\", _bf_probe_error); game_end(); }\n");
}
group.QueueReplace("gml_GlobalScript_bf_outline_probe", File.ReadAllText(probePath)
    + "\nglobal.bf_outline_probe_bunker = " + (bunker ? "true" : "false") + ";\n");
group.Import(true);
Log.Information("[outline-probe] test-only boot and drawing hooks installed");
