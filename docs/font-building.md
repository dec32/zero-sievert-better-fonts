# Python 字体配方

根目录 [font_recipe.py](../font_recipe.py) 是默认候选的完整构造脚本，当前仍为狮尾圆体 Regular + Titillium Web 400。来源 URL、地区文件选择及候选需要的处理步骤都写在普通 Python 中；不维护字体来源 JSON、依赖锁文件或声明式操作语言。使用根目录 `.venv/` 与 `requirements.txt`，生产工具不依赖研究环境或 FontForge。

## 构建与替换候选

在仓库根目录运行，首次按[环境准备](font-configuration.md#准备依赖)执行 `just setup`：

```powershell
.venv/Scripts/python.exe font_recipe.py
.venv/Scripts/python.exe tools/build_fonts.py --region sc
.venv/Scripts/python.exe tools/build_fonts.py --recipe .cache/candidates/other.py --output .cache/candidates/other-fonts
```

[tools/build_fonts.py](../tools/build_fonts.py) 只执行 Python 配方并校验返回的字体。默认输出 `.cache/fonts/recipes/font_recipe/`；其他脚本默认使用自己的文件名作为缓存目录，也可以显式 `--output`。`--region` 可重复使用，默认请求 `sc/tc/jp`；`--refresh` 传入配方，由配方决定如何重新取得输入。

配方只有一个约定：

```python
def build(output_dir, regions, refresh):
    # 取得原料、选择成员、处理格式、修正或合并，然后返回成品。
    return {region: final_font_path for region in regions}
```

键必须恰好包含所请求的地区；值是可读取的独立静态 TTF/OTF 路径。多个地区可以指向同一文件。缺少某地区版本时，在配方中明确选择复用哪个现有版本；复用不会创造另一套地区字形。没有西文替换需求时直接返回底本或复制底本，不必提供 `lgc`。语言与度量策略继续采用[固定规则](font-configuration.md)，即使省略西文合并，西文界面仍从实际成品计算 lgc metric。

脚本可以自由使用 FontTools、其他 Python 库或外部程序；没有强制的步骤对象或处理后端。修改默认脚本即可替换正式候选；测试其他脚本时可以使用独立目录，不必覆盖默认配方或发行包：

```powershell
.venv/Scripts/python.exe tools/build.py --recipe .cache/candidates/other.py --output .cache/candidates/other-package
```

发行构建一次取得三个地区的成品，再计算 `sc_cjk`、`jp_cjk`、`tc_cjk`、`tc_lgc` 四组结果。字体复制到 `mods/BetterFonts/fonts/<成品文件名>`，共用字体只打包一次；不同内容的成品使用不同文件名。字号、基线与行距始终根据最终成品重新计算。

## 可复用的处理函数

[tools/fonts.py](../tools/fonts.py) 提供普通文件取得功能；[tools/font_processing.py](../tools/font_processing.py) 提供字体准备、合并和验证。配方可以按需组合，也可以直接操作 FontTools 对象。

| 函数 | 用途 |
| --- | --- |
| `fetch(url, refresh=False)` | 取得任意原料，包括 ZIP、tar、TTF、OTF、TTC；不把下载结果预先限定成某种字体 |
| `download_font(url, member=None, refresh=False)` | 当前配方使用的快捷入口，取得并验证可独立读取的字体；压缩包按 URL 共享缓存 |
| `prepare_font(path, member=None, face=None, axes=None, truetype=False, upem=None, drop_hints=False)` | 从压缩包或集合选择字体、固定可变轴，并按需转换轮廓、UPM 或移除 TrueType 指令 |
| `build_font(base, output, overlay=None, region="candidate", recipe=None)` | 无 overlay 时原样复制底本；有 overlay 时合并互斥 cmap 并验证字形归属，生成缓存报告 |

例如，从同一个包的集合中选取一个字体，让三个地区共用，而且不替换西文：

```python
from pathlib import Path
from tools.fonts import fetch
from tools.font_processing import prepare_font, build_font


def build(output_dir, regions, refresh):
    archive = fetch("https://example.org/family.zip", refresh=refresh)
    base = prepare_font(archive, member="fonts/Family.ttc", face="FamilyTC-Regular")
    font = build_font(base, output_dir / ("candidate" + base.suffix), recipe=Path(__file__))
    return {region: font for region in regions}
```

`member` 是区分大小写的精确包内路径，使用 `/`。内置 ZIP 与 tar/gz/bz2/xz 读取只在内存中取得所选成员，不释放包内路径到磁盘；其他编码可以由配方调用相应工具处理。`face` 支持从零开始的索引或精确 PostScript 名称；多成员集合未指定时会列出成员并报错。可变字体的 `axes` 指定需要的坐标，其余轴固定在默认值；未知轴或越界值报错。

`prepare_font` 默认保留轮廓种类。显式 `truetype=True` 才把 CFF 三次曲线近似为 glyf 二次曲线，误差参数为原 UPM/1000，不转移 PostScript hinting；转换并不保证和原始字体逐像素一致。`upem` 换算同时处理轮廓和度量，不做视觉字面匹配；有 TrueType 字形指令的字体须明确 `drop_hints=True` 后才能换算 UPM。准备后的实际字体另行用于字号计算。

当前共享合并函数要求静态 glyf、相同 UPM，拒绝静默丢失 overlay 的字形指令。overlay 的全部 cmap 优先，底本提供其余字符；若候选 overlay 带有不想替换的汉字、标点或其他字符，应在 Python 中先裁剪，再合并。不同格式或其他算法也可以由配方自行处理，最终接口仍然只是地区到成品的映射。

## 缓存与验证

网络输入及生成文件留在忽略的 `.cache/`，不提交依赖或二进制字体。信任来源 URL 的稳定性，不维护预设 SHA-256；原料取得方式由脚本决定，同一压缩包可以先 `fetch` 一次再选取多个成员。

`prepare_font` 成品按内容缓存在 `.cache/fonts/prepared/`。`build_font` 根据实际输入、配方代码、处理代码、FontTools 版本与地区决定缓存键，命中时核对成品内容。普通码位及 variation sequence 的轮廓、hmtx、字形指令、CVT 和复合引用验证通过后，才替换成功成品和报告。无 overlay 的分支按字节保留底本。处理后验证针对准备后的输入，不能据此声称之前的格式转换无损。

每份 `build_font` 成品旁的同名 JSON 记录输入版本、内容指纹与验证范围；构建器另生成 `build.json`，记录本次配方与实际地区路径。这些都是生成报告，不是源配置。完整发行包仍先在 staging 中完成再替换成功版本；配方自己执行的额外操作遵循普通 Python 语义。

## 检查候选

在研究环境运行现有检查器，它从 `build.json` 读取实际成品，支持多个地区共用同一文件：

```powershell
research/.venv/Scripts/python.exe research/tools/inspect_merged_fonts.py --font-dir .cache/fonts/recipes/font_recipe
research/.venv/Scripts/python.exe research/tools/inspect_merged_fonts.py --font-dir .cache/candidates/other-fonts --output .cache/candidates/other-preview/report.json
```

检查原版中英文 CSV 覆盖、六档 cjk 度量，生成简繁日与西文混排样张。存在可识别的构建报告时，还在 12、16、32 em 像素对完整归属某一输入的样本进行 FreeType/HarfBuzz 对照；跨来源或未覆盖的样本单独记录，不当作源字体一致性检查通过。样张使用实际成品，等 em，Pillow BASIC 四倍栅格化后缩小，不是游戏截图。研究环境及 Pillow 不参与正式构建。

原狮尾 / Titillium 的[离线检查](../research/evidence/merged-swei-titillium-2026-12-06.json)、[SC 字号换算](font-metrics.md#缝合字体的定标边界)与[地区选择实机证据](../research/evidence/fixed-language-policy-2026-12-06.json)仍只支持各自记录的输入与范围。新配方不会自动继承旧候选的实机验收；完整 NPC、PDA、tooltip 与小字视觉仍需后续确认。
