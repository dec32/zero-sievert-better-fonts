[CmdletBinding(DefaultParameterSetName='Compile')]
param(
    [Parameter(Mandatory=$true, ParameterSetName='Compile')][string]$OriginalData,
    [Parameter(Mandatory=$true, ParameterSetName='Verify')][string]$PatchedData,
    [Parameter(Mandatory=$true)][string]$LibraryDirectory,
    [Parameter(Mandatory=$true, ParameterSetName='Compile')][string]$PackageDirectory
)
# Compile the production CSX/GML entirely in memory. No GMLoader executable,
# UndertaleIO.Write, game launch, installation, or save-directory access.
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$expected = @('169cdb80a94561b311a6a1e0e9b86f4fcd1235f332829a0693701ccb2e348092',
              '23b50da0f238c42267d3892ceac903e5ff5853bfb60f08609c558158049b5165')
if ($PSCmdlet.ParameterSetName -eq 'Compile' -and
    (Get-FileHash -LiteralPath $OriginalData -Algorithm SHA256).Hash.ToLowerInvariant() -notin $expected) {
    throw 'OriginalData must be a recognized original backup; patched game data is not a valid input'
}
$cache = Join-Path $root '.cache/font-patch-check'
[void][IO.Directory]::CreateDirectory($cache)
foreach ($file in @('Underanalyzer.dll', 'UndertaleModLib.dll', 'Newtonsoft.Json.dll',
                    'Serilog.dll', 'Microsoft.CodeAnalysis.Scripting.dll',
                    'Microsoft.CodeAnalysis.CSharp.Scripting.dll')) {
    [void][Reflection.Assembly]::LoadFrom((Join-Path $LibraryDirectory $file))
}
$references = @((Get-ChildItem (Join-Path $PSHOME 'ref') -Filter '*.dll').FullName) + @(
    'Underanalyzer.dll', 'UndertaleModLib.dll', 'Newtonsoft.Json.dll', 'Serilog.dll',
    'Microsoft.CodeAnalysis.dll', 'Microsoft.CodeAnalysis.CSharp.dll',
    'Microsoft.CodeAnalysis.Scripting.dll', 'Microsoft.CodeAnalysis.CSharp.Scripting.dll'
    | ForEach-Object { Join-Path $LibraryDirectory $_ }
)
$assembly = Join-Path $cache ('check-' + [Guid]::NewGuid().ToString('N') + '.dll')
Add-Type -ReferencedAssemblies $references -CompilerOptions '/nowarn:1701' -OutputAssembly $assembly -TypeDefinition @'
using System;
using System.IO;
using System.Linq;
using Microsoft.CodeAnalysis.CSharp.Scripting;
using Microsoft.CodeAnalysis.Scripting;
using Newtonsoft.Json;
using Underanalyzer.Decompiler;
using UndertaleModLib;

