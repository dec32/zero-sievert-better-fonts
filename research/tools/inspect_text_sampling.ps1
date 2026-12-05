# Read-only sampling audit. Requires PowerShell 7 and the game's GMLoader libraries.
# Example (from the repository root):
# pwsh -NoProfile -File research/tools/inspect_text_sampling.ps1 `
#   -OriginalData "$env:ZS_GAME_DIR/backup.win" `
#   -LibraryDirectory "$env:ZS_GAME_DIR/mods/lib" `
#   -OutputFile '.cache/text-sampling.json'
# No runner, loader, data write, installation or player-file access.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$OriginalData,
    [Parameter(Mandatory=$true)][string]$LibraryDirectory,
    [Parameter(Mandatory=$true)][string]$OutputFile
)
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$expected = (Get-Content -Raw -LiteralPath (Join-Path $root 'research/inputs.json') | ConvertFrom-Json).data_win.sha256
$actual = (Get-FileHash -LiteralPath $OriginalData -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $expected) { throw 'OriginalData must match research/inputs.json' }
$output = [IO.Path]::GetFullPath($OutputFile)
if ($output -eq [IO.Path]::GetFullPath($OriginalData)) { throw 'OutputFile must differ from OriginalData' }
foreach ($file in @('Underanalyzer.dll', 'UndertaleModLib.dll', 'Newtonsoft.Json.dll', 'Serilog.dll')) {
    [void][Reflection.Assembly]::LoadFrom((Join-Path $LibraryDirectory $file))
}
$references = @((Get-ChildItem (Join-Path $PSHOME 'ref') -Filter '*.dll').FullName) + @(
    'Underanalyzer.dll', 'UndertaleModLib.dll', 'Newtonsoft.Json.dll', 'Serilog.dll'
    | ForEach-Object { Join-Path $LibraryDirectory $_ }
)
Add-Type -ReferencedAssemblies $references -CompilerOptions '/nowarn:1701' -TypeDefinition @'
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Security.Cryptography;
using Newtonsoft.Json;
using Underanalyzer.Decompiler;
using UndertaleModLib;
using UndertaleModLib.Models;

