# 字体声明与生成配置

`src/config.json` 只声明项目需要的字体和语言，不保存字号、偏移或行距：

```json
{
  "languages": {
    "chinese_simplified_modded": {
      "family": "Noto Sans SC"
    }
  }
}
```

语言键当前是游戏中的精确 ID。字体可声明 `family`、`weight`、`style`，后两项默认为 `400`、`normal`；未声明的语言保留原版行为。字体来源固定为 Fontsource，不需要 provider 或 lock 文件。正则语言规则属于后续工作，当前不接受正则键。

## 准备依赖

构建和离线报告都需要 FontTools：

```powershell
python -m pip install --target .cache/font-research fonttools==4.69.1
```

## 自动下载与缓存

构建会自动从 Fontsource 下载缺失字体；也可以先运行不依赖游戏目录的命令：

```powershell
python tools/fonts.py
```

工具通过 [Fontsource Registry](https://api.fontsource.org/v1/registry/families/noto-sans-sc) 查找完整原始 TTF，用平台给出的 SHA-256 校验文件。不会取默认 Latin 子集，也不会下载整套 Web 字体 ZIP。可变字体由现有 FontTools 固定到指定字重，其他轴使用原始默认值，保留源文件的全部 Unicode 映射，生成供游戏加载的静态 TTF。当前仅支持 TrueType 轮廓的 TTF，OTF 不会被静默转换或替换。

自动下载不获取许可证文件，不做许可审批；发行包只包含字体。源配置仍只有 family、weight、style。

```text
.cache/fonts/
├── sources/<Fontsource SHA-256>.ttf
└── noto-sans-sc/400-normal/
    ├── noto-sans-sc-400-normal.ttf
    └── fontsource.json
```

`fontsource.json` 是本地缓存元数据，记录源文件和输出文件哈希、字体版本、字重及 FontTools 版本，不提交到 Git，也不随发行包打包。有效缓存直接复用，不联网、不自动升级。损坏或缺失的缓存会重新解析、下载或生成；多种字重共享同一个经过校验的原始文件。下载或转换失败不会覆盖已有静态字体，构建在准备失败时保留上次成功的发行包。

如需主动升级到 Fontsource 当前源文件：

```powershell
python tools/fonts.py --refresh
just build
```

没有仓库锁文件，因此不同时间首次下载可能取得不同版本；更新后工具会重新计算配置，实机效果需按新文件验证。

## 构建与数据来源

```powershell
python tools/build.py
```

游戏目录默认从 Steam 自动定位，`--game-dir` 和 `ZS_GAME_DIR` 可覆盖。工具读取游戏目录中的 `ZS_vanilla/gamedata/languages.json` 和原版字体，只读计算，不修改游戏。目标语言存在于原版配置时直接使用其度量；否则选取最长的原版语言 ID 前缀，例如 `chinese_simplified_modded` 对应 `chinese_simplified`。没有可用参考时停止构建。

字号、四倍栅格化、基线和安全行距按 [字体度量模型](font-metrics.md) 自动计算，不提供手工微调选项。生成结果位于 `dist/gmloader/mods/better-fonts/font-config.json`，以 `languages` 保存各目标语言配置。它与源声明不是同一个文件。

发行目录：

```text
dist/gmloader/mods/
├── csx/post/better_fonts.csx
└── better-fonts/
    ├── runtime.gml
    ├── font-config.json
    └── fonts/noto-sans-sc/400-normal/
        └── noto-sans-sc-400-normal.ttf
```

CSX 和 GML 原样复制。CSX 读取生成 JSON 和 GML，通过初始化调用传入配置，不使用源码占位符。安装包不携带源声明，也不包含游戏数据。

## 单独导出计算结果

用于检查的命令不会覆盖源声明：

```powershell
python tools/generate_font_config.py --output "$env:TEMP\better-fonts-candidate.json"
```

默认按目标语言读取源声明，并自动取得对应字体。可指定 `--font` 检查本地候选，以及 `--reference-language`、`--language-id`、`--game-dir` 和 `--output`；生产计算策略固定。工具拒绝向 `src/` 写入生成配置。

## 研究报告

```powershell
python research/tools/analyze_font_metrics.py --raster-scale 4 --output "$env:TEMP\font-standard-report.json"
```

报告包含标准字符轮廓、CJK 字面框、字号估计、偏移候选与当前已构建配置。研究命令可比较不同栅格倍率和对齐方式，不会修改生产声明或游戏。验证方法见 [开发验证流程](development.md)，已完成范围见 [项目状态](status.md)。
