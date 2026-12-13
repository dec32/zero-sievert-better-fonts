// GMLoader post phase. Recompile only structural font/render adapters.
// Redirect other native calls without rebuilding game instructions or closures.
// Runtime helpers live in a separate appended global script.
var context = new GlobalDecompileContext(Data);
var importGroup = new CodeImportGroup(Data, null, defaultDecompSettings)
{
    ThrowOnNoOpFindReplace = true
};
string packagePath = Path.Combine(modsPath, "BetterFonts");
string helperSource = File.ReadAllText(Path.Combine(packagePath, "runtime.gml"));
var fontConfig = JObject.Parse(File.ReadAllText(Path.Combine(packagePath, "font-config.json")));
var languages = fontConfig["languages"] as JObject;
var defaultConfig = fontConfig["default"] as JObject;
if (languages == null || !languages.HasValues || defaultConfig == null || !defaultConfig.HasValues)
    throw new InvalidOperationException("[better-fonts] missing languages or default font configuration");
if (String.IsNullOrWhiteSpace(helperSource))
    throw new InvalidOperationException("[better-fonts] missing runtime helper");
// The loader and the VM may have different working directories. Resolve the
// portable package paths once, using the loader's own ModsDirectory.
foreach (JObject profile in languages.Properties().Select(p => (JObject)p.Value).Append(defaultConfig))
{
    const string prefix = "mods/BetterFonts/fonts/";
    string packaged = (string)profile["font"];
    string name = Path.GetFileName(packaged);
    if (String.IsNullOrEmpty(name) || packaged != prefix + name)
        throw new InvalidOperationException("[better-fonts] invalid font path: " + packaged);
    string installed = Path.GetFullPath(Path.Combine(packagePath, "fonts", name));
    if (!File.Exists(installed))
        throw new FileNotFoundException("[better-fonts] missing font", installed);
    profile["font"] = installed.Replace('\\', '/');
}
// Generate only the initialization call. The maintained GML is copied unchanged.
string configJson = fontConfig.ToString(Newtonsoft.Json.Formatting.None);
string sharpStateGetter = Data.Functions.ByName("gml_Script_gui_sharp_state") == null
    ? "undefined" : "gui_sharp_state";
var adapterSpecs = new Dictionary<string, string> {
    { "ux_hud_surf_begin", "hud_begin" }, { "ux_hud_surf_end", "hud_end" },
    { "ux_hud_surf_draw", "hud_draw" }, { "ux_hud_surf_draw_at", "hud_draw_at" },
    { "ux_quest_hud_draw", "quest_draw" }, { "__quest_hud_ev", "quest_event" },
    { "uiAddNativeFunction", "ui_native" }, { "__ui_keyed_run", "keyed_run" },
    { "ui_key_unit", "key_unit" }, { "ui_key_cap_h", "key_height" },
    { "__coop_hud_text", "coop_text" },
    { "__catspeak_preset_draw", "catspeak_draw" }, { "__katspeak_preset_draw", "katspeak_draw" },
    { "__catspeak_preset_get", "catspeak_get" }, { "__katspeak_preset_get", "katspeak_get" }
};
string adapters = "{" + String.Join(",", adapterSpecs.Select(pair => pair.Value + ":"
    + (Data.Functions.ByName("gml_Script_" + pair.Key) == null ? "undefined" : pair.Key))) + "}";
helperSource += "\nbf_initialize(json_parse(" + JsonConvert.SerializeObject(configJson)
    + "), " + sharpStateGetter + ", " + adapters + ");\n";
int fontSelectionPatched = 0;
int textPatched = 0;
int measurePatched = 0;
int builderPatched = 0;
int outlinePatched = 0;
int surfacePatched = 0;

// Reuse the input game's standard passthrough vertex stage, without shipping
// game shader bytecode. The new pixel stage is built from our own HLSL source.
var vertexTemplate = Data.Shaders.ByName("shd_full_alpha");
if (vertexTemplate == null || vertexTemplate.HLSL11_VertexData.Data == null
    || !vertexTemplate.GLSL_ES_Vertex.Content.Contains("v_vColour = in_Colour")
    || !vertexTemplate.GLSL_ES_Vertex.Content.Contains("v_vTexcoord = in_TextureCoord"))
    throw new InvalidOperationException("[better-fonts] passthrough vertex shader not found");
if (Data.Shaders.ByName("shd_better_fonts_outline") != null)
    throw new InvalidOperationException("[better-fonts] outline shader already exists");
