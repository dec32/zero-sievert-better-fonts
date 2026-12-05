# 开发验证流程

适用输入和已验收范围见 [项目状态](project-status.md)。本页描述开发构建和检查流程。玩家安装及可复用于各发布页的依赖说明见 [玩家安装说明](../INSTALL.md)。

## 安装

开发构建需要 Python 3.12+、通过 `just setup` 准备的 `research/.venv/` 环境、网络或有效字体缓存，以及本机游戏目录中的原版语言/字体输入。描边 shader 构建需要 Windows 系统的 `d3dcompiler_47.dll`，不另需 SDK 或 `fxc.exe`；当前 shader 仅提供 Windows Direct3D 11 实现。运行需要与游戏输入匹配的 ZERO Sievert 专用 GMLoader。安装前保留匹配的原版数据和备份；GMLoader 默认备份后写回磁盘 `data.win`，受版本 hash 检查约束。

在仓库根目录运行：

```powershell
research/.venv/Scripts/python.exe tools/build.py
research/.venv/Scripts/python.exe tools/install.py
```

随后在游戏目录运行 GMLoader，确认 `Finished executing 'better_fonts.csx'` 且没有补丁异常，再启动游戏。`install.py` 跳过发行包根目录的 `INSTALL.md`，只部署模组文件；它预检发行包与目标路径，先卸载上次安装，再记录清单并复制发布包；不负责重编译或启动。

构建生成 `dist/better-fonts/` 和 `dist/better-fonts.zip`：目录与 ZIP 内容相同，顶层为并列的 `INSTALL.md` 与 `mods/`，包含原样复制的 CSX/GML、生成的字体配置、编译后的 shader、Noto Sans SC 与 Inter 字体，以及根目录的 `INSTALL.md`。安装说明从仓库根目录的 `INSTALL.md` 原样复制。包内不含 GMLoader、开发工具或游戏数据；玩家不需要 Python 或 FontTools。可直接使用 `just build` / `just install`，不需要创建 `.env`。定位顺序为 `--game-dir` 显式参数、非空 `ZS_GAME_DIR`、Steam 注册表/默认位置及库清单；支持其他磁盘上的 Steam 库。多个有效安装时停止并要求显式选择，错误的显式路径不会回退到另一个安装。非 Steam 安装和隔离副本可用 `--game-dir` 或 `.env` 中的 `ZS_GAME_DIR` 覆盖；直接运行 Python 不会读取 `.env`。只读查看定位结果可执行 `research/.venv/Scripts/python.exe tools/game_paths.py`。

`src/config.json` 的 `languages` 将游戏语言 ID 映射到字体声明，示例见 [字体配置](font-configuration.md)。构建自动计算字号、基线与行距；修改声明后重新构建、安装、运行 GMLoader 并重启游戏。不要手工修改 `dist/` 中的生成配置。

排查时核对语言 ID、游戏目录的 `mods/BetterFonts/fonts/noto-sans-sc/400-normal/noto-sans-sc-400-normal.ttf` 和补丁日志。运行日志 `better-fonts-runtime.log` 位于游戏保存目录，本机为 `%LOCALAPPDATA%\ZERO_Sievert`。

发布渠道共用同一套内容：Nexus Mods / GitHub Releases 分发 ZIP，Workshop 使用对应目录内容或 ZIP 作为下载载荷；当前不生成 Workshop 原生模组入口，也不自动上传。各发布页开头使用玩家安装说明中的依赖提示，明确订阅后仍需部署和运行 GMLoader。玩家安装说明只保留基本操作；管理器的路径与生成文件处理见下节。本页的清单安装器用于开发测试，不与管理器混用。Workshop 上传/订阅、MO2 和 Vortex 的实际流程尚未验收，不能仅凭 ZIP 结构宣称完整兼容。

## 管理器部署与排查

