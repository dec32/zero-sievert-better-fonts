# 来源、证据与复现

资料整理日期：2026-12-03。来源按“源码已检查、文档已读取、访问受限”区分；网上项目存在不等于已对本游戏运行验证。

## 网络来源

| 来源 | 已取得的有效信息 | 本地材料 |
| --- | --- | --- |
| [Senjay-id/GMLoader](https://github.com/Senjay-id/GMLoader) | 非YYC数据重编译、CSX/GML/YAML入口、备份与hash机制、默认写回行为 | [源码快照](../research/sources/gmloader/) |
| [GMLoader用户指南](https://github.com/Senjay-id/GMLoader/wiki/Users-guide) | 安装、增删mod后重新运行、ZERO Sievert发行链接、Vortex/MO2说明、hash更新FAQ | [Wiki快照](../research/sources/gmloader/wiki/) |
| [ZERO Sievert专用指南](https://github.com/Senjay-id/GMLoader/wiki/ZERO-Sievert-Guide) | 游戏数据目录、LazyDataLib调用示例、JSON覆盖框架链接、旧版初始化事件参考 | 同上 |
| [GMLoader开发指南](https://github.com/Senjay-id/GMLoader/wiki/Modders-guide) | CSX阶段、GML局部补丁语法、资源操作入口 | 同上 |
| [GMLML](https://github.com/BlurOne-GIT/GML-Mod-Loader) | GMLoader README明确将其列为proof-of-concept来源；未单独审计 | 见GMLoader README credits |
| [UndertaleModTool](https://github.com/UnderminersTeam/UndertaleModTool) | FONT/glyph格式、CODE指令格式、字体PNG/CSV和.yy导入脚本 | [模型源码](../research/sources/undertalemodlib/)、[字体脚本](../research/sources/utmt-font-scripts/) |
| [JSON Override Framework](https://www.nexusmods.com/zerosievert/mods/46) | 专用指南推荐用来修改游戏数据；详情403，合并语义与语言支持未核实 | [生态说明](ecosystem.md) |
| [LazyDataLib](https://www.nexusmods.com/zerosievert/mods/96) | 专用指南已展示item_set/trader_set；详情403，语言接口未核实 | 同上 |

源码固定版本：

- GMLoader：`b1ec3471b7467852382694fbdaed32f1021286cc`。
- GMLoader Wiki：`5a7f3b1bad02b796567a5bb0c6c2a0cb5dafc2ec`。
- UndertaleModTool字体脚本：`d73b2cbe89675cc197033f5572c5eb635e67089a`。
- 最初取得的四个UndertaleModLib模型文件来自上游master，未记录固定commit；它们用于格式解释，不作为锁定整个工具版本的依据。

快照只供研究；重新分发上游源码时遵守其许可证。发行工具二进制从各项目正式渠道取得，不存放在这里。

### 后续原生hook的参考入口

- [Aurie](https://github.com/AurieFramework/Aurie)：原生模块和hook框架。
- [YYToolkit](https://github.com/AurieFramework/YYToolkit)：已读README和接口源码，可按名找函数、调用built-in并访问全局/struct；Next的VM runner支持标为不够可靠。检查commit `86c133dc7f4e87991dd2cb7f2eac056dc5f13124`。
- [GMML](https://github.com/cgytrus/gmml)：已归档；源码展示原数据buffer经UndertaleIO解析、执行mod、重新序列化和缓存。检查commit `db70b5067fab989462a07e5c1db5f01a5e57d1c3`。
- [GS2ML](https://github.com/rgc-exists/gs2ml)：已检查C#与原生入口，本机生成修改版数据，再以-game启动。检查commit `4cc06262dcd549f8a10380deb2618d1816e3d418`；仓库当时最新push日期2024-08-09，未归档不代表活跃维护。

以上仅作技术参考，当前实施采用Senjay-id/GMLoader。上述支持能力均未在本游戏中实测。

## 本地输入标识

[inputs.json](../research/inputs.json)保存研究数据、文泉驿压缩包标识及本机 Windows 工具版本。早期输入的 1.4.6 标签已修正：2026-12-03 的 backup.win SHA256 与原研究输入一致，而主菜单显示 1.4.13。原 hash 保持不变，不能把历史标签当作另一份已验证数据。所有游戏文件由当前电脑自己的安装提供。

游戏自带的 `Modding Documentation` 中LanguageCreate/LanguageSetFontSizes/LanguageSetFontOffsets、ScriptGet及示例41提供了公开API语义；内部实际行为由反汇编证据补充。

文泉驿包是用户提供的研究输入：只保留[wqy-ui.diff](../research/evidence/wqy-ui.diff)与[分析结论](reverse-engineering.md)，不保存完整mod或游戏资源。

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
| [text-resolution-excerpts.txt](../research/evidence/text-resolution-excerpts.txt) | 全量调用扫描后选取的 GUI 尺寸、文字局部缩放、相机、surface 及 UI 根框证据；统计入口见 [绘制规格文档](text-rendering-resolutions.md) |
| [font-standard-metrics.json](../research/evidence/font-standard-metrics.json) | 默认 TTF 与 Noto 的 OpenType 标准字符和 CJK ICF 度量检查 |

静态反汇编输出与上面的固定输入 hash 对应，只读 Python 工具不恢复原始 GML 源码；不据函数名称或某条调用单独宣称运行时已经命中。Windows 运行日志是独立的实测证据，完整过程及边界见 [验证记录](windows-injection-test.md)。

## 在任意电脑复现

需要Python标准库和本地游戏安装。`ZS_GAME_DIR`直接指向包含data.win的目录。

Windows PowerShell：

```powershell
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
python research/tools/disassemble.py language_resolve_font uiResolveFont
python research/tools/disassemble.py __MODS_LanguageCreate gamedata_load
```

macOS/Linux shell或本地已下载depot：

```sh
export ZS_GAME_DIR='/本机/游戏目录'
python3 research/tools/disassemble.py language_resolve_font uiResolveFont
python3 research/tools/disassemble.py __MODS_LanguageCreate gamedata_load
```

检查本地输入hash：

```powershell
Get-FileHash "$env:ZS_GAME_DIR\data.win" -Algorithm SHA256
```

hash不同则先记录游戏版本并重新解析；不要把本文旧偏移直接用于补丁。工具在缺少ZS_GAME_DIR时直接给出配置提示，不会寻找或复制云盘中的游戏数据。

实现、工具和文档统一在本仓库维护，发布包生成到 `dist/`。游戏数据、图集、修改后 data.win、备份、测试副本和实机生成结果留在仓库外；研究目录只保存工具、必要源码、反汇编和结论证据。