var outlineShader = new UndertaleShader {
    Name = Data.Strings.MakeString("shd_better_fonts_outline"),
    // Keep the GLSL-origin matrix convention of this translated vertex stage.
    Type = vertexTemplate.Type,
    Version = vertexTemplate.Version,
    GLSL_ES_Vertex = vertexTemplate.GLSL_ES_Vertex,
    GLSL_ES_Fragment = Data.Strings.MakeString(""),
    GLSL_Vertex = Data.Strings.MakeString(""), GLSL_Fragment = Data.Strings.MakeString(""),
    HLSL9_Vertex = Data.Strings.MakeString(""), HLSL9_Fragment = Data.Strings.MakeString(""),
    HLSL11_VertexData = new UndertaleShader.UndertaleRawShaderData {
        Data = vertexTemplate.HLSL11_VertexData.Data, IsNull = false },
    HLSL11_PixelData = new UndertaleShader.UndertaleRawShaderData {
        Data = File.ReadAllBytes(Path.Combine(packagePath, "outline.bin")), IsNull = false }
};
foreach (var attribute in vertexTemplate.VertexShaderAttributes)
    outlineShader.VertexShaderAttributes.Add(new UndertaleShader.VertexShaderAttribute { Name = attribute.Name });
Data.Shaders.Add(outlineShader);

// Only structural drawing/font-construction adapters need a GML round trip.
// Every other game root keeps its original instructions, scopes and closures.
var structuralRoots = new HashSet<string> {
    "gml_GlobalScript_gamedata_build_languages", "gml_GlobalScript_scr_languages",
    "gml_GlobalScript_scr_draw_text_outlined", "gml_GlobalScript_scr_draw_text_outlined_ext",
    "gml_Object_obj_npc_draw_text_Draw_0", "gml_Object_obj_extraction_point_Draw_64",
    "gml_GlobalScript_class_ui_text", "gml_GlobalScript_class_ui_text_action",
    "gml_GlobalScript_uiClassScrollBox", "gml_GlobalScript_uiClassScrollBoxCredits",
    "gml_GlobalScript_uiClassScrollBoxMap"
};
var redirects = new Dictionary<string, string>();
foreach (string native in new[] { "draw_set_font", "draw_text", "draw_text_ext", "draw_text_color",
    "draw_text_ext_color", "draw_text_transformed", "draw_text_transformed_color",
    "draw_text_ext_transformed", "draw_text_ext_transformed_color",
    "string_width", "string_width_ext", "string_height", "string_height_ext" })
    redirects.Add(native, "gml_Script_bf_" + native);
// GameMaker exposes both spellings as distinct function-table entries.
foreach (string native in new[] { "draw_text_color", "draw_text_ext_color",
    "draw_text_transformed_color", "draw_text_ext_transformed_color" })
    redirects.Add(native.Replace("color", "colour"), redirects[native]);
var minimumArguments = new Dictionary<string, int>();
foreach (var pair in new Dictionary<string, int> {
    { "ux_hud_surf_begin", 3 }, { "ux_hud_surf_end", 1 }, { "ux_hud_surf_draw", 1 },
    { "ux_hud_surf_draw_at", 3 }, { "ux_quest_hud_draw", 0 }, { "uiAddNativeFunction", 1 },
    { "__ui_keyed_run", 10 }, { "__coop_hud_text", 4 },
    { "__catspeak_preset_draw", 1 }, { "__katspeak_preset_draw", 1 },
    { "__catspeak_preset_get", 1 }, { "__katspeak_preset_get", 1 } })
{
    string original = "gml_Script_" + pair.Key;
    if (Data.Functions.ByName(original) == null) continue;
    redirects.Add(original, "gml_Script_bf_" + pair.Key);
    minimumArguments.Add(original, pair.Value);
}
// Only the quest-card capture function gets these surface adapters. Other
// surfaces in its root (icons and sprite construction) keep their original calls.
var questSurfaceRedirects = new Dictionary<string, string>();
foreach (string native in new[] { "surface_create", "surface_set_target", "surface_reset_target",
    "surface_get_width", "surface_get_height", "draw_surface_ext" })
    questSurfaceRedirects.Add(native, "gml_Script_bf_quest_" + native);
