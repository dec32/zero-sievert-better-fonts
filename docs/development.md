# 开发验证流程

适用输入和已验收范围见 [项目状态](status.md)。本页描述如何检查改动。

## 安装

构建需要 Python 3，运行需要与游戏输入匹配的 ZERO Sievert 专用 GMLoader。安装前保留匹配的原版数据和备份；GMLoader 默认备份后写回磁盘 `data.win`，受版本 hash 检查约束。

在仓库根目录运行：

```powershell
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
python tools/build.py
python tools/install.py
```

随后在游戏目录运行 GMLoader，确认 `Finished executing 'better_fonts.csx'` 且没有补丁异常，再启动游戏。`install.py` 只复制发布包，不负责重编译或启动。

发布包生成到 `dist/gmloader/`，包含 CSX、Noto Sans SC 和 [OFL 许可证](../mod/font/OFL.txt)，不含完整游戏数据。也可在 `.env` 中设置 `ZS_GAME_DIR`，使用 `just build` / `just install`；直接运行 Python 不会读取 `.env`。

`mod/config.json` 的 `language_id` 必须匹配游戏当前语言，示例见 [语言配置](status.md#语言配置)。修改配置后重新构建、安装、运行 GMLoader 并重启游戏。构建不会自动重算字号，生成方法见 [字体配置](font-configuration.md)。

排查时核对语言 ID、游戏目录的 `mods/fonts/NotoSansSC-Regular.ttf` 和补丁日志。运行日志 `better-fonts-runtime.log` 位于游戏保存目录，本机为 `%LOCALAPPDATA%\ZERO_Sievert`。

## 1. 不启动游戏的检查

以下示例为 Windows PowerShell，在仓库根目录运行。回归测试及配置生成器依赖 FontTools，安装方法见 [字体配置指南](font-configuration.md#准备依赖)；`build.py` 本身只使用 Python 标准库。

```powershell
python -m unittest discover -s tests -v
python tools/build.py
git diff --check
```

测试读取已保存的 Windows 字体度量，核对垂直度量模型、表选择、同字体替换、行距保护与非法参数。它们不执行 GML，不证明 GMLoader 编译或游戏画面通过。

构建只生成 `dist/gmloader/`，不会重新计算或覆盖 `mod/config.json`。检查候选配置时可写到仓库外：

```powershell
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
python tools/generate_font_config.py --output "$env:TEMP\better-fonts-candidate.json"
```

对比候选结果后再决定是否替换生产配置。字体、栅格字号、缩放与垂直参数应一起检查，保留人工调整的依据。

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

`better-fonts-runtime.log` 应记录当前语言、实际字体路径、六档有效句柄、请求字号、缩放和垂直配置。晚注册语言短暂未命中后，应继续看到成功构建。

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

按实际改动选择必要场景，不把一次菜单截图推广为全部文本通过。原版描边保持不变；风格实验需要单独明确范围和验收目标。

测试结束后核对正常退出和玩家文件恢复，归档必要日志/度量，移除发布包中的临时 helper、启动跳过和截图钩子。完整运行产物留在仓库外，仓库只保存必要的输入标识、文本证据和小型度量数据。

## 6. 证据与文档更新

当前证据入口统一在 [项目状态](status.md#验证范围)，度量公式见 [字体度量](font-metrics.md)。

新实验保留日期、输入、设置、观察和边界；失效结论直接替换，普通修订历史由 Git 保存。功能或验收范围变化时更新状态页，原理变化更新对应技术文档。`docs/note.md` 与上游源码快照保持原样。

## 研究复现

以下反汇编命令需要 Python 标准库和含原版 `data.win` 的本地研究副本。`ZS_GAME_DIR` 指向该副本；实际安装已打补丁时，先按 [隔离测试流程](#2-在仓库外准备隔离副本) 准备原版输入，不直接将修改后的数据作为原版扫描。字体度量工具另依赖 FontTools，见 [字体配置指南](font-configuration.md)。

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

hash 不同则先记录游戏版本并重新解析；研究用偏移不用于生产补丁。工具需要显式配置 `ZS_GAME_DIR`。

调用表可用 `python research/tools/build_text_evidence.py` 生成。全量绘制规格证据按以下顺序生成，`$testDir` 是按前述流程准备的仓库外原版副本，`$gameDir` 是包含 `ZS_vanilla/ui` 的游戏目录：

```powershell
$env:ZS_GAME_DIR = $testDir
python -B research/tools/scan_text_resolution.py $testDir
Copy-Item research/tools/export_text_resolution.csx "$testDir/mods/csx/pre/export_text_resolution.csx"
$env:ZS_TEXT_RESOLUTION_ROOTS = "$testDir/text-resolution-roots.txt"
$env:ZS_TEXT_RESOLUTION_OUTPUT = "$testDir/text-resolution"
Push-Location $testDir
try { & .\GMLoader.exe } finally { Pop-Location }
python -B research/tools/build_text_resolution_evidence.py $testDir --ui-dir "$gameDir/ZS_vanilla/ui"
```

仅启用此次导出 CSX；保留 loader 的 `mods/lib` 等配套依赖。完整导出结果不入库。

导出脚本只读不代表 GMLoader 进程只读；它仍会写出测试副本的 `data.win`。运行探针尚未完整整理进仓库，保存的度量 JSON 只能支持离线回归，不能一键重放实机实验。
