# 文本路径与绘制空间

以下是 [固定原版输入](../research/inputs.json) 的静态结论，运行验收见 [状态](project-status.md)。应追踪绘制前最后一次字体设置、局部变换和目标 surface，不能仅凭资源名判断实际字体。

## 字体来源与档位

`data.win` 有 16 个内嵌 FONT 资源；外部 TTF 由语言系统创建为 `global.language_fonts[0..5]`。`language_resolve_font` 将其中 15 个角色映射到外部句柄，`__uiDefaultFont` 除外。

| 档位 | 字体角色 | 原版请求字号 |
| --- | --- | ---: |
| 0 | `font_quest`、`font_munro_8px`、`font_credits_small` | 13 |
| 1 | `font_name_speaker`、`font_minuscolo_16px`、`font_credits_big` | 15 |
| 2 | `font_main_menu`、`font_munro_12px` | 18 |
| 3 | `font_munro_24`、`font_death_screen` | 27 |
| 4 | `font_munro_32px`、`font_quest_32px`、`font_credits_32px` | 36 |
| 5 | `font_munro_64px`、`font_credits_64px` | 68 |

`language_set_font(n)` 直接选择动态句柄；`draw_set_font_language` 还更新语言偏移。通用 UI 文本、文本框、按钮和 tooltip 类在测量/绘制前 resolve，之后恢复旧字体。因此 `.ui` 中的 `font = "font_munro_32px"` 通常会进入外部档位 4。

原版 controller 快捷栏、logo 和 UGC installer 存在直接选择内嵌字体的路径；补丁通过已知角色解析接入。未知句柄和第三方字体保留原行为。描边 helper 自身不选字体，继承调用者状态。

证据：[字体解析](../research/evidence/font-resolution.txt)、[文本类与语言绘制](../research/evidence/text-language-and-rendering.txt)、[调用表](../research/evidence/text-paths.tsv)、[UI 声明](../research/evidence/ui-font-refs.tsv)。

## 原版像素风格的证据

固定原版输入的 16 个 FONT 中，除 `__uiDefaultFont` 外均关闭抗锯齿；主体使用 Munro / Munro Small，`font_main_menu` 是 Arial Black。资源名不能代替真实字号：`font_minuscolo_16px` 的 EmSize 字段为 8。原版语言字体构建也显式执行 `font_add_enable_aa(false)`，见 [构建反汇编](../research/evidence/font-resolution.txt)。

本机原版 English 与简中 Silver TTF 完全相同，全部 13 个语言配置使用同一组六档请求字号。Silver 的 `H/x/0/g/水` 五个轮廓探针均落在 100 设计单位的网格上；`H` 为 5×9 格、advance 为 6 格，`水` 为 11×12 格、advance 为 12 格。它们支持语言替换仍延续像素字形的判断，但不能证明全部字符或全部分辨率均严格像素对齐。输入标识、真实字号和字形 cell 度量见 [原版字体数据](../research/evidence/original-font-design.json)。

结合 480 GUI 的小字放大、1920 GUI 中的较大字体角色和原版描边，可以推断设计追求分层的像素文字与布局比例。这个推断不等于作者声明；现有 sans 高分辨率方案保留布局度量，但改变了字形的像素颗粒。GUI 尺寸也不代表固定低分辨率 surface。

## 场景与坐标