public static class TextSamplingAudit {
    static bool Flag(Enum flags, string name) {
        return flags.HasFlag((Enum)Enum.Parse(flags.GetType(), name));
    }
    static object Excerpts(string source, string[] needles) {
        var lines = source.Replace("\r", "").Split('\n');
        var selected = new SortedSet<int>();
        for (int i = 0; i < lines.Length; i++) {
            if (!needles.Any(n => lines[i].Contains(n))) continue;
            for (int j = Math.Max(0, i - 2); j <= Math.Min(lines.Length - 1, i + 3); j++)
                selected.Add(j);
        }
        return selected.Select(i => new { line = i + 1, text = lines[i] }).ToArray();
    }
    public static string Run(string input, string sha256) {
        using var stream = File.OpenRead(input);
        var data = UndertaleIO.Read(stream);
        var roots = data.Code.Where(c => c.ParentEntry == null).ToArray();
        var context = new UndertaleModLib.Decompiler.GlobalDecompileContext(data);
        var settings = new DecompileSettings();
        var stateNames = new HashSet<string> {
            "gpu_set_alphatestenable", "gpu_set_alphatestref", "gpu_set_texfilter",
            "gpu_set_texfilter_ext", "texture_set_interpolation", "texture_set_interpolation_ext",
            "gpu_set_blendmode", "gpu_set_blendmode_ext", "gpu_set_blendmode_ext_sepalpha",
            "draw_set_blend_mode", "draw_set_blend_mode_ext", "gpu_set_blendenable",
            "gpu_set_colorwriteenable", "gpu_set_colourwriteenable", "gpu_push_state", "gpu_pop_state"
        };
        var direct = new List<object>();
        var references = new List<object>();
        foreach (var code in roots) {
            var calls = code.Instructions.Where(i => i.Kind == UndertaleInstruction.Opcode.Call && i.ValueFunction != null)
                .Select(i => i.ValueFunction.Name.Content).Where(stateNames.Contains).Distinct().OrderBy(n => n).ToArray();
            var refs = code.Instructions.Where(i => i.Kind != UndertaleInstruction.Opcode.Call && i.ValueFunction != null)
                .Select(i => i.ValueFunction.Name.Content).Where(stateNames.Contains).Distinct().OrderBy(n => n).ToArray();
            if (calls.Length > 0) direct.Add(new { root = code.Name.Content, calls });
            if (refs.Length > 0) references.Add(new { root = code.Name.Content, references = refs });
        }
        var excerpts = new Dictionary<string, object>();
        var requests = new Dictionary<string, string[]> {
            ["gml_Object_obj_main_menu_Draw_64"] = new[] { "display_set_gui_size", "defaultOnion" },
            ["gml_Object_obj_controller_Draw_64"] = new[] { "display_set_gui_size", "defaultOnion", "display_npc_marker", "language_set_font(UnknownEnum.Value_0)", "scr_draw_text_outlined(_marker", "scr_draw_text_outlined(npc", "scr_draw_text_outlined(_draw" },
            ["gml_GlobalScript_uiClassScrollBox"] = new[] { "__EnsureSurface", "__uiSurfaceCreate", "surface_set_target", "draw_clear_alpha", "_child.__Draw", "surface_reset_target", "draw_surface(__surface" },
            ["gml_GlobalScript_uiClassScrollBoxQuests"] = new[] { "function uiClassScrollBoxQuests", "static __Step" },
            ["gml_GlobalScript___uiSurfaceCreate"] = new[] { "surface_create" },
            ["gml_GlobalScript_class_ui_text"] = new[] { "dropShadow =", "outlineThickness =", "draw_set_font_language", "else if (outlineThickness", "draw_text_ext((0.5" },
            ["gml_GlobalScript_class_ui_text_button"] = new[] { "__font =", "oversize", "draw_set_font_language", "draw_text(" },
            ["gml_GlobalScript_scr_draw_text_outlined"] = new[] { "draw_text" },
            ["gml_GlobalScript_uiClassVideo"] = new[] { "drawInYUV =", "if (drawInYUV)", "gpu_set_texfilter" }
        };
        foreach (var pair in requests) {
            var code = roots.Single(c => c.Name.Content == pair.Key);
            var source = new DecompileContext(context, code, settings).DecompileToString();
            excerpts.Add(pair.Key, Excerpts(source, pair.Value));
        }
        var ui = new List<object>();
        var uiDirectory = Path.Combine(Path.GetDirectoryName(Path.GetFullPath(input)), "ZS_vanilla", "ui");
        foreach (string name in new[] { "mm_root.ui", "mm_sidebar_main.ui", "npc.ui", "npc_right_quest.ui" }) {
            var path = Path.Combine(uiDirectory, name);
            if (!File.Exists(path)) continue;
            var bytes = File.ReadAllBytes(path);
            ui.Add(new {
                path = "ZS_vanilla/ui/" + name,
                sha256 = Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant(),
                excerpts = Excerpts(File.ReadAllText(path), new[] {
                    "1920", "UiTextButton", "oversize", "UiScrollBox", "UiText {", "font =", "NPCDialogueGetQuestFull"
                })
            });
        }
        return JsonConvert.SerializeObject(new {
            input_sha256 = sha256,
            method = "Read-only original bytecode scan and selected decompilation; no runner or live GPU-state capture",
            root_count = roots.Length,
            general_flags = data.GeneralInfo.Info.ToString(),
            options_flags = data.Options.Info.ToString(),
            general_interpolate = Flag(data.GeneralInfo.Info, "Interpolate"),
            options_interpolate_pixels = Flag(data.Options.Info, "InterpolatePixels"),
            direct_state_calls = direct,
            state_function_references = references,
            root_excerpts = excerpts,
            ui_files = ui,
            shader_names = data.Shaders.Select(s => s.Name.Content).ToArray(),
            limits = new[] {
                "Function references are not direct calls; dynamic dispatch and mods can change state.",
                "Project flags establish configuration, not every live draw's sampler/blend state.",
                "Does not measure the user's NPC quest page, PDA, pixel coverage or visual preference."
            }
        }, Formatting.Indented);
    }
}
'@
$report = [TextSamplingAudit]::Run($OriginalData, $actual)
[void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($output))
[IO.File]::WriteAllText($output, $report)
Write-Output "Sampling audit: $output"
