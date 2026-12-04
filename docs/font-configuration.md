# 字体配置与离线度量操作

本页说明如何生成配置及导出度量报告。字段和算法见 [字体度量模型](font-metrics.md)，当前支持与验收范围见 [项目状态](status.md)。以下命令从仓库根目录执行。

## 准备依赖

生成配置和离线报告都需要 FontTools：

```powershell
python -m pip install --target .cache/font-research fonttools==4.69.1
```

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
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
python research/tools/analyze_font_metrics.py --raster-scale 4 --output "$env:TEMP\font-standard-report.json"
```

报告是离线估计，不会启动游戏或修改生产配置。验证方法见 [开发验证流程](development.md)，已完成范围见 [项目状态](status.md)。