| 文本类别 | 绘制坐标规格 | 额外文字比例 / 中间目标 | 入口和结论边界 |
| --- | --- | --- | --- |
| 主菜单、设置、语言页、存档选择、暂停菜单 | **1920×1080 GUI** | 多数普通文本不额外放大；控件可能有阴影或描边 | `obj_main_menu_Draw_64` 明确设置后调用默认 onion；`mm_root.ui` 声明同尺寸根框 |
| 背包、仓库、交易、制作、武器改装窗口 | **1920×1080 UI 宿主** | 图标与文字独立；图标经常乘 4，不能推断文字也乘 4 | controller Draw GUI 的 onion 区段；`inventory_*.ui`、`crafting.ui`、`modding.ui` |
| 物品堆叠数量、制作需求数量、搜索百分比 | **1920×1080 UI 宿主** | 自定义物品类直接画文字，部分有相差 4 单位的黑色副本 | `class_ui_item`、`__class_ui_loot_button_shared`、`class_ui_loot_*`；不是旧 HUD 的档位 0 路径 |
| 库存金额中的 ₽ 符号 | **1920×1080 UI 宿主** | 金额数字是 `class_ui_text` 的档位 4；₽ 是独立的 `s_roubles_8x8` sprite | `inventory_exec_shared.ui` 的金额 `UiText` 只负责数字；符号不在文本字符串中，不经过 Better Fonts 的字体选择、测量或绘字 wrapper |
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

## 其他 sprite 与文字的边界

对固定原版反编译证据中的全部 `draw_sprite*` 调用按是否承担可读文字语义进行了筛选。当前确认的类别如下：

| 类别 | 入口/资源形态 | 结论 |
| --- | --- | --- |
| 货币标识 | `inventory_exec_shared.ui` 金额旁的 `s_roubles_8x8` | 与金额数字分离的固定像素 ₽ 图标；这是当前唯一确认的“文字语义标识完全由独立 sprite 承担”的库存案例 |
| 手柄/输入提示 | `draw_text_outlined_with_control`、`draw_gamepad_action_button`、`gamepad_glyphs` | 手柄模式画厂商/按键 glyph sprite；键盘模式把按键写成 `[按键]` 文本。sprite 替代的是按键表示，不替代提示正文；这是一种有条件的文本/图标切换 |
| 状态与技能图标 | `scr_draw_skill` 的 `s_hud_inv_stat`、玩家状态的 `status_sprite`、流血/准星等 sprite | 图标旁边仍有数值或说明文字，属于图标 + 文本，不是字体替代路径 |
| 数值条与仪表 | `uiClassTooltipMeter`、玩家 HUD 的血量/耐力/流血条 | sprite 或 sprite 分片表达连续数值，不能改成单个字体字符 |
| 文字框与加载/页面图像 | `scr_testo_con_box` 的 `s_testo_box`、加载图、logo/UGC 页面图像 | sprite 是背景、边框或页面内容；前景文字仍由 `draw_text*` 绘制 |
| 角色与世界对象 | NPC 背包、武器、伤害/命中特效、地图/场景图像 | 视觉对象或特效，不承载可读字符串 |

这次筛选覆盖仓库保存的原版 CODE 反编译摘录、文字调用清单和 UI 控件清单。它不能证明动态加载的其他 mod、新版本数据或未导出的资源没有类似实现；但在当前固定输入中，没有发现第二个像 ₽ 一样把普通可读标签完全改成独立 sprite 的已确认案例。


普通文字替换不能改变精灵、预制贴图或直接使用 `draw_sprite*` 的符号。库存金额是一个容易误判的实例：`inventory_exec_shared.ui` 中的金额数字由 `UiText` 绘制，实际进入档位 4 的 `sc.ttf`；旁边的 ₽ 则是独立的 `s_roubles_8x8` sprite，不属于文本字符串，因此不经过 `bf_draw_set_font`、`bf_draw_text_*` 或 `bf_string_*`。从资源命名和 8×8 尺寸看，它更像一个固定的像素 UI 图标，用来保持货币标识的形状、占位和语言独立性；仓库没有找到作者注释或设计文档，不能把这个推断当成已证实的动机。若要替换它，需要单独替换/重绘该 sprite，或补丁化实际的 sprite 绘制入口并提供新的纹理资源。已有库存探针捕获了数字的真实 `class_ui_text` 调用；符号来源和排除关系见[货币绘制证据](../research/evidence/currency-raster-origin-2026-12-07.json)。

