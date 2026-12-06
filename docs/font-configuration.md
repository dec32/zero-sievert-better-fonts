# 字体来源与生成配置

字体由[TOML 配方](../recipes/kosugi.toml) 构造，选型理由和当前组合见[字体选型](font-selection.md)。本页定义语言路由、成品位置和生成配置的使用方式。

## 语言与地区

| 实际语言 ID | 字体入口 | 度量 |
| --- | --- | --- |
| `chinese_simplified` | sc | cjk |
| `japanese` | jp | cjk |
| `chinese_traditional` | tc | cjk |
| 其他非空 ID（含 `korean`） | tc | lgc |

Python [固定策略](../tools/game/languages.py) 与运行时采用相同的精确判断。空 ID 不选择配置；非官方 ID 不按前后缀推断地区，没有正则或翻译 mod 别名配置。原版没有繁中翻译条目，TC 字体存在不等于已完成繁中翻译验收。

TC 是基于粉圆的独立地区文件，不能以寒蝉包含繁体字为由改成共用 SC。三个成品均通过普通 overlay 补入 Gowun 韩文字形；韩语界面和其他未单列语言一样使用 TC 默认配置，没有独立地区入口或特殊度量策略。

构建为简中、繁中、日文三个语言和其他语言的默认项分别计算字号、偏移和行距，引用三份实际成品。TC/JP 仅在原底本缺字时补入寒蝉全圆字形，保留已有地区字形；补字不等于所有缺字都经过当地字形审校。

## 准备依赖

生产构建与测试使用根目录 `.venv/` 和 `requirements.txt`。研究使用独立的 `research/.venv/` 与 `research/requirements.txt`，Pillow 用于本地样张；字体构造与游戏度量不导入样张渲染器，不依赖研究环境或 FontForge。

```powershell
just setup
.venv/Scripts/python.exe tools/font_candidates.py recipes/kosugi.toml
.venv/Scripts/python.exe tools/build.py
```

`sources.toml` 声明共用原料，`recipes/*.toml` 声明底本和覆盖层。可用 `--recipe` 选择发行配方，用候选命令比较多份配方，见[构建方法](font-building.md)。下载和中间产物位于 `.cache/fonts/`，成品和样张位于 `.cache/font-candidates/`；失败保留上次成功结果。

构建只读本机原版语言和字体数据，默认从 Steam 定位，支持 `--game-dir` 与 `ZS_GAME_DIR`。各配置仍统一以原版英文 Silver 的六档字号、偏移作为布局基准；只替换字体和布局相关字段，不改 CSV、语言 ID 或显示名。

发行目录及 ZIP 的顶层为并列的 `INSTALL.md` 和 `mods/`：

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
            ├── sc.ttf
            ├── tc.ttf
            └── jp.ttf
```

`font-config.json` 只有两个顶层字段：

- `languages`：键直接使用游戏语言 ID，即 `chinese_simplified`、`chinese_traditional`、`japanese`。
- `default`：其他非空语言 ID 的配置，包括韩语、英语、俄语等，使用 `tc.ttf` 和西文度量。

每项只输出游戏实际使用的六个字段：

| 字段 | 用途 |
| --- | --- |
| `font` | 字体文件路径，供语言构建器及 bitmap/SDF 副本加载 |
| `font_sizes` | 六档逻辑字号 |
| `font_offset` | 六档原版布局偏移：`x`、`y` 和显式换行间距 `linebreak_height` |
| `font_vertical` | 六档绘制基线补偿 `baseline_shift` 和默认逻辑行高 `line_height`，同时用于测量 |
| `font_ascent` | 换算不同栅格密度下的原生基线 |
| `antialias` | 控制字体创建的抗锯齿和相关绘制路径 |

中日韩与西文的定标方式仅由构建策略决定，不输出 `metrics` 标签。项内没有重复的 `language_id`，也没有另一套自定义语言名称。研究报告需要的实验条件单独记录，不进入发行配置。

这些数值由构建器自动计算；同一字体用于中日韩和西文时仍分别定标。不手工编辑生成结果，不把逻辑字号当作可见像素高度。尺寸、基线和行距模型见[字体度量](font-metrics.md)。配置使用标准 JSON，按[排版函数](../tools/json_format.py)生成。

## 单独检查候选

```powershell
.venv/Scripts/python.exe tools/generate_font_config.py --language-id korean --output .cache/korean-profile.json
research/.venv/Scripts/python.exe research/tools/select_kosugi_companions.py
```

配置生成器支持 `--font`、TOML `--recipe`、`--game-dir`；不覆盖源声明。研究样张使用原生目标字号 FreeType 绘制，无游戏进程、Steam 或 runner 依赖。实际合并成品的字号、比例及字符归属需另检，不能用源字体样张冒充成品结果。

## 适配与后续边界

当前配方在构建阶段组合地区底本、补字、韩文和西文，再按成品重新计算六档布局配置。默认合并中，每个输入层只应用一个统一变换，不逐字纠正。算法和字符归属见[字体构建](font-building.md)。

加载阶段自动定标和独立项目依赖尚未实现。候选配方选择和批量比较已可用；更换正式配方仍需重新构建和运行 GMLoader。
