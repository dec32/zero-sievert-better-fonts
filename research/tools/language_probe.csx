// Test-only post script. Set ZS_LANGUAGE_PROBE_GML and run in an isolated copy.
string probePath = Environment.GetEnvironmentVariable("ZS_LANGUAGE_PROBE_GML");
if (String.IsNullOrWhiteSpace(probePath) || !File.Exists(probePath))
    throw new InvalidOperationException("Set ZS_LANGUAGE_PROBE_GML to language_probe.gml");
var ctx = new GlobalDecompileContext(Data);
var group = new CodeImportGroup(Data, null, defaultDecompSettings);
foreach (string name in new[] { "gml_Object_obj_logo_screen_Create_0",
    "gml_Object_obj_logo_screen_Step_0", "gml_Object_obj_main_menu_Draw_64" })
{
    var code = Data.Code.Single(c => c.ParentEntry == null && c.Name.Content == name);
    string source = new Underanalyzer.Decompiler.DecompileContext(ctx, code,
        defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
    if (name.EndsWith("Create_0"))
        source = new Regex(@"if\s*\(1\s*&&\s*gpu_pref_boot\(\)\)").Replace(source, "if (false)", 1);
    else if (name.EndsWith("Step_0"))
        source += "\nif (phase == 3 && !loading_works) phase++;\n"
            + "if (phase == 16) { video_close(); show_prompt = false; fade_out = true; phase++; }\n";
    else source += "\ntry { bf_language_probe_tick(); } catch (_bf_error) { bf_language_probe_write(\"bf-language-error.json\", _bf_error); game_end(); }\n";
    group.QueueReplace(code, source);
}
string references = JObject.Parse(File.ReadAllText("ZS_vanilla/gamedata/languages.json"))["data"]["languages"].ToString(Newtonsoft.Json.Formatting.None);
group.QueueReplace("gml_GlobalScript_bf_language_probe", File.ReadAllText(probePath)
    + "\nglobal.bf_language_probe_references = json_parse(" + JsonConvert.SerializeObject(references) + ");\n");
group.Import(true);
Log.Information("[language-probe] test-only runtime hooks installed");
