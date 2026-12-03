// GMLoader post phase: decompile only root CODE entries, then make the smallest
// source-level redirect possible. Resource IDs and file offsets are never used.
var context = new GlobalDecompileContext(Data);
var importGroup = new CodeImportGroup(Data, null, defaultDecompSettings)
{
    ThrowOnNoOpFindReplace = true
};
string helperSource = /* HELPER_SOURCE */;
if (String.IsNullOrWhiteSpace(helperSource))
    throw new InvalidOperationException("[better-fonts] missing embedded helper");
int drawPatched = 0;
int builderPatched = 0;
bool helperInjected = false;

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

    string patched = source;

    // scr_languages contains the game's implementation of draw_set_font_language.
    // Its native draw_set_font call must remain untouched or the helper recurses.
    if (name != "gml_GlobalScript_scr_languages")
    {
        string drawPatchedSource = Regex.Replace(patched,
            @"(?<![A-Za-z0-9_])draw_set_font\s*\(", "bf_draw_set_font(");
        if (drawPatchedSource != patched)
        {
            patched = drawPatchedSource;
            drawPatched++;
        }
    }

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

    if (patched == source) continue;

    if (!helperInjected)
    {
        patched = helperSource + "\n" + patched;
        helperInjected = true;
    }
    importGroup.QueueReplace(code, patched);
}

if (builderPatched != 2 || drawPatched == 0 || !helperInjected)
    throw new InvalidOperationException("[better-fonts] expected both language roots and at least one draw path");

Log.Information("[better-fonts] queued {DrawCount} draw roots and {BuilderCount} language roots",
    drawPatched, builderPatched);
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
