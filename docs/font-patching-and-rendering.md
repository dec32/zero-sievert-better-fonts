# 补丁实现

实现以 [CSX](../src/better_fonts.csx)、[GML helper](../src/runtime.gml) 和 [字体声明](../src/config.json) 为准。适用输入及验收范围见 [状态](project-status.md)。

## 构建与加载

```text
src/config.json + Fontsource 下载/缓存字体 + 本机原版语言/字体度量
  → tools/build.py 计算配置、原样复制 CSX/GML、编译 HLSL、打包资源与安装说明，并生成 ZIP
  → dist/better-fonts/mods/csx/post/better_fonts.csx
  → dist/better-fonts/mods/BetterFonts/{runtime.gml,font-config.json,outline.bin,fonts/}
  → GMLoader 执行 CSX、读取 GML/JSON、局部改写并统一导入
  → 写回本机 data.win
```

TTF 复制到 `mods/BetterFonts/fonts/<字体>/<字重>-<样式>/`。字体由游戏运行时的 `font_add` 加载，loader 不会自动把这个目录导入为 FONT 资源。

所检查的 GMLoader 默认读取匹配备份，执行 pre / builtin / post CSX，写出数据，再执行 after CSX；受版本 hash 检查约束。它直接写磁盘，有备份不等于事务式写入。关闭或修改 hash 检查不能证明兼容新版本。

post 阶段默认扫描 `mods/csx/post` 第一层，并按文件名排序。`mods/code/*.gml` 是以已有 CODE 名称为文件名的完整替换入口，不能用任意文件名注册 helper。better-fonts 通过 CSX 的 `CodeImportGroup.QueueReplace` 创建独立的 `gml_GlobalScript_better_fonts`，由库注册全局初始化。依据见 [上游快照](research-sources-and-evidence.md)。

## 修改入口

| 入口 | 处理 |
| --- | --- |
| `gml_GlobalScript_gamedata_build_languages` | 启动字体构建前应用目标语言配置 |
| `gml_GlobalScript_scr_languages` | 切语言构建前应用配置；保留内部原生字体 setter，避免递归 |
| 已知角色的直接 `draw_set_font` | 接入语言解析；恢复动态句柄时同步恢复语言偏移 |
| 八种文字绘制调用 | 使用语言构建器的 bitmap 字体，保留缩放、旋转、四角颜色、透明度、基线与逻辑行框 |
| 宽高测量调用 | 继续用语言构建器拥有的字体句柄测量，应用相同的缩放、行距与行框补偿 |
| 六个描边根入口 | 两个公共 helper、NPC 淡出、撤离倒计时、`class_ui_text` 与 `class_ui_text_action` |
| 三个 AI 调试根的 `.until` | 简单赋值改为 `variable_struct_set`，读取改为 `variable_struct_get`，保留原字段名与 AI 计时语义 |

CSX 只向根 CODE 导入，按名称与局部结构检查、排队，满足匹配条件后统一导入。发布包不包含旧版整段游戏对象源码，也不依赖固定字体 ID 或字节偏移。

