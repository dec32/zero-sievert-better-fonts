# 文本绘制路径总览

各类文本实际采用的 GUI 坐标规格、额外缩放及 surface 路径，另见 [绘制规格统计](text-rendering-resolutions.md)。字体来源相同不代表绘制规格相同。

这份文档整理固定 hash 的本地 `data.win` 静态反汇编结果。旧资料中的 1.4.6 标签已修正：同 hash 的本机数据在 Windows 运行时菜单显示 1.4.13。输入标识记录在 [`research/inputs.json`](../research/inputs.json)，完整调用点见 [`research/evidence/text-paths.tsv`](../research/evidence/text-paths.tsv)，关键函数的反汇编见 [`research/evidence/text-language-and-rendering.txt`](../research/evidence/text-language-and-rendering.txt)。UI 文件中的字体声明见 [`research/evidence/ui-font-summary.tsv`](../research/evidence/ui-font-summary.tsv) 和 [`research/evidence/ui-font-refs.tsv`](../research/evidence/ui-font-refs.tsv)。运行验证另见 [Windows 记录](windows-injection-test.md)，本表不代表所有路径已实测。

## 最简模型

研究中只区分两种字体来源。

- **内嵌字体**是 `data.win` 中实际存在的 FONT 资源，包含字体元数据和 glyph atlas。
- **外部字体**是语言数据中的 TTF 文件，例如原版的 `silver.ttf` 或本 mod 的 `NotoSansSC-Regular.ttf`。游戏通过 `font_add` 为它创建六个动态字体句柄，并保存到 `global.language_fonts[0..5]`。

`language_resolve_font(...)` 不是第三种字体。它是转换过程，把内嵌字体句柄或字体名称转换成 `language_fonts[n]` 中的外部字体句柄。

文本绘制路径因此有四种状态。

1. 代码直接使用 `language_fonts[n]` 或已经保存的动态字体句柄，最终使用外部字体。
2. 代码提供内嵌字体标识符，并调用 `language_resolve_font(...)`，最终使用外部字体。
3. 代码提供内嵌字体标识符，但没有调用 `language_resolve_font(...)`，直接传给 `draw_set_font(...)`，最终使用内嵌字体。
4. 代码没有设置字体，直接调用 `draw_text*`，继承当前绘图状态。当前状态可能来自外部字体，也可能来自内嵌字体。

判断某个文本是否受外部字体控制，关键是追踪绘制前最后一次字体设置，而不是只看文本函数名称或 UI 文件中的 `font =` 字段。

## 内嵌字体资源

当前 `data.win` 中有 16 个 FONT 资源。

- `__uiDefaultFont`
- `font_credits_32px`
- `font_credits_64px`
- `font_credits_big`
- `font_credits_small`
- `font_death_screen`
- `font_main_menu`
- `font_minuscolo_16px`
- `font_munro_12px`
- `font_munro_24`
- `font_munro_32px`
- `font_munro_64px`
- `font_munro_8px`
- `font_name_speaker`
- `font_quest`
- `font_quest_32px`

`language_resolve_font(...)` 映射其中 15 个资源。`__uiDefaultFont` 没有进入这套映射。

## 外部字体的六个档位

语言构建函数从语言数据读取外部字体路径和六个字号，调用 `font_add` 创建六个动态字体。`language_set_font(n)` 直接取得 `language_fonts[n]`，`draw_set_font_language(...)` 设置当前字体并更新 `global.language_font_offset`。

`language_resolve_font(...)` 把内嵌字体标识符转换到这些档位。多个内嵌字体共享同一个外部字体档位。

- **档位 0**：`font_quest`、`font_munro_8px`、`font_credits_small`，使用 `languages.font_sizes[0]`。
- **档位 1**：`font_name_speaker`、`font_minuscolo_16px`、`font_credits_big`，使用 `languages.font_sizes[1]`。
- **档位 2**：`font_main_menu`、`font_munro_12px`，使用 `languages.font_sizes[2]`。
- **档位 3**：`font_munro_24`、`font_death_screen`，使用 `languages.font_sizes[3]`。
- **档位 4**：`font_munro_32px`、`font_quest_32px`、`font_credits_32px`，使用 `languages.font_sizes[4]`。
- **档位 5**：`font_munro_64px`、`font_credits_64px`，使用 `languages.font_sizes[5]`。

