# ZERO Sievert better-fonts

这是一个面向 ZERO Sievert 1.4.6 / Mod API 3 的实验性字体 mod。它通过 GMLoader 在用户本机处理 `data.win`，让语言表已经支持的文本使用外部字体，同时把直接引用内嵌 FONT 的绘制路径转接到游戏的语言字体解析逻辑。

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

也可以使用 just：

```sh
just build
```

输出在 `dist/gmloader/`。把输出内容合并到 ZERO Sievert 专用 GMLoader 的工作目录，再按 GMLoader 的正常流程运行。初版目标是研究中的 1.4.6 输入；请从原版 `data.win` 开始，并保留 GMLoader 的备份。

开发者可以把本机游戏目录写入 `.env` 的 `ZS_GAME_DIR`，然后使用：

```sh
just install
```

`install` 会先构建，再把 `dist/gmloader/` 中的文件复制到 `ZS_GAME_DIR`，最后仍需手动运行游戏目录中的 GMLoader 重编译 `data.win`。它要求目标目录存在且包含 `data.win`，不会复制或修改游戏数据本身。

生成包只包含两部分：

- `mods/csx/post/better_fonts.csx`：GMLoader 执行的 CODE 补丁。构建时会把 `mod/config.json` 和 [mod/gml/better_fonts.gml](mod/gml/better_fonts.gml) 的字体配置嵌入其中。
- `mods/fonts/NotoSansSC-Regular.ttf`：运行时由游戏语言系统加载的外部字体。

因此发布包不再包含 `languages.json`，也不依赖 JSON Override Framework。CSX 会在游戏原本构建语言字体之前直接修改 `language_data.languages.chinese_simplified` 的字体字段，然后让游戏继续执行原有的 `font_add`、字体句柄和偏移构建流程。

## JSON Override Framework 与 LazyDataLib

当前实现不依赖 JSON Override Framework，也不依赖 LazyDataLib。CSX 在 GMLoader 写回 `data.win` 前直接修改语言构建代码，配置由构建脚本嵌入补丁。

这条路线仍需在 Windows 游戏副本中验证语言构建入口、缓存失效和切换语言行为；如果静态补丁无法稳定接入，再分别评估 JSON Framework 或 LazyDataLib。

## 状态和限制

研究结论、证据和下一步工作见 [docs/roadmap.md](docs/roadmap.md) 和 [docs/reverse-engineering.md](docs/reverse-engineering.md)。目前还没有 Windows 实机验证，NPC 名称和过场 tips 的确切 CODE 也还没有完成单资源标记实验，因此本仓库的生成包是初版实验实现，不代表已经覆盖所有文本。

字体文件采用 SIL Open Font License 1.1，许可证在 [mod/font/OFL.txt](mod/font/OFL.txt)。
