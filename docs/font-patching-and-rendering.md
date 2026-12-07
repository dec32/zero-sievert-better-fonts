# 补丁实现

实现以 [CSX](../src/better_fonts.csx)、[GML helper](../src/runtime.gml) 和 [字体来源](../recipes/kosugi.toml) 与[固定语言策略](../tools/game/languages.py) 为准。适用输入及验收范围见 [状态](project-status.md)。

## 构建与加载

```text
sources.toml + recipes/kosugi.toml + 固定语言策略 + 准备小杉谱系地区字体与 Gowun / Titillium Web + 本机原版语言/字体度量
  → tools/build.py 计算配置、原样复制 CSX/GML、编译 HLSL、打包资源与安装说明，并生成 ZIP
  → dist/better-fonts/mods/csx/post/better_fonts.csx
  → dist/better-fonts/mods/BetterFonts/{runtime.gml,font-config.json,outline.bin,fonts/}
  → GMLoader 执行 CSX、读取 GML/JSON、局部改写并统一导入
  → 写回本机 data.win
```

TTF 复制到 `mods/BetterFonts/fonts/`。字体由游戏运行时的 `font_add` 加载，loader 不会自动把这个目录导入为 FONT 资源。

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
| 三种 UI 滚动 surface 的绘制组 | 基础、Credits、Map 共用一个成对的预乘 alpha/采样适配器；基础类的继承者随之生效 |
| 三个 AI 调试根的 `.until` | 简单赋值改为 `variable_struct_set`，读取改为 `variable_struct_get`，保留原字段名与 AI 计时语义 |

CSX 只向根 CODE 导入，按名称与局部结构检查、排队，满足匹配条件后统一导入。发布包不包含旧版整段游戏对象源码，也不依赖固定字体 ID 或字节偏移。

### 源码职责与拆分边界

当前保留单个 CSX 入口：顶部负责配置、shader 资源和统一导入，`PatchRoot` 规定改写顺序，各结构适配函数负责验证与改写，共用 `RedirectCalls` 重定向原生调用；编译器兼容处理单独保留为函数。运行时字体、布局和采样策略放在 GML，shader 字节码构建放在 Python，CSX 不承担这些策略。

暂不按文件行数拆分 CSX。当前适配器共享一次反编译/排队/匹配计数流程，拆成独立 post 脚本会引入执行顺序和中间状态；所检查的 loader 以字符串执行脚本，未配置按入口路径解析 `#load`。以后若结构适配器形成可独立维护的模块，可在源码侧拆分并由构建器生成单个发行入口，同时调整源码映射与测试，避免让玩家端处理模块加载。