480×270 和 1920×1080 是 GUI 虚拟坐标范围，不是字体纹理或 surface 尺寸。普通世界文字经过相机和动态 application surface，不能统一描述为固定四倍放大。

普通世界文本最终所用 application surface 由 `obj_shader_controller_Step_0` 动态调整：

```text
height = window_get_height()（为 0 时改用 display_get_height()）
width  = height × 16/9
surface_width  = round(width  × settings_get("resolution scaling"))
surface_height = round(height × settings_get("resolution scaling"))
```

因此相机的 480×270 是世界视野，不是断言世界只渲染到 480×270 像素。相机还存在过场、武器查看、编辑等尺寸变化，不能把所有普通 Draw 写成固定 4 倍。

滚动框的 surface 由 `__uiSurfaceCreate(self, localRight-localLeft, localBottom-localTop)` 创建；普通文本条则创建 `testo_surface_w[i] × string_height_ext(...)` 像素的目标。它们没有一组适用于所有控件的固定像素尺寸。本次没有运行时枚举所有框体实例的实际宽高。

## 无衬线文字的锐利感

用户观察到地堡 NPC 名称改用 SDF 后明显柔和，而主菜单和 NPC 接任务正文在全量 SDF 实验中仍显锐利。普通正文目前按目标密度选择原生字号 bitmap，并由公共目标像素规则选择过滤；三种 UI 滚动 surface 共用透明合成与栅格对齐。下述原版静态事实、公式和受控运行验证分别标注来源；没有在用户试玩中的游戏上取证，也未将 PDA 任务详情视为已复现页面。当前 bitmap 截图不能作为历史全量 SDF 的对照。

### 建字形抗锯齿与缩放过滤是两回事

对固定原版的 3,284 个根 CODE 和项目标志做了只读检查：`GEN8.Interpolate` 与 `OPTN.InterpolatePixels` 均关闭。直接调用扫描没有找到开启线性过滤的游戏代码；`uiClassVideo` 唯一的直接过滤设置是未启用的 YUV 分支中的 `gpu_set_texfilter(false)`。脚本接口表中保存的 API 引用不是执行这些 API 的证据。详见 [静态采样审计](../research/evidence/text-sampling-static-2026-12-05.json)。其他 mod、动态调用和 runner 状态仍可能改变具体绘制时的设置。

原版建字体还关闭了字形 AA。修复前 BetterFonts 已开启字形 AA，但普通 bitmap wrapper 继承原过滤状态；SDF wrapper 则在绘制时开启线性过滤、结束后恢复。两者必须分别检查：[建字形 AA](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_add_enable_aa.htm) 决定字体纹理中的边缘灰阶，[纹理过滤](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Drawing/GPU_Control/gpu_set_texfilter.htm) 决定缩放时如何取样。

因此“四倍字号 + 0.25 缩放”只保证提供更细的字形纹理，**并不自动执行超采样平均**。最近邻缩小会跳过源纹素，已有的 AA 边缘也可能被跳过。线性过滤改善相邻纹素间的插值，但一次双线性采样同样不等于对整个缩小 footprint 求面积平均。这解释修复前 bitmap 正文的采样风险，不能用于解释已经在线性过滤下直接绘制的历史 SDF 主菜单。

以下解释先前四倍方案的风险：假定 16:9 GUI 铺满同尺寸输出、文字局部缩放为 1，旧版 `font_scale=0.25`：

| 路径 | 720p 字形纹素到输出的倍率 | 1080p 倍率 | 含义 |
| --- | ---: | ---: | --- |
| 地堡 NPC 名称，480×270 GUI | 2/3 | 1 | 字形纹理接近最终输出尺寸 |
| 主菜单，1920×1080 GUI | 1/6 | 1/4 | 大幅缩小字形；不能仅凭源纹理较大推断画质 |
| 任务滚动框内的文字 | 先约 1/4 到局部 surface | 先约 1/4 到局部 surface | 再随 UI 合成；实际矩阵、viewport 和 surface 尺寸仍需运行时核对 |

