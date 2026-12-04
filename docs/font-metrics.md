# 字体尺寸、基线与自动配置研究

2026-12-03。固定输入及版本依据见 [inputs.json](../research/inputs.json)，度量结果见 [font-metrics-summary.json](../research/evidence/font-metrics-summary.json)。当前生产配置已采用离线候选作为第一版标准化起点，并将四倍建字形字号与 `0.25` 绘制缩放配对。候选仍未经过游戏引擎逐档校准，不能视为最终视觉验收结果。

## 结论

可以自动生成有根据的初始参数，并用游戏渲染进一步校准；不能仅靠一个 TTF 的字号或 ascender 算出所有场景都合适的最终配置。当前六档结构足以做一轮近似匹配，但它会丢失原字体角色和对齐方式的信息。

应优先匹配默认语言的 silver.ttf，而不是逐个照搬内嵌 FONT 的 EmSize。默认语言已经把多个内嵌字体角色合并成六档；自定义字体继续走这套映射时，匹配默认语言的实际布局更合理。

字号、偏移和模糊是相关但不同的问题。自动几何匹配不能保证文本清晰：采样字号、缩放、像素落点、抗锯齿和 surface 过滤还需按实际绘制路径检查。

## 数据取得方式

- 在仓库外 GMLoader 测试副本的 pre-CSX 阶段读取原始 Data.Fonts，导出元数据及必要的绘制函数；不导出纹理或 atlas，不修改字体资源。
- 读取安装目录的 ZS_vanilla/gamedata/languages.json 和默认 TTF。
- 用 fontTools 读取字体单位和全局指标，用 Pillow/FreeType 对测试字符实际生成字形掩码，测量非零 alpha 像素边界及 advance。
- 字体文件及完整临时结果留在仓库外；仓库只保存工具、必要元数据及分析结论。

Pillow 13.0.0 / fontTools 4.69.1 的测量是离线估计。没有用 GameMaker 的 font_get_info、string_width/string_height 和最终渲染 surface 对这些候选逐档校准，因此报告标记 engine_calibrated=false。

## 内嵌字体不能只看资源名

导出的 EmSize 是 UndertaleFont 元数据值，不把它直接等同于屏幕像素高度。下表的 cell 高度是 glyph 矩形的中位数，包含空白，**不是可见墨迹高度**。ScaleX/ScaleY 均为 1，SDFSpread 均为 0。

| FONT | EmSize | Ascender | AscenderOffset | LineHeight | glyph cell 高度 |
| --- | ---: | ---: | ---: | ---: | ---: |
| __uiDefaultFont / Droid Sans Mono | 11 | 15 | 0 | 0 | 19 |
| font_credits_32px | 32 | 39 | 0 | 0 | 49 |
| font_credits_64px | 64 | 78 | 0 | 0 | 98 |
| font_credits_big | 16 | 0 | 0 | 0 | 25 |
| font_credits_small | 8 | 0 | 0 | 0 | 12 |
| font_death_screen | 24 | 30 | 0 | 37 | 37 |
| font_main_menu / Arial Black | 12 | 18 | 0 | 23 | 23 |
| font_minuscolo_16px | 8 | 0 | 0 | 0 | 12 |
| font_munro_12px | 12 | 0 | 0 | 0 | 18 |
| font_munro_24 | 24 | 0 | 0 | 0 | 37 |
| font_munro_32px | 32 | 34 | 0 | 0 | 49 |
| font_munro_64px | 64 | 70 | 0 | 0 | 98 |
| font_munro_8px | 8 | 8 | 1 | 12 | 13 |
| font_name_speaker | 16 | 0 | 0 | 0 | 25 |
| font_quest_32px | 32 | 39 | 0 | 0 | 49 |
| font_quest | 8 | 0 | 0 | 0 | 12 |

大部分为 Munro/Munro Small，另外两项已注明。很多字体的 Ascender/LineHeight 为 0，不能解释成基线在原点或没有行高；运行时的有效值必须另测。__uiDefaultFont 不在当前语言字体角色映射内。

原版 role 映射也不是一对一：font_minuscolo_16px（EmSize=8）和 font_name_speaker（EmSize=16）都进入档位 1；font_main_menu 与 font_munro_12px 都进入档位 2，但前者 cell 高度为 23，后者为 18。仅有六个 size/offset，无法同时精确还原每个源角色的所有几何特征。

