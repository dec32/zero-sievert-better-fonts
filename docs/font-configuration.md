# 字体声明与生成配置

`src/config.json` 声明语言匹配规则、字体及度量策略，不保存字号、偏移或行距：

```json
{
  "languages": {
    "chinese_simplified": {
      "family": "Noto Sans SC",
      "metrics": "cjk"
    },
    "english": {
      "family": "Inter",
      "metrics": "lgc"
    }
  }
}
```

`languages` 的键使用 ASCII 正则语法，对游戏中的实际语言 ID 做区分大小写的搜索，只要部分匹配就命中。默认规则覆盖任何包含 `chinese_simplified` 或 `english` 的 ID，例如 `chinese_simplified_modded`、`mod_english_translation`。未知命名方式需显式调整规则，不根据显示名称猜测语言；空 ID 或未匹配的语言保留原版行为。

每条规则声明 `family`、可选的 `weight`/`style`（默认为 `400`/`normal`），以及 `metrics`。度量策略当前支持 `cjk` 和 `lgc`（当前分别验证中文与英文），命名范围与度量区别见 [字体度量](font-metrics.md)。字体来源固定为 Fontsource，不需要 provider 或 lock 文件。

### 正则匹配范围与冲突

支持 ASCII 字面字符、`.`、字符类与范围、否定字符类、分组与非捕获分组、`|`、`?`、`*`、`+`，以及 ASCII `\d`/`\w`/`\s` 和对应大写反集。用 `^` 限定开头、`$` 限定结尾；例如 `^english$` 只匹配完整 ID（`$` 也遵循 Python 在末尾换行之前匹配的规则）。边界在各自分支内生效，`^a|b$` 表示以 a 开头或以 b 结尾；`\^`、`\$` 匹配字面符号。暂不支持 Unicode ID、内联标志、回溯引用、前后查找、计数重复或惰性量词；无效或不支持的语法在构建时明确报错，不静默退化为字面匹配。

仅以 `^`、`$` 包围的固定 ID（ASCII 字母、数字、下划线或连字符，例如 `^english_special$`）视为精确覆盖，优先于一般正则。普通 `english_special` 仍为搜索规则。构建时检查原版语言表中的实际 ID，若多条规则命中且没有精确覆盖则报错；不拒绝仅在假想 ID 上可能发生的重叠。运行时遇到此类冲突会记录规则与 ID，并缓存未命中结果、保留原版字体。规则不以文件顺序决定优先级。

[规则编译器](../tools/language_rules.py) 将表达式编译为 DFA 状态和字符范围表，随生成配置传给 GML；运行时只执行匹配表，不调用 Python 或依赖外部正则扩展。两个语言构建入口都会扫描当前已注册的语言条目，因此启动后才由 mod 注册的新 ID 也能匹配；同一 ID 的规则查询结果在运行时缓存。

## 准备依赖

构建与测试使用根目录的 `.venv/`，依赖版本由根目录 `requirements.txt` 声明。首次使用在仓库根目录运行 `just setup`，或在 Windows 执行：

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

下方命令显式使用虚拟环境的 Python，不需要激活环境。其他平台对应 `.venv/bin/python`；Windows shader 构建仍仅支持 Windows。当前实际使用的第三方依赖只有 FontTools；研究环境独立放在 `research/.venv/`，由 `research/requirements.txt` 声明依赖；在 `research/` 内运行 `just setup` 准备，不与构建环境共享。

## 自动下载与缓存

构建会自动从 Fontsource 下载缺失字体；也可以先运行不依赖游戏目录的命令：

```powershell
.venv/Scripts/python.exe tools/fonts.py
```

