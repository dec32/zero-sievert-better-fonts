param(
    [Parameter(Mandatory=$true)][string]$InputData,
    [Parameter(Mandatory=$true)][string]$LibraryDirectory,
    [Parameter(Mandatory=$true)][string]$ExportDirectory,
    [Parameter(Mandatory=$true)][string[]]$CodeName
)
# Read-only targeted source export. Keep exported game source in ignored cache.
$ErrorActionPreference = 'Stop'
foreach ($name in @('Underanalyzer.dll', 'UndertaleModLib.dll')) {
    [void][Reflection.Assembly]::LoadFrom((Join-Path $LibraryDirectory $name))
}
$refs = @((Get-ChildItem (Join-Path $PSHOME 'ref') -Filter '*.dll').FullName) + @(
    (Join-Path $LibraryDirectory 'Underanalyzer.dll'), (Join-Path $LibraryDirectory 'UndertaleModLib.dll'))
Add-Type -ReferencedAssemblies $refs -CompilerOptions '/nowarn:1701' -TypeDefinition @'
using System;
using System.IO;
using System.Linq;
using UndertaleModLib;
using UndertaleModLib.Decompiler;
public static class TargetedRootExport {
    public static void Run(string input, string output, string[] names) {
        Directory.CreateDirectory(output);
        using var stream = File.OpenRead(input);
        using var data = UndertaleIO.Read(stream);
        var context = new GlobalDecompileContext(data);
        foreach (string name in names) {
            var code = data.Code.Single(c => c.Name.Content == name && c.ParentEntry == null);
            if (Path.GetInvalidFileNameChars().Any(name.Contains)) throw new Exception("Unsafe output name");
            string source = new Underanalyzer.Decompiler.DecompileContext(context, code,
                data.ToolInfo.DecompilerSettings).DecompileToString();
            File.WriteAllText(Path.Combine(output, name + ".gml"), source);
            Console.WriteLine(name + " " + source.Length);
        }
    }
}
'@
[TargetedRootExport]::Run((Resolve-Path -LiteralPath $InputData).Path,
    [IO.Path]::GetFullPath($ExportDirectory), $CodeName)