## 默认语言与自定义字体的区别

原版中英文配置的六档参数一致；默认 TTF 的单位和自定义 Noto Sans SC 不同。

| 指标（字体设计单位） | 默认 silver.ttf | Noto Sans SC Regular |
| --- | ---: | ---: |
| unitsPerEm | 1900 | 1000 |
| hhea ascent / descent / lineGap | 1200 / -900 / 0 | 1160 / -288 / 0 |
| OS/2 typo ascent / descent / lineGap | 1200 / -900 / 0 | 880 / -120 / 0 |
| Windows ascent / descent | 1200 / 900 | 1160 / 288 |
| cap height / x-height | 900 / 600 | 733 / 543 |

不同度量表有不同用途，不能把 typo、hhea 和 Windows ascent 混用成同一个基线。参见 [OpenType OS/2 规范](https://learn.microsoft.com/en-us/typography/opentype/spec/os2)。

| 档位 | 默认 size | 默认 y | 默认 linebreak_height | 当前 Noto 逻辑 size | 建字形 size | 绘制 scale | 当前 Noto y |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 13 | 2 | 18 | 7 | 28 | 0.25 | 2 |
| 1 | 15 | 2 | 20 | 9 | 36 | 0.25 | 2 |
| 2 | 18 | 3 | 23 | 11 | 44 | 0.25 | 3 |
| 3 | 27 | 5 | 32 | 17 | 68 | 0.25 | 5 |
| 4 | 36 | 6 | 41 | 23 | 92 | 0.25 | 6 |
| 5 | 68 | 10 | 73 | 43 | 172 | 0.25 | 10 |

这些参数都不是字形高度的直接同义词。官方 [font_add 文档](https://manual.gamemaker.io/lts/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_add.htm) 对文件字体说明 size 使用像素，且忽略 first/last 范围；不能把内嵌 FONT 的 EmSize 与外部 TTF 参数按名称一一照抄，也不能从 9467 的上限推断汉字必定不显示。

离线测量测试串“中文酒保博士”时，当前旧版 Noto 六档 advance 是对应默认字体的约 1.23–1.37 倍。当前配置已经改为离线候选的逻辑字号，并以四倍字号创建字形、以 `0.25` 缩放绘制。逻辑字号和实际建字形字号必须分开理解，不能用建字形字号直接推断屏幕上的最终字面大小。

## offset 的实际语义

反编译 class_ui_text 显示：先设置 hAlign/vAlign，再在给定绘制锚点上加 language_font_offset.x/y；它将 linebreak_height 直接传给 draw_text_ext 的 sep。offset.y 是锚点平移量，**不是字体自身的 baseline 字段**。sep 的意义见 [draw_text_ext 文档](https://manual.gamemaker.io/lts/en/GameMaker_Language/GML_Reference/Drawing/Text/draw_text_ext.htm)。

世界文字也不统一：scr_draw_text_sopra_character 使用居中水平对齐、顶部垂直对齐，加 offset 后分别在 y-18 和 y-19 绘制两层；scr_draw_text_outlined 先加 offset，再按参数 s 缩放文字并多次绘制描边。offset 和字号的改变会与这些绘制步骤共同影响结果。

设某种垂直对齐下，文字锚点到实际基线的距离为 B，测试字符相对基线的墨迹上下边界为 t、b（向下为正），当前偏移为 o。要让两种字体的墨迹中心一致，可用：

```text
新 y = 旧 y + B_ref - B_custom
              + (t_ref + b_ref)/2 - (t_custom + b_custom)/2
```

若目标是严格对齐基线，则去掉最后的墨迹中心差。这是两种不同的目标，应让校准策略明确选择。

B 取决于 top/middle/bottom 对齐。即便顶部对齐算出一个好用的 y，居中或底部对齐仍可能产生不同结果。因此应至少分开记录三种对齐的残差；若必须保留现有六档统一 offset，只能按主要场景折中。x 同样受 advance、sidebearing 和水平对齐影响，不能靠一个全局 x 修复所有字符串的宽度变化；原型暂保留默认 x=0。

## 离线自动拟合原型

### 标准度量与原型的区别

后续标准核对发现，不必从自选短句开始定义字面。应优先采用现成的字体度量体系；下述原型的样本权重属于研究启发式，不是行业标准算法。

- OpenType [ICF / Ideographic Character Face](https://learn.microsoft.com/en-us/typography/opentype/spec/baselinetags#ideographic-character-face) 定义 CJK 字形的平均或近似字面框，区别于整个字体所有 glyph 的总包围框。BASE 表中 icfb/icft 可给出边界，不依赖绑定一个测试汉字。
- [CSS Fonts 5 的 font-size-adjust](https://www.w3.org/TR/css-fonts-5/#font-size-adjust-prop) 定义按 x-height、cap-height、数字 0 的 advance，以及“水”字的水平/垂直 advance 归一化字号。该 Level 5 文档当前为工作草案；其中“水”的 advance 代表字幅，不代表其可见墨迹高度，ic-height 也不是字形包围框高度。
- [OpenType OS/2](https://learn.microsoft.com/en-us/typography/opentype/spec/os2#sxheight) 定义 sxHeight/sCapHeight；缺少设计值时，可使用 x/H 的未 hinting 轮廓边界作为相应高度的估计。

实际文件检查见 [font-standard-metrics.json](../research/evidence/font-standard-metrics.json)：Noto 的 hani 水平轴 icfb=-67、icft=827，垂直轴左右边界为 53、947；unitsPerEm=1000，因此 ICF 高宽均为 0.894em，垂直中心位于 Latin 基线上方 0.380em。默认 silver.ttf 没有 BASE 表，不能直接进行双边 ICF 匹配。

OpenType 规范允许没有 ICF 信息时，用部分或全部表意文字/假名字形的边界与 em-box 边距统计进行启发式估算，但没有在该条款中指定唯一必选字符清单。因此应把“存在标准度量和比例匹配公式”与“有一套唯一标准字符集能算出最终视觉字号”分开。

建议下一版采用的顺序是：优先 ICF 字面匹配；缺失时按明确且可复现的汉字集合估计 ICF；另外用“水”的 advance 约束字幅、x-height/cap-height 检查中西文协调。游戏短句用于布局和渲染验收，不再承担定义基础度量的职责。对归一化高度 m=字面高度/unitsPerEm，比例匹配公式为 size_custom=size_ref×m_ref/m_custom；对齐则由匹配后的字面框或基线另算，不能把宽度、字面高度与行高混成同一个指标。

### 当前原型的行为

[analyze_font_metrics.py](../research/tools/analyze_font_metrics.py) 已实现只读原型：

1. 从默认语言配置取得六档参考 size、offset 和行距。
2. 检查两个字体的 cmap，拒绝用缺字方框做拟合。
3. 测试 Hgx、数字、带下伸部的 Latin 字符、中文和全角标点；中文/标点合计权重 70%，Latin/数字合计 30%。样本和权重是初始研究选择，不代表全游戏文本分布。
4. 扫描整数字号，以加权的 advance 比值和墨迹高度比值误差选择候选；保留附近三个候选，避免伪装成唯一解。
5. 按三种垂直对齐估计 y，并保留默认行距。Pillow 的 ascent+descent 仅作为行单元格高度的代理，需引擎校准。

当前输入得到的 **离线候选** 为 `[7, 9, 11, 17, 23, 43]`。这组值现在作为 `mod/config.json` 的逻辑字号初始配置，实际 `font_add` 使用四倍后的 `[28, 36, 44, 68, 92, 172]`，绘制和测量 helper 使用 `0.25` 缩放恢复逻辑尺寸。它仍然不是游戏内验收过的最终参数。

与旧版 `[11, 13, 14, 23, 29, 54]` 相比，这组逻辑字号追求接近原版紧凑布局，小档位只有 7/9px，可能牺牲黑体可读性。四倍建字形和缩放绘制解决的是字形采样分辨率问题，不能证明小字号在所有场景都更易读。不同对齐方式的 y 候选差别也很大，例如最大档位的离线估计为 top=-1、middle=-7、bottom=-14，当前配置暂时采用参考语言的 y 偏移，仍需引擎校准。

同字体回归对照通过：把默认 silver.ttf 同时作为待拟合字体，原型恢复了原版六个字号和三种对齐下的全部原始偏移。该对照验证了计算的一致性，没有验证 FreeType 与本机 GameMaker 的像素结果相同。

## 下一步：用引擎闭环，而不是继续猜参数

建议制作独立校准场景：同一 Draw/Draw GUI 中，用参考字体与候选字体绘制同一组中英文/标点，在相同位置和三种对齐方式下记录实际结果。

- 用 [font_get_info](https://manual.gamemaker.io/lts/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_get_info.htm) 读取有效的 ascender、ascenderOffset、glyph yoffset 和 advance，并用 string_width/string_height 核对行单元格；字段可用性与实际含义以本机引擎结果为准。
- 将测试文字渲染到临时 surface，再分析 alpha 边界，直接求实际墨迹中心和占用空间。不要把 glyph 缓存纹理位置 x/y 误当作文本绘制偏移。
- 先满足框宽、行高、基线和最低可读字号，再对相邻整数/半整数字号做清晰度对照。分数 size 或落点不是必然更好，需检查最终屏幕缩放。
- 分别测试菜单 GUI、tooltip 和世界 surface。单个字体的几何信息无法解释整个渲染链的模糊。
- 首轮保留默认 linebreak_height 维持已有布局；多行文本若发生碰撞，再根据实际字形上下界、描边和行间空白约束调整。不要机械地令行距等于 hhea 或 OS/2 的总高度。

如果多种对齐和原字体角色的误差无法同时收敛，应扩展为按角色/场景的校准，而不是反复修改一个共享 offset。

## 生产配置生成

[tools/generate_font_config.py](../tools/generate_font_config.py) 是生产配置生成工具，与 `research/tools/` 下的版本绑定研究脚本分开。它读取游戏默认语言的 TTF 和语言配置，使用与离线拟合相同的样本、advance/墨迹高度评分和字号搜索，生成 `mod/config.json`。

默认命令如下：

```powershell
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
python tools/generate_font_config.py
```

工具默认保留当前 `mod/config.json` 中的 `language_id`，默认使用 `NotoSansSC-Regular.ttf`、四倍建字形、参考语言的 y 偏移和抗锯齿。可以通过 `--font`、`--language-id`、`--raster-scale`、`--alignment` 和 `--output` 覆盖这些输入。

生成结果中的 `font_sizes` 是逻辑字号，`font_raster_sizes` 是实际传给 `font_add` 的字号，`font_scale` 是绘制和测量缩放。生成后可以直接编辑 `mod/config.json` 覆盖任意字号、偏移、行距或缩放参数。`tools/build.py` 只验证并打包当前配置，不会在构建时重新运行拟合工具。再次运行生成工具会重新写出目标 JSON，因此人工调试结果应在确认后保留在配置文件中，或使用 `--output` 生成候选文件进行比较。

这套生成仍然是离线估计。最终参数需要在 Windows 的 GameMaker 实际测量、绘制和不同 GUI/surface 场景中校准。

## 复现

安装离线依赖（只写仓库忽略的研究依赖目录）：

```powershell
python -m pip install --target .cache/font-research fonttools==4.69.1 pillow==13.0.0
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
python research/tools/analyze_font_metrics.py --output "$env:TEMP\font-fit-report.json"
```

指定另一个自定义 TTF 使用 --font；默认取 mod/font/NotoSansSC-Regular.ttf。脚本不读取 .env，也不会写回配置或安装目录。

若需重新取得内嵌字体度量，将 [export_font_metrics.csx](../research/tools/export_font_metrics.csx) 放入仓库外 GMLoader 测试副本的 mods/csx/pre，设置 ZS_FONT_RESEARCH_DIR 为仓库外输出目录，然后运行该测试副本。脚本本身只导出元数据；GMLoader 本身仍会继续执行重编译，所以不要把这个步骤当作对原安装目录的纯只读运行。将导出的 embedded-font-metrics.json 通过 --embedded 参数提供给分析脚本即可一并汇总。

本次完整临时结果位于系统 TEMP 的 better-fonts-metrics-20261203 目录。正式字体配置、游戏 data.win 和游戏进程未在本轮研究中改动。
