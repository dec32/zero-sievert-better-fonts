# Mod 质量审计记录

静态审计输入 SHA256 为 `169cdb80a94561b311a6a1e0e9b86f4fcd1235f332829a0693701ccb2e348092`，通过 `ZS_GAME_DIR` 读取。该输入曾标注为 1.4.6；2026-12-03 核对发现本机 backup.win 与其 hash 一致，而游戏菜单显示 1.4.13，版本标识修正见 [inputs.json](../research/inputs.json)。GMLoader [Wiki 快照](../research/sources/gmloader/wiki/)对应 commit `5a7f3b1bad02b796567a5bb0c6c2a0cb5dafc2ec`。

## 历史问题与修复

### 原 CSX 不会命中语言构建函数

实际 CODE 结构如下。

| 根 CODE | 目标子 CODE | 作用 |
| --- | --- | --- |
| `gml_GlobalScript_gamedata_build_languages` | `gml_Script_gamedata_build_languages` | 启动时构建动态语言字体 |
| `gml_GlobalScript_scr_languages` | `gml_Script_language_set_new_language` | 切换语言时重建动态语言字体 |
| `gml_GlobalScript_scr_languages` | `gml_Script_draw_set_font_language` | 设置动态字体及其偏移 |
| `gml_GlobalScript_scr_languages` | `gml_Script_language_resolve_font` | 把内嵌字体标识符转换到外部字体档位 |

上述目标子 CODE 都有非空 `ParentEntry`。GMLoader 使用的 `CodeImportGroup` 拒绝向子 CODE 导入，并要求向共享根 CODE 导入。原 CSX 跳过所有子 CODE，同时只比较 `gml_Script_...` 名称，因此不会把两个语言构建函数计入 `builderPatched`，最后会抛出语言构建补丁未命中的异常。

### 原 CSX 会破坏 `draw_set_font_language`

`gml_Script_draw_set_font_language` 的实际实现首先调用原生 `draw_set_font(argument0)`，然后更新 `global.language_font_offset`。这个调用位于 `gml_GlobalScript_scr_languages` 根 CODE 内。

原 CSX 对所有根 CODE 的反编译文本执行全局替换，所以会把该原生调用改成 `bf_draw_set_font(argument0)`。helper 又会调用 `draw_set_font_language`，形成递归路径。当前 CSX 已跳过这个根 CODE 的直接 draw 替换，只在其中修改语言切换构建函数。

### 启动构建与切语言构建的字符范围不一致

静态反汇编确认。

- `gamedata_build_languages` 调用 `font_add` 时使用 `32..255`。
- `language_set_new_language` 调用 `font_add` 时使用 `32..9467`。

早期 CSX 只修改 `font_add_enable_aa(false)`，没有处理这个差异。当前补丁把启动路径的上限改为 9467，使两条构建路径一致。后续核对官方 API 文档发现，文件字体的 first/last 参数被忽略，因此不能从这个上限推断中文覆盖；本机也已实际显示中文菜单和地堡标签。详见 [字体度量研究](font-metrics.md)，完整字符覆盖仍需按字体 cmap 和实际样本验证。

## 字体路径核对

- `npc.ui` 的对话标题使用 `font_munro_64px`。
- `uiClassText` 会调用 `language_resolve_font` 和 `draw_set_font_language`，因此这个路径已有动态语言字体映射。
- `obj_loading_map_Draw_64` 的 tips 路径多次调用 `language_set_font(0)`，也已经进入动态语言字体路径。
- `obj_npc_human_parent_Draw_0` 的普通文本开始处调用 `language_set_font(0)`。该对象后面的 `draw_set_font(_debug_font)` 位于调试信息绘制和状态恢复路径，不能单凭这条调用认定为 NPC 名称的主绘制入口。
- 全部直接 `draw_set_font` 调用扫描得到 7 个调用点，分布在 6 个根 CODE 中。`gml_GlobalScript_scr_languages` 中的 1 个调用是语言字体 setter 内部调用，必须排除。

这说明“NPC 名称和 tips 没有完整跟随字体”不能继续用“所有 direct draw 都没有接入语言字体”概括。tips 和至少一部分 NPC 文本已经显式使用语言字体，剩余问题需要对具体显示场景做 marker 或字体替换实验，区分标题、头顶名称、调试文本和缓存测量路径。

## 字体来源的最简结论

