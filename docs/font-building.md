# 字体配方与构建

字体原料由 [sources.toml](../sources.toml) 定义，组合由 [recipes/](../recipes/) 中的 TOML 配方定义；默认使用 [kosugi.toml](../recipes/kosugi.toml)。字体选择见[选型依据](font-selection.md)，游戏语言路由见[字体配置](font-configuration.md)。构建和测试使用根目录 `.venv/` 与 `requirements.txt`，不依赖研究环境。

## 构建与比较

在仓库根目录先执行 `just setup`：

```powershell
# 字体与本地样张；默认输出 .cache/font-candidates/kosugi/
.venv/Scripts/python.exe tools/font_candidates.py recipes/kosugi.toml --open
# 各配方成品、样张与统一比较页
.venv/Scripts/python.exe tools/font_candidates.py "recipes/*.toml" --open
# 复用成品，只刷新样张
.venv/Scripts/python.exe tools/font_candidates.py "recipes/*.toml" --preview-only --open
# 游戏发行包：计算实际成品度量，输出 dist/better-fonts/ 和 ZIP
.venv/Scripts/python.exe tools/build.py --recipe recipes/kosugi.toml
```

`tools/build_fonts.py` 也可执行同一候选命令。候选命令的 `--output` 在单配方时指定完整候选目录（内含 `fonts/` 和 `preview/`），多配方时指定各候选的父目录；`--refresh` 重新取得网络原料。候选目录由工具管理，成功后整体替换，失败保留上一份完整字体和样张，不存放手工文件。多配方还生成 `compare/`；比较页使用统一文本和像素字号。

字体引擎支持任意标签；本项目交给游戏打包的配方必须恰好定义 `sc/tc/jp` 三个成品入口。单一底本可将三个标签都指向同一个原料，工具会复用同一文件，发行包只复制一次。不定义独立韩文成品；韩文与西文都是普通覆盖层。

## 原料与配方

原料表声明 URL、本地文件、包内成员、集合成员或可变轴。配方用原料别名声明底本，再按顺序处理覆盖层。例如：

```toml
fonts = { sc = "chill", tc = "huninn", jp = "kosugi" }

[[overlays]]
source = "chill"
mode = "missing"
fit = "han"

[[overlays]]
source = "gowun"
characters = "hangul"
fit = "hangul"

[[overlays]]
source = "saira"
characters = "western"
fit = "cap-height"
```

| 覆盖层字段 | 默认值与含义 |
| --- | --- |
| `source` | 必填原料名 |
| `mode` | `replace` 覆盖已有码位；`missing` 仅补当前成品缺字 |
| `characters` | `all`、`hangul`、`western`，或 Unicode 范围数组，如 `["U+0020-007E"]` |
| `fit` | `none` 保持 em 比例；`han` 匹配汉字框；`hangul` 将韩文框适配汉字框；`cap-height` 匹配 H；也可写 `{ source = "H", target = "水" }` |
| `scale` | `1.0`，在适配比例上额外缩放并对齐探针底边 |
| `shift_em` | `0.0`，按目标 em 追加垂直位移，正值向上 |
| `targets` | 默认全部成品；可指定 `["tc", "jp"]` |

后面的层优先；空层跳过。`western` 包括拉丁、希腊、西里尔、通用符号、组合附标及原料已映射的私用区辅助字形，排除东亚标点块。适配对整层执行一个统一变换，不逐字修正；轮廓、字宽和 OpenType 定位同步处理，donor 移除 hinting 并统一 UPM。需要合并的 CFF 底本会近似转换为 TrueType；未发生合并的成品按字节保留输入。

配方可声明本地原料或覆盖共用原料的部分参数：

```toml
[sources.saira.axes]
wght = 500

[sources.local]
path = "inputs/custom.ttf"
```

`path` 与 `url` 二选一。配方相对路径以配方目录为准，原料表相对路径以仓库根目录为准。另支持 `member`、`face`、`axes`、`truetype`、`upem`、`drop_hints`。`member` 是区分大小写的精确 ZIP/tar 成员路径，`face` 为集合索引或精确 PostScript 名称。最终输出独立静态 TTF/OTF。

可选 `[specimen]` 用 `sizes = [12, 16, 24, 32]` 和 `texts = ["返回 營地 装備 가나다", "AVATAR Hx0g 0123456789"]` 设置单配方样张。默认使用统一中日韩与西文样本。样张基于 Pillow/FreeType，有 RAQM 时使用 HarfBuzz，显示缺字，并支持整数倍放大；不模拟游戏渲染。

## 缓存、报告与检查

下载、准备、适配、合并和详细校验报告留在忽略的 `.cache/fonts/`。合并缓存按实际输入、规则、处理代码与 FontTools 版本复用；配方改名或仅改样张不会使合并缓存失效。字体二进制、依赖和缓存不提交。部分来源 URL 跟随分支，不能据此保证未来下载内容相同。

默认候选成品在 `.cache/font-candidates/kosugi/fonts/`。`build.json` 的 `fonts` 是相对于报告目录的文件名映射，`construction` 来自实际构造，`validation` 指向本机缓存中的详细校验报告。后者不是可移植交付接口；跨机器检查需要保留相应原料和缓存，无法访问时不能宣称源输入一致性已验证。正式发行包只复制字体，不包含这些开发报告。

```powershell
research/.venv/Scripts/python.exe research/tools/inspect_merged_fonts.py --font-dir .cache/font-candidates/kosugi/fonts
research/.venv/Scripts/python.exe research/tools/inspect_kosugi_build.py
```

检查器读取实际成品，检查 CSV 覆盖、度量和离线样张。有详细报告时核对输入指纹并执行记录范围内的栅格对照；缺少报告时只检查成品，不将源一致性当作通过。完整页面、局部缩放和描边仍需游戏验收，见[项目状态](project-status.md)。
