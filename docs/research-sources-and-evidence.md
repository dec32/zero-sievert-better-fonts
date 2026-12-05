# 来源、证据与复现

上游资料主要采集于 2026-12-03，后续运行证据按日期补充。本页维护来源和证据索引，不将快照描述为上游最新状态；当前依赖、适用输入和验收范围统一见 [项目状态](project-status.md)。

## 目录用途

`research/` 用于项目各类研究和实验，包括字体选型、度量分析、渲染验证与逆向工程。可复用工具放在 `research/tools/`，原始证据放在 `research/evidence/`，上游快照放在 `research/sources/`；研究依赖放在 `research/.venv/`，由 `research/requirements.txt` 重建，与根目录构建环境 `.venv/` 和 `requirements.txt` 独立；下载、批量导出及临时结果放在 `.cache/` 或仓库外实验目录，二者均不提交 Git。研究材料按用途组织，不以是否属于逆向工程或文件扩展名划界：有解释价值的小型图像、数据等可保留为证据，依赖安装目录、完整游戏副本及可再生成的大型输出不混入研究资料。

研究目录自带环境定义和 `justfile`，进入 `research/` 后运行 `just setup`；也可执行 `python -m venv .venv` 和 `.venv/Scripts/python.exe -m pip install -r requirements.txt`（Windows）。环境准备见 [字体配置](font-configuration.md#准备依赖)。

## 网络来源

| 来源 | 已取得的有效信息 | 本地材料 |
| --- | --- | --- |
| [Senjay-id/GMLoader](https://github.com/Senjay-id/GMLoader) | 非YYC数据重编译、CSX/GML/YAML入口、备份与hash机制、默认写回行为 | [源码快照](../research/sources/gmloader) |
| [GMLoader用户指南](https://github.com/Senjay-id/GMLoader/wiki/Users-guide) | 安装、增删mod后重新运行、ZERO Sievert发行链接、Vortex/MO2说明、hash更新FAQ | [Wiki快照](../research/sources/gmloader/wiki) |
| [ZERO Sievert专用指南](https://github.com/Senjay-id/GMLoader/wiki/ZERO-Sievert-Guide) | 游戏数据目录、LazyDataLib调用示例、JSON覆盖框架链接、旧版初始化事件参考 | [Wiki 快照](../research/sources/gmloader/wiki/ZERO-Sievert-Guide.md) |
| [GMLoader开发指南](https://github.com/Senjay-id/GMLoader/wiki/Modders-guide) | CSX阶段、GML局部补丁语法、资源操作入口 | [Wiki 快照](../research/sources/gmloader/wiki/Modders-guide.md) |
| [GMLML](https://github.com/BlurOne-GIT/GML-Mod-Loader) | GMLoader README明确将其列为proof-of-concept来源；未单独审计 | 见GMLoader README credits |
| [UndertaleModTool](https://github.com/UnderminersTeam/UndertaleModTool) | FONT/glyph格式、CODE指令格式、字体PNG/CSV和.yy导入脚本 | [模型源码](../research/sources/undertalemodlib)、[字体脚本](../research/sources/utmt-font-scripts) |
| GameMaker [SDF 字体](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_enable_sdf.htm)、[spread](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_sdf_spread.htm)、[内置效果](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_enable_effects.htm) | 外部 TTF 可运行时启用 SDF；spread 为纹理距离并限制效果范围。内置效果未在本机游戏正常渲染，具体原因尚未定位，暂用自定义着色器解决 | [实现](font-patching-and-rendering.md#bitmap-正文与-sdf-描边)、[先前描边实机证据](../research/evidence/windows-sdf-outline-2026-12-05.txt)、[全 SDF 离线检查](../research/evidence/sdf-offline-2026-12-05.json) |
| [Inter](https://rsms.me/inter/)、[上游许可](https://github.com/rsms/inter/blob/master/LICENSE.txt) | 英文平滑字体候选，SIL OFL 1.1；本机取得完整 TTF、固定为 400 字重，并检查原版英文 CSV 的字符覆盖 | [中英文验证](../research/evidence/windows-language-rules-2026-12-05.txt) |
| [JSON Override Framework](https://www.nexusmods.com/zerosievert/mods/46) | 专用指南推荐用来修改游戏数据；详情403，合并语义与语言支持未核实 | 尚未验证 |
| [LazyDataLib](https://www.nexusmods.com/zerosievert/mods/96) | 专用指南已展示item_set/trader_set；详情403，语言接口未核实 | 尚未验证 |

源码固定版本：

- GMLoader：`b1ec3471b7467852382694fbdaed32f1021286cc`。
- GMLoader Wiki：`5a7f3b1bad02b796567a5bb0c6c2a0cb5dafc2ec`。
- UndertaleModTool字体脚本：`d73b2cbe89675cc197033f5572c5eb635e67089a`。
- 最初取得的四个UndertaleModLib模型文件来自上游master，未记录固定commit；它们用于格式解释，不作为锁定整个工具版本的依据。

快照只供研究；重新分发上游源码时遵守其许可证。发行工具二进制从各项目正式渠道取得，不存放在这里。

## 本地输入标识

[inputs.json](../research/inputs.json)保存研究数据、文泉驿压缩包标识及本机 Windows 工具版本。早期输入的 1.4.6 标签已修正：2026-12-03 的 backup.win SHA256 与原研究输入一致，而主菜单显示 1.4.13。原 hash 保持不变，不能把历史标签当作另一份已验证数据。所有游戏文件由当前电脑自己的安装提供。

游戏自带的 `Modding Documentation` 中LanguageCreate/LanguageSetFontSizes/LanguageSetFontOffsets、ScriptGet及示例41提供了公开API语义；内部实际行为由反汇编证据补充。

文泉驿包是用户提供的研究输入：只保留[wqy-ui.diff](../research/evidence/wqy-ui.diff)与[分析结论](text-rendering-paths.md#语言接口与-json-边界)，不保存完整mod或游戏资源。

## 逆向证据索引

| 文本 | 内容 |
| --- | --- |
| [language-system.txt](../research/evidence/language-system.txt) | gamedata加载、语言构建、LanguageCreate、字号/偏移setter、刷新入口 |
| [font-resolution.txt](../research/evidence/font-resolution.txt) | 切语言、字体解析、六档字体获取、字体设置、uiResolveFont |
| [font-aliases.txt](../research/evidence/font-aliases.txt) | 旧字体名称到资源的初始化映射 |
| [ui-font-drawing.txt](../research/evidence/ui-font-drawing.txt) | class_ui_text、tooltip meter/text的测量和绘制 |
| [mod-api.txt](../research/evidence/mod-api.txt) | mod函数暴露表 |
| [windows-font-runtime-2026-12-03.txt](../research/evidence/windows-font-runtime-2026-12-03.txt) | 本机启动及语言往返切换的实际字体路径、字号和有效句柄 |
| [world-text-rendering.txt](../research/evidence/world-text-rendering.txt) | 原版反编译摘录：地堡 NPC 标记的 Draw GUI 分支、480/1920 GUI 切换、八方向描边和世界文本路径 |
| [text-resolution-excerpts.txt](../research/evidence/text-resolution-excerpts.txt) | 全量调用扫描后选取的 GUI 尺寸、文字局部缩放、相机、surface 及 UI 根框证据；统计入口见 [文本路径](text-rendering-paths.md) |
| [font-standard-metrics.json](../research/evidence/font-standard-metrics.json) | 默认 TTF 与 Noto 的 OpenType 标准字符和 CJK ICF 度量检查 |
| [font-baseline-metrics-2026-12-04.json](../research/evidence/font-baseline-metrics-2026-12-04.json) | 字体表度量、控制字体实验、逻辑高度和基线像素对照 |
| [windows-font-sizing-runtime-2026-12-04.txt](../research/evidence/windows-font-sizing-runtime-2026-12-04.txt) | 高分辨率字形实验的编译与运行摘录 |
| [windows-font-baseline-runtime-2026-12-04.txt](../research/evidence/windows-font-baseline-runtime-2026-12-04.txt) | 基线修复、语言切换及启动复核摘录 |
| [windows-original-outline-2026-12-04.txt](../research/evidence/windows-original-outline-2026-12-04.txt) | 撤回细描边后的编译和反编译核对 |

静态反汇编输出与上面的固定输入 hash 对应，只读 Python 工具不恢复原始 GML 源码；不据函数名称或某条调用单独宣称运行时已经命中。Windows 运行日志是独立的实测证据；当前范围见 [项目状态](project-status.md)。



## 复现入口

准备本地输入、检查 hash 和运行反汇编的步骤见 [研究复现指南](build-install-and-test.md#研究复现)。
