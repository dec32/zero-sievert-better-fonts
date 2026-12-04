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

六档参考字号来自默认语言的 `languages.json`。每档独立计算一个连续字号。这个连续结果就是 `font_sizes` 中的理想逻辑字号记录，不参与字体创建。生成器另行将连续字号乘以栅格化倍率，再以正数四舍五入得到实际传给 `font_add` 的整数建字形字号。

当前 `font_sizes` 保留标准度量计算出的连续值。`font_raster_sizes` 保存四倍建字形后的整数值，`font_scale` 负责将绘制和测量恢复到逻辑尺寸。配置校验只要求三组数组长度匹配、数值有效，并不要求它们之间做反向等式约束。

当前使用本机游戏目录中的 `chinese_simplified/silver.ttf` 和仓库中的 Noto Sans SC 生成的六档配置为：

```text
continuous estimate = [8.2409, 9.5088, 11.4105, 17.1158, 22.8211, 43.1064]
font_sizes          = [8.2409, 9.5088, 11.4105, 17.1158, 22.8211, 43.1064]
font_raster_sizes   = [33, 38, 46, 68, 91, 172]
font_scale          = [0.25, 0.25, 0.25, 0.25, 0.25, 0.25]
```

这组结果已经写入 `mod/config.json`。其中 `font_sizes` 是可读的理想尺寸记录，`font_raster_sizes` 才是字体构建使用的字号。它仍是标准度量得到的离线初值，需通过 Windows GameMaker 实机校准。

## 高分辨率建字形

字号估计完成后，工具应用独立的栅格化倍率，并在栅格化阶段进行量化：

```text
continuous_size = standard-metric estimate
font_size = continuous_size  # retained as the ideal logical-size record
raster_size = round_half_up(continuous_size × raster_scale)
font_raster_size = raster_size
font_scale = 1 / raster_scale
```

默认 `raster_scale` 为 4，因此 `font_raster_sizes` 是实际传给 `font_add` 的整数字号，`font_sizes` 保留标准度量得到的连续理想值，`font_scale` 负责将绘制和测量恢复到逻辑尺寸。这里的四舍五入使用 `floor(value + 0.5)`，避免 Python 内置 `round()` 在 .5 时采用银行家舍入。

GameMaker 官方文档将 `font_add` 的 `size` 参数声明为 `Real`，并说明加载 TTF/OTF 文件时单位是像素。文档没有规定小数像素的内部处理方式，也没有说明 runner 会截断、四舍五入或保留小数。详见 [`font_add` 官方文档](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_add.htm)

ZERO Sievert 使用的 runner 字符串包含 `FreeType :: error ... Unable to set font pixel size`。这证明运行时的文件字体路径使用了 FreeType 的像素字号设置流程，但仓库中没有 runner 实现，无法从该字符串确定 GameMaker 在调用 FreeType 前采用的量化规则。`font_get_size` 官方文档也只说明它返回字号信息，没有说明它返回请求值还是内部栅格化值。详见 [`font_get_size` 官方文档](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_get_size.htm)

因此当前方案主动把栅格字号量化放到可控的离线生成器中。四倍建字形让实际字体纹理获得更高采样分辨率，`font_sizes` 同时保留未经量化的理想值，方便人工比较和后续调试。

四倍建字形提高字体纹理中的采样分辨率。它不改变标准度量计算，也不能单独证明最终 GUI、surface、过滤或描边效果已经通过验收。

## 偏移和行距

原版基线和行框的自动计算与实机结果见 [基线与行距校准](font-baseline.md)。生成器新增 `font_vertical`，按 USE_TYPO_METRICS 选择 OS/2 typo 或 hhea 度量，计算每档字体基线补偿和原版逻辑行框；所有绘制和高度测量包装同步使用这组参数。

`font_offset.x/y` 表示游戏布局锚点；`--alignment reference` 默认沿用参考语言的锚点偏移。字体基线补偿在绘制时另行应用一次。

使用 `--alignment top`、`middle` 或 `bottom` 时，工具根据参考字体和候选字体的 CJK 字面框对应边界计算 y 偏移：

- `top` 对齐字面框顶部。
- `middle` 对齐字面框中心。
- `bottom` 对齐字面框底部。

这些选项是额外的字面框设计调整，不代替 `font_vertical` 的字体基线校正。`linebreak_height` 取参考界面的基线步进与新字体安全墨迹高度的较大值；当前字体可安全使用原版六档步进。未显式指定 sep 时，使用从原版字体数据算出的逻辑行框，以保留原版的多行基线位置。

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
- 参考语言的布局锚点、基线和行框，并计算新字体的安全显式行距。

可用参数：

```text
--font
--reference-language
--language-id
--raster-scale
--font-dpi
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
- 每个六档字号的连续理想值、整数栅格字号和实际缩放后的字号等结果。
- 不同字面框对齐方式下的偏移候选。

```powershell
python -m pip install --target .cache/font-research fonttools==4.69.1
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
python research/tools/analyze_font_metrics.py --raster-scale 4 --output "$env:TEMP\font-standard-report.json"
```

报告是离线估计。当前配置已通过 Windows 六档建字形、基本测量框、菜单和地堡名称检查，见 [实机验证](windows-sizing-test.md)；本轮没有调整生成的六档参数。复杂换行、所有对话和 surface 场景仍需继续校准。

## 证据边界

字体标准度量可以给出可解释、可复现的字号初值。它不能预测所有文本场景的最终清晰度。GUI 尺寸、surface 合成、纹理过滤、描边、像素落点和具体文本路径需要单独验收。
