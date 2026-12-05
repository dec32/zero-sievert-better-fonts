# 字体尺寸、基线与标准化配置

这份文档定义字体配置生成器使用的度量方法。当前分为 `cjk` 与 `lgc` 两种策略，以 OpenType 字体度量和实际字形轮廓为基础。`lgc` 取自 Latin / Greek / Cyrillic，表达该策略的预期文字范围；目前仍使用拉丁字符采样，仅完成英文适配，未验证希腊文或西里尔文。`cjk` 目前仅完成中文适配。它是离线生成方法；具体输入的实机验收范围统一见 [项目状态](project-status.md)。

## 目标

游戏语言系统将不同内嵌字体角色合并为六档外部字体。自定义字体需要在这六档中尽量保持以下几类比例：

- CJK 字面框高度。
- CJK 字幅。
- Latin 大写高度。
- Latin 小写 x-height。
- 数字 `0` 的 advance。
- Latin 下伸部与基线的关系。

字体字号不直接根据内嵌 FONT 的 `EmSize` 推导。外部 TTF 的 `unitsPerEm`、CJK 字幅和 Latin 度量可能不同。

## 标准度量

生产工具使用 [tools/font_metrics.py](../tools/font_metrics.py) 读取字体的设计单位，并归一化到 `unitsPerEm`。

标准字符含义如下：

| 字符或度量 | 含义 |
| --- | --- |
| `H` | cap height，Latin 大写高度 |
| `x` | x-height，Latin 小写主体高度 |
| `0` | 数字字宽，作为 `ch` 类度量 |
| `g` | 下伸部深度和基线关系 |
| `水` | CJK 字幅和单个汉字轮廓 |
| `BASE.icfb` / `BASE.icft` | 字体声明的 CJK 字面框上下边界 |

`cjk` 模式要求 `H`、`x`、`0`、`g` 和 `水` 都存在。`lgc` 模式只要求前四个字符，不读取 CJK 字面框或要求字体包含汉字。缺少本模式必需字符时，工具停止生成，避免用缺字方框参与估计。

### CJK 字面框

如果字体的 BASE 表提供 `HorizAxis` 下的 `icfb` 和 `icft`，工具使用它们计算 CJK 字面框高度。

如果字体没有这两个值，工具使用固定的 CJK 集合估计上下边界：

```text
水中日月田国木永人大小
```

集合按代码固定。工具会使用其中存在有效轮廓的字符，并记录实际使用的字符。`水` 始终作为标准字幅探针单独测量。

当前游戏的 `silver.ttf` 没有 BASE ICF 数据，因此使用 CJK 轮廓回退。Noto Sans SC 提供 BASE ICF 数据。已有的字体度量检查见 [font-standard-metrics.json](../research/evidence/font-standard-metrics.json)。

## `font_sizes` 的计算

对于参考字体和候选字体，工具先计算归一化度量：

```text
metric_em = metric_in_font_units / unitsPerEm
```

每个度量分别给出一个候选字号：

```text
candidate_size = reference_size × reference_metric_em / custom_metric_em
```

生产配置使用这些度量的加权几何平均值，权重固定写在 `tools/font_metrics.py`。`cjk` 模式沿用以下权重：

| 度量 | 权重 |
| --- | ---: |
| CJK 字面框高度 | 0.35 |
| `水` 的 advance | 0.25 |
| `H` 的 cap height | 0.15 |
| `x` 的 x-height | 0.10 |
| `0` 的 advance | 0.10 |
| `g` 的下伸部 | 0.05 |

CJK 字面框高度和 `水` 的 advance 占主要权重，Latin 度量用于保持混合文本的比例和基线关系。`lgc` 模式独立使用 cap height 0.35、x-height 0.30、数字 advance 0.20、下伸部 0.15，不把 CJK 度量带入英文拟合。该权重是当前英文适配策略，不能直接推广为日语、韩语或其他文字系统的方案。

六档参考字号统一来自原版 `languages.json` 的 `english` 条目，参考字体也使用该条目的 Silver，不随匹配语言变化。每档独立计算一个连续字号。这个连续结果直接保存到 `font_sizes`，作为传给原生 `font_add` 的请求字号，不再量化到 0.25 或整数。

字号配置只保留 `font_sizes` 六档正有限数值（中英 runner 实测见 [理想字号验证](../research/evidence/ideal-font-sizes-2026-12-05.json)）；布局和绘制使用同一组理想字号。输出倍率、SDF 源字号及绘制缩放属于 mod 内部行为，不再保存为平行配置数组。

## 原生布局字号与独立绘制字号

```text
continuous_size = standard-metric estimate
font_sizes = continuous_size  # native layout font requests, without quantization
font_ascent = selected_ascent × 96 / 72 / unitsPerEm
```

