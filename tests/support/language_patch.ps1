param([string]$SourcePath)
$ErrorActionPreference = 'Stop'
$source = Get-Content -Raw -LiteralPath $SourcePath
$methods = $source.Substring($source.IndexOf('string PatchLanguageBuilder('))
Add-Type -TypeDefinition @"
using System;
using System.Text.RegularExpressions;
public class LanguagePatcher {
    public string Apply(string source) => PatchLanguageBuilder(source, "language_set_new_language", false);
    $methods
}
"@
$fixture = @'
global.language_font_offset_array = [];
function language_set_new_language(arg0) {
    font_add_enable_aa(false);
    var f = font_add("font.ttf", 18, false, false, 32, 9467);
    global.language_font_offset_array = [];
    var literal = "{ quoted }";
    // { comment }
    /* } another comment { */
}
function language_title_font() {
    font_add_enable_aa(false);
    return font_add("title.ttf", 48, false, false, 32, 9467);
}
'@
$result = [LanguagePatcher]::new().Apply($fixture)
if (($result.Split('bf_report_fonts();')).Count -ne 2) { throw 'Wrong number of language completion hooks' }
if (!$result.StartsWith('global.language_font_offset_array = [];')) { throw 'Global initializer changed' }
$title = $fixture.Substring($fixture.IndexOf('function language_title_font'))
if (!$result.EndsWith($title)) { throw 'Sibling title function changed' }
if (!$result.Contains('bf_font_add("font.ttf"')) { throw 'Language allocation was not adapted' }
Write-Output 'Scoped language adapter preserved the global initializer and title function'