`font_quest` 只属于档位 0。档位 5 的大号任务相关资源是 `font_munro_64px` 和 `font_credits_64px`，`font_quest_32px` 属于档位 4。

## 已确认的外部字体路径

### 直接使用 `language_fonts[n]`

多个脚本调用 `language_set_font(0)` 或其他档位，然后调用原生 `draw_text*`。这类路径直接选择动态外部字体。

静态确认的路径包括：

- `gml_Object_obj_loading_map_Draw_64` 的 loading tips。绘制和尺寸测量前多次调用 `language_set_font(0)`。
- `gml_Script_scr_draw_text_sopra_character` 的角色上方文字。绘制前调用 `language_set_font(0)`，随后使用 `draw_text_color` 和 `language_font_offset`。
- `gml_Object_obj_npc_draw_text_Draw_0` 的两次 `draw_text_transformed_color`。
- `gml_GlobalScript_scr_draw_skill`、`gml_GlobalScript_scr_draw_skill_trait`、PDA、地图、提示和多个 HUD 脚本。

`language_string_width` 和 `language_string_height` 也会保存当前字体，切换到 `language_fonts[n]` 完成测量，再恢复原字体。

### 通过 `language_resolve_font(...)` 使用外部字体

以下 UI 文本类已经直接确认在测量或绘制前执行字体转换。

- `UiText`
- `UiTextBoxed`
- `UiTextButton`
- `UiTextAction`
- `UiTooltipText`
- `UiTooltipMeter`

它们的共同流程是：

```text
取得内嵌字体标识符
    ↓
language_resolve_font(...)
    ↓
draw_set_font_language(language_fonts[n])
    ↓
string_width* / string_height* 或 draw_text*
    ↓
恢复旧字体
```

因此 UI 文件中的 `font = "font_munro_32px"` 不足以证明最终绘制使用了内嵌 FONT。需要继续看对应 UI 类是否调用了 `language_resolve_font(...)`。

`npc.ui` 的标题声明为 `font_munro_64px`。该标题通过通用 UI 文本类进入外部字体档位 5。这个结论只覆盖对话 UI 标题，不能替代 NPC 世界对象头顶文字的单独追踪。

## 已确认的直接内嵌字体路径

原版反汇编中明确找到以下直接使用内嵌字体的路径。

| CODE 根 | 字体标识符 | 原版位置 | 原版行为 |
| --- | --- | --- | --- |
| `gml_Object_obj_controller_Draw_64` | `font_quest` | 匿名函数 `gml_Script_anon@7539...`，相对位置约 `0x2e58` | 直接传给 `draw_set_font` |
| `gml_Object_obj_logo_screen_Draw_64` | `font_main_menu` | 相对位置约 `0x6f4` 和 `0x784` | 直接传给 `draw_set_font` |
| `gml_Object_ugc_steamworks_installer_Draw_75` | `font_death_screen` | 相对位置约 `0x12c` | 直接传给 `draw_set_font` |

这些是原版直接内嵌字体路径。当前 better-fonts 的 CSX 会尝试把非 `gml_GlobalScript_scr_languages` 根 CODE 中的 `draw_set_font(...)` 改成 `bf_draw_set_font(...)`，因此上述路径在目标语言已经初始化时会被 helper 接管。

`gml_Object_obj_npc_human_parent_Draw_0` 中的 `draw_set_font(_debug_font)` 和 `gml_GlobalScript_string_clip` 中的变量字体参数不是固定内嵌资源。它们属于字体状态保存、恢复或测量辅助路径，最终来源取决于运行时传入的句柄。

## 未指定字体的路径

有些脚本直接调用 `draw_text*`，没有在附近设置字体。这不是一种新的字体来源，而是继承当前绘图状态。

```gml
draw_text(...);
```

如果当前状态来自 `language_fonts[n]`，文本会使用外部字体。如果当前状态来自 `draw_set_font(font_quest)` 或其他内嵌资源，文本会使用内嵌字体。调用顺序、分支和状态恢复都会影响结果。

