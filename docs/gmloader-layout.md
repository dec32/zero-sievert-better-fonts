# GMLoader 目录与 JSON Override Framework

## 已检查的依据

目录与加载机制以仓库保存的 GMLoader 源码 b1ec3471b7467852382694fbdaed32f1021286cc 和 Wiki 快照为依据。本机 loader 已实际验证 post-CSX 执行与重编译，文件版本为 1.1.0.0；未审计 Nexus 发行包的全部内容及其与源码快照的对应关系。

- `research/sources/gmloader/GMLoader/GMLoader.ini`：路径由配置决定，默认 `GMLCodeDirectory=mods/code`、`GMLCodePatchDirectory=mods/config/code_patch`、`ImportPostCSX=mods/csx/post`。
- `Program.cs` 624–639：对阶段目录直接调用 `Directory.GetFiles(..., "*.csx")`，按文件名忽略大小写排序，不递归扫描 mod 子目录。
- `Program.cs` 774–780：isolated mods 处理入口被注释掉。`mods_isolated` 和相关元数据结构的存在不表示该功能实际运行。
- `Program.cs` 867 起：未启用的 isolated metadata 解析读取 `metadata.json`，不是游戏官方 mod 的 `meta.ini`。
- `wiki/ZERO-Sievert-Guide.md`：GMLoader 为 Nexus #34；JSON Override Framework 为 #46，和 LazyDataLib 一起作为额外工具链接。

## 分工

GMLoader 是本机重编译工具。JSON Override Framework 是依赖该生态的另一项 mod，不是已检查 GMLoader 核心源码内实现的 JSON 加载功能。某个专用发行包是否附带 Framework 尚未核对，不能由项目关系推断打包内容。

`mods/csx/post/*.csx` 是 GMLoader 的默认执行入口；`mods/override/<名称>/languages.json` 来自文泉驿包的布局证据。后者的目录扫描、递归字段合并、数组处理及加载时机，仍需取得 Framework 实现后核查。原版 `gamedata_load` 的顶层赋值不提供字段级合并。

任意 `mods/fonts/` 目录不会仅因为存在字体文件就被 GMLoader 自动处理；这里的 TTF 由注入的 GML 通过语言配置路径读取。

## 本项目调整

此前发布树同时放置 `mods/better-fonts/languages.json` 和 `mods/override/better-fonts/languages.json`，属于本项目重复配置，不是 GMLoader 要求。

当前路线不再分发 `languages.json`，也不依赖 JSON Override Framework。构建脚本把 `mod/config.json` 和 GML 辅助代码嵌入 `mods/csx/post/better_fonts.csx`，再由 CSX 在语言字体构建前修改内存中的语言条目。外部字体作为 `mods/fonts/NotoSansSC-Regular.ttf` 随包分发。

本机已通过补丁编译、两个语言根匹配、六档字体句柄创建及游戏运行，详见 [Windows 验证记录](windows-injection-test.md)。这不代表已验证所有发行包、游戏版本或 NPC/tips 路径。


## `mods/code` 与当前补丁的关系

以下七个根 CODE 是初期字体选择补丁的范围。当前四倍建字形版还接管文本绘制和测量：本机实际为 58 个绘制根、33 个测量根；这些集合可重叠。对三个 AI 调试根修正保留字字段访问；此前对 controller 两处名称调用收细描边的改动已撤回，当前不改描边风格。见 [验证记录](windows-sizing-test.md)。

GMLoader 的内置 `ImportGML` 会读取 `GMLoader.ini` 中 `GMLCodeDirectory` 指定的目录。默认值是 `mods/code`。它只扫描该目录的第一层 `.gml` 文件，按文件名去掉扩展名后，将结果作为 CODE 名称，并把文件内容作为对应 CODE 的完整源码导入。

例如：

```text
mods/code/gml_Object_obj_player_Create_0.gml
```

对应 `gml_Object_obj_player_Create_0`。这个机制是完整 CODE 替换，不是向原 CODE 追加几行内容，也不是公共 GML 文件加载器。文件名对应的 CODE 必须已经存在，ImportGML 不会仅凭一个 `.gml` 文件创建新的全局脚本或函数容器。

当前 better-fonts 通过 CSX 修改的根 CODE 包括两个语言构建根：

```text
gml_GlobalScript_gamedata_build_languages
gml_GlobalScript_scr_languages
```

以及五个包含可替换 `draw_set_font` 调用的根 CODE：

```text
gml_GlobalScript_string_clip
gml_Object_obj_controller_Draw_64
gml_Object_obj_logo_screen_Draw_64
gml_Object_obj_npc_human_parent_Draw_0
gml_Object_ugc_steamworks_installer_Draw_75
```

CSX 会先从当前 `data.win` 反编译这些根 CODE，再对原始源码做局部修改，最后导入修改后的完整源码。语言根会插入字体配置和诊断逻辑，并统一启动构建的字体字符范围。其他根 CODE 中的 `draw_set_font(...)` 会被替换为 `bf_draw_set_font(...)`。`gml_GlobalScript_scr_languages` 仍然需要排除语言 setter 内部的全局替换，以避免递归。

因此，理论上可以为上述七个根 CODE 各保存一份 `mods/code/*.gml` 文件，但每份文件都必须包含对应 CODE 的完整源码。它还需要把当前版本的原始逻辑、helper 函数和补丁结果全部固定在仓库中。游戏更新后，完整源码替换可能覆盖新版本逻辑，维护风险高于当前基于反编译结果的局部结构匹配。

`mod/gml/better_fonts.gml` 当前由 CSX 的 `CodeImportGroup.QueueReplace("gml_GlobalScript_better_fonts", helperSource)` 创建为独立的全局脚本，库负责新增 CODE 与全局初始化注册。早期方案把 helper 塞进已有游戏根；新增基线 helper 后遇到 UI 静态初始化故障，改为独立脚本后通过运行。详见 [基线验证](font-baseline.md)。它仍不能直接作为 `mods/code/better_fonts.gml` 分发，因为 GMLoader 的文件导入入口不负责按这个文件名创建全局脚本。

本项目暂不使用 `mods/code` 承载 better-fonts 的正式补丁。
