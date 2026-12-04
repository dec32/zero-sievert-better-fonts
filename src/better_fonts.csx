// GMLoader post phase. All edits are queued and imported together after every
// root CODE has been checked. Helpers live in a separate appended global script
// so adding helpers cannot disturb an existing root's function/static layout.
var context = new GlobalDecompileContext(Data);
var importGroup = new CodeImportGroup(Data, null, defaultDecompSettings)
{
    ThrowOnNoOpFindReplace = true
};
string packagePath = Path.Combine(modsPath, "better-fonts");
string helperSource = File.ReadAllText(Path.Combine(packagePath, "runtime.gml"));
var fontConfig = JObject.Parse(File.ReadAllText(Path.Combine(packagePath, "font-config.json")));
var profiles = fontConfig["languages"] as JObject;
if (profiles == null || !profiles.HasValues)
    throw new InvalidOperationException("[better-fonts] missing generated language profiles");
if (String.IsNullOrWhiteSpace(helperSource))
    throw new InvalidOperationException("[better-fonts] missing runtime helper");
// Generate only the initialization call. The maintained GML is copied unchanged.
string profileJson = profiles.ToString(Newtonsoft.Json.Formatting.None);
helperSource += "\nbf_initialize(json_parse(" + JsonConvert.SerializeObject(profileJson) + "));\n";
int drawPatched = 0;
int textPatched = 0;
int measurePatched = 0;
int builderPatched = 0;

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

    // Underanalyzer emits dotted access for the game's struct field "until".
    // GMLoader's compiler parses that name as a keyword. A struct accessor
    // preserves the field and its read/write behavior when these roots import.
    if (name == "gml_GlobalScript_ai_human_combat"
        || name == "gml_GlobalScript_ai_investigation"
        || name == "gml_GlobalScript_ai_perception")
        patched = Regex.Replace(patched, @"\.until\b", "[$ \"until\"]");

    importGroup.QueueReplace(code, patched);
}

if (builderPatched != 2 || drawPatched == 0 || textPatched == 0 || measurePatched == 0)
    throw new InvalidOperationException("[better-fonts] expected language roots, draw paths, text paths and measurement paths");

importGroup.QueueReplace("gml_GlobalScript_better_fonts", helperSource);

Log.Information("[better-fonts] queued {DrawCount} draw roots, {TextCount} text roots, {MeasureCount} measurement roots and {BuilderCount} language roots",
    drawPatched, textPatched, measurePatched, builderPatched);

string PatchRoot(string name, string source)
{
    string patched = PatchFontSelection(name, source);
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

string PatchFontSelection(string name, string source)
{
    if (name == "gml_GlobalScript_scr_languages") return source;

    // Keep the language setter's internal native call untouched. Every other
    // direct font selection passes through the resolve-aware helper.
    string patched = Regex.Replace(source,
        @"(?<![A-Za-z0-9_])draw_set_font\s*\(", "bf_draw_set_font(");
    if (patched != source) drawPatched++;
    return patched;
}

string PatchTextDrawing(string source)
{
    string patched = source;
    string[] functions =
    {
        "draw_text_ext_transformed_color",
        "draw_text_ext_color",
        "draw_text_ext_transformed",
        "draw_text_transformed_color",
        "draw_text_transformed",
        "draw_text_color",
        "draw_text_ext",
        "draw_text"
    };
    foreach (string function in functions)
    {
        patched = Regex.Replace(patched,
            @"(?<![A-Za-z0-9_])" + Regex.Escape(function) + @"\s*\(",
            "bf_" + function + "(");
    }
    if (patched != source) textPatched++;
    return patched;
}

string PatchTextMeasurement(string source)
{
    string patched = source;
    string[] functions =
    {
        "string_width_ext",
        "string_height_ext",
        "string_width",
        "string_height"
    };
    foreach (string function in functions)
    {
        patched = Regex.Replace(patched,
            @"(?<![A-Za-z0-9_])" + Regex.Escape(function) + @"\s*\(",
            "bf_" + function + "(");
    }
    if (patched != source) measurePatched++;
    return patched;
}

importGroup.Import(true);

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
