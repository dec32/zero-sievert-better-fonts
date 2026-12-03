// Run in an isolated GMLoader pre-CSX phase. Exports metadata, never textures.
// ZS_FONT_RESEARCH_DIR must point outside the repository.
string output = Environment.GetEnvironmentVariable("ZS_FONT_RESEARCH_DIR");
if (String.IsNullOrWhiteSpace(output))
    throw new InvalidOperationException("Set ZS_FONT_RESEARCH_DIR to an external research output directory");
Directory.CreateDirectory(output);
var fonts = Data.Fonts.Select(font => new {
    name = font.Name.Content,
    display_name = font.DisplayName.Content,
    em_size = font.EmSize,
    bold = font.Bold, italic = font.Italic,
    scale_x = font.ScaleX, scale_y = font.ScaleY,
    ascender = font.Ascender, ascender_offset = font.AscenderOffset,
    line_height = font.LineHeight, antialias = font.AntiAliasing,
    sdf_spread = font.SDFSpread,
    glyphs = font.Glyphs.Select(g => new {
        character = (int)g.Character, width = g.SourceWidth,
        height = g.SourceHeight, advance = g.Shift, offset_x = g.Offset
    }).ToArray()
}).ToArray();
File.WriteAllText(Path.Combine(output, "embedded-font-metrics.json"),
    Newtonsoft.Json.JsonConvert.SerializeObject(fonts, Newtonsoft.Json.Formatting.Indented));
var context = new GlobalDecompileContext(Data);
string[] roots = { "scr_languages", "class_ui_text", "scr_draw_text_outlined",
    "scr_draw_text_sopra_character", "language_string_width", "language_string_height" };
foreach (var code in Data.Code) {
    if (code.ParentEntry != null) continue;
    if (!roots.Any(name => code.Name.Content == "gml_GlobalScript_" + name)) continue;
    string source = new Underanalyzer.Decompiler.DecompileContext(context, code,
        defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
    File.WriteAllText(Path.Combine(output, code.Name.Content + ".gml"), source);
}
Log.Information("[font-research] exported {Count} embedded font metrics to {Output}", fonts.Length, output);
