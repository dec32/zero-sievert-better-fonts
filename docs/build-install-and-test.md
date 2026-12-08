# 开发验证流程

适用输入和已验收范围见 [项目状态](project-status.md)。本页描述开发构建和检查流程。玩家安装说明见 [README](../README.md#install)。

## 安装

开发构建需要 Python 3.12+、在仓库根目录通过 `just setup` 准备的 `.venv/` 环境、网络或有效字体缓存，以及本机游戏目录中的原版语言/字体输入。描边 shader 构建需要 Windows 系统的 `d3dcompiler_47.dll`，不另需 SDK 或 `fxc.exe`；当前 shader 仅提供 Windows Direct3D 11 实现。运行需要与游戏输入匹配的 ZERO Sievert 专用 GMLoader。安装前保留匹配的原版数据和备份；GMLoader 默认备份后写回磁盘 `data.win`，受版本 hash 检查约束。

在仓库根目录运行：

```powershell
.venv/Scripts/python.exe tools/build.py
.venv/Scripts/python.exe tools/install.py
```

`just install` 依次构建、部署并自动在目标游戏目录运行 GMLoader；直接运行 `tools/install.py` 也会在部署后自动编译。命令先检查 GMLoader 可用，再预检发行包与目标路径、卸载上次安装、记录清单并复制模组文件。缺少 loader 时不会先删除旧安装。

自动编译与集成测试共用 [GMLoader 执行与日志检查](../tools/game/gmloader.py)，要求补丁明确执行完成且没有提前错误，不能以 `All good` 代替成功。执行期间临时设置 `AutoGameStart=false`，结束或失败后按原字节恢复 INI，不自动启动游戏；保留其他配置。编译失败时命令返回非零，保留已部署文件和游戏目录中的 `GMLoader.log`，不宣称安装生效。

构建生成 `dist/better-fonts/` 和 `dist/better-fonts.zip`：目录与 ZIP 内容相同，顶层仅包含 `mods/`，包含原样复制的 CSX/GML、生成的字体配置、描边用的 `outline.bin`、SC、TC、JP 三份地区成品（三个成品均含 Gowun 韩文覆盖层与 Jura 500 西文覆盖层）。包内不含 GMLoader、开发工具或游戏数据；玩家不需要 Python 或 FontTools。可直接使用 `just build` / `just install`，不需要创建 `.env`。定位顺序为 `--game-dir` 显式参数、非空 `ZS_GAME_DIR`、Steam 注册表/默认位置及库清单；支持其他磁盘上的 Steam 库。多个有效安装时停止并要求显式选择，错误的显式路径不会回退到另一个安装。非 Steam 安装和隔离副本可用 `--game-dir` 或 `.env` 中的 `ZS_GAME_DIR` 覆盖；直接运行 Python 不会读取 `.env`。只读查看定位结果可执行 `.venv/Scripts/python.exe -m tools.game.paths`。

语言选择按[固定策略](font-configuration.md)执行，不维护语言配置文件或正则。构建按地区成品自动计算四组字号、基线与行距；修改来源或构建逻辑后重新构建、安装、运行 GMLoader 并重启游戏。不要手工修改 `dist/` 中的生成配置。

排查时核对语言 ID、生成配置在游戏目录中所引用的 `mods/BetterFonts/fonts/sc.ttf`、`tc.ttf` 或 `jp.ttf` 和补丁日志。运行日志 `better-fonts-runtime.log` 位于游戏保存目录，本机为 `%LOCALAPPDATA%\ZERO_Sievert`。

发布渠道共用同一套内容：Nexus Mods / GitHub Releases 分发 ZIP，Workshop 使用对应目录内容或 ZIP 作为下载载荷；当前不生成 Workshop 原生模组入口，也不自动上传 Workshop。各发布页需明确依赖 GMLoader，订阅后仍需部署和运行 GMLoader。管理器的路径与生成文件处理见下节。本页的清单安装器用于开发测试，不与管理器混用。Workshop 上传/订阅、MO2 和 Vortex 的实际流程尚未验收，不能仅凭 ZIP 结构宣称完整兼容。

工坊安装器、GMLoader 自动下载和自动更新的拟议方案见[工坊发布与自动更新设计](workshop-auto-update-design.md)，尚未实现。

## GitHub Release

```powershell
just release
# 等价于 just release github
# 直接运行时可指定游戏目录：
.venv/Scripts/python.exe tools/release.py github --game-dir 'D:/SteamLibrary/steamapps/common/ZERO Sievert'
```

发布命令沿用 Better Trans 的滚动 `nightly` 流程，只支持 GitHub。需要 Git、已通过 `gh auth login` 登录且有仓库发布权限的 GitHub CLI，以及正常构建所需的 Windows 环境和游戏输入；`just` 会加载 `.env` 中的 `ZS_GAME_DIR`。

命令先检查 GitHub 登录状态并重新构建，再删除旧 `nightly` Release、本地标签和 `origin` 上的标签，最后创建标题为 `Nightly Build` 的 Release，上传 `dist/better-fonts.zip`。首次发布允许旧对象不存在；清理命令的非零返回不会中断流程，创建或上传失败则返回非零，已删除的旧 Release 不会自动恢复。

ZIP 来自当前工作区；命令不提交或推送代码，GitHub 自动从远端默认分支创建标签，因此发布前应自行提交并推送对应改动。命令不会运行 `just test`，发布前仍需完成本页的检查。不会上传 Nexus Mods 或 Steam Workshop。

## 管理器部署与排查

按 [GMLoader 上游指南](https://github.com/Senjay-id/GMLoader/wiki/Users-guide)配置 ZERO Sievert 的 MO2 插件或 Vortex 扩展。MO2 要求将 GMLoader 本体手动安装在游戏目录，再从 MO2 运行 GMLoader 和游戏，让补丁输入和运行时字体资源都可见；Vortex 需先启用并部署模组，再运行其 GMLoader 工具入口。不要从下载目录、Workshop 条目目录或管理器暂存目录运行 GMLoader，也不要将管理器部署与手动复制、清单安装器叠加使用。

MO2 生成的文件可能位于 Overwrite 或配置的输出模组中。切换配置档时核对当前生效的 `data.win` 是否对应该配置档；旧输出可能覆盖新结果。按插件与 loader 指南处理输出，不混用不同配置档的数据。更新、禁用或卸载后，先更新部署，再从同一管理器环境重新编译；只取消勾选或取消订阅不会撤销已编译的改动。

出现问题时收集游戏、模组及 GMLoader 版本、安装方式、语言 ID、`GMLoader.log` 和保存目录中的 `better-fonts-runtime.log`。遇到 hash 不匹配先核对版本、原版数据与备份；不以关闭检查作为兼容性解决办法。补丁日志的检查方法见下文。

## 卸载与重复安装

```powershell
just uninstall
# 或 .venv/Scripts/python.exe tools/uninstall.py --game-dir 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
```

`just uninstall` 不依赖构建、字体下载或 `dist/`。它读取游戏目录中的 `mods/BetterFonts/install-manifest.json`，只删除上次安装记录的文件及空的本项目目录，保留其他 mod 和未记录文件。文件已不存在时跳过，多次执行仍成功；清单损坏、权限不足或路径异常时明确失败。

安装清单包含 `schema_version: 1`、`state` 和相对于游戏根目录的 `files` 数组。安装器在复制前原子写入 `state: "installing"` 的计划清单，成功后改为 `"complete"`。安装中断后，计划中的缺失文件会被跳过，已复制的文件仍可清理。复制失败会立即尝试卸载；删除失败时保留清单，解决文件占用或权限问题后重试。

`install.py` 自己调用卸载函数，直接运行 Python 与 `just install` 行为一致。新包必须先通过完整性、路径和目标冲突检查；缺失新包不会先删除旧安装。卸载旧版失败时不复制新文件；未被旧清单记录的同名文件不会被覆盖。安装清单是游戏目录中的安装状态，不是构建输入或字体 lock 文件，不提交到仓库。

从旧 `mods/better-fonts/` 升级时，工具读取旧清单，清理已记录文件后安装到 `mods/BetterFonts/`；没有清单的旧布局只清理可识别的入口、运行资源和配置引用的字体，保留未记录文件。

没有清单时，工具只迁移能识别为 better-fonts 的旧入口、独立 GML/配置及配置引用的字体；最初嵌入式版本只清理已知的 `mods/fonts/NotoSansSC-Regular.ttf` 和 `OFL.txt`。不会扫描并清空整个共享字体目录。完全没有旧安装时直接跳过；无法识别的文件保留。

工具拒绝越界路径、绝对路径、符号链接及 Windows junction，不递归删除共享的 `mods/` 或 `mods/csx/post/`。卸载不要求 `data.win` 仍存在，也不修改它。**文件卸载后仍需运行 GMLoader，从匹配备份重新生成不含本补丁的 `data.win`。**

根目录的 `just setup` 用 `requirements.txt` 准备 `.venv/`，`just test`、`just build` 和 `just install` 只使用这套环境；`just uninstall` 只用系统 Python。研究工具独立使用 `research/.venv/` 和 `research/requirements.txt`，在 `research/` 内运行 `just setup` 准备。删除或重建研究环境不影响正常构建和安装。两套环境以及 `.cache/` 均不提交 Git。

## 1. 不启动游戏的检查

以下示例为 Windows PowerShell，在仓库根目录运行。回归测试及配置生成器依赖 FontTools，安装方法见 [字体配置指南](font-configuration.md#准备依赖)；构建同样使用 FontTools 计算配置。

```powershell
just test
git diff --check
```

Python 代码由回归测试执行；JavaScript 测试宿主随 Node.js 回归执行，C# 结构适配器由离线夹具编译，完整 CSX、GML 和 HLSL 由 `just test` 的构建及隔离 GMLoader 流程验证。

`just test` 依次运行回归测试、构建发行包、执行真实 GMLoader 的隔离编译与输出检查；任一阶段失败立即停止，全程不安装或启动游戏。需要本机游戏、匹配原版备份、GMLoader 和 PowerShell，详细过程见 [GMLoader 编译检查](#3-检查-gmloader-编译)。

回归测试读取已保存的 Windows 字体度量，并在临时目录中核对字体缓存、构建、ZIP 根路径与逐文件内容、压缩失败时保留旧产物、升级安装、重复卸载、故障恢复、缺失文件及路径隔离。若只需离线回归，可直接运行 `.venv/Scripts/python.exe -m unittest discover -s tests -v`；该部分不执行 GML，也不证明游戏画面通过。

### 离线 SDF 检查

[SDF 回归](../tests/test_sdf.py)使用 Node.js 执行生产 GML 渲染函数的兼容语法子集，mock 原生绘制函数，检查八种入口、换行/行距、旋转/缩放、四角颜色、透明度、缓存和状态恢复；这不是真实 runner 或 GPU 执行。PowerShell 直接编译/执行生产 CSX 中的纯 C# 描边改写函数，检查完整绘制组接入、结构不匹配拒绝、成功时跳过原绘制及 dropShadow 优先级。缺少 Node.js/PowerShell 时对应测试明确跳过。

普通正文的同一回归还检查原生 bitmap 的字号/基线补偿、GUI 与局部 surface 分流、倍率缓存复用/淘汰/释放、过滤恢复、非目标字体与自定义 shader 回退、字体页预算，以及滚动框预乘写入/合成、嵌套和整体透明度。CSX 夹具检查基础、Credits、Map 三种滚动框均须通过同一个适配器成对接入，透明黑颜色的具名/十六进制写法可接受，结构改变时拒绝。

公共像素策略另检查 GUI 输出区域/client 高度不一致、带黑边的输出尺度、原生 AA 点采样、surface 栅格原点对齐和状态恢复；实际缩放及旋转仍为线性过滤。采样探针还输出 `bf-bitmap-sharpness.png`：左右分别为原生 AA 字形的线性/点采样，八行对应局部 0/0.25/0.5/0.75 像素位置，前四行整数合成、后四行半像素合成。`bf-bitmap-phase-*-{linear,point,production}.png` 保存中间目标；点采样参考与生产输出都在最终垂直栅格原点取整，线性对照保留原小数位置；分析工具要求生产输出与这一点采样参考逐像素相同，且保留半透明 alpha。梯度能量只是固定像素对照的边缘变化指标，不是可读性评分。完整任务页仍需玩家验收。

### 普通正文采样探针

这是单独的研究流程，不属于 `just test`。先构建当前包，准备带原始资源、匹配 `backup.win`、游戏 executable 和 GMLoader 的仓库外副本，要求 `AutoGameStart=false`、`CheckHash=true`，关闭其他游戏进程，并确保 Steam 已运行且可初始化：

```powershell
research/.venv/Scripts/python.exe research/tools/run_text_sampling_probe.py --isolated-dir 'D:/experiments/zero-sievert' --output .cache/text-sampling-chinese --language-id chinese_simplified
research/.venv/Scripts/python.exe research/tools/analyze_text_sampling.py .cache/text-sampling-chinese
```

英文将语言 ID 改为 `english` 并使用独立输出目录。探针在副本启动 runner，完成 720p/1080p 固定样本、六档布局与 SDF 检查、原生 surface 像素读回，以及真实菜单中各 60 帧的逻辑字号/输出密度字号/逻辑字号/输出密度字号对照（均为原生 bitmap）；截图位于计时窗口之外。它不读取存档场景，结束后按 SHA256 恢复本地玩家文件；副本的 `data.win` 仍为测试数据，不能用于正常游玩或复制回安装目录。输出包括原始结果、编译日志、参考 PNG、画面对照和分析 JSON。

#### 候选字体的字面换算

`--font` 可将本地 TTF 仅注入隔离副本，按真实语言 ID 对应的度量策略重新计算配置，不修改源配置、发布包或正式安装。它同时生成 Win clipping、hhea、typo 控制字体，并记录六档 1×/2×/4× 请求、真实行框与 `H` cell 基线、包装后的多行高度。控制字体只在副本使用；typo 控制显式提升 OS/2 版本以使 USE_TYPO_METRICS 位有效。

```powershell
research/.venv/Scripts/python.exe research/tools/run_text_sampling_probe.py --isolated-dir 'C:/external/zero-sievert' --output .cache/merged-sc-runtime/chinese --language-id chinese_simplified --font .cache/font-candidates/kosugi/fonts/sc.ttf
research/.venv/Scripts/python.exe research/tools/analyze_font_conversion.py --font .cache/font-candidates/kosugi/fonts/sc.ttf --runtime .cache/merged-sc-runtime/chinese/bf-bitmap-result.json --isolated-dir 'C:/external/zero-sievert' --output .cache/merged-sc-runtime/chinese/conversion-analysis.json
research/.venv/Scripts/python.exe research/tools/analyze_text_sampling.py .cache/merged-sc-runtime/chinese
```

英文策略改用 `--language-id english` 和独立输出目录。换算分析与图像采样分析分别写 `conversion-analysis.json`、`analysis.json`，不要使用同一文件名。副本除 `ZS_vanilla` 外还需要根目录的 `template_index.json`、模板 `.bin`、音频和视频等运行资源；只复制 loader、exe 和语言文件不能形成有效实验。启动诊断见 `runner-console.log`。结果与范围见[字体度量](font-metrics.md#缝合字体的定标边界)，不据菜单计时宣称完整性能验收。

对照板左/中列为四倍字形的最近邻/双线性缩小，右列为当前原生字号方案。面积参考只用于分析旧大字号缩小，不应用于给不同字号 hinting 的字形作画质排名。输出中记录窗口/GUI 高度、缓存及六档局部 surface 布局一致性、SDF 源字号与绘制状态。完整 NPC 任务页或 PDA 仍需现场验收，证据见 [原生正文结果](../research/evidence/native-bitmap-rendering-2026-12-05.json)。

#### 逐字基线探针

当前默认配方的逐字诊断复用采样驱动的隔离、编译和玩家文件恢复流程：

```powershell
research/.venv/Scripts/python.exe research/tools/run_text_sampling_probe.py --isolated-dir 'C:/external/zero-sievert' --output research/.cache/glyph-baselines --glyph-baselines
research/.venv/Scripts/python.exe research/tools/analyze_glyph_baselines.py research/.cache/glyph-baselines --evidence research/evidence
```

先用生产环境构建当前配方和发行包。探针按 `--language-id` 选择实际地区与度量配置，从该地区构建报告取得两个真实输入，比较源字体、合并成品、去 hinting 对照、原版 Silver 和合成矩形；缓存的源字体应仍可读取。默认是简中 SC/cjk，英文加 `--language-id english` 并使用单独输出目录，会测量 TC/lgc，保留证据的文件名也带地区/策略。`--glyph-baselines` 不与 `--font` 或 `--routing` 混用。生成的控制字体、全量像素格和中间分析留在忽略的 `research/.cache/`；`--evidence` 才保留输入指纹、原始 runner JSON、相关测量和标注图。

原生比较按实测平底 `H` cell 对齐坐标基线，不按每个字的底部单独移动；预测 ascent 另行记录。字形格固定为 26 列、128×192 px，像素底边采用右/下排他边界，同时记录非零 AA 和 >=128 两种阈值。普通正文、半像素位置、1×/2× 与零半径 SDF 字芯各自留样，另比较「返回」和数字整串原生绘制与生产正文包装。结果和解释见[逐字底边](font-metrics.md#逐字底边与旧-sc-组合)，不能把这些受控样本当作全部实际页面的验收。

#### 自动捕捉 runner 错误

采样/语言、SDF 菜单和 AI until 三个实机研究驱动共用 [capture_probe_errors.csx](../research/tools/capture_probe_errors.csx) 与 [probe_errors.py](../research/tools/probe_errors.py)。钩子只编译进隔离数据，在第一个原版全局初始化之前注册 [`exception_unhandled_handler`](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Debugging/exception_unhandled_handler.htm)，保留游戏原有 `trace_error` 和 `show_error`。它记录引擎提供的错误正文、完整 `longMessage`、脚本、行号及调用栈，处理器配置返回码 73；无需读取或点击报错弹窗。

当前运行的日志在恢复玩家文件前复制到输出目录，驱动将已捕捉的错误判为失败，不再只等待结果文件：

- `bf-probe-crash.json`：引擎异常结构。
- `bf-probe-crash.txt`：可直接阅读的错误正文和调用栈。
- `runner-console.log`：stdout/stderr，包括初始化诊断。
- `run-status.json`：采样/语言驱动额外记录成功或失败、异常、runner 返回码及玩家文件 SHA-256 恢复结果。

SDF 菜单驱动使用其 `--output`；AI until 驱动仍在隔离目录保存结果。新一轮会清除上述两个旧 crash 副本，玩家原有文件则由备份恢复。编译失败另查保存的 GMLoader 日志；原生进程崩溃、卡死、处理器自身失败或游戏后续替换异常处理器的情况，仍需控制台日志和超时诊断，不能声称一定生成异常 JSON。

已用 Steam 未运行时的 `trace_error → __db_init` 启动错误复现并自动捕捉，错误正文与原弹窗一致，进程自动退出，22 个玩家文件恢复后逐文件 SHA-256 一致，见[错误捕捉证据](../research/evidence/runtime-probe-error-capture-2026-12-06.json)。此次共用钩子在采样驱动实机验证；SDF 菜单和 AI 驱动的接入仅完成 Python 语法检查，未据此宣称两套探针重新运行通过。

### 全量文字采样链路审计

静态工具只读输入，不启动 loader 或 runner，不写游戏数据。导出的完整游戏源码仅放在忽略的缓存目录：

```powershell
pwsh -NoProfile -File research/tools/inspect_text_sampling.ps1 -OriginalData "$gameDir/backup.win" -LibraryDirectory "$gameDir/mods/lib" -OutputFile .cache/resampling-audit/original.json -ExportDirectory .cache/resampling-audit/original
pwsh -NoProfile -File research/tools/inspect_text_sampling.ps1 -PatchedData "$gameDir/data.win" -LibraryDirectory "$gameDir/mods/lib" -OutputFile .cache/resampling-audit/installed.json -ExportDirectory .cache/resampling-audit/installed
research/.venv/Scripts/python.exe research/tools/audit_text_resampling.py --audit .cache/resampling-audit/original.json --sources .cache/resampling-audit/original --ui-dir "$gameDir/ZS_vanilla/ui" --output .cache/resampling-audit/review
```

原版模式要求输入 hash 匹配 `research/inputs.json`；已安装模式记录实际输入 hash。工具扫描全部根的直接调用和函数引用，导出绘制相关根、调用图及 shader 源；UI 分析另读取构造器继承、重复注册和 build 祖先，不能以直接调用图替代动态 UI 关系。输出包括逐控件 TSV、类型/文件 manifest、19 个 surface 声明、跨文件调用及未解析变量目标。出现反编译失败、未知类型或不平衡 UI 结构时须先检查，不以部分清单当全量结果。

运行采样探针还会生成 `bf-bitmap-chain-*`：bitmap/SDF 各自做整数或半像素偏移的 0–3 次 PMA 合成，分析工具根据探针记录的策略检查结果：历史线性策略的半像素复制应复现边缘扩散；公共像素策略在整数和半像素位置都应保留覆盖率及梯度能量。探针也实际构造三种 UI 容器，分析工具检查内部 RGBA 一致、PMA 覆盖率及状态恢复。`bf-bitmap-direct-gui.png` 比较直接 GUI 的生产 wrapper / 同字形点采样 / SDF 正文；`bf-bitmap-gui-mapping.png` 与 JSON 的 `gui_mapping` 独立记录定位色块、GUI、窗口和 application 输出区域。它们是受控样本，不替代所有真实页面、输出模式和 mod 的运行验证。当前结论见 [链路审计](text-rendering-paths.md#重复采样与软化排查)。

### 内存编译检查

在 Windows PowerShell 中，还可使用本机 GMLoader 随附的编译库，对匹配的原版输入运行完整的内存编译检查：

```powershell
.venv/Scripts/python.exe tools/build.py
pwsh -NoProfile -File research/tools/check_font_patch.ps1 `
  -OriginalData 'D:\ZERO Sievert\backup.win' `
  -LibraryDirectory 'D:\ZERO Sievert\mods\lib' `
  -PackageDirectory dist/better-fonts
```

该工具读取数据与依赖，执行完整生产 CSX，将修改仅保存在内存，并检查六个描边根中各有一次接入调用。它不运行 GMLoader、不调用 `UndertaleIO.Write`、不安装模组、不启动游戏，也不访问玩家目录；编译诊断留在 `.cache/font-patch-check/`。独立 PowerShell 宿主不保证与 GMLoader 的 `GameSpecificData` 加载环境一致，不能代替 `just test` 的真实流程检查。结果与覆盖边界见 [离线结果](../research/evidence/sdf-offline-2026-12-05.json)。全 SDF 的画面、真实 surface 合成与实际 GPU 状态仍需在允许启动隔离游戏后另行验收。

构建只写入 `dist/` 中的发行目录和 ZIP，重新计算配置，不覆盖 `src/`。如需单独检查计算结果，可以写到仓库外：

```powershell
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
.venv/Scripts/python.exe tools/generate_font_config.py --output "$env:TEMP\better-fonts-candidate.json"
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

发布前运行完整检查：

```powershell
just test
# 单独排查 GMLoader 时，先构建，再直接调用驱动：
.venv/Scripts/python.exe tools/build.py
.venv/Scripts/python.exe tests/check_gmloader.py
```

[集成驱动](../tests/check_gmloader.py)从本机安装只读复制 loader、完整 `GameSpecificData`、原有 builtin/after 和 ZERO Sievert 支持脚本、匹配原版 `backup.win` 与当前发行包到新建临时目录，不复制游戏可执行文件或玩家数据。`GameSpecificData` 是反编译环境的一部分，不能省略：其中类型定义会将整数颜色输出成 `#RRGGBB` 或具名常量；缺失时的通过结果不代表真实安装流程。报告记录定义文件 hash，回归测试检查该目录被完整保留。测试副本固定 `AutoGameStart=false`、`AutoDeleteBackup=false`、`CheckHash=true`，禁用转换/isolated-mod 模式，拒绝越界配置路径。

驱动分别运行标准流程及 `draw_set_colour` → `draw_set_color` 等价别名夹具，保留真实 builtin、post、写出与 sanity check 阶段。每次都要求补丁明确执行完成、六个描边根匹配、没有提前的错误/警告；即使出现 `All good` 或 loader 返回 0，任何脚本错误仍会失败。唯一容许的非零退出是全部成功阶段之后、重定向控制台引起的已知 `Console.ReadKey` 错误，其他错误仍拒绝。

写出后，复用 [检查工具](../research/tools/check_font_patch.ps1)的 `-PatchedData` 模式重新读取 `data.win`，确认仅有描边 shader、原生 bitmap 与目标像素/合成 helper 存在，普通正文没有 shader 切换，六个描边根各有一次接入调用，三种 UI surface 根各有一次 begin/draw 接入，且运行时只有两个描边适配器调用 SDF 绘制核心，普通正文没有接入；不以日志代替序列化结果验证。需要 Windows、本机 loader 及可加载其依赖的 PowerShell，无研究 Python 环境依赖。结果与日志保存在 `.cache/gmloader-tests/`，成功时清理临时游戏数据，失败时保留隔离目录；`--keep-sandbox` 可保留成功副本。

这项检查不会运行安装器或启动游戏，能在玩家游戏运行时检查仓库构建包，但不证明字体实际画面或完整游戏流程通过。输入、旧版失败和修复结果见 [GMLoader 集成证据](../research/evidence/gmloader-integration-2026-12-05.json)。

从隔离目录运行 loader，检查具体补丁日志：

- `better_fonts.csx` 执行完成，没有 C#、GML 导入或结构匹配异常。
- 语言构建、绘制和测量路径均按预期命中；数字只能与对应输入比较。
- 数据写出成功，额外 sanity check 作为辅助证据。

GMLoader 可能在 CSX 失败后继续写出数据。`All good` 或重编译完成提示不能替代补丁成功检查。

重定向控制台时，数据写出后等待按键可能产生 `Console.ReadKey` 异常。应核对它发生的阶段；不能把此前真正的补丁异常一起忽略。原始摘录见 [编译证据](../research/evidence/windows-font-baseline-runtime-2026-12-04.txt)。

## 4. 确认实际运行的是测试副本

启动后核对进程的可执行文件路径、输入/配置标识及新产生的运行日志。Steam 或 GPU 重启曾把隔离副本转回安装目录，因此进程存在和旧日志都不能单独作为本次测试通过的依据。

`better-fonts-runtime.log` 应记录当前语言、选择的地区/度量组、实际字体路径、六档有效句柄、请求字号、缩放和垂直配置。晚注册语言需要在后续构建入口被发现，并看到对应实际 ID 的成功构建。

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

启动隔离可执行文件时为该进程设置 `SteamAppId=1782120` 和 `SteamGameId=1782120`，并核对进程绝对路径，避免 Steam 转回安装目录。探针跳过启动视频，选择首组计算结果对应的已注册语言，在主菜单绘制对照板，生成 720p/1080p/1440p 截图、六档度量和绘制状态 JSON，执行 French/目标语言往返，再自动退出。French 现在按默认 tc/lgc 规则处理。不进入存档；仍需按前述流程备份、恢复玩家目录。

产物在游戏保存目录，文件名前缀为 `bf-outline-`。左右分别是原八方向与 SDF；六行分别为 `s/o=0.5/0.5、1/1、2/1、3/3`、红字绿边、正文 alpha 0.5/描边 alpha 0.25。度量 JSON 检查宽高、字体/颜色/alpha/对齐/过滤/shader 恢复和自定义 shader 回退；语言 JSON 检查专用句柄释放和非目标语言回退。删除测试 CSX 后重新编译，核对发行包和最终数据不含探针。对照板不代替真实世界文本与 surface 的验收。

可选设置 `ZS_OUTLINE_PROBE_BUNKER=1` 后再编译探针，会在对照板完成后恢复当前存档，生成地堡截图及实际使用的 SDF 档位，再自动退出。该模式会进入游戏的正常自动保存路径，必须先备份玩家目录，结束后恢复并核对全部文件 hash。

### 主菜单 SDF 性能探针

先按隔离流程准备外部副本并关闭游戏，构建当前发行包，再运行：

```powershell
research/.venv/Scripts/python.exe research/tools/run_sdf_menu_probe.py --isolated-dir "$testDir" --all-text-sdf --output .cache/sdf-performance/chinese
# 英文对照
research/.venv/Scripts/python.exe research/tools/run_sdf_menu_probe.py --isolated-dir "$testDir" --all-text-sdf --language-id english --output .cache/sdf-performance/english
```

`--all-text-sdf` 仅在测试副本中恢复先前的普通正文 SDF 路径，用于复现历史缓存问题；生产代码只对描边使用 SDF。不加此参数可检查当前生产绘制，普通菜单文字的 SDF 调用应为零。

[驱动](../research/tools/run_sdf_menu_probe.py)只对隔离副本加入 [计时钩子](../research/tools/sdf_menu_probe.csx)与 [菜单探针](../research/tools/sdf_menu_probe.gml)，使用完整 `GameSpecificData`。先以 2048 页预热 40 帧，随后每 20 帧依次使用原生页预算、2048、原生预算、生产策略；阶段转换时释放 SDF 句柄以便按新预算重建。比较每阶段最后 10 帧，避免冷建字形和切换开销。探针保持游戏本来的 GUI 设置，记录 `delta_time`、菜单 Draw 耗时、SDF 调用耗时、每档调用次数/耗时、GUI 宽高以及字体创建事件。两次原生预算阶段用于排除一次性预热的影响；`delta_time` 含完整帧间隔，不等同于 GPU 专项计时。

探针不进入存档，启动前备份玩家目录，结束后恢复并核对全部文件 hash。120 帧结束后自动退出，保存默认页与生产策略的截图、JSON 及编译日志；重新编译隔离数据移除测试 CODE。菜单新闻内容和帧同步会影响帧间隔，不能把一次菜单结果推广为所有语言、文本、分辨率或设备均已通过。完整截图与逐帧原始结果留在 `.cache/`，小型汇总在 [性能证据](../research/evidence/windows-sdf-menu-performance-2026-12-05.json)。

### 固定语言选择探针

在准备好的完整隔离副本上运行：

```powershell
research/.venv/Scripts/python.exe research/tools/run_text_sampling_probe.py --isolated-dir 'C:/external/zero-sievert' --output .cache/fixed-language-policy/runner --routing
```

驱动复用玩家目录备份/恢复和真实 GMLoader 流程，加载 [language_probe.csx](../research/tools/language_probe.csx) 与 [language_probe.gml](../research/tools/language_probe.gml)。依次切换简中、日文、韩文、繁中测试条目、英文、俄文、法文和非官方简中测试 ID，核对地区、度量与六档真实句柄路径。原版不含繁中语言条目，因此繁中和非官方 ID 仅克隆原版简中数据用于验证选择逻辑，不是翻译内容验收。非官方简中 ID 应走 tc/lgc 默认值，空 ID 应不选择配置。

输出为 `bf-language-result.json`、截图和编译日志。探针不进入存档，结束后恢复并核对全部玩家文件 hash；不得把测试 `data.win` 复制回正式安装。

### AI until 字段回归

在已准备完整游戏资源、匹配原版 `backup.win` 和 GMLoader 的仓库外隔离副本中，关闭游戏，设置 `AutoGameStart=false`、`CheckHash=true`，移除其他实验探针，先构建发行包，再运行：

```powershell
.venv/Scripts/python.exe tools/build.py
python research/tools/run_ai_until_probe.py --isolated-dir 'D:\isolated-zero-sievert'
```

[驱动](../research/tools/run_ai_until_probe.py)将 [CSX 探针](../research/tools/ai_until_probe.csx)临时追加到隔离副本中的生产入口，直接复用 `PatchUntilMembers` 编译 [GML 回归](../research/tools/ai_until_probe.gml)，再启动游戏。10 项断言覆盖实际 `__ai_human_can_search` 的截止时间前/等于/后、阻塞及知识条件，以及嵌套字段和数组内结构体的读取、赋值、比较和原字段更新。结果保存到隔离目录的 `ai-until-result.json`；失败、超时或缺失结果均报错。测试不加载玩家存档，运行前备份玩家目录并在结束时恢复文件。

驱动会在结束时移除 CSX 中的测试钩子，但已生成的隔离 `data.win` 仍含探针，必须重新编译后才能用于其他测试。不要将其复制回正式游戏或发行包。该检查需要真实 Windows runner 与游戏数据，不属于普通离线 unittest。旧 accessor 实现会在第一个断言前复现 `unable to convert string "until" to int64`；修复版通过 10 项，见 [原始结果](../research/evidence/windows-ai-until-2026-12-05.json)。此证据不代替完整战局与全部 AI 分支验收。

### 逐字基线与金额原点检查

`run_text_sampling_probe.py --glyph-baselines` 除原生、合并与包装对照外，还记录金额 `581167` 在四种输出倍率、独立 x/y 小数位置和 top/middle/bottom 对齐下的像素。`analyze_glyph_baselines.py <输出目录>` 的 `currency` 字段按阈值 128 分割数字，报告各字可见底边和最大高低差；检查样本与源字体覆盖保持分开，不能把源一致性当成所有绘制坐标已通过。

A/B 可以通过 `--runtime-source research/.cache/old-runtime.gml` 指定保存的旧运行时，覆盖仅发生在隔离副本中。报告记录运行时指纹和玩家文件恢复结果。比较时保持配方、字体、配置、probe 及倍率/坐标条件相同；已生成的隔离 `data.win` 含研究钩子，不作为发行包。

#### 实际库存金额路径

在完整仓库外副本、Steam 可初始化且无其他游戏进程时运行：

```powershell
research/.venv/Scripts/python.exe research/tools/run_text_sampling_probe.py --isolated-dir 'C:/external/game-copy' --output research/.cache/inventory-actual --inventory-currency
```

此模式明确加载本地 1 号存档、进入真实地堡，再调用 `player_action_open_inventory()` 打开原始 `inventory_player.ui`。探针记录金额控件的类型、bounds、对齐、字体档位、GUI 矩阵和最终原生绘制参数，并复用它正在使用的字体句柄做小数原点与 sep 对照。测试时仅在副本中强制逻辑焦点并禁用云存档，结束后恢复并核对玩家文件。不要与“不加载存档”的合成字形探针混为同一种验证。

A/B 用 `--runtime-source` 指定旧运行时；可选 `--font` 只改变副本中的候选字体配置。用 `analyze_inventory_currency.py <旧输出> <新输出> --screenshot <原截图> --evidence <JSON路径>` 生成真实库存前后比较。该分析器针对本次 1280×720、金额 581167 的固定复现条件；图片仅放研究缓存。

### 截图辅助文字

`research/tools/screenshot_caption.csx` 和 `.gml` 仅用于截图，不进入发行包。安装到游戏目录的 `mods/csx/post/zz_bf_screenshot_caption.csx` 和 `mods/BetterFontsScreenshot/caption.gml`，在已安装 Better Fonts 的基础上重新运行 GMLoader。辅助脚本在 controller Draw GUI 末尾将固定文案居中显示在本地玩家头顶，随玩家和相机移动；使用当前语言档位 0 的公共描边入口，暖白正文、黑色描边。文案和竖直距离在 `.gml` 中调整，修改后重新复制、编译并重启游戏。

取消时删除游戏目录中这两个辅助文件，再运行 GMLoader 并重启游戏。这些文件不由正式安装清单管理；辅助脚本不启动游戏或加载存档。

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