AI 根中包含调试文字，因此字体接入会重新编译同一根中的非绘制函数。当前编译器对链式 `[$ "until"]` 访问会生成把字段名转换为数值下标的指令，导致 `__ai_human_can_search` 等函数崩溃；不能以这种 accessor 代替 `.until`。补丁只接受当前输入中无副作用的成员/简单数组下标链及简单赋值，用显式结构体函数处理读写；遇到未支持的写法停止导入。真实崩溃函数与嵌套/数组字段的运行时回归见 [AI 回归验证](build-install-and-test.md#ai-until-字段回归)。

## 运行时行为

构建按固定语言策略生成三项语言配置和一项默认配置，见[字体来源与生成配置](font-configuration.md)。CSX 读取含 `languages` 与 `default` 的完整 JSON，追加 `bf_initialize(json_parse(...))` 调用，GML 主体保持合法且与源码一致。运行时以真实游戏语言 ID 查找 `languages`，未列出的非空 ID 使用 `default`；没有正则状态机、冲突处理或翻译 mod 别名推断。

两个语言构建入口扫描已注册条目并应用对应的字体路径、字号和偏移，保留 CSV、ID 和显示名。参数统一以原版 `english` 的 Silver 与布局为基准，字段变化时使语言构建缓存失效；字体创建、删除仍由原版构建器管理。

绘制前确认当前字体句柄属于语言字体，再应用对应档位参数。未知字体和 `__uiDefaultFont` 保留原生绘制行为。未设置字体的 helper 继承调用者状态，不能凭函数名推断字体档位。

## 高分辨率字形与布局

字体设计单位、建字形字号、逻辑坐标和输出像素是四个不同的量。布局字体直接以 `font_sizes` 中的理想字号创建原生抗锯齿 bitmap，不取整或量化。普通正文按绘制目标选择原生字号；描边单独保留四倍 SDF 字形。宽高测量、换行宽度和行距同步换算。理想字号与实际栅格字号的含义见 [字体度量](font-metrics.md)。

设字体缩放为 `s`，调用者局部缩放为 `t`，GUI 到输出的倍率为 `g`：

```text
字形纹理到输出的几何倍率 = s × t × g
```

480 宽 GUI 铺满 1920 宽输出时，`g=4`。地堡描边标记的 SDF 使用 `s=0.25、t=1`，字形纹理到输出倍率为 1；1080p UI 正文通常使用接近 `s=1` 的 bitmap。GUI 范围不等于 surface 像素尺寸；世界绘制还受相机和动态 application surface 影响，见 [文本路径](text-rendering-paths.md)。

基线补偿随局部纵向缩放和旋转变换。默认行距使用参考字体的逻辑行框，显式行距和最后一行 cell 的差异分别处理；绘制与测量必须一致，公式见 [基线与行距](font-metrics.md#基线与行距)。

## Bitmap 正文与 SDF 描边

普通正文使用原生抗锯齿 bitmap 字体。语言构建器拥有六档逻辑字号字体，helper 按需创建其他输出倍率的 bitmap 副本；保留基线、换行及测量补偿。八种普通绘制入口都不会调用 SDF 渲染器，也不会创建 SDF 字体，包括 NPC 任务滚动框中没有描边的长文。

只有描边入口会使用独立的 SDF 字体：一次绘制完成边框和该段文字的正文，不再额外叠画 bitmap 正文。`bf_try_draw_outline` 与 `bf_try_draw_ui_outline` 共用 `bf_try_draw_sdf`，源字号为理想布局字号的四倍、最终缩放为 0.25，由 mod 内部决定；源字号不再取整。逻辑描边距离、参考基线、行距、旋转、颜色和透明度语义保持原有描边方案。SDF 句柄按需创建，语言构建完成时释放；普通正文与测量始终保留 bitmap 句柄，已有 SDF 缓存也不会改变正文的绘制方式。

### 原生字号正文

不再要求所有正文先以四倍字号栅格化。高分辨率 UI 直接用接近最终目标像素尺寸的字体，让 GameMaker 自身生成边缘覆盖率；wrapper 按绘制比例临时选择过滤，不切换 shader，也不增加文字 surface。发布包只携带描边需要的 `outline.bin`，不再包含 `bitmap.bin`。

`bf_target_scale` 是普通文字与 surface 合成共用的目标像素尺度：局部 UI surface 为 1:1，GUI 输出到 backbuffer 时使用 `application_get_position()` 输出区域的宽高除以 GUI 宽高；窗口 client 高度不参与字号估算。16:9 与 16:10 窗口的定位色块验证了该规则。`bf_bitmap_density` 按目标和调用者的 x/y 比例分别计算，再取较大者创建字体，兼顾非等比变换；270p HUD 也按实际输出建字形。application surface 上的世界文字保留稳定四倍源，避免随缩放不断建字体。判定读取实际 render target，GUI 委托给 User Event 后仍沿用相同规则。其他 mod 的自定义投影/viewport 仍需专项验证。

配置只保留六档 `font_sizes`；布局字体直接使用这些理想字号，不再有 `font_raster_sizes` 或 `font_scale`。密度接近 1 时直接使用布局句柄；否则按需建立对应字号的 bitmap 副本，绘制时缩放回相同逻辑尺寸。密度以 `round(density*1024)` 作整数键，缓存最多四组倍率，每组最多六档，淘汰最早建立的一组。语言构建完成时释放全部自有副本；不删除游戏拥有的布局句柄。创建失败时回退布局字体；已有自定义 shader 或未开启 AA 时保留原采样路径。

实测文件字体的 `font_add` 支持小数请求字号，`font_get_size` 可能有浮点舍入，因此用返回字号计算最终缩放。`font_get_info` 的运行时 ascender/ascenderOffset 在本机为零，不能据此作基线校正；继续用离线校准的 ascent 系数求原生基线。原生小字号的 hinting 与大字号缩小可能产生不同字宽；局部滚动框使用同一布局字体测量和绘制，输出倍率副本及 SDF 与布局测量仍可能存在少量宽度差，完整页面需检查换行、裁剪。

`bf_texfilter` 为字形与 UI surface 提供同一采样规则：无旋转且源纹素到目标像素为 1:1 时使用点采样，保留原生 AA 灰阶；缩放、非等比变换、旋转或相机相关绘制继续使用线性过滤。判定允许 `font_get_size` 的浮点舍入，不把真正的缩放当成 1:1。绘制结束后恢复调用者设置。普通 bitmap 正文在 1:1 点采样时，先按原生换行和 sep 求出完整对齐行框，将垂直居中或底对齐等价换为 top，再把整行最终垂直栅格原点对齐目标像素；结束后恢复 valign。只取整传入的对齐锚点无法处理奇数像素行框。surface 的 1:1 合成也把栅格原点对齐目标像素，避免半纹素 tie 舍入导致重复/遗漏像素；布局、滚动值和命中区域保持逻辑坐标。真实库存的金额由 `class_ui_text` 以 right/middle 绘制：档位 4 的逻辑行距 41 在 720p 字形副本中成为约 27.3333；当前 runner 的原生居中对已测 sep=27、27.3333、27.6667 输出逐像素相同。按整数 27 的半行高计算，最终顶点落在约 650.5 输出像素。同一字形缓存只改变绘制原点，便能复现截图中 5、7 与 8、1、1、6 的错位；统一 top 原点后真实库存六个 digit 对齐。调用参数、矩阵和实景前后图见[真实库存路径验证](../research/evidence/inventory-currency-path-2026-12-07.json)；合成坐标矩阵实验仅作[专项对照](../research/evidence/currency-raster-origin-2026-12-07.json)。此修正不改字形轮廓，不逐字补偿，SDF、旋转、真正缩放和自定义 shader 仍走原路径。实现与中英文对照见 [统一采样验证](../research/evidence/consistent-text-sampling-2026-12-05.json)。

理想小数字号的中英六档请求、实际字号、surface/SDF 检查及菜单复测见 [理想字号验证](../research/evidence/ideal-font-sizes-2026-12-05.json)。原生字号初版的 720p/1080p 对照、六档布局/surface/SDF 检查及真实菜单计时见 [原生正文证据](../research/evidence/native-bitmap-rendering-2026-12-05.json)。先前多点采样和分级 surface 实验仅证明“大字号缩小”的采样问题可以改善，不再作为生产前提。纯 GML 分级减半仍是可行备选，计算与限制保留在 [研究证据](../research/evidence/gml-native-downsampling-2026-12-05.json)；当前正文不需要这个中间画布架构。

### 滚动框的透明合成

CSX 用同一个 `PatchUiSurface` 适配 `uiClassScrollBox`、`uiClassScrollBoxCredits`、`uiClassScrollBoxMap`：验证每个根唯一的 target/透明黑 clear、reset/合成对，统一接入 `bf_ui_surface_begin` / `bf_ui_surface_draw`。继承基础 Draw 的 Quests / Settings 随之生效。该适配不识别页面名、不复制各类 Draw，也不重写 children 的绘制实现；三个根必须全部匹配后才导入。

目标语言开启 AA、默认 shader、开启混合且使用标准 RGB 混合因素时，子控件以 `src_alpha / inv_src_alpha` 混合 RGB，以 `one / inv_src_alpha` 累积 alpha；合成时采用预乘 RGB 的 `one / inv_src_alpha`。支持同样写入模式的嵌套滚动框。已有自定义 shader、非标准混合或非目标语言保留整条原始 surface 路径。

本机验证 `draw_surface` 忽略绘制颜色，但应用当前绘制 alpha。因此预乘合成使用 `draw_surface_ext`，将整体 alpha 同时乘到 RGB tint 与 alpha，保留淡出语义；结束后恢复进入滚动框前的混合因素和过滤设置。采样和原点对齐均使用公共目标像素规则。真实构造的基础/制作人员/地图容器已完成同文 RGBA 逐像素对照，三个容器都保留 AA 覆盖率并恢复混合、过滤、shader 状态。半透明、嵌套与自定义状态回退也有 runner 验证；这不代替全部真实页面和其他 mod 子控件的验收。

### 字形缓存预算

SDF 字形生成的成本高于普通 bitmap 字形。GameMaker 的 `font_texture_page_size` 默认上限为 1024；一页放不下当前绘制的字形时，会淘汰并重新缓存。四倍栅格字号、CJK 字形和描边 padding 会放大这个工作集。先前全量 SDF 方案中，主菜单和新闻面板共用的大字档因此每帧反复重算；普通正文目前已改回 bitmap。此时增大 GUI 坐标范围不能解决缓存容量问题。

`bf_outline_font` 创建 SDF 字体前按栅格字号选择页上限：从 1024 起按 2 倍增长，直到不少于实际请求字号的 16 倍 或达到 4096；若调用者原设置更大则保留较大值。两个语言构建入口的 `font_add` 通过 `bf_font_add` 对匹配字体且开启 AA 的 bitmap 字体应用相同预算；布局字体由语言构建器拥有和释放，输出倍率副本由 bitmap 缓存管理。创建后立即恢复全局页设置；SDF 创建还恢复建字形 AA 设置。

当前中英六档布局 bitmap 的页预算均为 1024；四倍 SDF 的中文预算为 `[1024,1024,1024,2048,2048,4096]`，英文为 `[1024,1024,1024,1024,2048,4096]`。输出倍率副本按实际字号应用同一预算公式。更大的字体页和更多倍率副本可能增加内存/显存占用；预算不等于立即占满，也不保证任意文本都可完全驻留。

先前四倍 bitmap 的受控中文对照板中，默认 1024 预算出现持续约 45 ms 的绘制开销；同一板面扩大预算后预热约 0.3 ms。扩大预算消除了该样本的持续开销，符合缓存工作集不足的解释，但未直接计数内部淘汰，也不能把测试板耗时当作完整任务页耗时。该实验与 SDF 历史缓存实验分别记录。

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

设原版文字局部缩放为 `s`、描边偏移为 `o`，SDF 的字形缩放为 `sdf_scale = 0.25`：

```text
SDF 纹理中的外扩距离 = abs(o / (s × sdf_scale))
```

因此 `o` 不会被重复乘以 `s`。默认 SDF spread 为 8，需要更大半径时增至 `ceil(distance+1)`，保留抗锯齿余量；超过 31 的纹理半径回退原版。

### 内置效果异常与暂行方案

本机游戏中的 `font_enable_sdf` 能生成距离场，在先前同源字号实验中六档字体的宽高测量也与 bitmap 一致；但 `font_enable_effects` 未产生要求的轮廓和颜色，画面呈现为模糊的距离场纹理。在默认 shader 状态（`shader_current() == -1`）及保持效果启用时仍能复现，见 [实机记录](../research/evidence/windows-sdf-outline-2026-12-05.txt)。

**具体原因尚未定位，当前不能据此认定为 GameMaker 引擎缺陷。** 暂且使用 [自定义 HLSL 像素着色器](../src/outline.hlsl) 解决此问题：继续由 GameMaker 生成 SDF 字体，自定义着色器负责读取距离场，以屏幕导数控制边缘抗锯齿。正文接收原生文字顶点的四角颜色与 alpha；边框单独接收 uniform 颜色与 alpha，不再被正文颜色染色。后续定位原因并验证内置效果正常后，再评估是否恢复内置方案。

NPC 淡出仍保留正文 `bark_alpha`、描边 `bark_alpha*0.5` 的关系。描边只绘制一次，不再重复叠加半透明黑字。

[构建器](../tools/game/shader.py) 在 Windows 调用系统 `d3dcompiler_47.dll` 编译像素阶段，并写入 GameMaker HLSL11 参数绑定表。CSX 从匹配游戏的 `shd_full_alpha` 复用标准透传顶点阶段及其语言/矩阵约定，追加独立 shader；发行包不包含游戏 shader 字节码。

绘制前暂时开启线性过滤，结束后恢复字体、过滤和默认 shader，颜色、alpha、对齐及语言偏移不变。非目标语言、未知字体、零缩放、过大半径、shader 不可用或调用者已有自定义 shader 时，使用 bitmap 回退；不覆盖调用者的裁剪或其他自定义 shader。Bitmap 正文隔离与新增描边路径通过离线逻辑、内存编译，以及真实 GMLoader 的标准/颜色别名两种隔离流程；写出后重新读取数据检查六个接入调用。已完成主菜单 SDF 性能对照和截图检查，未完成全部新增描边入口的 runner 验收，见 [GMLoader 测试流程](build-install-and-test.md#3-检查-gmloader-编译)。