这是几何倍率，不是字形的实际墨迹高度。GUI 只定义虚拟坐标，并不证明整个 GUI 先渲染到一张固定 1920×1080 的图片；直接绘制的主菜单尤其不能据此臆造一层全屏缩放 surface。

### NPC 名称同时换了轮廓算法

地堡名称使用档位 0 和八方向描边 helper。原算法除了横纵偏移 `o`，还使用 `(±o, ±o)`，对角副本位移长度为 `sqrt(2) × o`；它不是恒定半径的圆形外扩。1080p 下 `o=1` 对应横纵 4 输出像素，对角副本约 5.66 像素，轮廓的方向差异相当可见。

SDF 改为等距离阈值外扩，保留横纵逻辑半径，同时改变了转角和斜边的形状。这部分改善来自描边几何，不能全部归功于正文 AA。原版 `class_ui_text_button` 的菜单标签只画一次正文；NPC 任务的 `UiText` 默认 `outlineThickness=0、dropShadow=false`，两者没有相同的旧轮廓可供改善。任务使用 `font_quest_32px`（档位 4），菜单普通/oversize 按钮分别使用档位 4/5；也不是同一档位同屏幕字号的对照。

### 任务滚动框会再次损伤半透明边缘

`npc_right_quest.ui` 的正文由 `UiScrollBoxQuests` 承载。原版该类只覆写 Step，继承 `uiClassScrollBox` 的 Draw：

```gml
surface_set_target(__surface);
draw_clear_alpha(0, 0);
// children 在透明黑 surface 上绘制，包含任务 UiText。
surface_reset_target();
draw_surface(__surface, __drawLeft, __drawTop);
```

原版这一段没有设置分别处理 RGB/alpha 的混合方式，也没有为最终 `draw_surface` 开启过滤。SDF wrapper 自己恢复过滤后，后续合成仍使用进入它之前的状态。