AI 根中包含调试文字，因此字体接入会重新编译同一根中的非绘制函数。当前编译器对链式 `[$ "until"]` 访问会生成把字段名转换为数值下标的指令，导致 `__ai_human_can_search` 等函数崩溃；不能以这种 accessor 代替 `.until`。补丁只接受当前输入中无副作用的成员/简单数组下标链及简单赋值，用显式结构体函数处理读写；遇到未支持的写法停止导入。真实崩溃函数与嵌套/数组字段的运行时回归见 [AI 回归验证](build-install-and-test.md#ai-until-字段回归)。

## 运行时行为

源配置按语言 ID 的正则搜索规则声明字体；构建为每条规则生成布局配置和 DFA 匹配表，规则语法与冲突处理见 [字体配置](font-configuration.md#正则匹配范围与冲突)。CSX 在补丁阶段读取生成 JSON，追加 `bf_initialize(json_parse(...))` 初始化调用，GML 主体保持合法且与源码一致。helper 按当前实际语言 ID 选择配置，两个构建入口扫描已注册条目并应用匹配规则；因此无需在构建发行包时预先列出翻译 mod 的全部 ID。

修改仅涉及匹配条目的字体路径、字号和偏移，保留其 CSV、ID 和显示名。布局参数统一以原版 `english` 条目的 Silver 字体及布局为基准；字体使用该规则的 `cjk` 或 `lgc` 度量策略。字段改变时使语言构建缓存失效；字体创建、删除仍由原版构建器管理。晚注册的条目会在后续语言构建入口被处理，需从日志确认其实际 ID、命中规则和最终字体路径。

绘制前确认当前语言和字体句柄属于目标配置，再应用对应档位参数。未知字体、`__uiDefaultFont` 和其他语言保留原生行为。未设置字体的 helper 继承调用者状态，不能凭函数名推断字体档位。

## 高分辨率字形与布局

字体设计单位、建字形字号、逻辑坐标和输出像素是四个不同的量。当前以四倍字号创建字形，再以 `0.25` 绘制；宽高测量、换行宽度和行距同步换算。理想字号与实际栅格字号的含义见 [字体度量](font-metrics.md)。

设字体缩放为 `s`，调用者局部缩放为 `t`，GUI 到输出的倍率为 `g`：

```text
字形纹理到输出的几何倍率 = s × t × g
```

480 宽 GUI 铺满 1920 宽输出时，`g=4`。普通地堡标记的 `s=0.25、t=1`，字形纹理到输出倍率为 1，原有逻辑位置保持不变。GUI 范围不等于 surface 像素尺寸；世界绘制还受相机和动态 application surface 影响，见 [文本路径](text-rendering-paths.md)。

基线补偿随局部纵向缩放和旋转变换。默认行距使用参考字体的逻辑行框，显式行距和最后一行 cell 的差异分别处理；绘制与测量必须一致，公式见 [基线与行距](font-metrics.md#基线与行距)。

## Bitmap 正文与 SDF 描边

普通正文使用语言构建器创建的抗锯齿 bitmap 字体，保留四倍栅格化、缩放、基线、换行及测量补偿。八种普通绘制入口都不会调用 SDF 渲染器，也不会创建 SDF 字体，包括 NPC 任务滚动框中没有描边的长文。

只有描边入口会使用独立的 SDF 字体：一次绘制完成边框和该段文字的正文，不再额外叠画 bitmap 正文。`bf_try_draw_outline` 与 `bf_try_draw_ui_outline` 共用 `bf_try_draw_sdf`，其行距、缩放、旋转、颜色和透明度处理保持不变。SDF 句柄按需创建，语言构建完成时释放；普通正文与测量始终保留 bitmap 句柄，已有 SDF 缓存也不会改变正文的绘制方式。

### SDF 字形缓存预算

SDF 字形生成的成本高于普通 bitmap 字形。GameMaker 的 `font_texture_page_size` 默认上限为 1024；一页放不下当前绘制的字形时，会淘汰并重新缓存。四倍栅格字号、CJK 字形和描边 padding 会放大这个工作集。先前全量 SDF 方案中，主菜单和新闻面板共用的大字档因此每帧反复重算；普通正文目前已改回 bitmap。此时增大 GUI 坐标范围不能解决缓存容量问题。

`bf_outline_font` 创建 SDF 字体前按栅格字号选择页上限：从 1024 起按 2 倍增长，直到不少于 `font_raster_size * 16` 或达到 4096；若调用者原设置更大则保留较大值。创建后立即恢复 `font_texture_page_size` 和建字形 AA 设置，不改变其他字体或 GUI。当前中文六档为 `[1024,1024,1024,2048,2048,4096]`，英文为 `[1024,1024,1024,1024,2048,4096]`。这是一项缓存预算策略，不是保证任意文本都可完全驻留的上界。

全量 SDF 实验中的主菜单预热后，以相同 GUI、语言和绘制次数执行默认 / 2048 / 默认 / 生产策略对照，确认默认缓存下的持续卡顿可重复出现，扩大缓存后消失。测量、分档耗时及边界见 [运行证据](../research/evidence/windows-sdf-menu-performance-2026-12-05.json)。这项验证针对主菜单，不追认所有游戏文本场景；更大的字体页也需要更多缓存空间。

GameMaker 的 [缓存说明](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_texture_page_size.htm) 和 [SDF 缓存不足性能报告](https://github.com/YoYoGames/GameMaker-Bugs/issues/14534)解释了同类机制。它与内置描边效果异常是两项独立问题。

### 描边入口

描边覆盖固定输入中确认的六个根入口：

| 入口 | 接入与保留行为 |
| --- | --- |
| `scr_draw_text_outlined` / `_ext` | 替代八方向描边和正文；保留颜色、缩放、逻辑半径与显式透明度 |
| `obj_npc_draw_text` Draw | 普通分支经公共 helper；淡出分支保留正文 `bark_alpha`、边框 `bark_alpha*0.5` |
| `obj_extraction_point` Draw GUI | 验证九次叠画的坐标、缩放和文本参数；兼容 `draw_set_color` / `draw_set_colour` 及整数、`0x` / `$` 十六进制、`#RRGGBB`、具名颜色，捕获实际正文/边框颜色；保留缩放 2 和描边距离 2 |
| `class_ui_text` | 接入 `outlineThickness > 0` 分支，保留预换行文本、显式行距和 `4*outlineThickness` 距离 |
| `class_ui_text_action` | 接入换行/不换行两种描边分支，保留换行宽度和自动行距 |

两个 UI 类在 SDF 成功后跳过旧边框与正文，仍执行颜色、alpha、字体和对齐恢复；失败时保留整组原始绘制。`dropShadow` 的优先级、偏移、颜色与多次绘制逻辑不变，使用普通 bitmap 绘制，不新增阴影效果。

保留调用者坐标与逻辑描边距离，不按输出像素缩小。地堡原版 1 GUI 单位描边在 1080p 输出下仍约为 4 像素；轮廓从偏移副本改为连续距离场的等距外扩。

设原版文字局部缩放为 `s`、描边偏移为 `o`，配置中的字形缩放为 `font_scale`：

```text
SDF 纹理中的外扩距离 = abs(o / (s × font_scale))
```

因此 `o` 不会被重复乘以 `s`。默认 SDF spread 为 8，需要更大半径时增至 `ceil(distance+1)`，保留抗锯齿余量；超过 31 的纹理半径回退原版。

### 内置效果异常与暂行方案

本机游戏中的 `font_enable_sdf` 能生成距离场，六档字体的宽高测量也与 bitmap 字体一致；但 `font_enable_effects` 未产生要求的轮廓和颜色，画面呈现为模糊的距离场纹理。在默认 shader 状态（`shader_current() == -1`）及保持效果启用时仍能复现，见 [实机记录](../research/evidence/windows-sdf-outline-2026-12-05.txt)。

**具体原因尚未定位，当前不能据此认定为 GameMaker 引擎缺陷。** 暂且使用 [自定义 HLSL 像素着色器](../src/outline.hlsl) 解决此问题：继续由 GameMaker 生成 SDF 字体，自定义着色器负责读取距离场，以屏幕导数控制边缘抗锯齿。正文接收原生文字顶点的四角颜色与 alpha；边框单独接收 uniform 颜色与 alpha，不再被正文颜色染色。后续定位原因并验证内置效果正常后，再评估是否恢复内置方案。

NPC 淡出仍保留正文 `bark_alpha`、描边 `bark_alpha*0.5` 的关系。描边只绘制一次，不再重复叠加半透明黑字。

[构建器](../tools/shader.py) 在 Windows 调用系统 `d3dcompiler_47.dll` 编译像素阶段，并写入 GameMaker HLSL11 参数绑定表。CSX 从匹配游戏的 `shd_full_alpha` 复用标准透传顶点阶段及其语言/矩阵约定，追加独立 shader；发行包不包含游戏 shader 字节码。

绘制前暂时开启线性过滤，结束后恢复字体、过滤和默认 shader，颜色、alpha、对齐及语言偏移不变。非目标语言、未知字体、零缩放、过大半径、shader 不可用或调用者已有自定义 shader 时，使用 bitmap 回退；不覆盖调用者的裁剪或其他自定义 shader。Bitmap 正文隔离与新增描边路径通过离线逻辑、内存编译，以及真实 GMLoader 的标准/颜色别名两种隔离流程；写出后重新读取数据检查六个接入调用。已完成主菜单 SDF 性能对照和截图检查，未完成全部新增描边入口的 runner 验收，见 [GMLoader 测试流程](build-install-and-test.md#3-检查-gmloader-编译)。