描边 helper 也属于这种需要追踪上下文的路径。`scr_draw_text_outlined` 和 `scr_draw_text_outlined_ext` 自身执行多次 `draw_text_transformed_color`，并使用 `global.language_font_offset` 调整坐标，但反汇编没有显示它们在入口主动选择字体。

`scr_draw_text_with_box` 主要负责创建文本实例、读取语言字符串和传递参数。最终字体要看被创建对象的绘制事件，不能只根据包装函数名判断。

## UI 文件映射

当前本地 `ZS_vanilla/ui` 有 117 个 UI 文件，其中 88 个包含文本类 `build` 元素。字体声明有 249 条，文本类元素声明有 368 条，合计 617 条原始记录。

| UI 声明 | 是否经过已确认的字体转换 | 外部字体档位 |
| --- | --- | ---: |
| `font_munro_64px` | `UiText` 系列会转换 | 5 |
| `font_munro_32px` | `UiText` 系列会转换 | 4 |
| `font_quest_32px` | `UiText` 系列会转换 | 4 |
| `font_credits_32px` | `UiText` 系列会转换 | 4 |
| `font_munro_24` | `UiText` 系列会转换 | 3 |
| `font_munro_12px` | `UiText` 系列会转换 | 2 |

UI 声明只是内嵌字体标识符。最终是否使用外部字体，要看实际绘制类是否调用 `language_resolve_font(...)`。

## 扫描范围和统计

扫描器按 GameMaker 指令边界解析 `data.win` 的 CODE、FUNC、VARI 和 STRG 表。它按根 CODE 归属记录函数调用，并保留调用所在 CODE entry 和相对字节偏移。当前结果包含 134 个根 CODE、599 个相关调用点和以下主要调用数量。

| 类别 | 调用数量 | 说明 |
| --- | ---: | --- |
| 直接 `draw_text*` | 174 | 原生文本绘制调用 |
| 文本包装函数调用 | 203 | `scr_draw_text_with_box`、描边和角色上方文字等包装层 |
| 字体相关调用 | 142 | `language_set_font`、`draw_set_font_language`、`language_resolve_font` 和原生 `draw_set_font` |
| 文本测量调用 | 80 | `string_width*` 和 `string_height*` |

扫描结果是调用关系证据。它不能从静态指令本身判断运行时字符串、条件分支是否执行，也不能证明外部字体缓存已经包含目标字符。

## 当前 mod 的工作方式

先看原版流程，再看 mod 做的两处修改。

### 原版流程

游戏有两种字体来源。

- `language_fonts[n]` 是由语言配置中的外部 TTF 创建的字体。
- `font_quest`、`font_main_menu` 等是 `data.win` 中的内嵌字体句柄。

文本绘制时，代码可能走以下路径。

| 源码行为 | 绘制时使用的字体 |
| --- | --- |
| 直接使用 `language_fonts[n]` | 外部字体 |
| 先调用 `language_resolve_font(...)`，再调用 `draw_set_font_language(...)` | 外部字体 |
| 直接调用 `draw_set_font(font_xxx)` | 内嵌字体 |
| 直接调用 `draw_text*`，此前没有设置字体 | 继承当前字体状态 |

第三种路径就是原版遗漏 resolve 的路径。第四种路径的结果取决于此前留下的字体状态。

### mod 修改一，替换外部字体

CSX 修改原版语言字体构建函数读取的配置。

```text
better-fonts 的 TTF、字号和偏移
    ↓
语言构建函数调用 font_add
    ↓
language_fonts[0..5] 使用 better-fonts 的外部字体
```

这一步不改文本绘制代码。原本已经使用 `language_fonts[n]` 的路径会自动使用 better-fonts 的外部字体。

已经确认属于这类路径的内容包括 loading tips、角色上方文字、PDA、地图、技能、HUD 和多数 UI 文本。

### mod 修改二，接管直接使用内嵌字体的代码

原版有少量代码直接写成：

```gml
draw_set_font(font_quest);
```

CSX 会把非 `gml_GlobalScript_scr_languages` 根 CODE 中的调用改成：

