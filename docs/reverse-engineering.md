# 逆向工程结论与证据

## 输入与结论等级

研究输入来自本地 Steam depot `app_1782120/depot_1782121`，Mod API 3。早期资料将其标注为 1.4.6；2026-12-03 实测主菜单显示 1.4.13，且本机 backup.win 与下述研究输入的 SHA256 完全一致，因此旧标签不作为另一个已确认版本。见 [输入记录](../research/inputs.json)。

- data.win：375,857,176字节（375.9 MB / 358.4 MiB）。
- SHA256：`169cdb80a94561b311a6a1e0e9b86f4fcd1235f332829a0693701ccb2e348092`。
- 输入不存放在这里。换版本需要重新解析；下述偏移仅用于复核此版本，不能作为发行补丁地址。

| 等级 | 当前内容 |
| --- | --- |
| 用户实测 | 官方新语言mod和外部TTF可用，但NPC名称和过场tips不随字体变化 |
| Windows 实测 | 补丁编译、启动、中文菜单及 English/Better Trans 往返切换通过，六个 Noto Sans SC 字体句柄有效；地堡中文标签可显示 |
| 静态确认 | 16个FONT资源、六档动态语言字体、UI映射与语言注册/JSON赋值行为 |
| 工作判断 | 遗漏或模糊可能涉及字体选择、状态继承、字号/偏移或渲染缩放，需要逐场景验证，不能仅凭观感定因 |
| 待实验 | NPC/tips 的确切 CODE 与 FONT、字号与偏移调整、部分黑体文本模糊的原因及补丁后全覆盖 |

## 内嵌字体与外部字体

`data.win` 的 FONT 段包含 16 个编译后的内嵌字体资源及 glyph 信息，经 TPAG 引用 TXTR 字形纹理。外部 TTF 则由语言系统调用 `font_add` 生成 `global.language_fonts[0..5]`。两种字体来源同时存在。

`language_resolve_font(...)` 不代表第三种字体来源。它是转换过程，可以把除 `__uiDefaultFont` 之外的 15 个内嵌字体标识符转换成 `language_fonts[n]` 中的外部字体句柄。

如果源码直接使用 `language_fonts[n]`，路径使用外部字体。如果源码把内嵌字体标识符传给 `language_resolve_font(...)`，路径也会转换到外部字体。如果源码跳过 resolve，直接把内嵌字体标识符传给 `draw_set_font(...)`，路径使用内嵌字体。如果源码没有设置字体，文本会继承当前绘图状态。

FONT chunk 起始713408（0xae2c0）：

| ID | 资源名 | 源字体显示名 |
| --- | --- | --- |
| 0 | __uiDefaultFont | Droid Sans Mono |
| 1 | font_credits_32px | Munro |
| 2 | font_credits_64px | Munro |
| 3 | font_credits_big | Munro |
| 4 | font_credits_small | Munro |
| 5 | font_death_screen | Munro |
| 6 | font_main_menu | Arial Black |
| 7 | font_minuscolo_16px | Munro |
| 8 | font_munro_12px | Munro Small |
| 9 | font_munro_24 | Munro Small |
| 10 | font_munro_32px | Munro Small |
| 11 | font_munro_64px | Munro Small |
| 12 | font_munro_8px | Munro Small |
| 13 | font_name_speaker | Munro Small |
| 14 | font_quest_32px | Munro |
| 15 | font_quest | Munro |

`font_name_speaker` 是NPC第一候选，尚未命中其实际绘制位置。需区分头顶名字与对话标题，后者原版npc.ui中使用font_munro_64px。

### 定位引用的方法

FONT资产使用pushref。例如反汇编 `break.i -11 100663309` 在该输入表示asset type 6、ID 13（0x0600000d）。只搜索名为font_name_speaker的普通变量引用会漏掉实际调用。

应按指令边界解析pushref，记录所属CODE/对象事件，再追踪draw_set_font、draw_text*、asset_get_index、字体测量及surface缓存。资源类型编码随GameMaker版本变化，不能在整个文件中盲扫整数。

## 外部字体构建与转换

证据：[font-resolution.txt](../research/evidence/font-resolution.txt)、[font-aliases.txt](../research/evidence/font-aliases.txt)、[ui-font-drawing.txt](../research/evidence/ui-font-drawing.txt)。

`language_set_new_language` 和 `gamedata_build_languages` 分别读取 CSV、font、font_sizes、font_offset，删除旧动态字体，并对六档字号调用 `font_add`。当前语言构建存在缓存，语言 ID 不变且当前文本表非空时可能提前返回，更新配置须使其失效。

