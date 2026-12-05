# 简繁日地区字形的存储与加载

选定的组合是狮尾圆体与 Titillium Web，理由见[字体选型](font-configuration.md#已选定的无衬线组合)。SC、TC、JP 表示同一个 Unicode 汉字在不同地区的惯用笔形；保留繁体字码位不能代替提供繁体地区字形。狮尾的地区区别见[上游说明](https://github.com/max32002/swei-gothic#readme)。

## 格式能力与 GameMaker 边界

| 技术 | 提供的能力 | 当前项目的判断 |
| --- | --- | --- |
| TTC / OTC 字体集合 | 在一个文件内包含多个字体资源，让它们共享相同的字体表和字形数据 | 符合共享数据、分别选择地区字体的目标；需要调用方选择集合成员，也需要真正重建共享字形，不能只封装三份文件 |
| OpenType `locl` | 在同一字体内，根据排版语言将默认字形替换为地区字形 | 需要排版引擎收到语言信息并执行 GSUB；当前接口没有对应控制参数 |
| 可变字体 | 按设计轴选择字重、宽度等实例，也可以设计离散替换 | 不会自动建立 SC/TC/JP 选择机制；当前接口没有设计轴参数，不作为当前方案 |

依据：[OpenType 字体集合](https://learn.microsoft.com/en-us/typography/opentype/spec/otff#font-collections)、[`locl` 定义](https://learn.microsoft.com/en-us/typography/opentype/spec/features_ko#tag-locl)、[可变字体概述](https://learn.microsoft.com/en-us/typography/opentype/spec/otvaroverview)。

本项目在 `src/runtime.gml` 中调用 `font_add(name, size, bold, italic, first, last)` 加载外部文件。[GameMaker 文档](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_add.htm)只声明 TTF/OTF 文件及上述参数，[字体 API 列表](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/Fonts.htm)未提供集合成员、排版语言、OpenType 特性或可变轴选择接口。这支持“不能依赖公开接口直接选择地区变体”的工程判断，不证明本机 runner 必然拒绝所有 TTC 文件；尚未执行 TTC、`locl` 或可变轴的游戏内探针。

## 原始字体的离线体积测量

2026-12-05 固定狮尾上游提交 `c363a1d845aa782a71b7a068b5db0aff3f83ee86`，测量 CJK SC / TC / JP 三份 Regular TTF。三份字体内部版本分别为 2.140 / 2.143 / 2.101，字符数量和整张字形表均有差异；同一仓库提交不代表三份地区文件采用完全同步的上游版本。

| 存储形式 | 字节数 | MiB |
| --- | ---: | ---: |
| 三份独立 TTF 合计 | 48,788,396 | 46.53 |
| FontTools 直接封装、共享相同整表的 TTC | 48,788,308 | 46.53 |
| 三份 TTF 的 7z 固实压缩包 | 10,902,842 | 10.40 |

直接封装 TTC 仅省 88 字节，因为三份 `glyf` 和 `loca` 表各不相同。FontTools 不会在封装时自动把这些不同的表改造成统一字形库；结果不能当作经过字形去重、索引重建后的 TTC 体积下限。压缩测试采用 7-Zip 24.09、LZMA2、64 MiB 字典、固实模式、等级 5；不等同于普通 ZIP 的结果。

证据见[测量报告](../research/evidence/regional-font-storage-2026-12-05.json)，包含下载 URL、哈希、版本和工具参数。TTC 各成员的所有原始表与输入逐项一致（排除集合存储改变的 `head.checkSumAdjustment`）；压缩包完整性检查及逐文件解压 SHA-256 均通过。没有加入 Titillium Web、裁剪字符或验证游戏加载。

## 后续实现方向

优先让加载器负责地区版本的选择和资源准备，GameMaker 继续读取普通静态 TTF：发行资源保存压缩数据或共享字形与地区映射，加载前按语言解包或重建相应 TTF。缓存策略应避免无意长期保留三份生成文件；选择地区字体时保留原始文本及 Unicode 码位。

现有压缩实验的保守估算是：10.40 MiB 压缩包加一份约 15.5 MiB 的活动地区 TTF，常驻资源约 26 MiB，低于三份独立 TTF 的 46.53 MiB。该估算要求只保留一份生成缓存，不含解压临时文件、备份、Titillium 合并及字体纹理内存；语言切换后缓存的清理时机仍需实现和验证。GameMaker 的 [`zip_unzip` 文档](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/File_Handling/Encoding_And_Hashing/zip_unzip.htm)仅声明 ZIP，不能用它直接解开本次测量的 7z；需另选加载器支持的编码或提供解码能力。

进一步优化可以重建共享字形的 TTC，再由加载器抽取成员，或保存公共数据和地区差异；目前只有体积可行性证据，没有完成此类重建。按字符范围裁剪也可降低体积，但应先明确支持标准和 mod 文本边界，不能只保留当前 CSV 就宣称完整支持简繁日。

## 复现

按证据中的 URL 下载三份 TTF，并将 `inputs` 数组保存为 `.cache/font-style-study/regional-storage/inputs.json`，路径与哈希保持一致。准备 `research/requirements.txt` 环境和本机 7-Zip，在仓库根目录运行：

```powershell
research/.venv/Scripts/python.exe research/tools/measure_regional_font_storage.py --inputs .cache/font-style-study/regional-storage/inputs.json --output-dir .cache/font-style-study/regional-storage/results
```

字体、TTC、压缩包及生成报告均留在忽略的 `.cache/`，不提交二进制字体。
