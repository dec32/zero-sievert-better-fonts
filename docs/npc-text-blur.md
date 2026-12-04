# NPC 名称模糊的原因与实验方案

2026-12-04 更新：四倍建字形已在实际地堡运行，720p/1080p/1440p 名称显示及历史细描边对照见 [Windows 字号与清晰度验证](windows-sizing-test.md)。局部细描边随后按用户要求撤回，当前保留全部原版描边。下文的未测试表述和候选路线属于早期研究记录。

后续已扩展到全游戏的 [文本绘制规格统计](text-rendering-resolutions.md)，包括 loading tips、HUD、启动/结算页的额外放大、标准 UI、世界文本及局部 surface。

2026-12-03，在独立 worktree、分支 `research/npc-text-blur` 研究。结论绑定游戏 1.4.13 和 [inputs.json](../research/inputs.json) 中的原版 hash。原版输入使用安装目录 `backup.win` 的外部测试副本；没有重编译安装目录，也没有修改存档或 `docs/note.md`。

## 结论

地堡“酒保、博士、联络员、火车”等标记的静态绘制入口已经定位：`gml_Object_obj_controller_Draw_64` 尾部的 `display_npc_marker` 分支。它使用 **480×270 的 GUI 坐标、外部字体档位 0、八方向黑色描边**。常规 UI 在同一事件中临时切到 **1920×1080** 绘制。这是 NPC 名称与菜单清晰度差异的直接结构证据。

当前配置把档位 0 的理想逻辑字号设为约 8.241，并以 33 号创建 Noto Sans SC 字形，再以 `0.25` 绘制，等效字号为 8.25。实际地堡已确认字形清晰度改善；名称描边现已恢复原版 1 GUI 单位。相机移动、4K 和其他文本路径仍需继续检查。

**不能把 480×270 GUI 等同于一张 480×270 surface。** 证据确认的是绘图坐标和字形放大，不是先画进固定低分辨率缓冲再放大整张缓冲。原版 application surface 另有随窗口大小和 `resolution scaling` 调整的逻辑。

## 具体路径

关键反编译摘录和行号保存在 [world-text-rendering.txt](../research/evidence/world-text-rendering.txt)。行号是反编译结果的行号，仅供研究核对，不用于补丁定位。

| 内容 | 绘制入口 | 字体和效果 | 坐标系 |
| --- | --- | --- | --- |
| 地堡 NPC/地点标记，包括屏幕边缘标记 | controller Draw GUI 的 `display_npc_marker` 分支 | `language_set_font(0)` → `scr_draw_text_outlined(..., 1, 1)` | 480×270 GUI |
| 交互提示，包括 NPC 交互项 | 同事件的 `global.list_interact` 分支 | 档位 0 → `draw_text_outlined_with_control` | 480×270 GUI；其包装层还需独立检查 |
| NPC 说话、逐字出现的 bark 文本 | `obj_npc_draw_text` 的普通 Draw | 档位 0；八方向描边，淡出时描边 alpha 为正文的一半 | 世界坐标，经相机变换 |
| 玩家换弹等角色上方文字 | `scr_draw_text_sopra_character`，controller 普通 Draw 调用 | 档位 0；两份文字，竖直相差 1 个世界单位 | 世界坐标，经相机变换 |
| 常规 UI onion | controller Draw GUI 中 `__uiGlobal().__defaultOnion.Draw()` | 通用 UI 类及其对应字体档位 | 临时设为 1920×1080，画完恢复 480×270 |
| NPC 对话窗口标题 | 通用 UI 的 `npc.ui` | `font_munro_64px` 经 resolve 进入档位 5 | UI 路径，不能用来判断地图上的 NPC 标记 |

`font_name_speaker` 的资源名不能用于推断地堡标签的字体。该标记分支明确调用档位 0，与是否存在这个内嵌资源无关。角色上方 helper 也不是地堡名称的入口；最初沿这个候选查找，随后由 controller Draw GUI 的完整分支确认实际路径。

## 为什么换了字体仍然模糊

### 1. TTF 经过小字号栅格化后再放大

GameMaker 的运行时字体使用字形纹理。字体添加后，扩大绘图变换并不会按最终屏幕大小重新栅格化 TTF；[官方字体说明](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/Fonts.htm) 描述了字形存放在 texture page 上的机制。