两条原版构建路径的 `font_add` 初始字符范围不同（32..255 / 32..9467）。当前补丁统一为 32..9467，本机中文菜单和地堡标签已能显示。官方 API 文档说明文件字体忽略 first/last 参数，故不能从此上限推断汉字覆盖；字体覆盖和动态缓存需分别核对，见 [字体度量研究](font-metrics.md)。

`class_ui_text` 的实际绘制路径为：

```text
保存当前字体
 -> language_resolve_font(__font)
 -> draw_set_font_language
 -> draw_text_ext
 -> 恢复字体
```

tooltip meter/text 也会在测量和绘制前执行这套转换。`uiResolveFont` 负责 default、asset_get_index、font_exists，它与 `language_resolve_font` 的字体转换职责不同。

`language_resolve_font`：CODE base 0x962f08，offset 0x7d8。

| 编译字体资源 | language_fonts档位（0-based） |
| --- | --- |
| font_quest / font_munro_8px / font_credits_small | 0 |
| font_minuscolo_16px / font_name_speaker / font_credits_big | 1 |
| font_munro_12px / font_main_menu | 2 |
| font_munro_24 / font_death_screen | 3 |
| font_credits_32px / font_munro_32px / font_quest_32px | 4 |
| font_credits_64px / font_munro_64px | 5 |

多数 UI 路径会把内嵌字体标识符转换到外部字体。针对用户已实测的遗漏场景，实验要找到跳过 resolve 或继承了内嵌字体状态的具体路径。

## 官方语言ID覆盖

证据：[language-system.txt](../research/evidence/language-system.txt)，`__MODS_LanguageCreate`父CODE base 0x968ce0。

- 0x12554–0x12574：仅检查global.Mods_Languages是否已有ID；该表初始为空，不等同于官方语言表。
- CSV和font路径是__Mods_Path_Current加参数，并检查存在。
- 构造含display_name/csv/font/font_sizes/font_offset的struct。
- 0x12a08–0x12a18：写入Mods_Languages[id]。
- 0x12a24–0x12a60：将同一struct写入language_data.languages[id]。

因此首次以chinese_simplified注册可在内存覆盖官方条目，同ID的第二个mod会冲突。该行为是静态确认，尚无此种官方ID覆盖的游戏实测。

字号/偏移setter仅操作Mods_Languages。公开暴露表未找到LanguageSetFont/LanguageSetCsv；ScriptGet仅查mod脚本和ScriptExpose暴露函数，不能任意调用内部GML。接口证据：[mod-api.txt](../research/evidence/mod-api.txt)。

## 原版JSON加载

`gamedata_load`：CODE base 0x7dc038，usage=languages选择global.language_data；遍历JSON的data直接子键，variable_struct_set赋值，无递归合并。

原文件结构是data.languages，因此局部languages映射会替换整张嵌套表。**原版加载器不是字段级合并框架。** JSON Override Framework是否另行实现深层合并需独立验证。

## 文泉驿字体包对比

来源为用户提供的 `文泉驿字体.rar`，原包大小与hash见[inputs.json](../research/inputs.json)。这里只保留差异证据，不保存包、字体或原始游戏文件。

包内包括WenQuanYi.ttf、mods/override/test/languages.json和6个tooltip UI；没有init.script/meta.ini/data.win。

语言JSON只列English和简中，字体指向WenQuanYi.ttf，字号为[11,13,14,23,29,54]，偏移/行高有调整；有尾随逗号，Python标准JSON不接受，游戏解析行为未测。

UI为tooltip_item、armor、backpack、repair_weapon、weapon、w_mod。与研究版本原版比较，主要修改列宽、间距、额外属性、价格显示条件等，原有字体名基本不变，无NPC/tips文件。见[wqy-ui.diff](../research/evidence/wqy-ui.diff)。包含与字体无关的功能改动，不应整体照搬。

`mods/override/test/languages.json`可能与生态JSON覆盖框架有关，是调查线索，不是已确认的加载目录规则。

## 工具限制

[disassemble.py](../research/tools/disassemble.py)是针对本输入布局的只读临时工具，解析STRG/CODE/FUNC/VARI并解析引用链。输出是反汇编，不是原始源码；函数end推断可能包含内部匿名函数或父函数尾部，要结合跳转解释。

字体调用扫描器和 CSX 游戏补丁已实现，后者已通过 Windows 编译及菜单/语言切换测试；glyph 图集导出和 NPC/tips 的独立标记实验尚未完成。复现方法见[来源与复现](sources.md)，运行证据见 [Windows 记录](windows-injection-test.md)。
