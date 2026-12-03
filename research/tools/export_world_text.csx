// Read-only export for an isolated GMLoader pre-CSX phase. The loader itself
// writes data.win afterwards: run only in an external disposable directory.
string output = Environment.GetEnvironmentVariable("ZS_WORLD_TEXT_OUTPUT");
if (String.IsNullOrWhiteSpace(output))
    throw new InvalidOperationException("Set ZS_WORLD_TEXT_OUTPUT outside the repository");
Directory.CreateDirectory(output);
string[] roots = {
    "gml_GlobalScript_scr_draw_text_sopra_character",
    "gml_GlobalScript_scr_draw_text_outlined",
    "gml_GlobalScript_scr_languages",
    "gml_GlobalScript_settings_determine_resolution",
    "gml_Object_obj_npc_draw_text_Draw_0",
    "gml_Object_obj_npc_human_parent_Draw_0",
    "gml_Object_obj_controller_Draw_0",
    "gml_Object_obj_controller_Draw_64",
    "gml_Object_obj_camera_Create_0",
    "gml_Object_obj_camera_Step_0",
    "gml_Object_obj_shader_controller_Create_0",
    "gml_Object_obj_shader_controller_Step_0",
    "gml_Object_obj_shader_controller_Draw_77"
};
var context = new GlobalDecompileContext(Data);
foreach (string name in roots) {
    var code = Data.Code.Single(c => c.Name.Content == name && c.ParentEntry == null);
    string source = new Underanalyzer.Decompiler.DecompileContext(context, code,
        defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
    File.WriteAllText(Path.Combine(output, name + ".gml"), source);
}
Log.Information("[world-text-research] exported {Count} roots", roots.Length);
