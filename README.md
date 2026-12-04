# ZERO Sievert better-fonts

这是一个面向 ZERO Sievert / Mod API 3 的实验性字体 mod，已在本机主菜单显示为 1.4.13 的游戏中验证中文菜单和语言切换。它通过 GMLoader 在用户本机处理 `data.win`，让语言表已经支持的文本使用外部字体，同时把直接引用内嵌 FONT 的绘制路径转接到游戏的语言字体解析逻辑。输入 hash 及旧版本标签的修正见 [输入记录](research/inputs.json)。

当前仓库把实现和研究资料放在一起维护。游戏安装目录、`data.win`、CSV 和 GMLoader 二进制不放进仓库。

## 目录

```text
mod/       mod 的源文件和默认字体配置
research/  反汇编证据、研究工具和输入标识
docs/      结论、路线、实验记录和生态说明
tools/     构建脚本
dist/      构建生成的 GMLoader 发布目录
```

实际开发只需要看 `mod/`、`research/` 和 `docs/`。`dist/` 是生成目录，不手工编辑。

`mod/` 内部按职责分为：

```text
mod/
├── config.json       字体、字号和偏移配置
├── font/             外部 TTF 与许可证
├── gml/              注入游戏的 GML 辅助代码
└── csx/              GMLoader 的重编译补丁
```

## 构建

需要 Python 3：

```sh
python3 tools/build.py
```

字体配置可以先用生产工具自动拟合：

```powershell
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
python tools/generate_font_config.py
```

它会生成 `mod/config.json`。生成后可以手动调整字号、建字形字号、缩放、偏移和行距；`tools/build.py` 只使用当前配置，不会覆盖人工调试结果。需要保留候选结果时，使用 `--output` 写入其他 JSON 文件。

生成器同时计算 `font_vertical` 的基线补偿和原版逻辑行框，并检查显式行距是否容纳新字体。更换字体或建字形字号后，应一并重新计算这些参数；算法与实机对照见 [基线与行距校准](docs/font-baseline.md)。

也可以使用 just：

```sh
just build
```

输出在 `dist/gmloader/`。把输出内容合并到 ZERO Sievert 专用 GMLoader 的工作目录，再按 GMLoader 的正常流程运行。请从与当前 loader 配置匹配的原版数据开始，保留 GMLoader 的备份；本次验证不代表自动兼容所有版本。

开发者可以把本机游戏目录写入 `.env` 的 `ZS_GAME_DIR`，然后使用：

```sh
just install
```

`install` 会先构建，再把 `dist/gmloader/` 中的文件复制到 `ZS_GAME_DIR`，最后仍需手动运行游戏目录中的 GMLoader 重编译 `data.win`。它要求目标目录存在且包含 `data.win`，不会复制或修改游戏数据本身。

Windows 也可以直接运行以下命令；直接运行 Python 时需要自行设置环境变量，脚本不会读取 `.env`：

```powershell
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
python tools/build.py
python tools/install.py
```

生成包包含：

- `mods/csx/post/better_fonts.csx`：GMLoader 执行的 CODE 补丁。构建时会把 `mod/config.json` 和 [mod/gml/better_fonts.gml](mod/gml/better_fonts.gml) 的字体配置嵌入其中。
- `mods/fonts/NotoSansSC-Regular.ttf`：运行时由游戏语言系统加载的外部字体。
- `mods/fonts/OFL.txt`：字体许可证。

因此发布包不再包含 `languages.json`，也不依赖 JSON Override Framework。CSX 会在游戏原本构建语言字体之前直接修改目标语言条目的字体字段，然后让游戏继续执行原有的 `font_add`、字体句柄和偏移构建流程。

目标语言由 `mod/config.json` 的 `language_id` 决定；当前本机翻译环境使用 `chinese_simplified_modded`，原版简体中文需改为 `chinese_simplified` 后重新构建。测试时可将游戏目录 `GMLoader.ini` 的 `AutoGameStart` 设为 `false`，避免每次重编译自动启动游戏。

## JSON Override Framework 与 LazyDataLib

当前实现不依赖 JSON Override Framework，也不依赖 LazyDataLib。CSX 在 GMLoader 写回 `data.win` 前直接修改语言构建代码，配置由构建脚本嵌入补丁。

启动及切换语言的构建入口已通过本机验证。mod 刷新、卸载恢复及更广泛的并用场景仍待验证；两个框架的语言支持、合并语义和加载时机没有在本项目中实测。

## 排查字体未生效

先确认游戏当前语言 ID 与 `mod/config.json` 一致，再检查游戏目录的 `mods/fonts/NotoSansSC-Regular.ttf` 是否存在。修改配置后需要重新构建、安装、运行 GMLoader，并重启游戏。

`GMLoader.log` 应包含 `Finished executing 'better_fonts.csx'`，并且没有补丁异常。仅显示重编译完成不足以证明补丁成功：GMLoader 可能在 CSX 失败后继续写出数据。

运行后可查看游戏保存目录中的 `better-fonts-runtime.log`，本机位置为 `%LOCALAPPDATA%\ZERO_Sievert\better-fonts-runtime.log`。`built` 记录包含当前语言、实际字体路径、六个句柄是否有效及其字号；翻译语言注册前短暂出现 `target language not registered` 后，应继续出现目标语言成功加载的记录。

## 状态和限制

想了解游戏字体的整体机制，可先看 [字体绘制模型](docs/font-rendering-model.md)：包括字体角色、六档动态字体、GUI/世界坐标、字形采样、基线与行距，以及各层如何影响最终显示。

研究结论、证据和下一步工作见 [docs/roadmap.md](docs/roadmap.md) 和 [docs/reverse-engineering.md](docs/reverse-engineering.md)。初期字体加载、语言切换及故障排查见 [注入验证记录](docs/windows-injection-test.md)；最新清晰度结果见下文，不能将这些局部验证推广到所有文本。

四倍建字形与绘制/测量缩放已在 Windows 1.4.13 实测：中文菜单、语言往返切换、六档基本测量和 720p/1080p/1440p 地堡名称通过检查。当前保留所有文字的原版描边；曾进行的 NPC/地点名称细描边实验已撤回。详见 [字号与清晰度验证](docs/windows-sizing-test.md)。长文本 tooltip、全部对话/tips、相机移动与 4K 等场景仍待完整验收。

语言选择目前仍依赖单个精确匹配的 language_id。后续需要自动识别原版与翻译 mod 注册的语言变体，再选择对应字体配置，避免为不同 mod 手动更改 ID；识别不确定时保留原字体并允许显式覆盖。设计与验收要求见 [开发路线](docs/roadmap.md#待实现语言识别与字体配置解耦)，此能力尚未实现。

字体文件采用 SIL Open Font License 1.1，许可证在 [mod/font/OFL.txt](mod/font/OFL.txt)。

实现源文件和配置生成工具位于 [tools/](tools/)，构建入口是 [tools/build.py](tools/build.py)。
