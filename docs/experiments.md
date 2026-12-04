# 字体覆盖实验

## 目标和准备

当前已完成外部字体注入和语言切换验证，见 [Windows 记录](windows-injection-test.md)。后续用最小实验区分 NPC/tips 的字体选择、状态继承与渲染缩放问题；不再把所有遗漏或模糊都归因于使用内嵌字体。

用户已经验证外部silver.ttf覆盖不完整，该结果作为基线，不必重新论证是否存在遗漏。

所有游戏数据、备份、测试副本、图集和实机生成结果放在仓库外。发布包由 `tools/build.py` 生成到 `dist/`；本目录只记录实验设计、hash、文本结果和必要证据。

每次记录：游戏/loader/依赖版本、原输入hash、单项修改、测试场景、观察结果及恢复对照。标注用户实测、agent实测或静态检查。

## A：工具兼容性基线

1. 使用ZERO Sievert专用GMLoader配置，在本地游戏副本执行空修改重编译。
2. 启动游戏，确认菜单、读档和目标场景可运行。
3. 用输出重新读取检查仅作为辅助，不能替代启动测试。
4. 若失败先处理loader/UndertaleModLib/编译器兼容性，不开始修改资源。

通过条件：可重复生成并运行。这个结果不代表具体字体补丁已经有效。

### A.1：Mac 验证边界

当前 Mac 不能完成 ZERO Sievert 的实机启动验证。Steam App 1782120 的在线平台信息仅启用 Windows；本机游戏目录中的 `ZERO Sievert.exe` 是 x86-64 PE32+ Windows GUI 程序，`data.win` 是 GameMaker 数据文件，图形、音频、Steam 和 EOS 依赖也都是 Windows DLL。目录中没有 macOS `.app` 或 Mach-O 游戏程序。直接执行主程序返回 macOS 的 `cannot execute binary file`。当前机器没有 Wine、CrossOver、Whisky 或 Game Porting Toolkit，因此也没有可用的兼容层路径。

本机能完成的部分包括配置生成、发布包构建、CSX/GML 静态检查、`data.win` 结构检查，以及 Windows 环境所需的测试命令准备。字体清晰度、窗口行为、GMLoader 写回后的启动结果和运行时日志仍需在 Windows 测试副本中确认。

### A.2：后台启动研究结论

GMLoader 当前的自动启动逻辑只把 `GameExecutable` 传给 `ProcessStartInfo`，设置工作目录并使用 shell 启动，没有传递参数，也没有隐藏窗口选项。`AutoGameStart=false` 只会阻止重编译后自动启动，适合反复构建和手动启动。

ZERO Sievert runner 的字符串中包含 `-headless`、`-manualvsync`、`-output` 和 `-game` 等参数，其中还包含 `Exception detected during headless!`。这证明 runner 具备与 headless 相关的代码路径，但尚未证明该游戏能在 `-headless` 下完成正常初始化，也未证明它会执行需要图形表面的字体绘制路径。Windows 上可以先用以下命令做逻辑和日志冒烟测试：

```powershell
Start-Process -FilePath '.\ZERO Sievert.exe' -ArgumentList '-headless' -WorkingDirectory (Get-Location)
```

该命令不能作为字体视觉验收。需要检查字体画面时仍要让 runner 创建图形窗口。若要求窗口不出现在当前屏幕，下一步应在 Windows 测试副本中比较启动后最小化、移到屏幕外和 runner 的 `-headless` 三种方式，并分别收集退出码、GMLoader 日志、游戏日志和窗口状态。不能仅凭 PowerShell 的 `-WindowStyle Hidden` 认定 Windows GUI 游戏窗口已经隐藏，也不能把 `-game` 解释为替代 `data.win` 的加载机制，除非实测确认。

## B：给一个字体资源加标记

