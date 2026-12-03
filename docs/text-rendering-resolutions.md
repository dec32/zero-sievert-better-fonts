# 各类文本的绘制规格统计

2026-12-03，在 main 上统计。输入为游戏 1.4.13 原版 CODE，SHA-256 与 [inputs.json](../research/inputs.json) 一致；UI 文件来自本机 `ZS_vanilla/ui`，逐文件 hash 另存。已删除合并后的研究 worktree。本次没有修改生产补丁、游戏安装数据或存档，没有新增游戏内运行时探针。

## 先区分三个尺寸

这里的“1920×1080 GUI”表示绘制所用的虚拟坐标范围，不保证最终画面、字体纹理或中间 surface 都是 1920×1080。

1. **GUI 或世界坐标范围**：决定文字位置和整体缩放。常规 GUI 有 480×270、1920×1080 两套；普通世界 Draw 使用相机，默认视野为 480×270 世界单位。
2. **字形自身的分辨率及局部缩放**：字体创建时的字号，以及 `draw_text_transformed`、描边 helper 的额外比例。即便 GUI 已是 1080p，小号字形仍可能被再次放大。
3. **实际渲染目标的像素尺寸**：窗口/后缓冲、动态 application surface 或局部滚动框 surface。它们需要按各自路径判断。

因此以下表格列的是代码确定的绘制规格；对继承状态、动态尺寸保留公式或标记待测，不把它们强行写成某个固定分辨率。

## 按玩家看到的文本分类

“明确”指事件内有尺寸设置，或已追踪到设置尺寸后的直接调用；“UI 宿主”指通过标准 onion 绘制链进入 1080p GUI，具体控件也可能先在局部 surface 内绘制。所有结果都是静态证据，尚未逐场景运行验收。