按 [GMLoader 上游指南](https://github.com/Senjay-id/GMLoader/wiki/Users-guide)配置 ZERO Sievert 的 MO2 插件或 Vortex 扩展。MO2 要求将 GMLoader 本体手动安装在游戏目录，再从 MO2 运行 GMLoader 和游戏，让补丁输入和运行时字体资源都可见；Vortex 需先启用并部署模组，再运行其 GMLoader 工具入口。不要从下载目录、Workshop 条目目录或管理器暂存目录运行 GMLoader，也不要将管理器部署与手动复制、清单安装器叠加使用。

MO2 生成的文件可能位于 Overwrite 或配置的输出模组中。切换配置档时核对当前生效的 `data.win` 是否对应该配置档；旧输出可能覆盖新结果。按插件与 loader 指南处理输出，不混用不同配置档的数据。更新、禁用或卸载后，先更新部署，再从同一管理器环境重新编译；只取消勾选或取消订阅不会撤销已编译的改动。

出现问题时收集游戏、模组及 GMLoader 版本、安装方式、语言 ID、`GMLoader.log` 和保存目录中的 `better-fonts-runtime.log`。遇到 hash 不匹配先核对版本、原版数据与备份；不以关闭检查作为兼容性解决办法。补丁日志的检查方法见下文。

## 卸载与重复安装

```powershell
just uninstall
# 或 research/.venv/Scripts/python.exe tools/uninstall.py --game-dir 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
```

`just uninstall` 不依赖构建、字体下载或 `dist/`。它读取游戏目录中的 `mods/BetterFonts/install-manifest.json`，只删除上次安装记录的文件及空的本项目目录，保留其他 mod 和未记录文件。文件已不存在时跳过，多次执行仍成功；清单损坏、权限不足或路径异常时明确失败。

安装清单包含 `schema_version: 1`、`state` 和相对于游戏根目录的 `files` 数组。安装器在复制前原子写入 `state: "installing"` 的计划清单，成功后改为 `"complete"`。安装中断后，计划中的缺失文件会被跳过，已复制的文件仍可清理。复制失败会立即尝试卸载；删除失败时保留清单，解决文件占用或权限问题后重试。

`install.py` 自己调用卸载函数，直接运行 Python 与 `just install` 行为一致。新包必须先通过完整性、路径和目标冲突检查；缺失新包不会先删除旧安装。卸载旧版失败时不复制新文件；未被旧清单记录的同名文件不会被覆盖。安装清单是游戏目录中的安装状态，不是构建输入或字体 lock 文件，不提交到仓库。

从旧 `mods/better-fonts/` 升级时，工具读取旧清单，清理已记录文件后安装到 `mods/BetterFonts/`；没有清单的旧布局只清理可识别的入口、运行资源和配置引用的字体，保留未记录文件。

没有清单时，工具只迁移能识别为 better-fonts 的旧入口、独立 GML/配置及配置引用的字体；最初嵌入式版本只清理已知的 `mods/fonts/NotoSansSC-Regular.ttf` 和 `OFL.txt`。不会扫描并清空整个共享字体目录。完全没有旧安装时直接跳过；无法识别的文件保留。

工具拒绝越界路径、绝对路径、符号链接及 Windows junction，不递归删除共享的 `mods/` 或 `mods/csx/post/`。卸载不要求 `data.win` 仍存在，也不修改它。**文件卸载后仍需运行 GMLoader，从匹配备份重新生成不含本补丁的 `data.win`。**

`just setup` 用 `research/requirements.txt` 重建开发依赖，`just test`、`just build` 和 `just install` 使用同一环境；`just uninstall` 只用系统 Python，不要求依赖环境仍存在。`research/` 保存研究代码与证据，`research/.venv/` 保存安装的 Python 依赖，`.cache/` 保存字体下载和其他可再生成产物，后两者不提交 Git。

## 1. 不启动游戏的检查

以下示例为 Windows PowerShell，在仓库根目录运行。回归测试及配置生成器依赖 FontTools，安装方法见 [字体配置指南](font-configuration.md#准备依赖)；构建同样使用 FontTools 计算配置。

```powershell
research/.venv/Scripts/python.exe -m unittest discover -s tests -v
research/.venv/Scripts/python.exe tools/build.py
git diff --check
```

测试读取已保存的 Windows 字体度量，并在临时目录中核对字体缓存、构建、ZIP 根路径与逐文件内容、随包安装说明、压缩失败时保留旧产物、升级安装、重复卸载、故障恢复、缺失文件及路径隔离。它们不执行 GML，不证明 GMLoader 编译或游戏画面通过。

构建只写入 `dist/` 中的发行目录和 ZIP，重新计算配置，不覆盖 `src/`。如需单独检查计算结果，可以写到仓库外：

```powershell
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
research/.venv/Scripts/python.exe tools/generate_font_config.py --output "$env:TEMP\better-fonts-candidate.json"
```

生成器固定使用已校准的计算策略，不提供生产字号、缩放或偏移微调选项。出现显示问题时修正模型并重新生成，按需进行实机验证。

## 2. 在仓库外准备隔离副本

实机测试需要 Windows、匹配的原版数据、本机游戏资源和 GMLoader 配套依赖。

1. 在仓库外创建专用测试目录，记录绝对路径。
2. 从已核对的原版数据准备 loader 输入；对照 [inputs.json](../research/inputs.json) 检查版本和 hash。已经安装补丁的 `data.win` 不能冒充原版输入。
3. 复制匹配的 loader、依赖、需要的游戏资源和已构建 mod。不要把完整游戏数据、atlas 或测试副本放入 `research/` 或 `dist/`。
4. 在测试目录配置 `AutoGameStart=false`、`AutoDeleteBackup=false`，保留 `CheckHash=true`。这些设置仅用于该副本，不以关掉 hash 检查代替兼容验证。
5. 进入存档或切换设置之前，备份整个本地玩家目录。本机路径为 `%LOCALAPPDATA%\ZERO_Sievert`。记录文件清单与 hash；游戏可能自动保存或与 Steam 同步，恢复本地文件不能宣称回滚云端历史。

`install.py` 可以复制发布包，但目标目录须已存在并含 `data.win`。源配置、游戏数据和输出目录的职责保持不变。

## 3. 检查 GMLoader 编译

从隔离目录运行 loader，检查具体补丁日志：

- `better_fonts.csx` 执行完成，没有 C#、GML 导入或结构匹配异常。
- 语言构建、绘制和测量路径均按预期命中；数字只能与对应输入比较。
- 数据写出成功，额外 sanity check 作为辅助证据。

GMLoader 可能在 CSX 失败后继续写出数据。`All good` 或重编译完成提示不能替代补丁成功检查。

重定向控制台时，数据写出后等待按键可能产生 `Console.ReadKey` 异常。应核对它发生的阶段；不能把此前真正的补丁异常一起忽略。原始摘录见 [编译证据](../research/evidence/windows-font-baseline-runtime-2026-12-04.txt)。

## 4. 确认实际运行的是测试副本

启动后核对进程的可执行文件路径、输入/配置标识及新产生的运行日志。Steam 或 GPU 重启曾把隔离副本转回安装目录，因此进程存在和旧日志都不能单独作为本次测试通过的依据。

`better-fonts-runtime.log` 应记录当前语言、命中规则、实际字体路径、六档有效句柄、请求字号、缩放和垂直配置。晚注册语言需要在后续构建入口被发现，并看到对应实际 ID 的成功构建。

需要临时探针时，使用明确的测试开关或独立脚本，并在生成包中检查其缺席。当前完整实机驱动尚未整理成仓库内的一键工具；历史 TEMP 脚本不能当作其他机器必备的依赖。

## 5. 分层验证画面

每次记录输入 hash、游戏/runner/loader 版本、配置、单项改动、场景、输出尺寸和观察结果。区分静态检查、字体句柄检查、测量检查和实际画面检查。

| 层次 | 需要核对的内容 |
| --- | --- |
| 字体选择 | 真实句柄、档位、目标语言及未知字体回退 |
| 字形 | 中英混排、缺字、实际可见尺寸、采样与描边 |
| 基线 | 顶/中/底对齐；平底 H 与汉字的设计差异分开解释 |
| 多行 | 默认行框、显式 sep、换行宽度、最后一行 cell 与裁剪 |
| 变换 | 颜色/alpha、局部缩放、旋转及绘制后状态 |
| 坐标与目标 | GUI 尺寸、相机、实际输出区域、局部 surface 与合成 |
| 生命周期 | 启动、语言往返、晚注册、刷新、重启及恢复 |

按实际改动选择必要场景，不把一次菜单截图推广为全部文本通过。当前 SDF 描边保留原版逻辑宽度；验证时对照同宽度的八方向版本，检查不同局部比例、颜色和透明度。

### 描边运行探针

按前述步骤准备隔离副本、备份玩家目录并安装构建包后，复制 [outline_probe.csx](../research/tools/outline_probe.csx) 为测试副本的 `mods/csx/post/zz_outline_probe.csx`，设置 `ZS_OUTLINE_PROBE_GML` 为 [outline_probe.gml](../research/tools/outline_probe.gml) 的绝对路径，再运行 GMLoader。确认 `[outline-probe] test-only boot and drawing hooks installed` 后才能启动；任何导入错误都需先修复。

启动隔离可执行文件时为该进程设置 `SteamAppId=1782120` 和 `SteamGameId=1782120`，并核对进程绝对路径，避免 Steam 转回安装目录。探针跳过启动视频，选择首条规则命中的已注册语言，在主菜单绘制对照板，生成 720p/1080p/1440p 截图、六档度量和绘制状态 JSON，执行 French/目标语言往返，再自动退出。当前默认配置未匹配 French，用于检查非目标语言回退。不进入存档；仍需按前述流程备份、恢复玩家目录。

产物在游戏保存目录，文件名前缀为 `bf-outline-`。左右分别是原八方向与 SDF；六行分别为 `s/o=0.5/0.5、1/1、2/1、3/3`、红字绿边、正文 alpha 0.5/描边 alpha 0.25。度量 JSON 检查宽高、字体/颜色/alpha/对齐/过滤/shader 恢复和自定义 shader 回退；语言 JSON 检查专用句柄释放和非目标语言回退。删除测试 CSX 后重新编译，核对发行包和最终数据不含探针。对照板不代替真实世界文本与 surface 的验收。

可选设置 `ZS_OUTLINE_PROBE_BUNKER=1` 后再编译探针，会在对照板完成后恢复当前存档，生成地堡截图及实际使用的 SDF 档位，再自动退出。该模式会进入游戏的正常自动保存路径，必须先备份玩家目录，结束后恢复并核对全部文件 hash。

### 中英文与晚注册语言探针

在已备份玩家目录的隔离副本中，将 [language_probe.csx](../research/tools/language_probe.csx) 复制为 `mods/csx/post/zz_language_probe.csx`，设置 `ZS_LANGUAGE_PROBE_GML` 为 [language_probe.gml](../research/tools/language_probe.gml) 的绝对路径，运行 GMLoader 并确认 `[language-probe] test-only runtime hooks installed`。此轮仅启用这一种运行探针；启动方式和进程路径检查同上。

探针不进入存档，在初次字体构建之后向内存语言表新增 `mod_english_runtime_probe` 和 `mod_chinese_simplified_runtime_probe`，另注册冲突 ID `english_chinese_simplified`，使用原版对应 CSV/字体声明模拟晚注册。随后执行中英文和两个新增 ID 的切换，生成 `bf-language-*.png` 与 `bf-language-result.json`，检查六档实际字体、bitmap/SDF 宽高、逻辑行高，以及前后缀部分匹配、未匹配 French 和空 ID 的回退、冲突 ID 的日志与原版字体保留，再自动退出。它验证注册表中晚出现的 ID，不代表所有翻译 mod 的注册流程或任意字体声明都已验收。

检查结果后恢复玩家目录及全部文件 hash，移除测试 CSX，重新编译并检查最终数据中没有 `bf_language_probe` CODE。完整截图和临时数据留在仓库外，必要的小型结果与结论保存在 `research/evidence/`。

测试结束后核对正常退出和玩家文件恢复，归档必要日志/度量，移除发布包中的临时 helper、启动跳过和截图钩子。完整运行产物留在仓库外，仓库只保存必要的输入标识、文本证据和小型度量数据。

## 6. 证据与文档更新

当前证据入口统一在 [项目状态](project-status.md#验证范围)，度量公式见 [字体度量](font-metrics.md)。

新实验保留日期、输入、设置、观察和边界；失效结论直接替换，普通修订历史由 Git 保存。功能或验收范围变化时更新状态页，原理变化更新对应技术文档。`research/sources/` 中的上游源码快照保持原样。

## 研究复现

以下反汇编命令需要 Python 标准库和含原版 `data.win` 的本地研究副本。`ZS_GAME_DIR` 指向该副本；实际安装已打补丁时，先按 [隔离测试流程](#2-在仓库外准备隔离副本) 准备原版输入，不直接将修改后的数据作为原版扫描。字体度量工具另依赖 FontTools，见 [字体配置指南](font-configuration.md)。

Windows PowerShell：

```powershell
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
research/.venv/Scripts/python.exe research/tools/disassemble.py language_resolve_font uiResolveFont
research/.venv/Scripts/python.exe research/tools/disassemble.py __MODS_LanguageCreate gamedata_load
```

macOS/Linux shell或本地已下载depot：

```sh
export ZS_GAME_DIR='/本机/游戏目录'
research/.venv/bin/python research/tools/disassemble.py language_resolve_font uiResolveFont
research/.venv/bin/python research/tools/disassemble.py __MODS_LanguageCreate gamedata_load
```

检查本地输入hash：

```powershell
Get-FileHash "$env:ZS_GAME_DIR\data.win" -Algorithm SHA256
```

hash 不同则先记录游戏版本并重新解析；研究用偏移不用于生产补丁。工具需要显式配置 `ZS_GAME_DIR`。

调用表可用 `research/.venv/Scripts/python.exe research/tools/build_text_evidence.py` 生成。全量绘制规格证据按以下顺序生成，`$testDir` 是按前述流程准备的仓库外原版副本，`$gameDir` 是包含 `ZS_vanilla/ui` 的游戏目录：

```powershell
$env:ZS_GAME_DIR = $testDir
research/.venv/Scripts/python.exe -B research/tools/scan_text_resolution.py $testDir
Copy-Item research/tools/export_text_resolution.csx "$testDir/mods/csx/pre/export_text_resolution.csx"
$env:ZS_TEXT_RESOLUTION_ROOTS = "$testDir/text-resolution-roots.txt"
$env:ZS_TEXT_RESOLUTION_OUTPUT = "$testDir/text-resolution"
Push-Location $testDir
try { & .\GMLoader.exe } finally { Pop-Location }
research/.venv/Scripts/python.exe -B research/tools/build_text_resolution_evidence.py $testDir --ui-dir "$gameDir/ZS_vanilla/ui"
```

仅启用此次导出 CSX；保留 loader 的 `mods/lib` 等配套依赖。完整导出结果不入库。

导出脚本只读不代表 GMLoader 进程只读；它仍会写出测试副本的 `data.win`。运行探针尚未完整整理进仓库，保存的度量 JSON 只能支持离线回归，不能一键重放实机实验。
