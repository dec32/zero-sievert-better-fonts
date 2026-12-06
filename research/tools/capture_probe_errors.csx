// Research-only: install before the first original global initializer.
// Append to a probe's post CSX; never package with the production mod.
var crashContext = new GlobalDecompileContext(Data);
var crashGroup = new CodeImportGroup(Data, null, defaultDecompSettings);
var crashFirst = Data.GlobalInitScripts[0].Code;
string crashPrelude = @"
exception_unhandled_handler(function(_exception) {
    var _json = json_stringify(_exception);
    show_debug_message(""[probe-crash] "" + _json);
    var _file = file_text_open_write(""bf-probe-crash.json"");
    file_text_write_string(_file, _json);
    file_text_close(_file);
    _file = file_text_open_write(""bf-probe-crash.txt"");
    if (is_struct(_exception) && variable_struct_exists(_exception, ""longMessage""))
        file_text_write_string(_file, _exception.longMessage);
    else file_text_write_string(_file, string(_exception));
    if (is_struct(_exception) && variable_struct_exists(_exception, ""stacktrace"")) {
        for (var _i = 0; _i < array_length(_exception.stacktrace); _i++) {
            file_text_writeln(_file);
            file_text_write_string(_file, _exception.stacktrace[_i]);
        }
    }
    file_text_close(_file);
    return 73;
});
";
string crashSource = new Underanalyzer.Decompiler.DecompileContext(crashContext, crashFirst,
    defaultDecompSettings ?? Data.ToolInfo.DecompilerSettings).DecompileToString();
crashGroup.QueueReplace(crashFirst, crashPrelude + "\n" + crashSource);
crashGroup.Import(true);
Log.Information("[probe-crash] early runtime error capture installed");