| 文本类别 | 绘制坐标规格 | 额外文字比例 / 中间目标 | 入口和结论边界 |
| --- | --- | --- | --- |
| 主菜单、设置、语言页、存档选择、暂停菜单 | **1920×1080 GUI** | 多数普通文本不额外放大；控件可能有阴影或描边 | `obj_main_menu_Draw_64` 明确设置后调用默认 onion；`mm_root.ui` 声明同尺寸根框 |
| 背包、仓库、交易、制作、武器改装窗口 | **1920×1080 UI 宿主** | 图标与文字独立；图标经常乘 4，不能推断文字也乘 4 | controller Draw GUI 的 onion 区段；`inventory_*.ui`、`crafting.ui`、`modding.ui` |
| 物品堆叠数量、制作需求数量、搜索百分比 | **1920×1080 UI 宿主** | 自定义物品类直接画文字，部分有相差 4 单位的黑色副本 | `class_ui_item`、`__class_ui_loot_button_shared`、`class_ui_loot_*`；不是旧 HUD 的档位 0 路径 |
| NPC 对话窗口的名字、正文、选项、任务和奖励 | **1920×1080 UI 宿主** | 由具体文本类和字体角色决定；部分内容可经滚动框 | `npc.ui` 根框为 1920×1080，子页面进入 onion；与世界中的 NPC 标记分开 |
| PDA 的任务、派系、属性、技能与基地说明 | **1920×1080 UI 宿主** | 使用 UI 字体档位；基地预览等子根框可能只占局部区域 | `pda.ui` 根框为 1920×1080；局部根框大小不等于更换整个 GUI |
| 物品 tooltip、右键菜单、确认框、各类 modal | **1920×1080 UI 宿主** | 内容框尺寸各异；文本字体也各异 | `tooltip_item.ui`、`context_menu*.ui`、`modal_*.ui` 等；不含旧式 toast |
| PDA 地图标记的文字提示 | **1920×1080 UI 宿主**，可在地图滚动 surface 内 | `s=1`；标记 tooltip 选择档位 3。地图底图本身另有乘 4 的绘制 | `class_ui_minimap_*_marker` → 描边 helper；不能把地图底图像素尺寸当作文字规格 |
| 设置滚动区、制作人员名单、地图滚动区中的文本 | **1080p UI 宿主 + 局部 surface** | surface 为控件的 `localWidth × localHeight` 像素，非固定全屏尺寸 | `uiClassScrollBox` / `Credits` / `Map`，先画 children，再 `draw_surface` 合成 |
| 地堡“酒保、博士、联络员、火车”等名称及边缘标签 | **480×270 GUI，明确** | `s=1`、八方向 `o=1` 描边；1080p 输出下总体约放大 4 倍 | controller Draw GUI 的 `display_npc_marker` 分支 |
| 玩家附近交互名称、按键提示、卡壳提示、可选弹药名称 | **480×270 GUI，明确** | 大多 `s=1`、`o=1`；`draw_text_outlined_with_control` 自身不切 GUI | 同事件 `global.list_interact`、弹药、卡壳分支 |
| HUD 流血数值/说明、装备耐久提示、注射器剩余时间、伤害警告 | **480×270 GUI，明确或直接调用确认** | 多数 `s=1`；部分框体单独测量 | controller 的旧 HUD；`harm_warning_draw_and_age` 由其 480 区段调用 |
| 快捷栏键位 `[3]`、`[4]` 等 | **480×270 GUI，明确** | `scr_draw_text_outlined_ext(..., s=0.5, o=0.5, ...)`；1080p 总字形缩放约 2 倍 | controller 快捷栏分支；原版直接 `font_quest`，当前 mod 会接管字体设置 |
| 背包/交易等界面附近的操作教学提示 | **480×270 GUI，调用确认** | `s=1`，直接画文本 | controller 恢复 480 后调用 `obj_action_prompt` 的 User Event 0；因此不随背包正文一起变成 1080p |
| 加载地图时的 tips、生成进度文字、“继续”、seed 调试行 | **480×270 GUI，明确** | `s=1`；背景图片临时用 1080p 绘制后已恢复 480 | `obj_loading_map_Draw_64`；不能根据加载背景是 1080p 判断提示文字 |
| 列车过场的“跳过” | **480×270 GUI，明确** | `s=1` | `obj_train_Draw_64`，结束时切回 1080p |
| 撤离倒计时文字 | **480×270 GUI，明确** | 文字另放大 **2 倍**，描边偏移 2；1080p 下总字形缩放约 **8 倍** | `obj_extraction_point_Draw_64`；末尾仍设为 480，不是恢复 1080p |
| 结算/死亡页的经验、收益、死因、存活时间 | **480×270 GUI，明确** | 普通说明多为 `s=1`；经验数字、等级、下一步按钮可为 `s=2` | `obj_exit_screen_Draw_64` |
| 结算页“生还/阵亡”大标题 | **480×270 GUI，明确** | 仍用档位 0 再放大 **3 倍**；1080p 总字形缩放约 **12 倍** | 同上 `scr_draw_text_outlined(..., 3, 3)`；标题大不代表使用大字号纹理 |
| 右下角消息 toast，例如操作失败、获得通知、手柄连接信息 | **480×270 GUI，明确** | `s=1`；保存并恢复进入前的 GUI 尺寸 | `scr_draw_text_with_box` 延迟创建 `obj_draw_something`，由其 Draw GUI End 绘制；消息来源可以是 1080p UI |
| 游戏启动页的“继续 / Space” | **1920×1080 GUI，明确** | 档位 0再额外放大 **4 倍** | `obj_logo_screen_Draw_64`；统一 GUI 后仍会遇到的小号纹理放大案例 |
| 启动页加载阶段编号、上次加载失败的英文说明 | **1920×1080 GUI，明确** | `font_main_menu` 再放大 **2 倍**；当前 mod 会接管字体设置 | 同一 logo 事件中的两个调用 |
| NPC 逐字说话的 bark 文本 | **世界坐标；默认相机视野 480×270** | `s=1`，八方向描边；经动态 application surface 和世界画面合成 | `obj_npc_draw_text_Draw_0`，不是 Draw GUI |
| 玩家头顶换弹文字 | **世界坐标；默认相机视野 480×270** | 正文和竖直相差 1 世界单位的阴影 | controller 普通 Draw → `scr_draw_text_sopra_character` |
| 飘动伤害数字及实体/AI 调试文字 | **世界坐标或世界调试 helper** | 相机可缩放，字体状态部分继承，受世界渲染目标影响 | `obj_damage_bullet`、`obj_npc_human_parent`、`obj_enemy_mutant_parent`、`obj_player_parent` 等普通 Draw |
| 序章目标提示、开场黑屏逐字文本 | **GUI 继承状态，待实测**；布局显然按 480×270 设计 | 目标提示通常 `s=1`，逐字文本位于 `(240,135)` | `obj_prologue_Draw_64/75` 内没有 GUI 尺寸设置，不能仅凭坐标认定绘制时必为 480 |
| 旧式地图“添加/删除标记”菜单 | **GUI 继承状态，待实测**；坐标使用世界位置减相机 | `s=1` | `obj_hud_minimap_menu_Draw_64` 不设 GUI；与新 `.ui` 地图菜单区分 |
| Steam 创意工坊安装状态、手柄输入示例调试窗口 | **GUI 继承状态，待实测** | 无独立 GUI 设置；工坊使用 `font_death_screen` | `ugc_steamworks_installer_Draw_75`、`obj_example_gamepadInputs_supplied_by_yoyo_Draw_75` |
| 旧 PDA 技能、盖革计数器、文本条等遗留 helper | **调用者决定或局部 surface；入口未确认** | `scr_barra_testo_draw` 明确创建局部文本 surface；其他保留当前目标 | 全量直接调用扫描未找到这些 helper 的直接调用点；不等于排除动态调用，也不证明仍是玩家可见路径 |