标记分支的参数 `s=1` 仅表示没有额外的局部文字缩放，不能证明屏幕上按 1:1 绘制。GUI 本身还有变换；[display_set_gui_size 官方说明](https://manual.gamemaker.io/beta/en/GameMaker_Language/GML_Reference/Cameras_And_Display/display_set_gui_size.htm) 明确说明内容会缩放到窗口。

在 GUI 正好铺满对应尺寸、没有额外 maximise 缩放时：

| 输出区域 | 相对 480×270 的放大倍数 | `o=1` 描边偏移对应的屏幕距离 |
| --- | ---: | ---: |
| 1280×720 | 2.667 | 约 2.67 px |
| 1920×1080 | 4 | 4 px |
| 2560×1440 | 5.333 | 约 5.33 px |
| 3840×2160 | 8 | 8 px |

字号 11 是传给 `font_add` 的值，不能直接写成“字形高 11 像素”。字形高度还取决于字体度量和 runner 的栅格化结果。

### 2. 抗锯齿只改善字体生成时的边缘

原版两个语言构建入口调用 `font_add_enable_aa(false)`；当前 mod 将目标语言改为 `true`。这能让小字号纹理拥有过渡灰度，但经过数倍放大后，过渡区域也变宽。它不会自动生成高分辨率字形，也不会控制 GPU 的纹理插值。参见 [font_add_enable_aa 官方说明](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_add_enable_aa.htm)。

因此简单开关 AA 可能在“灰糊”和“锯齿”之间改变观感，无法单独解决字形采样分辨率不足的问题。本次未记录标签绘制时实际的 `gpu_get_texfilter` 状态，不把线性插值或最近邻过滤中的任何一种写成已确认根因。

### 3. 描边在放大之前叠画八次

`scr_draw_text_outlined` 在 `(±o, 0)`、`(0, ±o)` 和四个对角位置画八次黑色文字，最后再画一次正文。地堡标记传入 `s=1, o=1`。

它不是按最终屏幕像素计算的细描边。以 1080p 为例，黑色副本相对正文偏移约 4 屏幕像素。中文细密笔画周围的黑色区域叠加，会令字显得粗重；AA 灰边的叠画也可能加重发灰和重影。原版像素字体与 Noto Sans SC 对这套效果的适应程度不同，不能只凭字体加载日志验收画质。

此前测试留下的仓库外 `bunker-fonts.png` 为 1280×720，能看到“酒保、博士、联络员、火车”等标签的锯齿、灰边和厚黑轮廓，与上述机制相符。它是既有视觉证据，不是本次新做的 A/B 截图，也不是绘制时字体句柄的独立探针。

### 4. 小数坐标可能造成帧间不稳定

标记使用 `npc_x - camx` 等坐标；相机位置由 `lerp` 更新，边缘标记位置也有平滑。即使 NPC 不动，相机相对坐标仍可能带小数。若字形纹理落在不同采样相位，边缘可发生变化。它是需要实测的次要候选，不能代替前面已经定位的 GUI 缩放和描边问题。

### 5. 世界画面的分辨率设置不是名称问题的充分解释

`obj_shader_controller` 的 Step 按窗口高度和 `resolution scaling` 调整 application surface；普通世界文本会受相机变换及世界画面合成影响。NPC 标记属于 Draw GUI，因此不能将普通 Draw 的 surface 或夜视后处理链路直接当作名称模糊的必经路径。四倍建字形只提高字体纹理的生成分辨率，不能自动消除最终 GUI 或 surface 的缩放。

## 改造路线与独立 GML 文件

GUI 尺寸是绘制时采用的虚拟坐标范围，不是窗口的物理分辨率，也不必对应一张同尺寸 surface。例如，480×270 的 GUI 铺满 1920×1080 输出区域时，1 GUI 单位对应 4 屏幕像素；改用 1920×1080 后，在这个输出区域中才近似为 1:1。窗口缩放、其他输出分辨率及 maximise 设置仍会影响最终比例。

可采用以下三条实现路线；减细描边、过滤对照和屏幕像素对齐是各路线都可以单独验证的配套调整。

| 路线 | 如何保持位置和显示大小 | 改造范围与取舍 |
| --- | --- | --- |
| 保留 480×270 GUI，专用高分辨率字体缩小绘制 | 名称字体以约 4 倍字号创建，绘制比例设为 0.25，坐标继续沿用原值 | 接管名称的两处绘制调用；对其他 HUD 干扰较少，适合先验证字形精度 |
| 仅名称切换为 1920×1080 GUI | 名称坐标及布局距离乘以 4，使用约 4 倍字号，绘制后恢复原 GUI | 用独立入口管理坐标、字体和描边；可作为逐步迁移 HUD 的第一步 |
| 全部旧 GUI 统一为 1920×1080 | 系统调整旧 480×270 布局、图标尺寸、文字字号、测量及命中区域 | 可行，但涉及多处绘制和交互逻辑；已经使用 1920×1080 的 UI 必须保持其原有比例 |

不能全局把 `display_set_gui_size(480, 270)` 替换为 `display_set_gui_size(1920, 1080)` 就完成迁移。以 1080p 输出为例，要保持原有视觉尺寸和位置，需要同步处理：

| 项目 | 原 480×270 坐标 | 迁移到 1920×1080 后 |
| --- | --- | --- |
| 画面中心 | `(240, 135)` | `(960, 540)` |
| 16×16 的图标 | 默认绘制尺寸 16×16 | 显式绘制为 64×64，或使用等效变换 |
| 名称字体 | 7 号逻辑字号，28 号建字形后缩放 | 仍需校准实际字宽和高度 |
| 名称描边偏移 | 1 GUI 单位，约 4 屏幕像素 | 四倍建字形不会自动改变描边宽度 |
| 文本测量、框体和鼠标命中 | 按原坐标计算 | 绘制、测量及输入必须使用一致的换算 |

在 1080p GUI 下，1440p、4K 输出仍然存在放大，因此“统一 1080p”本身不能保证所有分辨率的最终清晰度。字体缓存精度、描边和纹理过滤仍需检查。也不能仅放大坐标而遗漏字号，或者同时放大字号和绘制比例，造成尺寸不正确。

### 建议的源文件职责

绘制逻辑使用 GML，按独立文件维护；CSX 负责把原版调用接到新入口。以下是拟议结构，尚未创建这些绘制函数或修改构建脚本：

| 文件 | 职责 |
| --- | --- |
| `mod/gml/better_fonts.gml` | 现有字体配置、目标语言判断和字体生命周期；后续挂接专用名称字体的创建与销毁 |
| `mod/gml/better_fonts_labels.gml`（新增） | 名称绘制入口、GUI 坐标转换、专用字体选择、细描边以及绘图状态恢复 |
| `mod/csx/better_fonts.csx` | 按 CODE 名称及 `display_npc_marker` 分支的局部结构，替换屏幕内和边缘标记的两处调用，检查匹配次数 |
| `tools/build.py` | 按明确顺序组合两个 GML 源文件，嵌入现有 CSX helper 注入流程 |

独立 `.gml` 文件是源代码的组织方式，不能仅将文件放进 mod 目录就假定游戏会自动执行。当前构建只读取 `better_fonts.gml`，必须显式加入新文件，再通过既有 GMLoader 导入机制定义函数并改写调用入口。

原版标记绘制调用示意：

```gml
scr_draw_text_outlined(
    npc_x - camx, npc_y - camy - 15,
    language_get_string(_text),
    16777215, 0, 1, 1
);
```

补丁可将其改为以下形式；边缘标记也要对应接管：

```gml
bf_draw_npc_label(
    npc_x - camx, npc_y - camy - 15,
    language_get_string(_text)
);
```

`bf_draw_npc_label` 的输入约定保持为原来的 480×270 GUI 坐标。若选择局部 1080p 路线，其内部流程为：保存调用前 GUI 尺寸及所需绘图状态 → 判断目标语言和字体可用性 → 切换 GUI → 将输入坐标与偏移换算到新坐标系 → 选用专用大字号字体 → 绘制细描边和正文 → 恢复原 GUI 与字体、对齐、颜色、alpha 和改动过的 GPU 状态。恢复应使用调用前的值，不把所有调用者都假设为固定 480×270。

字体或目标语言尚未就绪时应走原绘制路径。字体缓存应按字体构建和语言切换重建，不能每帧 `font_add`；退出或替换缓存时需要释放。专用字体不得覆写共享的 `language_fonts[0]`。若新入口自行处理语言偏移，应明确只应用一次，避免与原 helper 的偏移累加。

建议先对 NPC 名称比较前两条路线，保留现有显示大小，完成画质和位置验收；再将交互提示、其他旧 HUD 逐块迁移。最终统一 GUI 可以作为后续改造目标，但不应与首次名称清晰度实验同时展开。世界 bark 属于普通 Draw，不能直接套用 Draw GUI 尺寸修改。

## 最小修正实验

优先只接管 `display_npc_marker` 分支的两处文字调用，按 CODE 名称及完整局部结构匹配。不要更改整个 controller 事件的 GUI 尺寸，也不要直接把所有 `language_fonts[0]` 调大，否则 HUD、tips、测量和行高都会一起改变。

1. **A：保持原始 mod**，记录分辨率、GUI 实际尺寸、字体句柄、字号、GPU 过滤状态和固定位置截图。
2. **B：仅取消名称描边**，保留字体、坐标和大小，判断粗黑轮廓的贡献。另做仅关闭字体 AA 的独立对照，不与其他改动混在一起。
3. **C：仅提高名称字形分辨率**。新增专用名称字体，以原字号的 4 倍创建，例如 `11 → 44`；局部 `draw_text_transformed*` 使用 `s=0.25`，保持字的显示尺寸接近原来。此时继续保留原 `o=1`，先独立判断字形精度；这是待测起点，不是验收过的最终参数。字体 hinting 会使宽度不一定严格成四倍，应实测。
4. **D：在 C 的基础上细化描边**。按屏幕距离计算 `o`，如 `o = 1 / GUI到屏幕的倍率`；1080p 常规布局为 `0.25` GUI 单位，720p 为 `0.375`。比较 1 px 与 1.5 px 屏幕描边的可读性。
5. **E：只在字形绘制阶段控制过滤，并将最终屏幕坐标对齐像素**。分别测试过滤开关，保存并恢复 GPU 状态；不要先对世界坐标取整。移动相机检查抖动。

另一条可行路线是为名称临时切到高分辨率 GUI，按同比例放大其坐标并选用对应的大字号，画完立即恢复 GUI 与绘图状态。必须同时处理标记位置、描边和偏移；只切 GUI 尺寸会改变文字大小与位置。优先实验 C 能减少对其余 controller 逻辑的干扰。

专用字体需要在语言构建完成后创建、切语言时释放重建，并随目标语言判断启用。测量必须按新字体测量后乘 `s`；不能让专用字体留给后续 HUD 使用。先完成名称实验，再分别处理世界 bark、交互提示和角色上方 helper，避免一次改变所有路径。

验收至少覆盖：720p、1080p、1440p；屏幕内与屏幕边缘标记；静止和相机移动；长名称；English/Better Trans 往返；正文实际尺寸和标记位置；绘制后字体、对齐、颜色、alpha、过滤状态恢复。4K 应检查 4 倍字形缓存是否仍不足，再决定采用更高字号或按输出尺度建立缓存。

## 复现与本次验证

原版 `backup.win` SHA-256：`169cdb80a94561b311a6a1e0e9b86f4fcd1235f332829a0693701ccb2e348092`。本机 GMLoader 文件版本 1.1.0.0。外部测试目录为系统 TEMP 下 `better-fonts-npc-blur-20261203-225630`，完整反编译代码和 loader 日志留在那里。

复现时在仓库外新建测试目录，复制本机匹配的 GMLoader、配套依赖（包含 `mods/lib`）和原版 `backup.win`。复制 GMLoader.ini 并设置 `AutoGameStart=false`、`AutoDeleteBackup=false`，保留 hash 检查。确保测试目录没有其他 mod 补丁，只将 [export_world_text.csx](../research/tools/export_world_text.csx) 放到 `mods/csx/pre/`。

```powershell
# $testDir 必须是仓库外专用测试目录，不是安装目录。
$env:ZS_WORLD_TEXT_OUTPUT = Join-Path $testDir 'evidence'
Push-Location $testDir
try { & .\GMLoader.exe } finally { Pop-Location }
python research/tools/build_world_text_evidence.py $testDir
```

本次 22:58:03 记录 `[world-text-research] exported 13 roots` 和 `Finished executing 'export_world_text.csx'`，未出现导出脚本错误。GMLoader 随后仍会写出测试目录的 `data.win`；导出脚本只读不代表 loader 进程只读。控制台重定向导致最后的 `Console.ReadKey` 抛异常，发生在导出和写出后，与导出失败无关。

证据生成器会检查输入 hash，再提取指定反编译片段；这些片段范围只适用于本研究输入。生产补丁仍应使用 CODE 名称和结构匹配，不能复用这里的行号或字节偏移。

本次没有更改 `mod/`、构建发行包、覆盖安装目录或实施实机 A/B。当前成果是名称模糊的具体绘制机制、可复现证据和隔离实验方案；GPU 实际采样状态与修复后的视觉效果仍待验证。
