param([string]$SourcePath)
$ErrorActionPreference = 'Stop'
$source = Get-Content -Raw -LiteralPath $SourcePath
$start = $source.IndexOf('HashSet<string> RedirectNativeCalls(')
$methods = $source.Substring($start, $source.IndexOf('string InstructionSignature(', $start) - $start)
Add-Type -TypeDefinition @"
using System;
using System.Collections.Generic;
using System.Linq;
public class NameValue { public string Content; public NameValue(string value) {Content=value;} }
public class Function { public NameValue Name; public Function(string name) {Name=new(name);} }
public class FunctionList : List<Function> { public Function ByName(string name) => this.SingleOrDefault(f=>f.Name.Content==name); }
public class CodeList : List<UndertaleCode> { public UndertaleCode ByName(string name) => this.SingleOrDefault(c=>c.Name.Content==name); }
public class UndertaleCode { public NameValue Name; public ushort ArgumentsCount; public List<UndertaleInstruction> Instructions=new(); }
public class UndertaleInstruction {
    public enum Opcode {Call,CallV,Push,Pop}
    public enum DataType {Int32=2,Variable=5}
    public Opcode Kind; public Function ValueFunction; public ushort ArgumentsCount;
    public DataType Type1=DataType.Int32,Type2=DataType.Variable;
    public int Owner=-6,JumpOffset=17;
}
public class TestData { public FunctionList Functions=new(); public CodeList Code=new(); }
public class BytecodePatcher {
    public TestData Data=new();
    public Dictionary<string,string> redirects=new() {{"draw_text","gml_Script_bf_draw_text"},{"draw_set_font","gml_Script_bf_draw_set_font"}};
    public Dictionary<UndertaleInstruction,string> scopedTargets=new();
    public int scopedPatched=0;
    public Dictionary<string,int> minimumArguments=new();
    $methods
    public static void Check() {
        var p=new BytecodePatcher();
        var helper=new Function("gml_Script_bf_draw_text"); p.Data.Functions.Add(helper);
        p.Data.Code.Add(new UndertaleCode {Name=helper.Name, ArgumentsCount=3});
        var native=new Function("draw_text");
        var call=new UndertaleInstruction {Kind=UndertaleInstruction.Opcode.Call,ValueFunction=native,ArgumentsCount=3};
        var indirect=new UndertaleInstruction {Kind=UndertaleInstruction.Opcode.CallV,ValueFunction=native,ArgumentsCount=3};
        var pointer=new UndertaleInstruction {Kind=UndertaleInstruction.Opcode.Push,ValueFunction=native};
        var room=new UndertaleInstruction {Kind=UndertaleInstruction.Opcode.Pop,Owner=-1};
        var code=new UndertaleCode {Name=new("gml_GlobalScript_ux_quest_hud")};
        code.Instructions.AddRange(new[] {call,indirect,pointer,room});
        var before=code.Instructions.ToArray();
        var changes=p.RedirectNativeCalls(code);
        if(!changes.SetEquals(new[] {"draw_text"}) || call.ValueFunction!=helper || call.ArgumentsCount!=3
            || call.Type1!=UndertaleInstruction.DataType.Int32 || call.Type2!=UndertaleInstruction.DataType.Variable
            || call.Owner!=-6 || call.JumpOffset!=17
            || indirect.ValueFunction!=native || pointer.ValueFunction!=native || room.Owner!=-1
            || !before.SequenceEqual(code.Instructions)) throw new Exception("Non-target instruction/operand changed");
        code.Name=new("gml_GlobalScript_better_fonts");call.ValueFunction=native;
        if(p.RedirectNativeCalls(code).Count!=0 || call.ValueFunction!=native) throw new Exception("Helper recursion introduced");
        code.Name=new("gml_GlobalScript_scr_languages");call.ValueFunction=new("draw_set_font");call.ArgumentsCount=1;
        if(p.RedirectNativeCalls(code).Count!=0 || call.ValueFunction.Name.Content!="draw_set_font") throw new Exception("Native language setter changed");
        code.Name=new("game");call.ValueFunction=native;call.ArgumentsCount=2;
        bool arityRejected=false;
        try {p.RedirectNativeCalls(code);} catch(InvalidOperationException) {arityRejected=true;}
        if(!arityRejected) throw new Exception("Invalid helper arity accepted");
        var capture=new Function("gml_Script_bf_ux_hud_surf_begin"); p.Data.Functions.Add(capture);
        p.Data.Code.Add(new UndertaleCode {Name=capture.Name,ArgumentsCount=6});
        p.redirects.Add("gml_Script_ux_hud_surf_begin",capture.Name.Content);
        p.minimumArguments.Add("gml_Script_ux_hud_surf_begin",3);
        foreach(ushort count in new ushort[] {3,4,5,6}) {
            call.ValueFunction=new("gml_Script_ux_hud_surf_begin");call.ArgumentsCount=count;
            p.RedirectNativeCalls(code);
            if(call.ValueFunction!=capture || call.ArgumentsCount!=count) throw new Exception("Optional capture arguments changed");
        }
        call.ValueFunction=new("gml_Script_ux_hud_surf_begin");call.ArgumentsCount=2;
        bool optionalRejected=false;
        try {p.RedirectNativeCalls(code);} catch(InvalidOperationException) {optionalRejected=true;}
        if(!optionalRejected) throw new Exception("Missing required capture arguments accepted");
        call.ValueFunction=native;
        call.ArgumentsCount=3;call.Type1=UndertaleInstruction.DataType.Variable;
        try {p.RedirectNativeCalls(code);} catch(InvalidOperationException) {return;}
        throw new Exception("Unknown call encoding accepted");
    }
}
"@
[BytecodePatcher]::Check()
Write-Output 'Only direct font callees changed; operands, dynamic calls, fields and helper recursion preserved'
