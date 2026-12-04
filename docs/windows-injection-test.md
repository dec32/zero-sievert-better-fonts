# Windows 注入验证（2026-12-03）

本页保留初期注入与小号字形验证。2026-12-04 的四倍建字形、编译兼容修复与实际地堡名称清晰度结果见 [Windows 字号与清晰度验证](windows-sizing-test.md)。

## 当前结论

本机已通过 CSX/GML 编译、游戏启动、中文菜单显示及 English/Better Trans 往返切换，运行日志确认六个 Noto Sans SC 字体句柄有效。GMLoader 文件版本为 1.1.0.0，主菜单显示游戏版本为 1.4.13。

当前遗留问题：字号和偏移量还需要调整；部分文本虽然已显示为黑体，渲染效果仍有些模糊。这些视觉问题留待后续解决，不把“字体加载成功”当作排版与清晰度已经全部验收。NPC/tips 的完整路径覆盖也仍待独立对照。

## 原始故障

游戏目录的 GMLoader.log（21:54:30）记录：

```text
better_fonts.csx(24,22): error CS0246: The type or namespace name 'DecompileContext' could not be found
```

GMLoader 默认导入 UndertaleModLib.Decompiler，但该类型属于 Underanalyzer.Decompiler。补丁使用完整类型名修复。原始运行的 backup.win hash 为 8496981219463214585，与 SupportedDataHash 一致；本次故障不是 hash 检查。

同时修正 Regex.Replace 的调用：使用实例方法的 count 参数，表达只替换一次的意图。

## 第二层故障

修复 C# 后，在仓库外临时目录用本机 GMLoader 和 backup.win 复现：

```text
[better-fonts] gamedata_build_languages: expected one 32..255 font range
```

实际反编译的 font_add 第一参数包含 struct_get_from_hash、variable_struct_get 和 variable_get_hash 嵌套调用，其中含有逗号。原规则假设前四个参数均不含逗号，导致漏匹配。新规则定位同一语句内的 false, false, 32, 255 后缀，并保留唯一匹配检查。

## 修复后验证

测试目录：系统 TEMP 下 better-fonts-test-20261203-215926。游戏数据、测试输出和完整日志均留在仓库外。测试复制本机 loader 配套文件及 mods，从 backup.win 读取，禁用自动启动游戏和自动删除备份；未覆盖安装目录的 data.win。

22:00:24–22:00:26 的日志：

```text
[better-fonts] queued 5 draw roots and 2 language roots
Finished executing 'better_fonts.csx'
Recompiling the data...
All good.
Game Data has been recompiled, you can now launch the modded data through the game executable.
```

补丁执行、GML 导入及 data.win 写出通过，未出现补丁异常。重定向控制台运行在结束等待按键时出现 Console.ReadKey 异常，发生在写出之后，与注入失败无关。

GMLoader 会在 CSX 失败后继续写出 data.win；末尾的重编译完成提示和 sprite sanity check 均不能单独证明字体补丁成功。原始日志的两次异常记录是同一编译错误被重复记录。

以上为初期编译验证，后续补充了实际游戏画面和字体句柄检查。

## 安装目录运行复核

同日 22:03 在实际游戏目录运行 GMLoader.exe，保留用户的 AutoGameStart=true 配置。backup.win hash 检查通过；日志记录 queued 5 draw roots and 2 language roots、Finished executing 'better_fonts.csx' 及 Launching the game，无 ERR/WRN。data.win 于 22:03:10 写出，大小 375861272 字节；随后存在 ZERO Sievert 游戏进程和同名主窗口。

此阶段 Computer Use 原生连接不可用（native pipe 不存在），仅确认了重编译及进程启动。后续改用桌面截图并完成菜单和语言切换验证，见下文；不能将此阶段的进程存在单独作为显示验收证据。

## 运行时未应用的配置原因

用户确认游戏正常启动但字体未生效。核对工作区及游戏目录的 NotoSansSC-Regular.ttf：均为 10595920 字节，SHA-256 均为 3CFC4F9F8695E528861B245F1C47FF2A094A88A38656A54C19A5F630316DCB5D，排除字体未分发。