按 GameMaker 默认 `bm_normal`，一枚不与其他图元重叠、颜色为白色且覆盖率为 `a` 的边缘像素，写入透明黑 surface 后得到 `RGB=a、alpha=a²`，再以默认方式画到黑色背景，白色贡献变为 `a³`。例如 `a=0.5`，直接画应贡献 0.5，经过这条路径只贡献 0.125；不透明内部 `a=1` 不变。边缘灰阶被压暗，外观会更细、更硬。此处是默认状态下的公式推导，不是对真实任务页像素的测量；重叠、背景和透明度会改变具体数值。[官方 surface 文档](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Drawing/Surfaces/Surfaces.htm)明确说明了 alpha 平方，完整推导与预乘方案见 [混合指南](https://manual.gamemaker.io/monthly/en/Additional_Information/Guide_To_Using_Blendmodes.htm)。

这条链路作用于 bitmap 和 SDF 输出：SDF 只是生成了一份更好的半透明边缘，后续仍可能损伤它。低于 1080p 时，局部 surface 还需要随 GUI 缩小；shader 的导数只看当前渲染目标，不知道稍后还有一次缩放。若合成使用最近邻，已经生成的细灰阶也可能丢失。后者需要结合实际 surface 与矩阵测量，不能仅凭 GUI 数字认定损伤程度。

### 历史 SDF 主菜单仍锐利的结论边界

主菜单按钮是直接绘制路径，不经过任务滚动框；不能把上述 alpha 问题套在它身上。[菜单性能探针](../research/evidence/windows-sdf-menu-performance-2026-12-05.json)已经记录每帧 17 次成功的 SDF 调用，排除了“整个菜单从未进入 SDF”的解释，但没有逐标签比较边缘像素。

当前 [HLSL](../src/outline.hlsl) 使用 `aa=0.5*fwidth(distance)` 和 `smoothstep(-aa,aa,distance)`。按照 [HLSL 导数定义](https://learn.microsoft.com/en-us/windows/win32/direct3dhlsl/dx-graphics-hlsl-fwidth)，它为当前目标提供约一个像素量级的边缘过渡，目标是清楚的抗锯齿边缘，而不是随字号扩大柔化范围。轴对齐、单位距离梯度的例子中，距离 `-0.25/+0.25` 像素对应 alpha `0.15625/0.84375`；理想直边面积覆盖的线性 ramp 则为 `0.25/0.75`。这种 `smoothstep` 本身具有较强的边缘对比，但还不足以证明它就是用户所见主菜单锐利感的主因。

因此目前可以确认描边几何、缩小倍率与任务 surface 混合的差异，**尚不能把历史主菜单 SDF 的观感归结为单一故障**。小字的实际输出尺寸、取样相位和当前 AA 曲线需要同字号对照；SDF 并不保证所有 UI 正文都比已有的 AA bitmap 更柔和。增大 SDF 字形缓存页只处理持续重建的性能问题，不改变这些采样或混合步骤。

### 当前修复与受控验证

普通正文取消默认四倍建字形：布局字体使用原生逻辑字号，GUI/HUD 按实际输出像素建字形，并按真实源/目标比例选择过滤。这样让原生栅格化产生所需边缘覆盖率，避免先制造强缩小再补偿采样。没有额外的 bitmap shader 或文字画布。世界路径保留稳定四倍源，SDF 描边单独使用理想字号的四倍源和 0.25 缩放。算法与缓存边界见 [原生字号正文](font-patching-and-rendering.md#原生字号正文)。

原生 1:1 正文在局部 surface 与直接 GUI 中都使用点采样，保留字形自身的 AA 覆盖率。`UiText` 使用文本框中心与对齐行框计算位置，滚动框又以 `-scrollX/-scrollY` 绘制 children，可能得到小数位置；对原生字形再线性插值会进一步软化边缘。本机对相同字体在 0、0.25、0.5、0.75 像素位置作受控实验：整数位置两种采样一致，小数位置线性过滤使边缘更分散；生产 wrapper 在八组中英文样本中与原生 AA 点采样参考逐像素一致，仍保留半透明边缘。这支持消除重复插值，不证明用户所见任务页已经与 NPC 名字主观等锐利。SDF 名字的距离场与描边算法保持不变；最终 surface 合成按相同目标像素规则选择过滤和栅格对齐，真正缩放时保留线性过滤。证据见 [局部正文锐利度](../research/evidence/native-local-text-sharpness-2026-12-05.json)。

三种 UI 滚动 surface 共用成对的预乘 alpha 写入/合成，包括整体透明度和嵌套状态恢复。runner 像素读回确认半覆盖边缘在中间目标保留 alpha `127/255`，合成到黑底仍贡献 `127/255`，半透明整体淡出贡献 `63/255`，嵌套仍为 `127/255`。自定义 shader 和非标准混合保留原路径。

当前中英文探针完成 720p/1080p 固定正文、六档局部 surface 的布局一致性及 SDF 原生调用/状态检查。真实菜单各作四阶段共 240 帧对照，预热后没有持续字体分配。A/B 分别为逻辑字号字体与输出密度字号字体，都使用原生默认 shader；不再是 bitmap shader 与线性过滤之间的比较。记录见 [原生正文证据](../research/evidence/native-bitmap-rendering-2026-12-05.json)。

小字号 hinting 会改变字宽；同一文本不同源字号的像素差不是画质评分。任务滚动框在本机规则下使用同一布局字体测量和绘制，其他倍率和描边可能有轻微宽度差。真实 NPC 完整任务页、PDA、所有 surface 子类和其他 mod 的矩阵/绘制仍需现场验收，不能把固定对照板当作这些页面已通过。

复现先构建当前包，运行 [采样探针](../research/tools/run_text_sampling_probe.py)，指定仓库外游戏副本与独立输出目录；它不加载存档，结束后按 SHA256 恢复玩家文件，再由 [分析工具](../research/tools/analyze_text_sampling.py)读取输出。对照板左/中列为旧四倍字形的最近邻/线性采样，右列为当前原生字号方案；原版静态审计由 [只读工具](../research/tools/inspect_text_sampling.ps1)完成。

## 重复采样与软化排查

2026-12-05 的全量排查覆盖固定原版 3,284 个根 CODE、174 处原生文字调用（58 个根），以及本机已安装数据的 3,285 个根。分别导出复核 239 / 250 个绘制相关根，反编译失败为零。24 个原生 surface 生产/消费根均已分类；已安装数据只新增 BetterFonts 自身的 surface helper，没有新增未知的 surface 根。调查的是原生字体与其合成链路，贴图中预制的美术文字不属于字体替换。

117 个 UI 文件与前次记录的 hash 一致，解析得到 45 个注册类型、484 处可能绘字的控件声明。其中 44 处在同一文件中有一层明确 surface 祖先，440 处没有；这些是源模板，包含循环、条件和旧文件，不是实际屏幕数量或缺陷数量。5 种类型有多个构造器注册，清单按全部候选保守纳入。完整的逐声明字体、描边/阴影设置及 surface 祖先见 [UI 清单](../research/evidence/text-resampling-ui-sites-2026-12-05.tsv)，输入、全部 24 个 surface 根和中英文实验见 [审计证据](../research/evidence/text-resampling-audit-2026-12-05.json)。

### 公共处理与覆盖场景

| 层次 | 公共实现 | 覆盖与边界 |
| --- | --- | --- |
| 输出像素尺度 | `bf_target_scale`：局部 surface 为 1:1，GUI 取 application 输出区域与逻辑 GUI 的比例 | 菜单、按钮、tooltip、物品/PDA 数字和 270p HUD 共用；16:9、16:10 窗口已用定位色块验证。窗口高度 1061 与实际 GUI 绘制缓冲 1080 的差异不再触发错误缩放 |
| 普通字形 | `bf_bitmap_density` 逐轴计算字号，`bf_texfilter` 判断实际源纹素到目标像素的比例 | 原生 1:1 保留 AA 点采样，并在垂直对齐换算后对齐整行栅格原点；缩放/非等比/旋转保留线性；直接 GUI 与局部文字采用同一规则。已有自定义 shader、非目标语言和未知字体保留原行为 |
| UI surface | 三个已审计容器经同一结构适配器接入 PMA 与公共采样 | 基础 ScrollBox、Credits、Map 共用；原生 1:1 合成对齐栅格原点并点采样，避免半像素复制的插值和取样 tie；真正缩放保留线性过滤 |
| SDF 描边 | 原有独立四倍 SDF 与描边 shader | 距离场、轮廓宽度及原有缩放不变；进入 UI surface 后，其已栅格化的输出也按公共合成规则处理 |
| 世界绘制 | 稳定四倍 bitmap 源与原有世界后处理 | 相机、夜视、色差、resolution scaling 属于世界路径；采样策略保留其必要的过滤，不将世界图像 surface 当作 UI 字体 surface 改写 |
| 动态与遗留入口 | 按审计证据保留范围 | 旧文本条没有直接调用者；原生 API 引用表在 117 个 UI 文件中没有直接绘字调用。其他 mod 的动态脚本、自定义矩阵或新增 surface 实现需兼容性验证 |

基础滚动框的 17 处声明覆盖 NPC 对话、问答、维修说明、任务及特殊对话，PDA 任务详情、基地说明、技能选择/说明、属性说明，以及设置、难度、语言、模组和调试菜单。另有制作人员名单和地图各一处独立实现。本次在这三个容器层统一适配，不按这些页面逐项追加改写。

地堡 NPC 名字走 480×270 Draw GUI 的直接 SDF 描边，与世界坐标的 NPC bark 分开。GUI 位于 Post Draw 之后，见 [官方绘制事件顺序](https://manual.gamemaker.io/monthly/en/The_Asset_Editors/Object_Properties/Draw_Events.htm)。本次保留其描边算法和外观，把普通正文与后续合成统一到目标像素规则。

### 受控像素验证

中英文实验包含 720p、1080p 和 1440×900 窗口。1080p 生产 GUI wrapper 与同字号、同几何的原生 AA 点采样参考逐像素一致；对照中的 SDF 正文采用不同源字号与栅格化方式，不要求和 bitmap 字形逐像素相同。见 [统一采样证据](../research/evidence/consistent-text-sampling-2026-12-05.json)。

bitmap 与 SDF 输出分别经过 0–3 次原生 1:1 合成，包括半像素调用位置。公共 helper 对齐栅格后，各次输出的覆盖率分布及梯度能量保持不变。单独关闭线性过滤而不对齐原点仍可能在半纹素位置重复/遗漏像素，因此像素对齐属于公共合成规则的一部分。真正的尺寸缩放仍需要重采样；它与重复软化是不同情形。

探针实际构造三种游戏 UI 容器，调用其编译后的 Draw，并用相同的抗锯齿文字作为 child：三个内部 surface 的 RGBA 逐像素一致，白色文字的预乘 RGB 与 alpha 相等，混合/过滤/shader 状态均恢复。它验证共享适配已覆盖三种实现，不代表所有完整 NPC/PDA/地图页面、屏幕模式或 mod 组合都已逐项游玩。

源文件没有字面声明两层 surface 嵌套；运行时插入仍可能形成嵌套。7 个变量文件加载位置和完整控件清单保留在审计证据中。颜色/阴影、字号 hinting 和真实缩放可以改变主观锐利度，本实现统一的是字形覆盖率与合成采样策略。

## 扫描范围

扫描 3,284 个根 CODE，选择 308 个反编译；174 个原生文字调用分布在 58 个根中，包括描边副本、调试和遗留分支，不等于可见字符串数。34 个 GUI 尺寸设置分布在 16 个根中。117 个 UI 文件中，排除整行注释后有 88 个文件包含 367 个指定文本类声明；词法统计不代表运行次数。

完整分类与输入信息见 [扫描汇总](../research/evidence/text-resolution-summary.json)、[复核汇总](../research/evidence/text-resolution-reviewed-summary.json)、[逐根清单](../research/evidence/text-resolution-root-inventory.tsv)、[UI 文件 hash](../research/evidence/text-resolution-ui-files.tsv) 和 [反编译摘录](../research/evidence/text-resolution-excerpts.txt)。继承 GUI 状态、动态调用及滚动框实际尺寸仍需运行时核对。

## 语言接口与 JSON 边界

`LanguageCreate` 仅检查 `Mods_Languages` 中的 ID，再将同一个条目写入官方语言表；首次用官方 ID 注册可在内存覆盖官方条目，同 ID 的第二个 mod 会冲突。这是静态结论，尚未实测这种覆盖。

字号和偏移 setter 仅操作 `Mods_Languages`；公开暴露表未找到 `LanguageSetFont` / `LanguageSetCsv`。`ScriptGet` 不能任意调用内部 GML。证据：[语言系统](../research/evidence/language-system.txt)、[公开接口](../research/evidence/mod-api.txt)。

原版 `gamedata_load` 逐个赋值 `data` 的直接子键，不递归合并；局部 `data.languages` 会替换整张嵌套表。JSON Override Framework 是否另行支持深层合并、语言字段和正确加载时机尚未实机确认，当前补丁不依赖它。

文泉驿包中的 `mods/override/test/languages.json` 仅是覆盖框架的调查线索。包内六个 tooltip UI 还包含列宽、属性和价格条件等非字体改动，不应整体照搬，见 [差异](../research/evidence/wqy-ui.diff)。
