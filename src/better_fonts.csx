// GMLoader post phase. All edits are queued and imported together after every
// root CODE has been checked. Helpers live in a separate appended global script
// so adding helpers cannot disturb an existing root's function/static layout.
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
// Generate only the initialization call. The maintained GML is copied unchanged.
string configJson = fontConfig.ToString(Newtonsoft.Json.Formatting.None);
helperSource += "\nbf_initialize(json_parse(" + JsonConvert.SerializeObject(configJson) + "));\n";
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

foreach (var code in Data.Code)
{
    if (code.ParentEntry != null || code.Name == null) continue;
    string name = code.Name.Content;
    if (name == "gml_GlobalScript_better_fonts") continue;

    string source;
    try
    {
        source = new Underanalyzer.Decompiler.DecompileContext(context, code,
            defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
    }
    catch (Exception error)
    {
        Log.Warning("[better-fonts] Could not decompile {Name}: {Error}", name, error.Message);
        continue;
    }

    string patched = PatchRoot(name, source);
    if (patched == source) continue;

    // Escape the keyword field with explicit struct calls. This compiler
    // miscompiles chained [$ "until"] access as a numeric array subscript.
    if (name == "gml_GlobalScript_ai_human_combat"
        || name == "gml_GlobalScript_ai_investigation"
        || name == "gml_GlobalScript_ai_perception")
        patched = PatchUntilMembers(patched);

    importGroup.QueueReplace(code, patched);
}

if (builderPatched != 2 || outlinePatched != 6 || surfacePatched != 3
    || fontSelectionPatched == 0 || textPatched == 0 || measurePatched == 0)
    throw new InvalidOperationException("[better-fonts] expected 2 language roots, 6 outline roots, 3 scroll surface roots, draw paths, text paths and measurement paths");

importGroup.QueueReplace("gml_GlobalScript_better_fonts", helperSource);

Log.Information("[better-fonts] queued {FontCount} font selection roots, {TextCount} text roots, {MeasureCount} measurement roots and {BuilderCount} language roots",
    fontSelectionPatched, textPatched, measurePatched, builderPatched);
Log.Information("[better-fonts] patched {OutlineCount} SDF outline roots", outlinePatched);
Log.Information("[better-fonts] patched {SurfaceCount} scroll surface roots", surfacePatched);

importGroup.Import(true);

// Root orchestration: structural adapters run before generic call redirection.
string PatchRoot(string name, string source)
{
    string patched = PatchOutline(name, source);
    patched = PatchUiSurface(name, patched);
    patched = PatchFontSelection(name, patched);
    patched = PatchTextDrawing(patched);
    patched = PatchTextMeasurement(patched);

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
    const string end = @"surface_reset_target\s*\(\s*\)\s*;\s*draw_surface\s*\(\s*__surface\s*,\s*__drawLeft\s*,\s*__drawTop\s*\)\s*;";
    int beginCount = Regex.Matches(source, begin).Count;
    int endCount = Regex.Matches(source, end).Count;
    if (beginCount != 1 || endCount != 1)
        throw new InvalidOperationException($"[better-fonts] {name}: scroll surface draw structure changed (begin={beginCount}, end={endCount})");
    string patched = Regex.Replace(source, begin,
        m => "var _bf_surface_state = bf_ui_surface_begin();\n        " + m.Value);
    patched = Regex.Replace(patched, end,
        "surface_reset_target();\n        bf_ui_surface_draw(__surface, __drawLeft, __drawTop, _bf_surface_state);");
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
        : @"^\s*(?<draw>draw_text_ext\([^;]+;)";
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

// Generic native-call adapters. Keep counting and root exceptions at the caller.
string RedirectCalls(string source, params string[] functions)
{
    string patched = source;
    foreach (string function in functions)
        patched = Regex.Replace(patched,
            @"(?<![A-Za-z0-9_])" + Regex.Escape(function) + @"\s*\(",
            "bf_" + function + "(");
    return patched;
}

string PatchFontSelection(string name, string source)
{
    if (name == "gml_GlobalScript_scr_languages") return source;

    // Keep the language setter's internal native call untouched. Every other
    // direct font selection passes through the resolve-aware helper.
    string patched = RedirectCalls(source, "draw_set_font");
    if (patched != source) fontSelectionPatched++;
    return patched;
}

string PatchTextDrawing(string source)
{
    string patched = RedirectCalls(source,
        "draw_text_ext_transformed_color",
        "draw_text_ext_color",
        "draw_text_ext_transformed",
        "draw_text_transformed_color",
        "draw_text_transformed",
        "draw_text_color",
        "draw_text_ext",
        "draw_text");
    if (patched != source) textPatched++;
    return patched;
}

string PatchTextMeasurement(string source)
{
    string patched = RedirectCalls(source,
        "string_width_ext",
        "string_height_ext",
        "string_width",
        "string_height");
    if (patched != source) measurePatched++;
    return patched;
}

// Compiler compatibility for the three reviewed AI roots only.
string PatchUntilMembers(string source)
{
    // These game roots use side-effect-free member/index chains and simple
    // assignments. Reject unfamiliar syntax rather than silently changing AI.
    const string member = @"\b[A-Za-z_]\w*(?:(?:\.[A-Za-z_]\w*)|(?:\[[A-Za-z_0-9]+\]))*";
    string patched = Regex.Replace(source,
        @"(?<owner>" + member + @")\.until\s*=\s*(?!=)(?<value>[^;\r\n]+);",
        match => "variable_struct_set(" + match.Groups["owner"].Value
            + ", \"until\", " + match.Groups["value"].Value + ");");
    patched = Regex.Replace(patched, @"(?<owner>" + member + @")\.until\b",
        match => "variable_struct_get(" + match.Groups["owner"].Value + ", \"until\")");
    if (Regex.IsMatch(patched, @"\.until\b")
        || Regex.IsMatch(patched, @"variable_struct_get\([^;\r\n]+, ""until""\)\s*(?:\+\+|--|[+*/-]?=(?!=))"))
        throw new InvalidOperationException("[better-fonts] unsupported until member expression");
    return patched;
}

string PatchLanguageBuilder(string source, string functionName, bool expandInitialRange)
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
