# 字体尺寸、基线与标准化配置

这份文档定义字体配置生成器使用的度量方法。当前方法以 OpenType 的字体度量为基础，优先使用 ICF，缺少 ICF 时使用固定的 CJK 轮廓集合估计字面框。结果仍需通过 GameMaker 实机验证。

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

`H`、`x`、`0`、`g` 和 `水` 都必须存在。缺少其中任意一个字符时，工具停止生成，避免用缺字方框参与估计。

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

生产配置使用这些度量的加权几何平均值，权重固定写在 `tools/font_metrics.py`：

| 度量 | 权重 |
| --- | ---: |
| CJK 字面框高度 | 0.35 |
| `水` 的 advance | 0.25 |
| `H` 的 cap height | 0.15 |
| `x` 的 x-height | 0.10 |
| `0` 的 advance | 0.10 |
| `g` 的下伸部 | 0.05 |

CJK 字面框高度和 `水` 的 advance 占主要权重，因为当前目标是中文 UI。Latin 度量用于保持混合文本的比例和基线关系。

六档参考字号来自默认语言的 `languages.json`。每档独立计算一个连续字号，再四舍五入为 GameMaker 使用的逻辑字号。生成器同时在研究报告中保存每个标准度量给出的候选字号，方便检查某类度量是否明显偏离。

当前 `font_sizes` 表示逻辑字号。它描述目标布局中的字号，供配置校验、报告和后续计算使用。

当前使用本机游戏目录中的 `chinese_simplified/silver.ttf` 和仓库中的 Noto Sans SC 生成的六档逻辑字号为：

```text
font_sizes        = [8, 10, 11, 17, 23, 43]
font_raster_sizes = [32, 40, 44, 68, 92, 172]
font_scale        = [0.25, 0.25, 0.25, 0.25, 0.25, 0.25]
```

这组结果已经写入 `mod/config.json`。它是标准度量得到的离线初值，仍需 Windows GameMaker 实机校准。

## 高分辨率建字形

字号估计完成后，工具应用独立的栅格化倍率：

```text
font_raster_size = round(font_size × raster_scale)
font_scale = 1 / raster_scale
```

默认 `raster_scale` 为 4，因此 `font_raster_sizes` 是实际传给 `font_add` 的字号，`font_scale` 负责将绘制和测量恢复到逻辑尺寸。

四倍建字形提高字体纹理中的采样分辨率。它不改变标准度量计算，也不能单独证明最终 GUI、surface、过滤或描边效果已经通过验收。

## 偏移和行距

`font_offset.x` 和 `linebreak_height` 沿用参考语言配置。`--alignment reference` 默认沿用参考语言的 y 偏移。

使用 `--alignment top`、`middle` 或 `bottom` 时，工具根据参考字体和候选字体的 CJK 字面框对应边界计算 y 偏移：

- `top` 对齐字面框顶部。
- `middle` 对齐字面框中心。
- `bottom` 对齐字面框底部。

这里的 y 偏移仍然是游戏锚点偏移，不是字体自身的 baseline 字段。行距没有从 hhea、OS/2 或 CJK 字面框自动推导，继续使用参考语言的 `linebreak_height`。

## 生成配置

```powershell
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
python tools/generate_font_config.py
```

工具默认读取：

- 参考语言 `chinese_simplified`。
- 当前 `mod/config.json` 中的目标 `language_id`。
- `mod/font/NotoSansSC-Regular.ttf`。
- 四倍建字形。
- 参考语言的 y 偏移和行距。

可用参数：

```text
--font
--reference-language
--language-id
--raster-scale
--alignment
--output
--no-antialias
```

`tools/build.py` 只验证和打包当前配置，不会自动重新生成字号。需要保留候选配置时，可以使用 `--output` 写入临时 JSON。

## 研究报告

研究工具使用同一套标准度量实现，并输出每个字体的：

- `units_per_em`。
- BASE ICF 来源或 CJK 回退字符集合。
- `H`、`x`、`0`、`g`、`水` 的轮廓和 advance。
- 归一化度量。
- 每个六档字号的连续估计、四舍五入结果和各度量独立结果。
- 不同字面框对齐方式下的偏移候选。

```powershell
python -m pip install --target .cache/font-research fonttools==4.69.1
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
python research/tools/analyze_font_metrics.py --output "$env:TEMP\font-standard-report.json"
```

报告是离线估计。GameMaker 的 `font_add`、`font_get_info`、`string_width`、`string_height` 和最终 surface 仍需在 Windows 实机中校准。校准结果应更新生产配置和验证文档。

## 证据边界

字体标准度量可以给出可解释、可复现的字号初值。它不能预测所有文本场景的最终清晰度。GUI 尺寸、surface 合成、纹理过滤、描边、像素落点和具体文本路径需要单独验收。