```gml
bf_draw_set_font(font_quest);
```

`bf_draw_set_font` 会先执行原生字体设置，再根据传入的句柄补充转换。

```text
传入 language_fonts[n]
    ↓
恢复这个外部字体对应的 language_font_offset

传入已知内嵌字体
    ↓
language_resolve_font(内嵌字体)
    ↓
得到 language_fonts[n]
    ↓
切换到外部字体

传入未知字体、第三方字体或 __uiDefaultFont
    ↓
保留原始字体
```

因此，原版的直接内嵌字体路径：

```text
font_quest
    ↓
draw_set_font
    ↓
draw_text
```

在目标语言已经建立动态字体后，会变成：

```text
font_quest
    ↓
bf_draw_set_font
    ↓
language_resolve_font
    ↓
language_fonts[0]
    ↓
draw_text
```

当前已确认的原版直接内嵌字体路径包括：

- controller 中的 `font_quest`
- logo screen 中的 `font_main_menu`
- UGC installer 中的 `font_death_screen`

### mod 没有自动解决的路径

如果代码只有：

```gml
draw_text(...);
```

它没有提供字体信息。better-fonts 无法从这个调用本身判断应该使用哪一个字号，只能让它继续继承当前字体状态。

如果当前状态是 `language_fonts[n]`，文本使用外部字体。如果当前状态是内嵌字体，文本仍然使用内嵌字体。

文本包装函数延迟到其他对象绘制、未知字体句柄和第三方字体，也需要单独定位。

`gml_GlobalScript_scr_languages` 不参与全局 `draw_set_font` 替换，因为其中的原生调用是 `draw_set_font_language` 的内部实现。替换它会造成 helper 递归。

CSX 还把启动时 `font_add` 的字符范围从 `32..255` 改为 `32..9467`，使它与切换语言路径一致。这个范围是否足以建立中文 glyph cache 仍需实机验证。

## 当前结论

文本不受外部字体控制时，优先检查以下情况。

- 绘制路径直接使用内嵌字体标识符，没有调用 `language_resolve_font(...)`。
- 绘制路径没有直接使用 `language_fonts[n]`。
- 绘制路径没有设置字体，继承了此前的内嵌字体状态。
- 绘制路径使用了 `__uiDefaultFont`、第三方字体或未知句柄，无法通过当前映射转换。
- 文本由包装函数延迟创建，真正的绘制事件尚未进入外部字体路径。

当前静态证据已经确认 loading tips、角色上方文字 helper 和主要 UI 文本类进入外部字体路径。后续反编译又确认地堡 NPC/地点标记在 `gml_Object_obj_controller_Draw_64` 的 `display_npc_marker` 分支中调用 `language_set_font(0)`，使用 480×270 GUI 和八方向描边；它不是普通世界 Draw。详见 [名称模糊研究](npc-text-blur.md) 和 [反编译摘录](../research/evidence/world-text-rendering.txt)。运行时独立标记对照、其他延迟文本和未设置字体的普通 `draw_text*` 仍待验证。

## 复现

在有目标版本 `data.win` 的机器上运行以下命令可以重新生成调用表和 UI 引用表。

```sh
ZS_GAME_DIR=/path/to/depot_1782121 python3 research/tools/build_text_evidence.py
```

关键函数的原始反汇编可以重新生成到标准输出，再保存为证据文件。

```sh
ZS_GAME_DIR=/path/to/depot_1782121 \
  python3 research/tools/disassemble.py \
  gml_Script_language_set_new_language \
  gml_Script_draw_set_font_language \
  gml_Script_language_resolve_font \
  gml_Script_uiClassText \
  gml_Object_obj_loading_map_Draw_64 \
  gml_Object_obj_npc_human_parent_Draw_0
```

下一步应在 Windows 测试副本中先完成 GMLoader 空修改基线，再对 loading tips、NPC 标记和世界 bark 分别做对照实验。地堡标记已定位到档位 0，不应根据 `font_name_speaker` 的名字推断其来源。每次实验只改变一个资源或一个 CODE 路径，并同时检查测量、换行、坐标偏移和绘制后的字体恢复。