本机 settings_shared.json 的 language 为 chinese_simplified_modded，原配置只指定 chinese_simplified，helper 会跳过当前语言的字体接管。已将 mod/config.json 对准当前语言并重新构建、安装脚本。若使用原版简体中文，须将 language_id 改回 chinese_simplified 后构建。

## 仅重编译，不自动启动游戏

游戏目录 GMLoader.ini 设置 AutoGameStart=false。已修改本机配置；此设置不会退出已经运行的游戏。源码 Program.cs 在 autoGameStart && exceptionCount == 0 时才 Process.Start，否则显示结果并等待按键。关闭自动启动不会跳过编译或 hash 检查，适合反复测试补丁。

## 最终运行验收：1.4.13

主菜单实测显示 v1.4.13。整理文档时重新计算本机 backup.win SHA256，结果为 `169cdb80a94561b311a6a1e0e9b86f4fcd1235f332829a0693701ccb2e348092`，与早期研究输入完全一致；旧资料中的 1.4.6 是未独立确认的历史标签，不能将它描述为另一份已确认版本。文件大小为 375857176 字节，xxHash64 为 8496981219463214585，与 loader 配置匹配。记录见 [inputs.json](../research/inputs.json)；本次结果不能推广到所有版本。

已在安装目录完成正式补丁重编译、启动、进入主菜单和语言设置页，目视确认中文字体为平滑字形，未出现缺字方框或明显菜单裁剪。运行时探针在两个语言构建入口输出 better-fonts-runtime.log，记录实际加载路径、font_get_fontname、font_get_size 和 font_exists，而不只记录补丁排队状态。

22:14:57 先加载默认英文 silver.ttf；22:14:59 翻译 mod 注册后，目标语言成功应用 NotoSansSC-Regular.ttf。22:15:00 六个句柄均有效，字号为 11、13、14、23、29、54。首次启动时出现 target language not registered 属于翻译语言尚未注册的阶段，后续构建已正确命中。

22:16:06 在语言菜单实际切为 English，六档恢复原生 silver.ttf；22:16:15 切回 Better Trans，六个 Noto Sans SC 句柄重新建立并恢复中文显示。最终设置保留 Better Trans。必要的字体诊断摘录见 [运行日志证据](../research/evidence/windows-font-runtime-2026-12-03.txt)。

继续游戏进入地堡，看到酒保、博士、联络员、火车等中文世界标签，无缺字；世界层文字仍呈明显像素化，不能把菜单的平滑效果推广到世界层，也未完成 NPC 字体资源的独立标记实验。随后正常保存返回主菜单。进入存档前已将本机整个玩家目录备份到 TEMP 下 better-fonts-save-backup-*，未进行战斗或任务操作。

截图通过 Windows 自带 System.Drawing.Graphics.CopyFromScreen 获取；截图和完整运行日志保留在仓库外测试目录。临时语言自动切换探针未留在最终发布脚本，最终切换验证使用游戏语言菜单完成。

自动化反复终止启动进程曾触发游戏“上次加载失败，按 Space 重试”的保护页，按提示重试后正常进入；不是新的 CSX 编译错误。带 -output 的启动还会触发 Steam 参数确认框，不宜将停在确认框时的进程存在误认为游戏初始化成功。运行日志中的 GameAnalytics DLL 位数警告及空存档槽加载消息不作为字体失败证据。

尚未完成：NPC 世界标签字体来源的对照、过场 tips 的逐项覆盖、mod 刷新/卸载及所有分辨率验收。

同日后续已静态定位地堡 NPC 标签到 controller Draw GUI 的 `display_npc_marker` 分支：480×270 GUI、动态字体档位 0、八方向描边。它与世界层 bark 文本不同。见 [NPC 名称模糊研究](npc-text-blur.md)；此进展不替代运行时标记对照或修复后的画质验收。
