# Windows 字号映射与清晰度验证（2026-12-04）

后续状态：按用户要求，NPC/地点名称细描边已撤回，所有文字保留原版描边。正式数据已重新编译；反编译核对两处名称调用和两个原版描边 helper 的颜色、缩放与偏移均已保留，见 [恢复原版描边的证据](../research/evidence/windows-original-outline-2026-12-04.txt)。下文的细描边结果与截图保留为当时的实验记录；四倍建字形、基线和行距修复继续保留。

## 结论

本机游戏 1.4.13 已运行本分支的四倍建字形补丁。中文主菜单、设置页、English/Better Trans 往返切换，以及地堡酒保、博士、联络员、火车名称显示通过检查。地堡名称在 1280×720、1920×1080、2560×1440 输出下均取得引擎截图，字形已不再沿用旧的小号字体放大效果。

六档建字形字号为 `33, 38, 46, 68, 91, 172`，绘制与测量比例均为 `0.25`；最终等效字号为 `8.25, 9.5, 11.5, 17, 22.75, 43`。`font_sizes` 仍保存度量工具计算的连续理想值。本轮没有手改六档配置；用生成工具向仓库外输出候选配置，结果与生产配置一致。

六档中英混排样本分别绘制了测量边框，字形位于边框内。另比较了纹理过滤开关，没有据此引入全局 GPU 状态修改。角色交互提示继续使用原描边；只将 controller 的两处 NPC/地点名称描边从 1 GUI 单位改为约 1 输出像素。文字位置、字号、语言偏移和对齐仍由原 helper 处理；其他语言保留原描边。

## 编译故障及修复

初次运行本分支，字体补丁整体导入失败。新接管的 AI 调试绘字入口使三个根 CODE 也需要重新编译：

- `gml_GlobalScript_ai_human_combat`
- `gml_GlobalScript_ai_investigation`
- `gml_GlobalScript_ai_perception`

Underanalyzer 输出的 `.until` 字段访问被 GMLoader 编译器解析为保留字，出现 `Expected variable or function call after dot`。现在只对这些被改写的根 CODE 将访问改为 `[$ "until"]`，保留同一 struct 字段的读写语义。

修复后记录 `queued 5 draw roots, 58 text roots, 33 measurement roots and 2 language roots`，随后出现 `Finished executing 'better_fonts.csx'`，GML 导入、数据写出和 sprite 检查通过。重定向控制台运行在最后等待按键时仍有 `Console.ReadKey` 异常；它发生在数据写出后，与此前的编译异常有区别。

`bf_settings()` 同时改为静态配置缓存，避免每次绘字及八方向描边都重新分配配置 struct/数组。

## 测试方式与证据

原版输入 SHA-256 仍为 `169cdb80a94561b311a6a1e0e9b86f4fcd1235f332829a0693701ccb2e348092`，与 loader 的版本 hash 检查匹配。GMLoader 版本 1.1.0.0。完整数据、字体、导出源码、日志和截图均留在仓库外的 `%TEMP%/better-fonts-sizing-20261204-193418`。

桌面控制的 native pipe 不可用，重连后仍失败。本轮使用隔离副本中的临时游戏内驱动调用真实 `language_set_new_language`、页面替换和 `saveslot_resume`，并使用 `screen_save` 取图；没有将程序启动或字体句柄存在单独算作画面验收。1440p 是大于本机桌面的游戏窗口渲染输出检查，不代表在 1440p 显示器上手动游玩的验收。

临时驱动还跳过 GPU 重启及启动按键提示，避免隔离副本被转回安装目录。早期一次启动确实被 Steam 转回旧安装目录，那次旧字号日志已排除。临时驱动、启动适配、测试面板和导出脚本均不进入正式包。

必要运行摘录见 [Windows 字号运行证据](../research/evidence/windows-font-sizing-runtime-2026-12-04.txt)。仓库外截图：

- `bf-test-menu.png`、`bf-test-settings.png`、`bf-test-english.png`：菜单及语言切换。
- `bf-test-six-sizes.png`：六档字体及测量框，左右为过滤关闭/开启。
- `bf-test-bunker-before.png`、`bf-test-1080-before.png`、`bf-test-1440-before.png`：原描边。
- `bf-test-bunker-after-720.png`、`bf-test-bunker-after-1080.png`、`bf-test-bunker-after-1440.png`：当时的细描边实验，现已撤回。

测试前备份整个本地玩家目录；测试会触发游戏正常的自动保存及 Steam 云同步。结束后恢复本地存档和设置，并逐文件核对备份。该恢复只验证本地文件，不声称已回滚云端历史。

## 验收范围

通过的是上述菜单、语言切换、六档基本测量和固定地堡场景。背包打开尝试未形成稳定页面，不能算作通过。尚未完整验收长文本 tooltip、NPC 对话所有页面、所有 loading tips、相机移动、4K、mod 刷新及卸载。

正式包重新从 `mod/` 构建、安装并由安装目录 GMLoader 重编译；正式数据不包含临时测试驱动。此次结果绑定当前游戏输入，不代表兼容所有版本。