## 可复核的数量

扫描了 **3,284 个根 CODE**，选取其中 **308 个根 CODE** 反编译，包含所有 Draw 事件、原生文字调用、文本 helper 和尺寸/surface 控制相关入口。

原生 `draw_text*` 共 **174 个调用点，分布在 58 个根 CODE**：105 个 `draw_text`、25 个 `draw_text_ext`、22 个 `draw_text_transformed_color`、13 个 `draw_text_transformed`、8 个 `draw_text_color`、1 个 `draw_text_ext_transformed`。这些数字包含描边副本、调试分支和遗留脚本，不能解释为 174 条字符串或 174 次实际绘制。

按这些原生调用点所在根的上下文分类如下。共享 helper 单独计数，避免把同一段描边代码同时算进 GUI 和世界文字；UI 模板中的大量文本共用类方法，所以调用点数量也不代表界面文字数量比例。

| 分类 | 根 CODE 数 | 原生文字调用点 |
| --- | ---: | ---: |
| 明确 480×270 GUI，或由 controller 的 480 区段调用确认 | 8 | 44 |
| 明确 1920×1080 GUI 的 logo 事件 | 1 | 3 |
| 标准 1920×1080 UI 宿主中的文本类、物品类等 | 21 | 54 |
| 普通世界绘制及角色上方 helper | 9 | 21 |
| AI 世界调试 helper | 4 | 5 |
| 不选择尺寸的共享描边/按键 helper | 3 | 19 |
| 没有本地尺寸设置的 GUI 事件 | 5 | 18 |
| 未找到直接调用者的其他旧 helper | 6 | 9 |
| 未找到直接调用者的局部文本 surface helper | 1 | 1 |
| **合计** | **58** | **174** |

完整逐根清单见 [text-resolution-root-inventory.tsv](../research/evidence/text-resolution-root-inventory.tsv)，原生调用点见 [native-sites.tsv](../research/evidence/text-resolution-native-sites.tsv)，调用者证据见 [direct-callers.tsv](../research/evidence/text-resolution-direct-callers.tsv)。这里的“UI 宿主”不是所有调用方式均固定 1080p 的保证，尤其是基础类可能被派生类或类型注册覆盖。

### GUI 尺寸设置

全量 CODE 中实际有 **34 个 `display_set_gui_size` 调用点，分布在 16 个根事件**：

| 参数 | 调用点数 |
| --- | ---: |
| `(480,270)` | 17 |
| `(1920,1080)` | 13 |
| 恢复先前读取的尺寸 | 4 |

没有发现原生 `display_set_gui_maximise/maximize` 直接调用点。这个结果不能排除动态脚本接口的调用，也不意味着所有无本地设置的 GUI 事件默认使用某个固定尺寸。

尺寸切换也存在纯特效用途：受击遮罩、白屏、睡眠淡出、紫色水晶/外神遮罩等事件会切到 480 再恢复或切回 1080，这些事件本身没有文字，却可能影响后续继承状态。逐事件设置点保存在 [state-sites.tsv](../research/evidence/text-resolution-state-sites.tsv)。

### UI 模板

本机共 **117 个 `.ui` 文件**。只按六类文本组件 `UiText/UiTextBoxed/UiTextButton/UiTextAction/UiTooltipText/UiTooltipMeter` 的文件内声明统计，排除整行 `//` 注释后，**88 个文件含 367 个声明**。旧报告为 368，差异来自本次排除了注释声明；这仍是词法统计，不是 UI 执行次数或字符串总数，其他按钮类、运行时循环生成和外部包含不按这个数字折算。

其中 45 个文件有 `UiRoot` 声明，42 个这样的文件含显式 `[0,0,1920,1080]` 边界。另有无 `UiRoot` 的 `mm_settings_gamepadmapping.ui` 也声明了同尺寸边界，所以全体文件中出现这种边界的文件共 43 个。`pda_base.ui` 采用百分比，`pda_base_preview.ui` 使用局部 `[266,267,841,842]`，技能专精 tooltip 通过引用另一个控件边界定位。这些局部区域仍可在 1080p GUI 中绘制。