研究只区分内嵌字体和外部字体。`data.win` 中有 16 个内嵌 FONT 资源，语言系统从外部 TTF 创建 `language_fonts[0..5]`。`language_resolve_font(...)` 是转换过程，它可以把其中 15 个内嵌字体标识符转换成外部字体句柄，唯一未进入映射的是 `__uiDefaultFont`。

因此文本路径有三种主要结果。

- 直接使用 `language_fonts[n]`，使用外部字体。
- 使用内嵌字体标识符并调用 `language_resolve_font(...)`，转换后使用外部字体。
- 使用内嵌字体标识符但没有 resolve，直接传给 `draw_set_font(...)`，使用内嵌字体。

如果绘制代码没有指定字体，它会继承当前绘图状态。此时最终使用外部字体还是内嵌字体，取决于此前的字体设置和状态恢复。

当前 better-fonts 会尝试接管部分直接 `draw_set_font(...)`，但源码遗漏 resolve 的路径和字体状态继承路径仍然需要单独验证。

## 完整文本路径盘点

完整的静态路径总览已整理到 [文本绘制路径总览](text-paths.md)。对应证据文件包括。

- [text-paths.tsv](../research/evidence/text-paths.tsv) 记录文本绘制、字体设置、字体解析、测量和包装函数的根 CODE、CODE entry 与相对偏移。
- [text-language-and-rendering.txt](../research/evidence/text-language-and-rendering.txt) 保存语言字体、UI 文本类、loading map、NPC、logo、controller 和 UGC installer 的关键反汇编。
- [ui-font-summary.tsv](../research/evidence/ui-font-summary.tsv) 和 [ui-font-refs.tsv](../research/evidence/ui-font-refs.tsv) 保存 `ZS_vanilla/ui` 中的字体声明及行号。

扫描结果显示，直接 `draw_text*` 有 174 个调用点，文本包装函数有 203 个调用点，语言字体相关调用有 142 个调用点，字体测量调用有 80 个调用点。包装函数调用只代表进入文本对象或描边 helper，不能单凭调用名推断最终字体。UI 文本类的测量和绘制会成对切换动态语言字体并恢复旧字体。loading tips 和角色上方文字 helper 已静态确认显式进入语言字体路径。NPC 世界对象名称仍需运行时场景或字体标记实验确认。

生成入口是 [research/tools/build_text_evidence.py](../research/tools/build_text_evidence.py)。它要求 `ZS_GAME_DIR` 指向目标游戏目录。

## 当前源码改动

`mod/csx/better_fonts.csx` 现在会。

1. 只向根 CODE 反编译和导入。
2. 以根 CODE 名称定位两个语言构建根。
3. 在目标函数体内插入 `bf_apply_font_config()`。
4. 修改启动构建的 `font_add` 范围，使其和切语言路径相同。
5. 跳过 `gml_GlobalScript_scr_languages` 的全局 `draw_set_font` 替换，避免破坏原生 setter。
6. 将文本绘制调用改写为缩放 helper，将文本测量调用改写为反向缩放 helper。
7. 要求两个语言根、绘制根、文本根和测量根都成功排队后才执行导入。

Windows 测试进一步修复了 `Underanalyzer.Decompiler.DecompileContext` 类型引用、正则替换次数调用和带嵌套逗号的 `font_add` 匹配。目标语言配置改为本机翻译 mod 注册的 `chinese_simplified_modded`。两个字体构建入口增加本地运行日志，记录真实字体路径、句柄和字号。

本机已通过 CSX 编译、`data.win` 写回、游戏启动和语言菜单往返切换，六个外部字体句柄有效。当前生产配置已经加入四倍建字形、`0.25` 绘制缩放以及测量反缩放逻辑，但这部分尚未在 Windows 实机运行验证。详细错误与验收证据见 [Windows 记录](windows-injection-test.md)。

## 仍需实机验证的项目

- 自定义字体对完整目标字符集的覆盖，以及实际引擎的缓存与渲染结果。
- NPC 头顶名称、对话标题和 loading tips 各自的实际字体句柄、测量路径和绘制结果。
- mod 刷新、禁用/卸载恢复及更多分辨率下的字体重建和缓存行为。
- 多个 mod 同时修改同一目标语言条目时的加载顺序和字段保留。
- 字号、偏移量和高分辨率字形缩放需要在 Windows 实机中逐场景校准；部分文本已显示为黑体，但新的四倍建字形和文本 wrapper 尚未完成运行验收。
