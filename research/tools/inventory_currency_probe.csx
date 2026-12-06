// Test only: enter the saved bunker and instrument the actual inventory UiText.
string probePath = Environment.GetEnvironmentVariable("ZS_OUTLINE_PROBE_GML");
if (String.IsNullOrWhiteSpace(probePath)) throw new InvalidOperationException("Set ZS_OUTLINE_PROBE_GML");
var inventoryContext = new GlobalDecompileContext(Data);
var inventoryGroup = new CodeImportGroup(Data, null, defaultDecompSettings);
foreach (string name in new[] { "gml_Object_obj_logo_screen_Create_0",
    "gml_Object_obj_logo_screen_Step_0", "gml_Object_obj_main_menu_Draw_64",
    "gml_Object_obj_controller_Draw_64", "gml_GlobalScript_class_ui_text" }) {
    var code = Data.Code.Single(c => c.ParentEntry == null && c.Name.Content == name);
    string source = new Underanalyzer.Decompiler.DecompileContext(inventoryContext, code,
        defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
    if (name.EndsWith("obj_logo_screen_Create_0"))
        source = new Regex(@"if\s*\(1\s*&&\s*gpu_pref_boot\(\)\)").Replace(source, "if (false)", 1);
    else if (name.EndsWith("obj_logo_screen_Step_0"))
        source += "\nif (phase == 3 && !loading_works) phase++;\n"
            + "if (phase == 16) { video_close(); show_prompt = false; fade_out = true; phase++; }\n";
    else if (name.EndsWith("obj_main_menu_Draw_64")) source += "\nbf_inventory_menu_tick();\n";
    else if (name.EndsWith("obj_controller_Draw_64")) {
        string needle = "__uiGlobal().__defaultOnion.Draw();";
        if (source.Split(new[] { needle }, StringSplitOptions.None).Length != 2)
            throw new InvalidOperationException("Expected one actual controller onion draw");
        source = source.Replace(needle, "bf_inventory_before_draw();\n" + needle + "\nbf_inventory_after_draw();");
    } else {
        string needle = "var _label = __label;";
        if (source.Split(new[] { needle }, StringSplitOptions.None).Length != 2)
            throw new InvalidOperationException("Expected the actual class_ui_text label");
        source = source.Replace(needle, needle + "\nbf_inventory_control(self, _label);");
        source = source.Replace("draw_set_font_language(_oldFont);",
            "global.bf_inventory_money_active = false;\ndraw_set_font_language(_oldFont);");
    }
    inventoryGroup.QueueReplace(code, source);
}
// Keep the hidden probe focused logically; UI inventory closes on focus loss.
var focusRoot = Data.Code.SingleOrDefault(c => c.ParentEntry == null && c.Name.Content == "gml_GlobalScript_game_in_focus");
if (focusRoot != null) inventoryGroup.QueueReplace(focusRoot, "function game_in_focus() { return true; }");
var cloudRoot = Data.Code.SingleOrDefault(c => c.ParentEntry == null && c.Name.Content == "gml_GlobalScript_db_cloud_enabled");
if (cloudRoot != null) inventoryGroup.QueueReplace(cloudRoot, "function db_cloud_enabled() { return false; }");
inventoryGroup.QueueReplace("gml_GlobalScript_bf_inventory_probe", File.ReadAllText(probePath));
inventoryGroup.Import(true);
Log.Information("[inventory-currency-probe] real saved-room inventory and UiText hooks installed");