var scopedTargets = new Dictionary<UndertaleInstruction, string>();
int scopedPatched = 0;
var questDraw = Data.Code.ByName("gml_Script_ux_quest_hud_draw");
if (questDraw != null)
{
    var root = questDraw.ParentEntry;
    uint address = 0;
    var starts = new Dictionary<uint, UndertaleInstruction>();
    foreach (var instruction in root.Instructions) {
        starts.Add(address, instruction); address += instruction.CalculateInstructionSize();
    }
    uint begin = questDraw.Offset / 4;
    if (begin == 0 || !starts.TryGetValue(begin - 1, out var skip) || skip.Kind != UndertaleInstruction.Opcode.B)
        throw new InvalidOperationException("[better-fonts] quest capture boundary not recognized");
    long end = begin - 1 + skip.JumpOffset;
    if (end <= begin || end > address) throw new InvalidOperationException("[better-fonts] invalid quest capture boundary");
    foreach (var pair in starts.Where(pair => begin <= pair.Key && pair.Key < end)) {
        var instruction = pair.Value;
        if (instruction.Kind == UndertaleInstruction.Opcode.Call && instruction.ValueFunction != null
            && questSurfaceRedirects.TryGetValue(instruction.ValueFunction.Name.Content, out string target))
            scopedTargets.Add(instruction, target);
    }
    if (scopedTargets.Count != 6) throw new InvalidOperationException("[better-fonts] unexpected quest capture surface calls: " + scopedTargets.Count);
}
var signatureFamilies = redirects.Concat(questSurfaceRedirects).ToDictionary(pair => pair.Key, pair => pair.Value);
// Compare equivalent call spellings through an original resource from each family.
// Some inputs contain only the British spelling; no synthetic resource is needed.
var signatureTargets = Data.Functions.Where(function => signatureFamilies.ContainsKey(function.Name.Content))
    .GroupBy(function => signatureFamilies[function.Name.Content])
    .ToDictionary(group => group.Key, group => group.First());
// Buffer only the reviewed border/body call sites. The original functions keep
// their positioning, font selection, alignment, branches and return values.
var outlineGroups = new Dictionary<string, int> {
    { "ux_wheel_num", 2 }, { "exit_text_outlined", 2 }, { "death_card_title", 2 },
    { "end_big", 2 }, { "end_big_pop", 2 }, { "__down_t", 5 },
    { "coop_count_ring", 10 }, { "coop_ui_text_ol", 5 }
};
foreach (var group in outlineGroups)
{
    var entry = Data.Code.ByName("gml_Script_" + group.Key);
    if (entry == null) continue;
    var root = entry.ParentEntry;
    uint address = 0;
    var starts = new Dictionary<uint, UndertaleInstruction>();
    foreach (var instruction in root.Instructions) {
        starts.Add(address, instruction); address += instruction.CalculateInstructionSize();
    }
    uint begin = entry.Offset / 4;
    if (begin == 0 || !starts.TryGetValue(begin - 1, out var skip) || skip.Kind != UndertaleInstruction.Opcode.B)
        throw new InvalidOperationException("[better-fonts] outline boundary not recognized: " + group.Key);
    long end = begin - 1 + skip.JumpOffset;
    if (end <= begin || end > address) throw new InvalidOperationException("[better-fonts] invalid outline boundary: " + group.Key);
    var calls = starts.Where(pair => begin <= pair.Key && pair.Key < end)
        .Select(pair => pair.Value).Where(i => i.Kind == UndertaleInstruction.Opcode.Call && i.ValueFunction != null).ToArray();
    if (calls.Any(i => Regex.IsMatch(i.ValueFunction.Name.Content, @"^(surface_|shader_|gpu_|matrix_)")))
        throw new InvalidOperationException("[better-fonts] stateful outline layout not supported: " + group.Key);
    var draws = calls.Where(i => new[] { "draw_text_transformed_color", "draw_text_transformed_colour",
        "gml_Script_draw_text_colour_fixed" }.Contains(i.ValueFunction.Name.Content)).ToArray();
    if (draws.Length != group.Value)
        throw new InvalidOperationException("[better-fonts] outline call layout changed: " + group.Key);
    for (int index = 0; index < draws.Length; index++) {
        var instruction = draws[index];
        bool body = (index + 1) % (group.Value == 10 ? 5 : group.Value) == 0;
        bool fixedColor = instruction.ValueFunction.Name.Content == "gml_Script_draw_text_colour_fixed";
        string helper = "gml_Script_bf_outline_" + (body ? "body" : "border") + (fixedColor ? "_fixed" : "");
        scopedTargets.Add(instruction, helper);
        string family = fixedColor ? "gml_Script_draw_text_colour_fixed" : "draw_text_transformed_color";
        // Multiple scoped callees normalize to the same original function family.
        string representative = fixedColor ? family : signatureFamilies[family];
        if (fixedColor && !signatureTargets.ContainsKey(representative))
            signatureTargets.Add(representative, Data.Functions.ByName(family));
        signatureTargets[helper] = signatureTargets[representative];
    }
}
var originalRoots = Data.Code.Where(code => code.ParentEntry == null).ToArray();
var untouched = originalRoots.Where(code => !structuralRoots.Contains(code.Name.Content))
    .ToDictionary(code => code.Name.Content, code => code.Instructions.Select(InstructionSignature).ToArray());
