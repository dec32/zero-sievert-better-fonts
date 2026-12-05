param([string]$SourcePath, [string]$CasesPath)
$ErrorActionPreference = 'Stop'
$source = Get-Content -Raw -LiteralPath $SourcePath
$start = $source.IndexOf('string PatchOutline(')
$end = $source.IndexOf('string PatchFontSelection(', $start)
$methods = $source.Substring($start, $end - $start)
# Execute the actual production C# patch functions, without loading GMLoader.
Add-Type -TypeDefinition @"
using System;
using System.Text.RegularExpressions;
public class FontOutlinePatcher {
    public int outlinePatched;
    public string Apply(string name, string source) {
        outlinePatched = 0;
        return PatchOutline(name, source);
    }
    $methods
}
"@
$patcher = [FontOutlinePatcher]::new()
$results = foreach ($case in (Get-Content -Raw -LiteralPath $CasesPath | ConvertFrom-Json)) {
    try {
        $output = $patcher.Apply($case.root, $case.source)
        @{name=$case.name; output=$output; count=$patcher.outlinePatched}
    } catch {
        @{name=$case.name; error=$_.Exception.Message}
    }
}
ConvertTo-Json -Depth 10 -InputObject @($results) -Compress
