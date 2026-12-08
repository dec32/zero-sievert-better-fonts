// Screenshot helper only. Install as mods/csx/post/zz_bf_screenshot_caption.csx.
string captionPath = Path.Combine("mods", "BetterFontsScreenshot", "caption.gml");
if (!File.Exists(captionPath))
    throw new InvalidOperationException("Missing screenshot helper: " + captionPath);
var captionCode = Data.Code.Single(c => c.ParentEntry == null
    && c.Name.Content == "gml_Object_obj_controller_Draw_64");
var captionContext = new GlobalDecompileContext(Data);
string captionSource = new Underanalyzer.Decompiler.DecompileContext(captionContext,
    captionCode, defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
if (captionSource.Contains("bf_screenshot_caption_draw"))
    throw new InvalidOperationException("Screenshot caption is already installed in the input");
var captionGroup = new CodeImportGroup(Data, null, defaultDecompSettings);
captionGroup.QueueReplace("gml_GlobalScript_bf_screenshot_caption", File.ReadAllText(captionPath));
captionGroup.QueueReplace(captionCode, captionSource + "\nbf_screenshot_caption_draw();\n");
captionGroup.Import(true);
Log.Information("[screenshot-caption] persistent player caption installed");