逐文件 hash、根框信息、文本声明数、滚动框类型及 `_OLD` 文件标记见 [ui-files.tsv](../research/evidence/text-resolution-ui-files.tsv)。旧文件名只作为线索，不据此宣称运行时一定未使用。

## surface 与屏幕倍率

普通世界文本最终所用 application surface 由 `obj_shader_controller_Step_0` 动态调整：

```text
height = window_get_height()（为 0 时改用 display_get_height()）
width  = height × 16/9
surface_width  = round(width  × settings_get("resolution scaling"))
surface_height = round(height × settings_get("resolution scaling"))
```

因此相机的 480×270 是世界视野，不是断言世界只渲染到 480×270 像素。相机还存在过场、武器查看、编辑等尺寸变化，不能把所有普通 Draw 写成固定 4 倍。

GUI 若铺满 1920×1080 区域且无其他变换，则 `屏幕字形倍率 = GUI 到屏幕倍率 × 文字局部比例`。几个优先检查的例子：

| 文本 | GUI 到屏幕倍率 | 局部比例 | 1080p 下总字形倍率 |
| --- | ---: | ---: | ---: |
| NPC 地堡标记、loading tips | 4 | 1 | 4 |
| 快捷栏键位 | 4 | 0.5 | 2 |
| 撤离倒计时 | 4 | 2 | 8 |
| 结算大标题 | 4 | 3 | 12 |
| logo 页“继续” | 1 | 4 | 4 |
| logo 页阶段编号/失败说明 | 1 | 2 | 2 |

该倍率是字形纹理的几何放大，不直接等于字号或字符可见高度。把所有 GUI 统一为 1080p 后仍必须处理额外局部放大；局部 surface 的采样和合成也应分开验证。

滚动框的 surface 由 `__uiSurfaceCreate(self, localRight-localLeft, localBottom-localTop)` 创建；普通文本条则创建 `testo_surface_w[i] × string_height_ext(...)` 像素的目标。它们没有一组适用于所有控件的固定像素尺寸。本次没有运行时枚举所有框体实例的实际宽高。

## 证据与复现

- [汇总](../research/evidence/text-resolution-summary.json)：原版 hash、全量扫描范围与调用数量。
- [复核汇总](../research/evidence/text-resolution-reviewed-summary.json)：GUI 参数分布、人工上下文分类及 UI 文件统计。
- [反编译摘录](../research/evidence/text-resolution-excerpts.txt)：GUI 切换、文字缩放、相机、surface 和 UI 根框的行号证据；行号不用于补丁。

工具分三步：在外部原版副本上生成清单，在外部 GMLoader pre-CSX 阶段导出选定代码，再生成报告。扫描器会核对原版 hash；不要直接对已经安装补丁的 `data.win` 运行并冒充原版结果。

```powershell
# $testDir 是仓库外的原版测试副本，data.win 和 backup.win 应为匹配 hash 的原版。
# $gameDir 是 ZS_GAME_DIR 指向的实际安装位置，用于读取 UI 文件。
$env:ZS_GAME_DIR = $testDir
python -B research/tools/scan_text_resolution.py $testDir

# 按既有隔离测试约定准备 loader 和 mods/lib；只启用只读导出脚本。
Copy-Item research/tools/export_text_resolution.csx "$testDir/mods/csx/pre/export_text_resolution.csx"
$env:ZS_TEXT_RESOLUTION_ROOTS = "$testDir/text-resolution-roots.txt"
$env:ZS_TEXT_RESOLUTION_OUTPUT = "$testDir/text-resolution"
Push-Location $testDir
try { & .\GMLoader.exe } finally { Pop-Location }

python -B research/tools/build_text_resolution_evidence.py $testDir --ui-dir "$gameDir/ZS_vanilla/ui"
```

GMLoader 应关闭自动启动和自动删除备份，保留 hash 检查。它会在导出后重写测试目录的 `data.win`，导出脚本只读不等于整个 loader 只读。本次日志 23:22:58 确认成功导出 308 个根；末尾重定向控制台的 ReadKey 异常发生在导出和写出完成后。完整代码及日志仍放在外部临时目录。

尚需运行时补齐：无本地 GUI 设置的事件、动态方法调用/脚本接口、各滚动框实例的实际 surface 像素尺寸、字体纹理与 GPU 过滤状态、不同分辨率和相机缩放下的实际截图。引擎内部绘制的调试 overlay、贴图里已有的文字及所有可能 mod 的自定义文本不计入 174 个原生调用点。