public class FontPatchGlobals {
    public UndertaleData Data;
    public string modsPath;
    public IDecompileSettings defaultDecompSettings;
}
public static class FontPatchCheck {
    public static string Run(string original, string package, string diagnostics) {
        using var stream = File.OpenRead(original);
        var data = UndertaleIO.Read(stream);
        var references = AppDomain.CurrentDomain.GetAssemblies()
            .Where(a => !a.IsDynamic && !String.IsNullOrEmpty(a.Location));
        var options = ScriptOptions.Default.WithReferences(references).WithImports(
            "System", "System.IO", "System.Linq", "System.Collections.Generic",
            "System.Text.RegularExpressions", "Newtonsoft.Json", "Newtonsoft.Json.Linq",
            "Serilog", "UndertaleModLib", "UndertaleModLib.Models",
            "UndertaleModLib.Compiler", "UndertaleModLib.Decompiler");
        var globals = new FontPatchGlobals {
            Data = data, modsPath = Path.Combine(package, "mods"),
            defaultDecompSettings = new DecompileSettings {
                RemoveSingleLineBlockBraces = true,
                EmptyLineAroundBranchStatements = true,
                EmptyLineBeforeSwitchCases = true
            }
        };
        var context = new UndertaleModLib.Decompiler.GlobalDecompileContext(data);
        foreach (string root in new[] { "gml_GlobalScript_class_ui_text", "gml_GlobalScript_class_ui_text_action" }) {
            var code = data.Code.Single(c => c.Name.Content == root && c.ParentEntry == null);
            var source = new Underanalyzer.Decompiler.DecompileContext(context, code,
                globals.defaultDecompSettings).DecompileToString();
            File.WriteAllText(Path.Combine(diagnostics, root + ".gml"), source);
        }
        CSharpScript.RunAsync(File.ReadAllText(Path.Combine(package,
            "mods/csx/post/better_fonts.csx")), options, globals).GetAwaiter().GetResult();
        return Verify(data, "memory_compile");
    }
    public static string ReadPatched(string path) {
        using var stream = File.OpenRead(path);
        return Verify(UndertaleIO.Read(stream), "serialized_output");
    }
    static string Verify(UndertaleData data, string mode) {
        var names = data.Code.Select(c => c.Name.Content).ToHashSet();
        string[] required = { "gml_Script_bf_try_draw_sdf", "gml_Script_bf_try_draw_ui_outline",
            "gml_Script_bf_draw_text_ext_transformed_color", "gml_Script_bf_ui_surface_begin",
            "gml_Script_bf_ui_surface_draw", "gml_Script_bf_font_add", "gml_Script_bf_bitmap_font",
            "gml_Script_bf_release_bitmap_fonts", "gml_Script_bf_target_scale", "gml_Script_bf_texfilter",
            "gml_Script_bf_outline_border", "gml_Script_bf_outline_body",
            "gml_Script_bf_outline_border_fixed", "gml_Script_bf_outline_body_fixed" };
        if (required.Any(n => !names.Contains(n)))
            throw new Exception("Missing compiled SDF helper");
        var runtime = data.Code.Single(c => c.ParentEntry == null
            && c.Name.Content == "gml_GlobalScript_better_fonts");
        // Outline and keyed-run adapters may enter the shared SDF renderer.
        // This also rejects accidental reintroduction of the ordinary-text route.
        int sdfDispatches = runtime.Instructions.Count(i =>
            i.Kind == UndertaleModLib.Models.UndertaleInstruction.Opcode.Call
            && i.ValueFunction != null && i.ValueFunction.Name.Content == "gml_Script_bf_try_draw_sdf");
        if (sdfDispatches != 4)
            throw new Exception($"Expected four outline/keyed/group SDF dispatches, found {sdfDispatches}");
        if (runtime.Instructions.Count(i => i.Kind == UndertaleModLib.Models.UndertaleInstruction.Opcode.Call
            && i.ValueFunction != null && i.ValueFunction.Name.Content == "shader_set") != 1)
            throw new Exception("Only the SDF renderer may set a font shader");
        string[] scrollRoots = { "gml_GlobalScript_uiClassScrollBox",
            "gml_GlobalScript_uiClassScrollBoxCredits", "gml_GlobalScript_uiClassScrollBoxMap" };
        foreach (string root in scrollRoots) {
            var scroll = data.Code.Single(c => c.ParentEntry == null && c.Name.Content == root);
            foreach (string helper in new[] { "gml_Script_bf_ui_surface_begin", "gml_Script_bf_ui_surface_draw" }) {
                if (scroll.Instructions.Count(i => i.Kind == UndertaleModLib.Models.UndertaleInstruction.Opcode.Call
                    && i.ValueFunction != null && i.ValueFunction.Name.Content == helper) != 1)
                    throw new Exception("Missing/duplicate scroll surface hook: " + root + ": " + helper);
            }
        }
        foreach (string shader in new[] { "shd_better_fonts_outline" }) {
            if (data.Shaders.Single(s => s.Name.Content == shader).HLSL11_PixelData.Data.Length == 0)
                throw new Exception("Missing font pixel shader: " + shader);
        }
        if (data.Shaders.Any(s => s.Name.Content == "shd_better_fonts_bitmap"))
            throw new Exception("Obsolete bitmap shader remains in native-font output");
        string[] builders = { "gml_GlobalScript_gamedata_build_languages", "gml_GlobalScript_scr_languages" };
        foreach (string name in builders) {
            var code = data.Code.Single(c => c.ParentEntry == null && c.Name.Content == name);
            if (code.Instructions.Count(i => i.Kind == UndertaleModLib.Models.UndertaleInstruction.Opcode.Call
                && i.ValueFunction != null && i.ValueFunction.Name.Content == "gml_Script_bf_font_add") != 1)
                throw new Exception("Missing/duplicate bitmap font allocation hook: " + name);
        }
        string[] outlineRoots = {
            "gml_GlobalScript_scr_draw_text_outlined", "gml_GlobalScript_scr_draw_text_outlined_ext",
            "gml_Object_obj_npc_draw_text_Draw_0", "gml_Object_obj_extraction_point_Draw_64",
            "gml_GlobalScript_class_ui_text", "gml_GlobalScript_class_ui_text_action"
        };
        foreach (string root in outlineRoots) {
            string callee = root.Contains("class_ui_text") ? "gml_Script_bf_try_draw_ui_outline"
                : "gml_Script_bf_try_draw_outline";
            var code = data.Code.Single(c => c.ParentEntry == null && c.Name.Content == root);
            if (code.Instructions.Count(i => i.ValueFunction != null
                && i.ValueFunction.Name.Content == callee) != 1)
                throw new Exception("Missing/duplicate compiled outline hook: " + root);
        }
        var roomFieldRoots = new[] { "gml_GlobalScript_ux_hud", "gml_GlobalScript_ux_quest_hud" }
            .Where(name => data.Code.Any(c => c.ParentEntry == null && c.Name.Content == name)).ToArray();
        foreach (string name in roomFieldRoots) {
            var hud = data.Code.Single(c => c.ParentEntry == null && c.Name.Content == name);
            var writes = hud.Instructions.Where(i => i.Kind == UndertaleModLib.Models.UndertaleInstruction.Opcode.Pop
                && i.ValueVariable?.Name?.Content == "room").ToArray();
            int selfWrites = writes.Count(i => i.TypeInst == UndertaleModLib.Models.UndertaleInstruction.InstanceType.Self);
            int builtinWrites = writes.Count(i => i.TypeInst == UndertaleModLib.Models.UndertaleInstruction.InstanceType.Builtin);
            if (selfWrites != 1 || builtinWrites != 0)
                throw new Exception("HUD cache room field was recompiled as an engine room setter: " + name);
        }
        bool? hudRoomFieldPreserved = roomFieldRoots.Contains("gml_GlobalScript_ux_hud") ? true : (bool?)null;
        return JsonConvert.SerializeObject(new { verified = true, mode,
            required_helpers = required, sdf_dispatches = sdfDispatches, outline_roots = outlineRoots,
            scroll_surface_roots = scrollRoots, bitmap_font_builders = builders,
            font_shaders = new[] { "shd_better_fonts_outline" }, hud_room_field_preserved = hudRoomFieldPreserved,
            room_field_roots = roomFieldRoots,
            wrote_game_data = false });
    }
}
'@
[void][Reflection.Assembly]::LoadFrom($assembly)
if ($PSCmdlet.ParameterSetName -eq 'Compile') {
    [FontPatchCheck]::Run((Resolve-Path -LiteralPath $OriginalData).Path,
        (Resolve-Path -LiteralPath $PackageDirectory).Path, $cache)
} else {
    [FontPatchCheck]::ReadPatched((Resolve-Path -LiteralPath $PatchedData).Path)
}
