// Research-only instrumentation, appended after the production post script.
// All DB reads/writes use a future copied profile; cloud/stat/achievement writes
// are disabled. This file is compiled by prepare_vm_font_acceptance.py, never shipped.
string acceptancePath = Environment.GetEnvironmentVariable("ZS_FONT_ACCEPTANCE_GML");
string acceptanceProfile = Environment.GetEnvironmentVariable("ZS_FONT_ACCEPTANCE_PROFILE");
if (String.IsNullOrWhiteSpace(acceptancePath)
    || !Regex.IsMatch(acceptanceProfile ?? "", @"^bf_font_accept_[a-f0-9]{8}/$"))
    throw new InvalidOperationException("Require an isolated acceptance profile prefix");
var acceptanceObject = new UndertaleGameObject {
    Name = Data.Strings.MakeString("obj_bf_font_acceptance"), Visible = true, Persistent = true
};
Data.GameObjects.Add(acceptanceObject);
var acceptanceGroup = new CodeImportGroup(Data, null, defaultDecompSettings);
// Register probe functions before compiling callers, otherwise an unknown name
// can compile as an instance-variable call instead of a script call.
acceptanceGroup.QueueReplace("gml_GlobalScript_bf_font_acceptance", File.ReadAllText(acceptancePath));
acceptanceGroup.Import(true);
acceptanceGroup = new CodeImportGroup(Data, null, defaultDecompSettings);
var acceptanceContext = new GlobalDecompileContext(Data);
foreach (string name in new[] { "gml_Object_obj_logo_screen_Create_0",
    "gml_Object_obj_logo_screen_Step_0", "gml_Object_obj_main_menu_Draw_64", "gml_GlobalScript___db_init" })
{
    var entry = Data.Code.ByName(name);
    string source = new Underanalyzer.Decompiler.DecompileContext(acceptanceContext, entry,
        defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
    if (name.EndsWith("Create_0"))
        source = new Regex(@"if\s*\(1\s*&&\s*gpu_pref_boot\(\)\)").Replace(source, "if (false)", 1);
    else if (name.EndsWith("Step_0"))
        source += "\nif (phase == 3 && !loading_works) phase++;\n"
            + "if (phase == 16) { video_close(); show_prompt = false; fade_out = true; phase++; }\n";
    else if (name.EndsWith("Draw_64")) source += "\nbf_acceptance_start();\n";
    else
    {
        const string rootAssignment = @"global\.database_savedata_root\s*=\s*[^;]+;";
        if (Regex.Matches(source, rootAssignment).Count != 1)
            throw new InvalidOperationException("Unexpected save-root initializer");
        source = Regex.Replace(source, rootAssignment,
            "global.database_savedata_root = " + JsonConvert.SerializeObject(acceptanceProfile) + ";");
    }
    acceptanceGroup.QueueReplace(entry, source);
}
acceptanceGroup.QueueReplace(acceptanceObject.EventHandlerFor(EventType.Draw, (uint)64, Data),
    "bf_acceptance_frame();");
acceptanceGroup.QueueReplace(acceptanceObject.EventHandlerFor(EventType.Step, (uint)0, Data),
    "bf_acceptance_step();");
acceptanceGroup.QueueReplace(acceptanceObject.EventHandlerFor(EventType.Draw, (uint)75, Data),
    "if (surface_get_target() == -1) bf_acceptance_capture();");
acceptanceGroup.QueueReplace(acceptanceObject.EventHandlerFor(EventType.Other, EventSubtypeOther.RoomStart, Data),
    "global.bf_acceptance_room_entries++; ");
acceptanceGroup.Import(true);
var captureCode = Data.Code.ByName("gml_GlobalScript_gui_sharp");
string captureSource = new Underanalyzer.Decompiler.DecompileContext(new GlobalDecompileContext(Data), captureCode,
    defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
const string captureNeedle = "_st.frames++;";
if (captureSource.Split(captureNeedle).Length != 2) throw new InvalidOperationException("Sharp end capture mismatch");
var captureImport = new CodeImportGroup(Data, null, defaultDecompSettings);
captureImport.QueueReplace(captureCode, captureSource.Replace(captureNeedle, captureNeedle + "\nbf_acceptance_capture();"));
captureImport.Import(true);
var acceptanceInit = Data.GlobalInitScripts.Single(script => script.Code.Name.Content == "gml_GlobalScript_bf_font_acceptance");
Data.GlobalInitScripts.Remove(acceptanceInit);
Data.GlobalInitScripts.Insert(0, acceptanceInit);
var suppressed = new Dictionary<string, string> {
    { "gml_Script_platform_cloud_available", "gml_Script_bf_acceptance_disabled" },
    { "gml_Script_platform_achievements_available", "gml_Script_bf_acceptance_disabled" },
    { "gml_Script_platform_achievement_unlock", "gml_Script_bf_acceptance_ignore1" },
    { "gml_Script_platform_stat_increment", "gml_Script_bf_acceptance_ignore2" },
    { "gml_Script_platform_cloud_write", "gml_Script_bf_acceptance_block_cloud" }
};
foreach (var code in Data.Code.Where(code => code.ParentEntry == null))
    foreach (var instruction in code.Instructions)
        if (instruction.ValueFunction != null
            && suppressed.TryGetValue(instruction.ValueFunction.Name.Content, out string replacement))
            instruction.ValueFunction = Data.Functions.ByName(replacement)
                ?? throw new InvalidOperationException("Missing acceptance stub: " + replacement);
Log.Information("[font-acceptance] isolated profile and platform write guards installed; game not launched by preparation");
