// Run only in an external disposable GMLoader directory. The exporter reads
// code; GMLoader itself still writes data.win after the pre-CSX phase.
string output = Environment.GetEnvironmentVariable("ZS_TEXT_RESOLUTION_OUTPUT");
string manifest = Environment.GetEnvironmentVariable("ZS_TEXT_RESOLUTION_ROOTS");
if (String.IsNullOrWhiteSpace(output) || String.IsNullOrWhiteSpace(manifest))
    throw new InvalidOperationException("Set ZS_TEXT_RESOLUTION_OUTPUT and ZS_TEXT_RESOLUTION_ROOTS");
Directory.CreateDirectory(output);
var roots = new HashSet<string>(File.ReadAllLines(manifest).Where(s => !String.IsNullOrWhiteSpace(s)));
var context = new GlobalDecompileContext(Data);
int count = 0;
foreach (string name in roots.OrderBy(s => s, StringComparer.Ordinal)) {
    var code = Data.Code.Single(c => c.ParentEntry == null && c.Name.Content == name);
    string source = new Underanalyzer.Decompiler.DecompileContext(context, code,
        defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
    File.WriteAllText(Path.Combine(output, name + ".gml"), source);
    count++;
}
Log.Information("[text-resolution-research] exported {Count} roots", count);
