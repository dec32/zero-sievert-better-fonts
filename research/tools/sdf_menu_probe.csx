// Test-only menu timing hooks; appended after the production patch imports.
string probePath = Environment.GetEnvironmentVariable("ZS_SDF_PERF_PROBE_GML");
if (String.IsNullOrWhiteSpace(probePath))
    throw new InvalidOperationException("Set ZS_SDF_PERF_PROBE_GML");
var probeGroup = new CodeImportGroup(Data, null, defaultDecompSettings);
foreach (string probeName in new[] { "gml_Object_obj_logo_screen_Create_0",
    "gml_Object_obj_logo_screen_Step_0", "gml_Object_obj_main_menu_Draw_64" })
{
    var entry = Data.Code.Single(c => c.ParentEntry == null && c.Name.Content == probeName);
    string body = new Underanalyzer.Decompiler.DecompileContext(context, entry,
        defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
    if (probeName.EndsWith("Create_0"))
        body = new Regex(@"if\s*\(1\s*&&\s*gpu_pref_boot\(\)\)").Replace(body, "if (false)", 1);
    else if (probeName.EndsWith("Step_0"))
        body += "\nif (phase == 3 && !loading_works) phase++;\n"
            + "if (phase == 16) { video_close(); show_prompt = false; fade_out = true; phase++; }\n";
    else body = "bf_sdf_perf_begin();\n" + body + "\nbf_sdf_perf_end();\n";
    probeGroup.QueueReplace(entry, body);
}
probeGroup.QueueReplace("gml_GlobalScript_bf_sdf_perf_probe",
    File.ReadAllText(probePath));
probeGroup.Import(true);
Log.Information("[sdf-perf] performance hooks installed");