1. 从FONT pushref及draw_set_font/draw_text*定位候选CODE；NPC先查font_name_speaker，tips按引用筛选。
2. 用UndertaleModTool的ExportAllFonts.csx导出候选FONT的PNG和glyphs_<名称>.csv。
3. 每次只改一个FONT：在目标文本会显示的已有非空glyph矩形内加醒目的不透明条纹/方块，保持图集尺寸、CSV、字体名称与资源ID不变。
4. 用GMLoader的写出前CSX阶段导入该项；保留原FONT对象和索引，让其指向独立的新TPAG/TXTR，核查TGIN纹理组。不要涂改可能被其他资源共享的整张TXTR。
5. 运行并记录哪些文本出现标记，再恢复原版确认标记消失。

目标文本只有中文且原atlas没有该汉字时，可在同一绘制路径临时使用已存在的ASCII测试字符，或为目标汉字制作marker glyph。不要把“没有可见测试字形”误判为引用未命中。

替代定位实验：在一个已确认的字体调用处，临时把请求换成另一个外观差异明显的现有FONT。修改范围包括测量和绘制的实际位置，避免仅更改全局映射键却没有触及目标路径。

记录表：

| 场景 | CODE/对象事件 | FONT名称 | 单项修改 | 观察结果 |
| --- | --- | --- | --- | --- |
| NPC名称 | 待定位 | font_name_speaker为第一候选 | 待实验 | 待实验 |
| 过场tips | 待定位 | 待定位 | 待实验 | 待实验 |

## C：接入外部语言字体

对命中的调用点，用当前 CSX 的局部源码改写方式处理，概念上将：

```text
draw_set_font(某个内嵌字体)
```

替换为游戏已有字体解析/设置逻辑：

```text
language_resolve_font(旧字体角色)
 -> draw_set_font_language(对应动态字体)
```

具体代码须以该函数反编译结果与返回类型为准。字号映射见[逆向结论](reverse-engineering.md)。检查当前字体的测量、偏移、换行以及绘制后状态恢复。

成功条件：替换外部字体后，命中的NPC/tips文字跟随改变；普通UI仍正确。切语言、返回菜单、mod刷新与重启后验证句柄和缓存是否正确更新。

## D：必要时重建FONT资源

只有无法用合适代码入口解决的路径，才走资源替换。流水线：

```text
目标TTF/OTF + 字号 + 字符集
 -> glyph atlas PNG + 字形坐标/间距
 -> 更新同名UndertaleFont与TPAG/TXTR/TGIN
 -> GMLoader在用户本机重编译
```

需一致更新：Character、SourceX/Y/Width/Height、Shift、Offset、kerning，以及字号、字符范围、缩放、ascender/行高。保留现有资源ID，不重排Fonts列表。

可参考的上游工具：

- ExportAllFonts.csx / ImportFonts.csx：PNG和分号分隔CSV；同名FONT原地更新，新建纹理。基础导入脚本未完整处理所有新版本元数据、kerning和纹理组，生产使用需补齐。
- ImportGMS2FontData.csx：GameMaker字体.yy和PNG，包含glyph/kerning与纹理组处理。

源码位于[utmt-font-scripts](../research/sources/utmt-font-scripts/)。尚未对本游戏执行。

每个FONT对象当前仅有一个TexturePageItem引用；不能假设同一个FONT的glyph可任意分散到多个独立atlas。完整中文集、字号、atlas尺寸和显存占用需先估算。修改EmSize或DisplayName本身不会重新生成字形。

## E：配置组合与完整验收

验证字体 mod 只改 font/sizes/offset，保留翻译语言原有的 CSV、ID 和显示名；目标 ID 必须与游戏选择的一致。当前默认为翻译 mod 的 chinese_simplified_modded。JSON 覆盖层不是当前依赖，若将来采用则另测合并语义、加载顺序、字体构建时机与刷新。

优先调整字号和偏移量，并为“已显示为黑体但仍模糊”的文本保留场景与分辨率对照。分别改变字号、抗锯齿及绘制缩放，避免把渲染清晰度问题误判为字体未注入；具体修复留待后续实验。

最终检查菜单、NPC头顶名字/对话标题、过场/加载tips、tooltip、PDA、地图、任务文本，以及切语言、返回菜单、刷新、重启、禁用/卸载与并用翻译mod。除字形外检查测量、基线、行高、裁剪和换行。

每个实验从与目标版本匹配的本地原版开始；输出先验证再安装。发行包不包含整份 data.win。