var metadata = Data.Code.Where(code => !structuralRoots.Contains((code.ParentEntry ?? code).Name.Content))
    .ToDictionary(code => code.Name.Content, CodeMetadata);
var callingConventions = Data.Code.ToDictionary(code => code.Name.Content,
    code => code.ArgumentsCount + "|" + code.WeirdLocalFlag + "|" + code.ParentEntry?.Name?.Content);
var bindings = new Dictionary<string, Dictionary<string, int>>();
foreach (var code in originalRoots)
{
    string name = code.Name.Content;
    if (!structuralRoots.Contains(name)) continue;
    bindings.Add(name, VariableBindings(code));
    string source = new Underanalyzer.Decompiler.DecompileContext(context, code,
        defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
    string patched = PatchRoot(name, source);
    if (patched == source)
        throw new InvalidOperationException("[better-fonts] structural root was not adapted: " + name);
    importGroup.QueueReplace(code, patched);
}
if (builderPatched != 2 || outlinePatched != 6 || surfacePatched != 3)
    throw new InvalidOperationException("[better-fonts] expected 2 language, 6 outline and 3 scroll surface roots");
importGroup.QueueReplace("gml_GlobalScript_better_fonts", helperSource);
importGroup.Import(true);
// Registration bridges may execute in original global initializers. Initialize
// our callbacks first; the relative order of all original initializers is kept.
var helperInit = Data.GlobalInitScripts.Single(script => script.Code.Name.Content == "gml_GlobalScript_better_fonts");
Data.GlobalInitScripts.Remove(helperInit);
Data.GlobalInitScripts.Insert(0, helperInit);

foreach (var code in originalRoots)
{
    string name = code.Name.Content;
    var changedCalls = RedirectNativeCalls(code);
    if (changedCalls.Contains("draw_set_font")) fontSelectionPatched++;
    if (changedCalls.Any(native => native.StartsWith("draw_text"))) textPatched++;
    if (changedCalls.Any(native => native.StartsWith("string_"))) measurePatched++;
    if (untouched.TryGetValue(name, out string[] before)
        && !before.SequenceEqual(code.Instructions.Select(InstructionSignature)))
        throw new InvalidOperationException("[better-fonts] non-font instructions changed: " + name);
}
foreach (var code in Data.Code)
{
    if (metadata.TryGetValue(code.Name.Content, out string before) && before != CodeMetadata(code))
        throw new InvalidOperationException("[better-fonts] untouched function metadata changed: " + code.Name.Content);
    if (callingConventions.TryGetValue(code.Name.Content, out string convention)
        && convention != code.ArgumentsCount + "|" + code.WeirdLocalFlag + "|" + code.ParentEntry?.Name?.Content)
        throw new InvalidOperationException("[better-fonts] original function calling convention changed: " + code.Name.Content);
}
if (scopedPatched != scopedTargets.Count)
    throw new InvalidOperationException("[better-fonts] quest capture interception incomplete");
foreach (var pair in bindings)
{
    var after = VariableBindings(Data.Code.ByName(pair.Key));
    foreach (var binding in pair.Value)
        if (!after.TryGetValue(binding.Key, out int count) || count < binding.Value)
            throw new InvalidOperationException("[better-fonts] structural variable binding changed: "
                + pair.Key + ": " + binding.Key + " (" + binding.Value + " -> " + count + ")");
}
if (fontSelectionPatched == 0 || textPatched == 0 || measurePatched == 0)
    throw new InvalidOperationException("[better-fonts] missing direct font/draw/measurement call sites");
Log.Information("[better-fonts] redirected calls in {FontCount} font selection roots, {TextCount} text roots, {MeasureCount} measurement roots and {BuilderCount} language roots",
    fontSelectionPatched, textPatched, measurePatched, builderPatched);
Log.Information("[better-fonts] patched {OutlineCount} SDF outline roots", outlinePatched);
Log.Information("[better-fonts] patched {SurfaceCount} scroll surface roots", surfacePatched);
Log.Information("[better-fonts] preserved {Count} game roots and their function metadata; recompiled only {StructuralCount} structural roots",
    untouched.Count, structuralRoots.Count);

// Root orchestration: structural adapters run before generic call redirection.
string PatchRoot(string name, string source)
{
    string patched = PatchOutline(name, source);
    patched = PatchUiSurface(name, patched);

    if (name == "gml_GlobalScript_gamedata_build_languages")
    {
        patched = PatchLanguageBuilder(patched, "gamedata_build_languages", true);
        builderPatched++;
    }
    else if (name == "gml_GlobalScript_scr_languages")
    {
        patched = PatchLanguageBuilder(patched, "language_set_new_language", false);
        builderPatched++;
    }
    return patched;
}

string PatchUiSurface(string name, string source)
{
    if (name != "gml_GlobalScript_uiClassScrollBox"
        && name != "gml_GlobalScript_uiClassScrollBoxCredits"
        && name != "gml_GlobalScript_uiClassScrollBoxMap") return source;
    // The three UI surface containers share one validated target/clear and
    // reset/composite adapter. Text, icons and nested children keep their Draw.
    const string begin = @"surface_set_target\s*\(\s*__surface\s*\)\s*;\s*draw_clear_alpha\s*\(\s*(?:0|c_black|0[xX]0+|\$0+|\#000000)\s*,\s*0\s*\)\s*;";
    const string end = @"surface_reset_target\s*\(\s*\)\s*;\s*"
        + @"(?<restore>(?:matrix_set\s*\(\s*(?:0|matrix_view)\s*,\s*_guiView\s*\)\s*;\s*"
        + @"matrix_set\s*\(\s*(?:1|matrix_projection)\s*,\s*_guiProj\s*\)\s*;\s*)?)"
        + @"draw_surface\s*\(\s*__surface\s*,\s*__drawLeft\s*,\s*__drawTop\s*\)\s*;";
    int beginCount = Regex.Matches(source, begin).Count;
    int endCount = Regex.Matches(source, end).Count;
    if (beginCount != 1 || endCount != 1)
        throw new InvalidOperationException($"[better-fonts] {name}: scroll surface draw structure changed (begin={beginCount}, end={endCount})");
    string patched = Regex.Replace(source, begin,
        m => "var _bf_surface_state = bf_ui_surface_begin();\n        " + m.Value);
    patched = Regex.Replace(patched, end,
        match => "surface_reset_target();\n        " + match.Groups["restore"].Value
            + "bf_ui_surface_draw(__surface, __drawLeft, __drawTop, _bf_surface_state);");
    surfacePatched++;
    return patched;
}

string PatchOutline(string name, string source)
{
    if (name == "gml_GlobalScript_scr_draw_text_outlined"
        || name == "gml_GlobalScript_scr_draw_text_outlined_ext")
    {
        bool extended = name.EndsWith("_ext");
        string functionName = extended ? "scr_draw_text_outlined_ext" : "scr_draw_text_outlined";
        Match function = Regex.Match(source, @"function\s+" + functionName + @"\s*\([^)]*\)\s*\{");
        if (!function.Success || Regex.Matches(source, @"\bdraw_text_transformed_color\s*\(").Count != 9)
            throw new InvalidOperationException("[better-fonts] unexpected outline helper: " + name);
        string alpha = extended ? "arg7" : "1";
        string guard = "\n    if (bf_try_draw_outline(arg0 + global.language_font_offset.x, "
            + "arg1 + global.language_font_offset.y, arg2, arg3, arg4, arg5, arg6, "
            + alpha + ", " + alpha + ")) return;\n";
        outlinePatched++;
        return source.Insert(function.Index + function.Length, guard);
    }
    if (name == "gml_Object_obj_npc_draw_text_Draw_0")
    {
        // Preserve the original fade branch's coordinates and half-alpha border.
        const string fadePattern = @"for\s*\(var\s+_outline_x\s*=\s*-1;[\s\S]*?draw_text_transformed_color\(_text_x,\s*_text_y,\s*sub_t,\s*1,\s*1,\s*0,\s*c1,\s*c1,\s*c1,\s*c1,\s*bark_alpha\);";
        if (Regex.Matches(source, fadePattern).Count != 1)
            throw new InvalidOperationException("[better-fonts] NPC outline fade branch not found");
        outlinePatched++;
        return Regex.Replace(source, fadePattern, match =>
            "if (!bf_try_draw_outline(_text_x, _text_y, sub_t, c1, c2, 1, 1, bark_alpha, bark_alpha * 0.5))\n{\n"
            + match.Value + "\n}");
    }
    if (name == "gml_Object_obj_extraction_point_Draw_64")
        return PatchCountdownOutline(source);
    if (name == "gml_GlobalScript_class_ui_text" || name == "gml_GlobalScript_class_ui_text_action")
        return PatchUiOutline(name, source);
    return source;
}

string PatchCountdownOutline(string source)
{
    // Native aliases and colour formatting are not a structural contract.
    // Capture side-effect-free colour literals/names, then validate every draw
    // coordinate so accepting aliases cannot silently change outline geometry.
    const string color = @"(?:#[0-9a-fA-F]{6}|0[xX][0-9a-fA-F]+|\$[0-9a-fA-F]+|[0-9]+|[A-Za-z_]\w*)";
    const string draw = @"draw_text_transformed\s*\((?<args>[^;\r\n]+)\)\s*;";
    string countdown = @"draw_set_colou?r\s*\(\s*(?<border>" + color + @")\s*\)\s*;\s*"
        + "(?:" + draw + @"\s*){8}draw_set_colou?r\s*\(\s*(?<core>" + color + @")\s*\)\s*;\s*" + draw;
    MatchCollection blocks = Regex.Matches(source, countdown);
    if (blocks.Count != 1)
        throw new InvalidOperationException("[better-fonts] extraction countdown outline not found: groups="
            + blocks.Count + ", draws=" + Regex.Matches(source, @"\bdraw_text_transformed\s*\(").Count);
    Match block = blocks[0];
    string[] offsets = { "_x+2,_y", "_x-2,_y", "_x-2,_y-2", "_x+2,_y-2",
        "_x-2,_y+2", "_x+2,_y+2", "_x,_y+2", "_x,_y-2", "_x,_y" };
    var draws = block.Groups["args"].Captures;
    if (draws.Count != offsets.Length)
        throw new InvalidOperationException("[better-fonts] unexpected extraction countdown draw count");
    for (int i = 0; i < offsets.Length; i++)
        if (Regex.Replace(draws[i].Value, @"\s+", "") != offsets[i] + ",_text,2,2,0")
            throw new InvalidOperationException("[better-fonts] unexpected extraction countdown geometry at draw " + i);
    outlinePatched++;
    return source.Remove(block.Index, block.Length).Insert(block.Index,
        "if (!bf_try_draw_outline(_x, _y, _text, " + block.Groups["core"].Value
        + ", " + block.Groups["border"].Value + ", 2, 2, draw_get_alpha(), draw_get_alpha()))\n{\n"
        + block.Value + "\n}");
}

string PatchUiOutline(string name, string source)
{
    bool action = name.EndsWith("_action");
    // The reviewed branches have at most one level of nested blocks (wrap/no
    // wrap). Keep their bodies verbatim as fallback, including colour restores.
    const string branch = @"else if\s*\(outlineThickness\s*>\s*0\)\s*(?<block>\{(?:[^{}]|\{[^{}]*\})*\})";
    Match outline = Regex.Match(source, branch);
    int expectedCalls = action ? 8 : 4;
    if (Regex.Matches(source, branch).Count != 1
        || Regex.Matches(outline.Value, @"\bdraw_text(?:_ext)?\s*\(").Count != expectedCalls
        || Regex.Matches(source, @"if\s*\(dropShadow\)").Count != 1)
        throw new InvalidOperationException("[better-fonts] unexpected UI outline branch: " + name);

    // Find only the foreground statement immediately after the outline branch;
    // do not wrap the callback's closing scopes or its render-state cleanup.
    int end = outline.Index + outline.Length;
    const string extStatement = @"(?:draw_text_ext\([^;]+;|\{\s*draw_text_ext\([^;]+;\s*\})";
    const string plainStatement = @"(?:draw_text\([^;]+;|\{\s*draw_text\([^;]+;\s*\})";
    string foregroundPattern = action
        ? @"^\s*(?<draw>if\s*\(__wrap\s*&&\s*__wrapWidth\s*>\s*0\)\s*" + extStatement + @"\s*else\s*" + plainStatement + ")"
        : @"^\s*(?<draw>draw_text_ext\([^;]+;|if\s*\(!dropShadow[\s\S]*?)(?=\s*draw_set_colou?r\s*\(\s*_oldColor\s*\))";
    Match foreground = Regex.Match(source.Substring(end), foregroundPattern);
    if (!foreground.Success)
        throw new InvalidOperationException("[better-fonts] UI outline foreground not found: " + name);
    string draw = foreground.Groups["draw"].Value;
    string patched = source.Remove(end, foreground.Length).Insert(end,
        "\nif (!_bf_outline_drawn)\n{\n" + draw + "\n}\n");

    string sep = action ? "-1" : "global.language_font_offset.linebreak_height";
    string width = action ? "(__wrap && __wrapWidth > 0 ? __wrapWidth : -1)" : "999999";
    string body = outline.Groups["block"].Value;
    string replacement = "else if (outlineThickness > 0)\n{\n"
        + "_bf_outline_drawn = bf_try_draw_ui_outline("
        + "(0.5 * (__drawLeft + __drawRight)) + global.language_font_offset.x, "
        + "(0.5 * (__drawTop + __drawBottom)) + global.language_font_offset.y, "
        + "_label, " + sep + ", " + width + ", _color, _alpha, 4 * outlineThickness);\n"
        + "if (!_bf_outline_drawn)\n" + body + "\n}";
    patched = patched.Remove(outline.Index, outline.Length).Insert(outline.Index, replacement);
    patched = new Regex(@"if\s*\(dropShadow\)").Replace(patched,
        "var _bf_outline_drawn = false;\nif (dropShadow)", 1);
    outlinePatched++;
    return patched;
}

// Bytecode-only adapters: normalize only the explicitly redirected callee.
HashSet<string> RedirectNativeCalls(UndertaleCode code)
{
    var changed = new HashSet<string>();
    if (code.Name.Content == "gml_GlobalScript_better_fonts") return changed;
    foreach (var instruction in code.Instructions)
    {
        if (instruction.Kind != UndertaleInstruction.Opcode.Call || instruction.ValueFunction == null) continue;
        string native = instruction.ValueFunction.Name.Content;
        if (!scopedTargets.TryGetValue(instruction, out string replacement)
            && !redirects.TryGetValue(native, out replacement)) continue;
        if (native == "draw_set_font" && code.Name.Content == "gml_GlobalScript_scr_languages") continue;
        var target = Data.Functions.ByName(replacement);
        var definition = Data.Code.ByName(replacement);
        if (target == null || definition == null)
            throw new InvalidOperationException("[better-fonts] missing helper: " + replacement);
        int minimum = minimumArguments.TryGetValue(native, out int required) ? required : definition.ArgumentsCount;
        if (instruction.Type1 != UndertaleInstruction.DataType.Int32
            || instruction.ArgumentsCount < minimum || instruction.ArgumentsCount > definition.ArgumentsCount)
            throw new InvalidOperationException("[better-fonts] incompatible call arity: " + native);
        // Keep opcode, arguments, value types, instruction size and surrounding stack code.
        instruction.ValueFunction = target;
        if (scopedTargets.ContainsKey(instruction)) scopedPatched++;
        changed.Add(native);
    }
    return changed;
}

string InstructionSignature(UndertaleInstruction instruction)
{
    var target = instruction.ValueFunction;
    bool normalized = false;
    try
    {
        if (instruction.Kind == UndertaleInstruction.Opcode.Call && target != null)
        {
            string family = signatureFamilies.TryGetValue(target.Name.Content, out string replacement)
                ? replacement : target.Name.Content;
            if (signatureTargets.TryGetValue(family, out var original) && target != original)
            {
                instruction.ValueFunction = original;
                normalized = true;
            }
        }
        var variable = instruction.ValueVariable;
        return instruction.ToString() + "|" + instruction.CalculateInstructionSize()
            + (variable == null ? "" : "|" + variable.InstanceType + ":" + variable.VarID);
    }
    finally { if (normalized) instruction.ValueFunction = target; }
}

string CodeMetadata(UndertaleCode code)
{
    return code.Length + "|" + code.Offset + "|" + code.LocalsCount + "|" + code.ArgumentsCount
        + "|" + code.WeirdLocalFlag + "|" + code.ParentEntry?.Name?.Content;
}

Dictionary<string, int> VariableBindings(UndertaleCode code)
{
    var bindings = new Dictionary<string, int>();
    var addresses = new Dictionary<uint, UndertaleInstruction>();
    uint size = 0;
    foreach (var instruction in code.Instructions)
    {
        addresses.Add(size, instruction);
        size += instruction.CalculateInstructionSize();
    }
    var scopes = new List<Tuple<uint, uint, string>>();
    foreach (var child in Data.Code.Where(entry => entry.ParentEntry == code))
    {
        uint start = child.Offset / 4;
        if (child.Offset % 4 != 0 || start == 0 || !addresses.TryGetValue(start - 1, out var skip)
            || skip.Kind != UndertaleInstruction.Opcode.B)
            throw new InvalidOperationException("[better-fonts] unknown function boundary: " + child.Name.Content);
        long end = (long)start - 1 + skip.JumpOffset;
        if (end <= start || end > size)
            throw new InvalidOperationException("[better-fonts] invalid function boundary: " + child.Name.Content);
        scopes.Add(Tuple.Create(start, (uint)end, child.Name.Content));
    }
    scopes = scopes.OrderBy(scope => scope.Item2 - scope.Item1).ToList();
    uint address = 0;
    foreach (var instruction in code.Instructions)
    {
        var scope = scopes.FirstOrDefault(range => range.Item1 <= address && address < range.Item2);
        address += instruction.CalculateInstructionSize();
        var variable = instruction.ValueVariable;
        if (variable == null) continue;
        string key = (scope == null ? code.Name.Content : scope.Item3) + "|"
            + instruction.Kind + "|" + instruction.TypeInst + "|" + instruction.ReferenceType
            + "|" + variable.Name.Content + "|" + variable.InstanceType;
        bindings.TryGetValue(key, out int count);
        bindings[key] = count + 1;
    }
    return bindings;
}

string PatchLanguageBuilder(string source, string functionName, bool expandInitialRange)
{
    // A root can also contain title-font allocation and global initialization.
    // Apply the language adapter to its named function, preserving those siblings.
    Match start = Regex.Match(source,
        @"function\s+" + Regex.Escape(functionName) + @"\s*\([^)]*\)\s*\{");
    if (!start.Success)
        throw new InvalidOperationException("[better-fonts] language function not found: " + functionName);
    int depth = 1;
    int end = start.Index + start.Length;
    char quote = '\0';
    bool escaped = false;
    for (; end < source.Length && depth > 0; end++)
    {
        char c = source[end];
        if (quote != '\0')
        {
            if (escaped) escaped = false;
            else if (c == '\\') escaped = true;
            else if (c == quote) quote = '\0';
        }
        else if (c == '"' || c == '\'') quote = c;
        else if (c == '/' && end + 1 < source.Length && source[end + 1] == '/')
        {
            int newline = source.IndexOf('\n', end + 2);
            end = newline < 0 ? source.Length : newline;
        }
        else if (c == '/' && end + 1 < source.Length && source[end + 1] == '*')
        {
            int close = source.IndexOf("*/", end + 2, StringComparison.Ordinal);
            if (close < 0) throw new InvalidOperationException("[better-fonts] unclosed language comment");
            end = close + 1;
        }
        else if (c == '{') depth++;
        else if (c == '}') depth--;
    }
    if (depth != 0)
        throw new InvalidOperationException("[better-fonts] unbalanced language function: " + functionName);
    string body = source.Substring(start.Index, end - start.Index);
    string patched = PatchLanguageBuilderBody(body, functionName, expandInitialRange);
    return source.Remove(start.Index, end - start.Index).Insert(start.Index, patched);
}

string PatchLanguageBuilderBody(string source, string functionName, bool expandInitialRange)
{
    int aa = Regex.Matches(source, @"font_add_enable_aa\s*\(\s*false\s*\)").Count;
    if (aa != 1)
        throw new InvalidOperationException($"[better-fonts] {functionName}: expected one AA call, found {aa}");

    string patched = new Regex(@"font_add_enable_aa\s*\(\s*false\s*\)").Replace(source,
        "font_add_enable_aa(bf_antialias())", 1);

    if (expandInitialRange)
    {
        const string rangePattern =
            // The first argument contains nested struct/hash calls with commas.
            // Match the known boolean/range suffix rather than counting commas.
            @"font_add\s*\((?<prefix>[^\r\n;]+?,\s*false\s*,\s*false\s*,\s*)32\s*,\s*255\s*\)";
        Match range = Regex.Match(patched, rangePattern);
        if (!range.Success || Regex.Matches(patched, rangePattern).Count != 1)
            throw new InvalidOperationException($"[better-fonts] {functionName}: expected one 32..255 font range");

        string replacement = "font_add(" + range.Groups["prefix"].Value + "32, 9467)";
        patched = patched.Remove(range.Index, range.Length)
            .Insert(range.Index, replacement);
    }

    // Report after the game's own builder has created the six font handles.
    if (Regex.Matches(patched, @"(?<![A-Za-z0-9_])font_add\s*\(").Count != 1)
        throw new InvalidOperationException("[better-fonts] expected one language font allocation");
    patched = Regex.Replace(patched, @"(?<![A-Za-z0-9_])font_add\s*\(", "bf_font_add(");
    const string reportPattern = @"global\.language_font_offset_array\s*=\s*[^\r\n;]+;";
    if (Regex.Matches(patched, reportPattern).Count != 1)
        throw new InvalidOperationException("[better-fonts] language build completion not found");
    patched = Regex.Replace(patched, reportPattern, match => match.Value + "\n    bf_report_fonts();");

    Match function = Regex.Match(patched,
        @"function\s+" + Regex.Escape(functionName) + @"\s*\([^)]*\)\s*\{");
    if (!function.Success)
        throw new InvalidOperationException("[better-fonts] function body not found: " + functionName);

    return patched.Insert(function.Index + function.Length,
        "\n    bf_apply_font_config();\n");
}