本机文件字体支持小数请求字号。生成器保留模型的计算结果，GameMaker 接收请求并进行原生栅格化；`font_get_size` 返回值有浮点舍入，不代表 mod 主动量化字号。实际可见字高仍由栅格化决定，不能把请求字号直接视为像素高度。接口参数与文件字体范围的语义见 [font_add](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_add.htm)：文件字体忽略 first/last，因此不能据 `32..9467` 判断中文覆盖。

普通正文以布局字号或对应输出密度的原生字号绘制，并开启线性过滤；局部 UI surface 默认直接使用布局字体。SDF 描边独立使用 `font_sizes × 4` 创建距离场，以 0.25 绘制；源字号也不取整。它保留原版逻辑描边距离，不由普通正文的输出密度缓存驱动。实现见 [原生字号正文](font-patching-and-rendering.md#原生字号正文)。

`font_ascent` 是每单位请求字号对应的离线基线系数，用于计算输出倍率副本和四倍 SDF 的基线。新字号的补偿为：

```text
reference_baseline = layout_baseline_shift + ceil(font_ascent × layout_size)
draw_scale = layout_size / actual_font_size
baseline_shift = reference_baseline - ceil(font_ascent × actual_font_size) × draw_scale
```

布局宽高仍以语言拥有的六档字体为准。小字号与大字号的 hinting 不完全相同，字宽不保证与旧版四倍缩小逐像素相同；行距和基线保留原版逻辑框，换行及裁剪必须按实际页面验收。

## 基线与行距

[font_metrics.py](../tools/font_metrics.py) 在 `fsSelection` 的 `USE_TYPO_METRICS` 位设置时选择 OS/2 typo 度量，否则选择 hhea，并记录来源。选择结果中的下降部转为正深度。此处选择规则对应 OpenType 的 [OS/2](https://learn.microsoft.com/en-us/typography/opentype/otspec190/os2) 和 [hhea](https://learn.microsoft.com/en-us/typography/opentype/spec/hhea) 字段；此版本 runner 的实测模型是：

```text
factor = requested_size × 96 / 72 / unitsPerEm
baseline_px = ceil(selected_ascent × factor)
native_line_height = floor((selected_ascent + selected_descent + selected_lineGap)
                           × factor + 0.5)

baseline_shift = reference_baseline_px - custom_baseline_px
virtual_line_height = max(reference_native_line_height, safe_ink_height)
```

96/72 是本机文件字体路径实测的换算模型，不把它描述成所有 GameMaker 平台的 API 保证。生产生成器固定采用此已校准的 96 DPI 策略。**不能先将换算后的 em 像素取整**；直接用 Windows `CreateFontW` 的整数高度会在部分字号得到不同的结果。

两种字体各六档的行框预测全部等于游戏 `string_height` 实测值，预测基线也全部等于运行时平底 `H` 字形 cell 的底部。见 [原始字体与运行度量](../research/evidence/font-baseline-metrics-2026-12-04.json)。

仅看原始字体还不足以区分 hhea 和 Windows clipping 字段，因为它们恰好数值相同。因此还在仓库外生成了三份只改元数据的 Noto 实验字体，以字号 33 在游戏里测量：只改 `usWinAscent/Descent`，高度/基线仍为 `64/52`；只改 hhea 为 `1500/-500/lineGap 200`，变为 `97/66`；设置 USE_TYPO_METRICS 并将 typo 改为 `900/-300/lineGap 100`，变为 `57/40`。这组控制实验确认了表的选择和 lineGap 的贡献。Windows clipping 度量不参与这里的行框计算；实验字体没有进入仓库或发布包。

2026-12-04 四倍字形的基线校准样例为（当前字号直接使用理想值，基线也按自身字号重新计算；该历史表并非当前配置，实际构建值以 `dist/better-fonts/mods/BetterFonts/font-config.json` 为准）：

| 档位 | 基线位移 | 原版逻辑行框 |
| --- | ---: | ---: |
| 0 | -2 | 19 |
| 1 | -1.75 | 22 |
| 2 | -2 | 27 |
| 3 | -3.5 | 40 |
| 4 | -4.25 | 53 |
| 5 | -8.75 | 100 |

`font_offset.x/y` 继续表示原版布局锚点和人工调整；字体自身的补偿单独放入 `font_vertical`，在最终绘制时只应用一次，不依赖每个调用者是否已加语言偏移。

## linebreak 高度

需要区分三种数值：

- 原生字体 cell 高度，包含字体声明的上升部和下降部。
- 未显式指定行距时的逻辑行框，本实现恢复为原版 cell 高度。
- 游戏配置的 `linebreak_height`，是显式的基线步进，属于界面设计。

生成器保留参考界面的显式基线步进，并用新字体的 CJK 字面框、`H/x/0/g/水` 的上下边界计算安全墨迹高度：

```text
safe_ink_height = ceil((ink_top - ink_bottom) / unitsPerEm
                       × logical_size × font_dpi / 72)
linebreak_height = max(reference_linebreak_height, safe_ink_height)
```

`lgc` 模式使用 `H/x/0/g` 及字体中存在的预设 Latin 重音字母、下伸字母轮廓形成安全包络，不使用 CJK 字面框。该包络仍不保证覆盖任意组合附加符号。

旧 Noto 对照的六档均能安全装入原版行框和步进，因此显式步进仍为 `18,20,23,32,41,73`。保留这些值可保持原版各行的基线位置。更换字形特别高或下伸特别深的字体时，工具会扩大必要的默认行框和显式行距，此时优先避免重叠，不能再保证每一行都停在原版位置。安全包络并不保证覆盖所有罕见组合附加符号。

## 绘制与测量同步

八种绘制包装统一进入 `bf_draw_text_ext_transformed_color`。默认行距改为原版逻辑行框，再除以字体缩放后交给原生 API；显式行距及换行宽度也同样转换。基线位移随调用者的 y 缩放和旋转一起变换。

一个实测细节：带变换/颜色的扩展绘字中，显式 `sep` 也决定垂直对齐行框，包括最后一行。统一使用正确的 sep 后，不能再叠加一次字体 cell 高度差补偿，否则会向上过冲。但普通 `draw_text_ext` 对最后一行使用字体 cell，高度为 `cell+(n-1)×sep`；它的包装额外补偿 `(sep-reference_cell)×valign/2`，才能与公共绘制入口一致。官方 [`draw_text_ext`](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Drawing/Text/draw_text_ext.htm) 与 [带变换和颜色的扩展绘字](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Drawing/Text/draw_text_ext_transformed_colour.htm) 说明了 sep、宽度和变换参数；最后一行的差异来自本机实验。

另一方面，`string_height_ext` 的结果仍包含最后一行的原生 cell。测量包装把这个 cell 换成原版逻辑行框。否则绘制基线虽然对齐，布局和裁剪仍可能采用另一套高度。

## 配置字段与调整

`font_offset.x/y` 是游戏布局锚点，`font_vertical.baseline_shift` 是字体内部的基线差，二者分开应用。生产构建沿用参考语言的锚点；研究报告中的 `top/middle/bottom` 候选额外对齐 CJK 字面框的上沿、中心或下沿，不能代替基线校正。

[配置指南](font-configuration.md) 提供生成命令。更换字体或逻辑字号时，一起重算基线和行距。标准度量只是可复现的初值，不保证所有字符组合、GUI、surface 或分辨率均正确。

## 缝合字体的定标边界

狮尾 / Titillium Web SC 的隔离 runner 验证见[实机换算证据](../research/evidence/merged-sc-game-conversion-2026-12-06.json)。其 units/em 为 1000，BASE 字面框仍为狮尾的 `-74..834`，hhea 为 `880/-120/0`。替换西文后，`H/x/0/g` 已改变，因此即使汉字轮廓不变，混合加权计算也会使字号比原狮尾增加约 1.95%、比当前 Noto 增加约 2.24%；不能复用两者的旧配置。

中文 `cjk` 策略的六档实测如下。字号是请求值，原生行框包含本机 96/72 换算与取整；逻辑行框由 wrapper 恢复为原版布局值。

| 档位 | 请求字号 | 原生行框 px | 逻辑行框 px | 基线补偿 px |
| --- | ---: | ---: | ---: | ---: |
| 0 | 8.354135 | 11 | 19 | +1 |
| 1 | 9.639386 | 13 | 22 | +1 |
| 2 | 11.567263 | 15 | 27 | +2 |
| 3 | 17.350895 | 23 | 40 | +2 |
| 4 | 23.134527 | 31 | 53 | +3 |
| 5 | 43.698550 | 58 | 100 | +6 |

中英文两种策略各六档、1×/2×/4× 共 36 组原生行框及 `H` cell 基线均与模型吻合；六档布局字体加补偿后的基线各自与 Silver 对齐。两种策略的单行、默认多行和显式行距测量、局部 surface、SDF 兼容及状态恢复通过。字号 33 的元数据控制结果再次区分字段：原字体和仅增大 Win clipping 时均为行高 44 / 基线 39；修改 hhea 为 `1500/-500/200` 后是 97 / 66；OS/2 版本至少为 4、启用 USE_TYPO_METRICS 并采用 `900/-300/100` 后是 57 / 40。成品较大的 Win clipping 不会在此 runner 中撑大行框。

拟合是折中，不保证所有字面同时等大。按设计单位和最终字号估计，SC 中文策略相对 Silver 的 CJK advance 约 +1.75%、ICF 高度约 -7.61%、数字 advance 约 +13.96%；这些不是逐像素测量结果。后续窄控件和长文本可能产生不同换行，不能据基线正确就宣称布局完全相同。原版中英文 CSV 的实际墨迹包络在此次两种策略下均能放入六档原版默认行框和显式步进；这个范围不包括所有附加符号、其他翻译或任意 mod 文本。