工具通过 [Fontsource Registry](https://api.fontsource.org/v1/registry/families/noto-sans-sc) 查找完整原始 TTF，用平台给出的 SHA-256 校验文件。不会取默认 Latin 子集，也不会下载整套 Web 字体 ZIP。可变字体由现有 FontTools 固定到指定字重，其他轴使用原始默认值，保留源文件的全部 Unicode 映射，生成供游戏加载的静态 TTF。当前仅支持 TrueType 轮廓的 TTF，OTF 不会被静默转换或替换。

自动下载不获取许可证文件，不做许可审批；发行包包含字体资源。传给字体下载器的声明仍只有 family、weight、style，匹配与度量字段由构建器处理。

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
.venv/Scripts/python.exe tools/fonts.py --refresh
just build
```

没有仓库锁文件，因此不同时间首次下载可能取得不同版本；更新后工具会重新计算配置，实机效果需按新文件验证。

## 构建与数据来源

```powershell
.venv/Scripts/python.exe tools/build.py
```

游戏目录默认从 Steam 自动定位，`--game-dir` 和 `ZS_GAME_DIR` 可覆盖。工具读取游戏目录中的 `ZS_vanilla/gamedata/languages.json` 和原版字体，只读计算，不修改游戏。所有规则统一使用原版 `english` 条目的 Silver 字体、六档字号及偏移作为布局基准，不提供逐语言参考配置。当前原版各语言的字号及偏移相同，中英文 Silver 文件内容一致；俄语 Silver 文件不同，但当前采用的拉丁采样与行框度量一致。布局基准不会替换实际匹配语言的 ID、CSV 或显示名。

逻辑字号、绘制字号、基线和安全行距按 [字体度量模型](font-metrics.md) 自动计算，不提供手工微调选项。生成结果位于 `dist/better-fonts/mods/BetterFonts/font-config.json`，以 `languages` 保存各目标语言配置。它与源声明不是同一个文件。

生成配置继续使用标准 JSON。构建包和单独导出共用 [排版函数](../tools/json_format.py)：外层对象保留两空格缩进，短数组和仅含标量的小对象尽量单行；长标量数组按约 120 字符行宽分组，复杂数组逐项展开。字符串和数值保持标准 JSON 编码，不拆分、不截断或降低精度；排版只改变空白。

构建还生成 `dist/better-fonts.zip`，ZIP 顶层为并列的 `INSTALL.md` 与 `mods/`，与下列目录的文件一致。玩家安装及 GMLoader 依赖说明见 [安装说明](../INSTALL.md)。

发行目录：

```text
dist/better-fonts/
├── INSTALL.md
└── mods/
    ├── csx/post/better_fonts.csx
    └── BetterFonts/
        ├── runtime.gml
        ├── font-config.json
        ├── outline.bin
        └── fonts/
            ├── noto-sans-sc/400-normal/noto-sans-sc-400-normal.ttf
            └── inter/400-normal/inter-400-normal.ttf
```

CSX 和 GML 原样复制。CSX 读取生成 JSON 和 GML，通过初始化调用传入配置，不使用源码占位符。安装包不携带源声明，也不包含游戏数据。

## 单独导出计算结果

用于检查的命令不会覆盖源声明：

```powershell
.venv/Scripts/python.exe tools/generate_font_config.py --output "$env:TEMP\better-fonts-candidate.json"
```

默认按 `--language-id` 匹配源规则，取得字体与度量策略。可指定 `--font` 检查本地候选，仍采用该规则的度量策略和统一 Silver 基准；另支持 `--game-dir` 和 `--output`。例如 `--language-id english_custom` 使用英文规则与 `lgc` 度量。工具拒绝向 `src/` 写入生成配置。

## 研究报告

```powershell
research/.venv/Scripts/python.exe research/tools/analyze_font_metrics.py --raster-scale 4 --output "$env:TEMP\font-standard-report.json"
```

报告包含标准字符轮廓、CJK 字面框、字号估计、偏移候选与当前已构建配置。研究命令可比较不同栅格倍率和对齐方式，不会修改生产声明或游戏。验证方法见 [开发验证流程](build-install-and-test.md)，已完成范围见 [项目状态](project-status.md)。

## 已选定的无衬线组合

用户查看混排样张后，选定[狮尾圆体（Swei Gothic）](https://github.com/max32002/swei-gothic)搭配 [Titillium Web](https://github.com/google/fonts/tree/main/ofl/titilliumweb) 作为后续字体方案。汉字由方正骨架圆角化，保留中宫开阔、方正略胖的感觉；西文则以较方的曲线结构和略窄的比例带出技术感。两者从相反方向接近相似的圆润程度，同时保留陌生感，更符合游戏战术、末日、粗粝而略带卡通的美术方向。

比较样本采用狮尾 Regular / Titillium Web 400；选择针对非像素无衬线正文，仍要求小字号下笔画不过粗。后续需保留简体、繁体和日文的地区字形，匹配中西文字高、基线与标点。这是用户确认的视觉选型结论，尚未生成合并字体、替换生产配置或完成游戏内验收。

## 非像素无衬线候选

当前默认配置仍为 Noto Sans SC / Inter，后续视觉方案已选定狮尾圆体 / Titillium Web，理由见上节。以下保留 2026-12-05 的候选比较与覆盖证据，其他西文仅作为参照；先前的候选优先级不再代表当前选择。继续保留“中宫开阔、方正略胖、笔画不粗、适合极小字号正文”的要求。这里的“胖”来自结构与圆角，不把大字面、加粗或标题装饰性作为目标。风格评价不是实机验收，也没有将字体字面框度量当作中宫大小的量化结果。

| 英文候选与试用字重 | 选型判断 |
| --- | --- |
| [Play](https://github.com/google/fonts/tree/main/ofl/play)，400 | 比较参照；作者明确以同时具有方和圆特征的 O 构造整套字母；开阔内白和较大 x-height，实际混排较均衡 |
| [Saira](https://github.com/Omnibus-Type/Saira)，400、常规宽度 | 比较参照；方形内白和圆弧连接更明显。常规宽度较早期 Semi Condensed 样本更适合观察与方块汉字的共同轮廓 |
| [Exo 2](https://github.com/googlefonts/Exo-2.0)，400 | 比较参照；方形轮廓较柔和，偏正文设计；异质感较克制 |
| [Aldrich](https://github.com/google/fonts/tree/main/ofl/aldrich)，400 | 方化更明显，小写和数字也有圆角矩形特征；样本更宽、更有个性，需检查正文节奏 |
| [Monda](https://github.com/googlefonts/mondaFont)，400 | 正文备选；方化较弱、风格更克制 |
| [Titillium Web](https://github.com/google/fonts/tree/main/ofl/titilliumweb)，400 | 已选定的西文；用户确认与狮尾圆体的混排组合，较窄、有技术感，后续仍需匹配中西比例 |
| [Michroma](https://github.com/googlefonts/Michroma-font)，400 | rounded-square / Eurostile 方向的造型参照；轮廓明确但较宽，暂不作为小字号整段正文首选 |

本轮关注 `o/c/e/a/s` 的圆弧是否出现平直段、圆角与内白是否和狮尾汉字协调，不只比较笔画端头是否圆润。Michroma 的上游说明明确把自身归入 Microgramma/Eurostile 的 rounded-square 路线。早期已认可的 Chakra Petch、Rajdhani 以及其他技术风候选仍可参考[窄方证据](../research/evidence/squared-sans-candidates-2026-12-05.json)，但切角的硬朗感与圆角矩形并非同一形态。

[混排证据](../research/evidence/rounded-square-latin-2026-12-05.json)记录八个西文输入（包括 Inter 对照）、狮尾汉字文件标识和许可元数据。所有候选以 Fontsource 的完整 TrueType TTF 取得；本次比较采用 400 字重。同样的 400 数值不保证视觉粗细相等，同 em 也不保证可见字高相等。

混排样张采用狮尾 SC 汉字与候选西文分段绘制，使用共同基线和 30/18/14/12 em 像素字号，尚未调整各字体大小和粗细，也没有生成缝合字体。若后续合并，需分别确定拉丁字母、数字、标点和扩展文字的来源，并检查中西比例、基线、字幅及布局特性；SC/TC/JP 的汉字地区字形应分别保留，可替换同一套西文。所查候选和狮尾均为 OFL 1.1；发布衍生字体时应按 [OFL 修改说明](https://openfontlicense.org/ofl-faq/#3-modifying-ofl-licensed-fonts)保留来源版权和许可，并处理保留名称。当前没有执行合并或改动生产字体资源。

| 中文候选与样本 | 选型判断 | 原版中文 CSV 缺字 | 资源接入边界 |
| --- | --- | --- | --- |
| [昭源环方 / Chiron GoRound TC](https://github.com/chiron-fonts/chiron-go-round-tc)，400 | 已认可的风格基准；思源黑体香港版 → 昭源黑体 → 圆角化，并搭配 Nunito 西文 | 无，GB2312 汉字 6763/6763 | 已通过 Fontsource 完整 TrueType TTF 下载和静态化，含所查假名范围及 11172 个现代韩文音节；地区笔形仍需审视 |
| [文渊圆体 / WenYuan Rounded SC](https://github.com/takushun-wu/WenYuanFonts)，400 | 简体正文优先比较项；思源系骨架与圆角，简体地区字形和符号习惯 | 无，GB2312 汉字 6763/6763 | 官方 v1.110 TrueType 可变 TTF 固定到 400；所查假名齐全，无现代韩文音节；外部资源未接入生产下载器 |
| [霞鹜 975 圆体 / LXGW 975 Yuan SC](https://github.com/lxgw/975Yuan)，400W | 2026 年重制以昭源环方为主、文渊圆体为辅；字面缩到 97.5%、略加粗，西文搭配 Baloo 2；血缘很近，但需检查小字密度及数字风格 | 无，GB2312 汉字 6763/6763 | 官方固定提交静态 TTF，2026-07-26 发布文件（字体内版本 26.207）；只有 SC 版本，所查假名齐全，无现代韩文音节；未接入生产下载器 |
| [源泉圆体 / GenSen Rounded 2 TW](https://github.com/ButTaiwan/gensen-font)，Regular | 思源黑体 → 源起黑体 → 圆角化；TW 为现代台湾习惯，TC 为传统印刷笔形，另有 JP/PJP | 无，GB2312 汉字 6763/6763 | 本次取官方 TW Regular 的 CFF OTF，不能直接进入当前 TTF 下载链；所查假名齐全，韩文音节 2350 个，非全部现代韩文 |
| [狮尾圆体 / Swei Gothic CJK SC](https://github.com/max32002/swei-gothic)，Regular | 已认可的汉字目标底本；思源黑体加圆并“拔脚”，移除字角伸出的短笔画；更圆，但作者记录部分字可能出现不平衡 | 无；GB2312 汉字 6762/6763，缺 `巽` | 官方固定提交静态 TTF；所查假名齐全，含 11172 个现代韩文音节；有 SC/TC/JP 地区字形；未接入生产下载器 |
| [狮尾腿圆体 / Swei Gothic Leg CJK SC](https://github.com/max32002/swei-gothic-leg)，Regular | 同属思源系圆角化，保留伸脚，减少拔脚造成的悬空问题；适合和狮尾圆体并排看“口、国”等字 | 无；GB2312 汉字 6762/6763，缺 `巽` | 官方固定提交静态 TTF；所查假名齐全，含 11172 个现代韩文音节；未接入生产下载器 |
| [资源圆体 / Resource Han Rounded SC](https://github.com/CyanoHao/Resource-Han-Rounded)，Normal 350 | 思源系骨架及程序化圆角，较细字重；中日韩覆盖及小字密度的备选 | 无，GB2312 汉字 6763/6763 | 官方 v0.990 的完整 TTF 包内静态字体，所查假名齐全，含 11172 个现代韩文音节；未接入生产下载器 |

这些项目都以 OFL 1.1 开源发布。狮尾与腿圆的差别主要是是否拔脚，不代表两种完全不同的骨架。975 圆体则直接使用昭源环方与文渊圆体的字形，是这一组中与当前偏好关系特别近的项目，但作者说明其西文源字体只有较粗字重。上述四款新增样本与复用的三个对照输入，其标识、文字系统覆盖及六档计算见[思源系圆体证据](../research/evidence/source-han-rounded-2026-12-05.json)。

### 简、繁、日三套地区字形

打包格式、GameMaker 选择变体的接口边界及原始字体体积实测见[地区字形的存储与加载](font-regional-storage.md)。

如果要求同一字体家族分别提供大陆简体、繁体与日文习惯字形，当前已核实满足的是：

| 家族 | 简体地区版 | 繁体地区版 | 日文地区版 |
| --- | --- | --- | --- |
| 资源圆体 v0.990 完整 TTF 包 | `ResourceHanRoundedSC-*` | `ResourceHanRoundedTC-*`（另有 HC） | `ResourceHanRoundedJ-*` |
| 狮尾圆体 | `CJK SC/SweiGothicCJKsc-*` | `CJK TC/SweiGothicCJKtc-*` | `CJK JP/SweiGothicCJKjp-*` |
| 狮尾腿圆体 | `CJK SC/SweiGothicLegCJKsc-*` | `CJK TC/SweiGothicLegCJKtc-*` | `CJK JP/SweiGothicLegCJKjp-*` |

这是作者地区字形说明与实际发布文件清单的核对，不是三个地区文件均已完成游戏验证。前述狮尾 SC 文件的 `巽` 缺字结论也不能直接推广到未检查的 TC/JP 文件。

昭源環方只提供 TC 家族，文渊圆体与 975 圆体提供 SC；源泉圆体有 TW、TC、JP/PJP，但没有独立大陆 SC 地区版。它们可以含其他地区语言所需字符，仍不等于提供三套地区字形。若统一简繁日的视觉家族，优先比较资源圆体及狮尾腿圆体，并按语言分别选对应地区文件；不能依靠一份 SC 字体包含多种字符就自动获得日文、繁体习惯笔形。

“包含汉字”不等于“完整支持中日韩”。[幼圆方向覆盖证据](../research/evidence/youyuan-like-cjk-2026-12-05.json)分别检查 GB2312 的 6763 个汉字、平假名 `U+3041–3096`、片假名 `U+30A1–30FA` 和现代韩文音节 `U+AC00–D7A3`。这些范围的 cmap 映射不代表覆盖全部 Unicode CJK、日语全部常用汉字标准或正确地区字形。资源圆体应区分完整 TTF 与地区子集：上游明确说明 v0.990 的 TTF 各地区版包含全部字形，`CN` 子集不含韩文，不能混用结论。

寒蝉全圆体与半圆体属于小杉圆体、粉圆等路线，不属于当前优先的思源系圆角化路线。[幼圆方向证据](../research/evidence/youyuan-like-cjk-2026-12-05.json)仍保留两者的检查：原版中文无缺字且 GB2312 汉字完整，均无韩文音节，全圆体所查假名缺 `ゔゕゖヴヷヸヹヺ`，半圆体缺 `ゕゖ`。仓耳舒圆体 W02 也只作为造型参考：缺 `啰！（）：；？`，不是当前优先的开源方案。

这些思源系圆角字体与 Noto 的共同骨架很多，风格变化会比较细微。小字号下应重点检查圆角是否仍可见、复杂字内部空间、暗背景下的笔画连续性，以及现有描边是否令字显得过粗。中宫开阔不能代替实际阅读检查，也不能保证复杂字在任意小尺寸仍清楚。

已排除直接替换的样本：[粉圆 Huninn](https://github.com/justfont/Huninn)的饱满感符合部分风格要求，但面向繁体中文，本次原版简体文本缺 512 个字符；[仓耳渔阳体](https://www.zcool.com.cn/special/zcoolfonts/) W02 的视觉效果偏纤细，且缺 `啰`，不作为这轮首选。二者仍保留覆盖和度量证据。此前的滑油字、金山云技术体及窄体中文候选不再是当前中文选型重点。

原版英文 `npc.serge_nt_desya_popo` 的 `Sergeаnt Desya Popo` 混入西里尔字母 `а`（U+0430），不是拉丁字母 `a`。本轮 Inter、Play、Exo 2 覆盖原版英文 CSV 的全部非空白字符；Saira、Aldrich、Monda、Titillium Web 和 Michroma 缺该 `а`。这只是 CSV 范围检查，不代表完整拉丁、希腊、西里尔文字或翻译 mod 覆盖。旧比较中 Electrolize 还缺四条文本使用的 `…`，如重新选用需处理。

上述已检查输入通过现有 `calculate_profile` 的六档计算，并不意味着字符覆盖合格或游戏视觉通过。外部 TTF 的离线计算与静态化复用了现有函数，尚未增加配置中的本地字体入口或改动生产下载器。与幼圆的造型比较只读取本机 `SIMYOU.TTF`，保留文件标识，不分发该字体资源。

其他方向的[原始比较证据](../research/evidence/sans-style-candidates-2026-12-05.json)与[窄方比较证据](../research/evidence/squared-sans-candidates-2026-12-05.json)保留字体标识、覆盖和计算结果，后者也支持上表英文候选的离线结论。黄油体的 Fontsource 响应曾与声明 SHA-256 不符，研究样本改从固定 Google Fonts 提交取得并通过同一哈希校验，生产校验没有放宽。[得意黑](https://github.com/atelier-anchor/smiley-sans)作者不推荐正文和手机界面，本次 Fontsource 查询也未找到，未纳入度量样本。

复现比较：

```powershell
research/.venv/Scripts/python.exe -m pip install -r research/requirements.txt
research/.venv/Scripts/python.exe research/tools/compare_font_styles.py --font-list research/font-candidates/source-han-rounded.json --output-dir .cache/font-style-study/source-han-rounded --specimen-mode small-text
research/.venv/Scripts/python.exe research/tools/compare_font_styles.py --font-list research/font-candidates/rounded-square-latin.json --output-dir .cache/font-style-study/rounded-square-latin --rows-per-sheet 4 --pair-cjk .cache/font-style-study/source-han-rounded/swei.ttf
```

[比较工具](../research/tools/compare_font_styles.py)复用当前下载器和度量函数；[思源系新增候选清单](../research/font-candidates/source-han-rounded.json)声明四款字体及 Noto 对照、官方固定提交和哈希。上述命令输出 `.cache/font-style-study/source-han-rounded/report.json` 与 `cjk-comparison.png`，报告记录明确范围的文字系统覆盖。与昭源、文渊、资源的组合样张复用此前文件，标识见思源系证据。`small-text` 模式采用相同 em 像素字号 24/16/14/12，四倍栅格化后缩小，不按字面高度归一化，避免隐藏字号下的外形比例。它不模拟 GameMaker、SDF 或实际 GUI 缩放，也没有把 em 像素字号当成游戏 `font_add` 参数。下载资源与生成图片不入库。

第二条命令使用[方化西文候选](../research/font-candidates/rounded-square-latin.json)，先复用第一条命令取得的狮尾 SC TTF，再输出 `.cache/font-style-study/rounded-square-latin/report.json`、西文字形表及 `paired-comparison-1.png` / `paired-comparison-2.png`。`--pair-cjk` 的样张在 `U+0000–024F` 采用西文候选，其他字符采用指定汉字字体，使用 Pillow BASIC 独立文本段，不证明实际排版引擎、字距特性或合并 cmap 的行为。

[幼圆方向候选清单](../research/font-candidates/youyuan-like.json)使用 `--output-dir .cache/font-style-study/youyuan --specimen-mode small-text`，其中资源圆体的 7z 包还需要 `7z` 或 `7zz` 命令。

[宽松中宫候选清单](../research/font-candidates/open-counters-cjk.json)与[对应证据](../research/evidence/open-counters-cjk-2026-12-05.json)保留 400 字重文渊、资源、昭源，以及仓耳和粉圆排除项的检查。复现时使用 `--output-dir .cache/font-style-study/open-counters --specimen-mode small-text --exclude-specimen Huninn`。

英文窄方对照使用[窄方候选清单](../research/font-candidates/squared-sans.json)、`--output-dir .cache/font-style-study/squared --rows-per-sheet 5`，省略 `--font-list` 则使用原始候选。默认 `shape` 模式按中文的字面框或英文的大写高度归一化；它与小字号同 em 模式用于回答不同问题，不能混称为同一尺寸的游戏画质对比。

这些结果支持“能计算候选布局”，不证明已通过游戏字体加载、任务长文本、最小字号或描边测试。当前按语言配置单一字体：中文界面中的英文和数字也使用所选中文字体，不会自动改用英文规则的字体。

## 多字体方案与像素字体：设计结论

本节记录像素字体与用户选择功能的后续设计。当前每条语言规则仍只有一个平滑字体，生产方案使用原生字号抗锯齿 bitmap，描边独立使用四倍 SDF；尚未提供像素字体方案、字体选择菜单或选择持久化。未选定或实机验收新的像素字体。

### 配置与渲染策略

将现有的“语言 → 一个字体”扩展为“语言 → 可选方案”，每个方案同时声明字体资源与渲染模式，并生成独立的六档字号、缩放、基线和行框参数：

```text
语言 → 默认方案、允许选择的方案 ID
方案 → 字体资源、渲染模式、六档布局配置
用户选择 → 稳定的方案 ID
```

菜单可以展示“原版”“改良像素字体”“无衬线字体”等可读名称，保存使用稳定 ID。渲染模式应明确区分 `pixel` 与 `smooth`，不按字体名称或是否属于 sans 分类自动推断；像素字体也可能采用无衬线设计。最终配置字段和迁移方式需在实现时确定，上述结构不是当前可用配置。

| 处理 | 平滑字体方案 | 像素字体方案 |
| --- | --- | --- |
| 字体角色解析、六档映射、绘制与测量同步 | 共用现有入口 | 共用现有入口 |
| 基线、默认行框、显式行距与换行补偿 | 按本方案字体计算 | 同样按本方案字体计算 |
| 栅格字号与绘制缩放 | 保留当前高分辨率策略 | 按原生像素网格选择离散尺寸与缩放 |
| 建字形抗锯齿 | 开启 | 关闭 |
| 纹理过滤 | SDF 绘制时临时开启线性过滤 | 采用最近邻采样，并恢复调用者状态 |
| 描边 | 当前 SDF 连续描边 | 原版八方向描边，保留调用者的逻辑距离 |

基线和布局补偿属于字体替换的共用能力，不是平滑字体专属优化。像素模式不能绕过测量同步或直接复用 Noto 的补偿数值。[运行时](../src/runtime.gml) 的 `bf_try_draw_outline` 可以在像素模式返回 `false`，利用已保留的原版描边分支；普通文字的过滤策略也需分流，不能只关闭 SDF。

### 像素字体的尺寸与网格

[配置生成器](../tools/generate_font_config.py) 当前按连续标准度量拟合字号，再乘四量化。像素字体应先确认原生网格与适用尺寸，再从可用离散尺寸中选择接近原版布局的一档；连续拟合结果可帮助选择候选，不能作为任意缩放字形的依据。

不能统一规定像素模式使用绘制倍率 1，也不能直接沿用所有档位四倍字号加 `0.25` 缩放。最终网格同时取决于字体栅格化、局部文字缩放、GUI/相机变换和实际渲染目标，需按 [文本路径](text-rendering-paths.md) 分别验证 270p GUI、1080p UI 与世界文本。本机 TTF 字号还受已校准的 `96/72` 换算影响，字号数值不等于可见字高，见 [字体度量](font-metrics.md)。

关闭抗锯齿不能修复不合适的网格缩放。如果候选字体的原生网格无法装进原版小字号，应选择更小网格的字体，或明确接受并验证布局调整。位置对齐也只能在已确认的绘制空间中处理，不能全局对所有文本坐标取整，否则可能改变世界文字随相机移动的表现。

### 运行时选择与原版恢复

`bf_settings` 当前只按语言 ID 解析配置，需要增加方案选择；`bf_apply_font_config` 需要只应用各语言当前选中的有效方案。切换语言时检查所选方案的语言覆盖，不支持时使用该语言的默认方案。

字体切换需要完成资源、布局与状态更新，不能仅替换文件路径或全局方案 ID：

```text
预检字体资源与生成配置
→ 在安全时机应用方案并重建六档字体
→ 清理描边专用 SDF 句柄及相关缓存
→ 刷新受影响 UI 的字体引用、宽高测量、换行与布局
→ 保存成功应用的方案 ID
```

避免在绘制进行到一半时删除字体。现有控件可能保存旧句柄或布局结果，需核对刷新范围，不能仅凭公共绘制包装已更新判断切换完成。原版构建器仍负责主字体创建和删除；切换失败后的恢复路径需要实测，不能先假定它具备事务式回滚。

若提供“原版”选项，必须保存每种语言在首次被本 mod 改写前的字体路径、字号和偏移字段，切回时还原这些字段并重建字体，同时停用自定义字体的绘制和测量策略。仅令配置解析返回未命中，不会还原已经写入语言条目的值。恢复应保留翻译 mod 的 CSV、语言 ID 和显示名，并覆盖晚注册语言的情况。

### 设置菜单接入

本机现有 `mm_sidebar_settings.ui`、`mm_settings.ui` 与 `mm_settings_languages.ui` 可见分类按钮、动态设置内容及独立选择页结构，可作为“字体”入口、方案列表和中英混排预览的参考。这是对本机 UI 文件的观察，不是菜单注入已验证的证据，也不应据此整份覆盖其他 mod 修改过的设置文件。

实施前还需确认：

- 原生设置系统能否注册并持久化新增键；如不适合，使用本 mod 的独立配置文件，保持加载时机与默认值明确。
- 将切换回调接入 UI 脚本的可调用接口；新增 GML helper 本身不证明 `.ui` 已能调用它。
- 菜单注入位置、设置键注册入口、手柄导航、返回与 UI 刷新方式，以及与其他菜单 mod 的兼容边界。
- 像素字体候选的字符覆盖、原生网格及取得方式。当前下载器仅支持 Fontsource TrueType TTF；若候选需要本地字体或位图 atlas，应另行设计资源接入，不能假定现有下载器支持。

### 实施与验证顺序

先完成多方案解析和两种渲染策略，用开发配置验证字体、六档布局与原版恢复，再接入设置菜单。首轮验证主菜单切换、保存与重启恢复，随后验证暂停菜单和游戏中的切换。

验证应覆盖两种方案往返、与原版往返、语言切换及晚注册、缺失资源或失效方案 ID 的回退；同时检查不同 GUI/世界绘制空间中的像素网格、描边、过滤状态、基线、换行和 UI 缓存刷新。现有 SDF 实机结论不能直接作为新像素字体的验收结果。
