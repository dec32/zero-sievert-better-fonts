# 从字体数据恢复原版基线与行距

2026-12-04，游戏 1.4.13、Windows runner 2026.0.0.23、GMLoader 1.1.0.0。原版输入 SHA-256 为 `169cdb80a94561b311a6a1e0e9b86f4fcd1235f332829a0693701ccb2e348092`。

## 原因

上一版只匹配可见字面大小，并沿用参考语言的 `font_offset.y`。但 y 是游戏布局锚点的偏移，不是字体的基线。Silver 与 Noto 的字体行框不同，即使可见字高接近，也不能共用同一段从绘制原点到基线的距离。

Silver 的 `unitsPerEm=1900`，typo/hhea 上升部为 `1200`、下降部为 `-900`。Noto Sans SC 的 `unitsPerEm=1000`，hhea 为 `1160/-288`，typo 却为 `880/-120`。需要先识别 runner 选择哪张表，不能混用。字段定义参考 [OpenType OS/2](https://learn.microsoft.com/en-us/typography/opentype/otspec190/os2) 和 [hhea](https://learn.microsoft.com/en-us/typography/opentype/spec/hhea)。

默认配置的第一档，Silver 请求字号 13，运行时行框高 19；Noto 请求字号 33，行框高 64，缩放后为 16。顶部基线分别位于 `11` 与 `52×0.25=13`。不补偿就会向下偏 2 个逻辑单位；在 480 宽 GUI 放大到 1080p 时，相当于 8 个输出像素。

居中与底对齐还涉及整段文字的行框。直接给 `font_offset.y` 减一个目测值，不能同时修复所有对齐、换行、缩放和旋转路径。

## 自动计算

[font_metrics.py](../tools/font_metrics.py) 在 `fsSelection` 的 `USE_TYPO_METRICS` 位设置时选择 OS/2 typo 度量，否则选择 hhea，并记录来源。选择结果中的下降部转为正深度。此版本 runner 的实测模型是：

```text
factor = requested_size × 96 / 72 / unitsPerEm
baseline_px = ceil(selected_ascent × factor)
native_line_height = floor((selected_ascent + selected_descent + selected_lineGap)
                           × factor + 0.5)

baseline_shift = reference_baseline_px - custom_baseline_px × font_scale
virtual_line_height = max(reference_native_line_height, safe_ink_height)
```

96/72 是本机文件字体路径实测的换算模型，不把它描述成所有 GameMaker 平台的 API 保证。生成器提供 `--font-dpi`，默认 96。**不能先将换算后的 em 像素取整**；直接用 Windows `CreateFontW` 的整数高度会在部分字号得到不同的结果。

两种字体各六档的行框预测全部等于游戏 `string_height` 实测值，预测基线也全部等于运行时平底 `H` 字形 cell 的底部。见 [原始字体与运行度量](../research/evidence/font-baseline-metrics-2026-12-04.json)。这不是只按一个字的可见底边目测位移。

仅看原始字体还不足以区分 hhea 和 Windows clipping 字段，因为它们恰好数值相同。因此还在仓库外生成了三份只改元数据的 Noto 实验字体，以字号 33 在游戏里测量：只改 `usWinAscent/Descent`，高度/基线仍为 `64/52`；只改 hhea 为 `1500/-500/lineGap 200`，变为 `97/66`；设置 USE_TYPO_METRICS 并将 typo 改为 `900/-300/lineGap 100`，变为 `57/40`。这组控制实验确认了表的选择和 lineGap 的贡献。Windows clipping 度量不参与这里的行框计算；实验字体没有进入仓库或发布包。

生成的 `font_vertical` 为：

| 档位 | 基线位移 | 原版逻辑行框 |
| --- | ---: | ---: |
| 0 | -2 | 19 |
| 1 | -1.75 | 22 |
| 2 | -2 | 27 |
| 3 | -3.5 | 40 |
| 4 | -4.25 | 53 |
| 5 | -8.75 | 100 |

`font_offset.x/y` 继续表示原版布局锚点和人工调整；字体自身的补偿单独放入 `font_vertical`，在最终绘制时只应用一次，不依赖每个调用者是否已加语言偏移。字号及四倍字形缓存保持原值。

## linebreak 高度

需要区分三种数值：

- 原生字体 cell 高度，包含字体声明的上升部和下降部。
- 未显式指定行距时的逻辑行框，本实现恢复为原版 cell 高度。
- 游戏配置的 `linebreak_height`，是显式的基线步进，属于界面设计。

生成器保留参考界面的显式基线步进，并用新字体的 CJK 字面框、`H/x/0/g/水` 的上下边界计算安全墨迹高度：

```text
safe_ink_height = ceil((ink_top - ink_bottom) / unitsPerEm
                       × raster_size × font_dpi / 72 × font_scale)
linebreak_height = max(reference_linebreak_height, safe_ink_height)
```

当前 Noto 六档均能安全装入原版行框和步进，因此显式步进仍为 `18,20,23,32,41,73`。这次没有为了改变数字而缩短行距；保留这些值，才能保持原版各行的基线位置。更换字形特别高或下伸特别深的字体时，工具会扩大必要的默认行框和显式行距，此时优先避免重叠，不能再保证每一行都停在原版位置。安全包络并不保证覆盖所有罕见组合附加符号。

## 绘制与测量同步

八种绘制包装统一进入 `bf_draw_text_ext_transformed_color`。默认行距改为原版逻辑行框，再除以字体缩放后交给原生 API；显式行距及换行宽度也同样转换。基线位移随调用者的 y 缩放和旋转一起变换。

一个实测细节：带变换/颜色的扩展绘字中，显式 `sep` 也决定垂直对齐行框，包括最后一行。统一使用正确的 sep 后，不能再叠加一次字体 cell 高度差补偿，否则会向上过冲。但普通 `draw_text_ext` 对最后一行使用字体 cell，高度为 `cell+(n-1)×sep`；它的包装额外补偿 `(sep-reference_cell)×valign/2`，才能与公共绘制入口一致。官方 [`draw_text_ext`](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Drawing/Text/draw_text_ext.htm) 与 [带变换和颜色的扩展绘字](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Drawing/Text/draw_text_ext_transformed_colour.htm) 说明了 sep、宽度和变换参数；最后一行的差异来自本机实验。

另一方面，`string_height_ext` 的结果仍包含最后一行的原生 cell。测量包装把这个 cell 换成原版逻辑行框。否则绘制基线虽然对齐，布局和裁剪仍可能采用另一套高度。

## Windows 验证

测试副本和完整截图位于仓库外 `%TEMP%/better-fonts-baseline-20261204-195721`。使用临时游戏内驱动操作真实字体、语言和页面；它不进入发布包。桌面 native pipe 仍不可用，截图由引擎 `screen_save` 生成。

必要编译和运行摘录见 [基线运行证据](../research/evidence/windows-font-baseline-runtime-2026-12-04.txt)，逐项度量与像素结果见 [结构化证据](../research/evidence/font-baseline-metrics-2026-12-04.json)。完整测试驱动移除后，另做了仅含启动跳过/菜单截图钩子的启动复核，菜单正常显示并自动正常退出。正式安装目录已重新构建，确认不含这些钩子、测试 helper 或实验字体路径。测试前的 22 个本地玩家文件已恢复并逐项核对 SHA-256；不声称回滚游戏自动保存产生的云端历史。

已验证：

- 六档单行样本 × 顶/中/底对齐，共 18 个位置：1080p 截图中，原版白色 H 与替换字体青色 H 的基线底边差均为 **0 像素**。
- 六档单行、默认两行、显式行距两行：18 组高度测量均与原版一致。
- 八种绘制入口 × 三种对齐的两行 H 样本，共 24 组：包含颜色、25 度旋转和 1.25 倍纵向缩放，沿文字局部垂直轴测得最大差为 1 输出像素，属于栅格量化范围。
- 实际中文主菜单和地堡 NPC/地点名称正常显示。
- Python 回归测试覆盖 12 个原始字体行框/基线、三种控制字体的表选择和 lineGap、同字体替换不变、过高字形的行距保护及非法字号/DPI。

`font_get_info` 虽然提供 ascender 信息，但本机动态字体的 `ascender`、`ascenderOffset` 均返回 0，不能把它们当作有效数据直接相减。API 定义见 [font_get_info](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_get_info.htm)。

新增 helper 时，把更多函数继续塞入已有游戏根曾触发 UI `_rootStack` 静态初始化故障。改为由 `CodeImportGroup.QueueReplace` 创建独立 `gml_GlobalScript_better_fonts` 后恢复启动。它的创建和全局初始化注册由 loader 库负责；不会再让 helper 数量改变已有根的函数布局。只对这次实际输入确认结果，不将其推断为所有静态初始化故障的通用原因。

以上不代表已验收全部 tooltip、对话页面、tips、字体组合、mod 刷新或其他平台。完整游戏数据、字体 atlas、临时启动适配和玩家文件均不进入仓库。
