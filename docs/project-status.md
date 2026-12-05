# 项目状态

更新于 2026-12-06。这里统一记录当前实现、验收范围和已知限制；算法细节与原始证据从下方链接查阅。

## 适用输入

| 项目 | 已核对的本机环境 |
| --- | --- |
| 游戏 | ZERO Sievert 1.4.13 / Mod API 3 |
| Windows runner | 2026.0.0.23 |
| GMLoader | 文件版本 1.1.0.0，Senjay-id/GMLoader 路线 |
| 原版数据 | 输入大小、SHA-256、loader hash 见 [inputs.json](../research/inputs.json) |

游戏版本依据上述固定输入的 Windows 菜单确认。验证结果不能推广到所有游戏版本、平台或 mod 组合。

## 当前实现与决策

- 简中使用狮尾 / Titillium Web SC，日文使用 JP，其余使用 TC；CJK 使用 cjk 度量，其他使用 lgc，以 `font_sizes` 六档理想字号直接创建布局字体，不量化；绘制字号与倍率由 mod 内部决定；同步处理宽高测量、默认行框和显式行距。
- 从字体数据选择 hhea 或 OS/2 typo 度量，计算与原版对齐的基线补偿。字段、公式与控制实验见 [字体度量](font-metrics.md)。
- 普通正文使用原生字号抗锯齿 bitmap，按公共目标像素尺度选择字号与过滤，原生 1:1 字形及 surface 合成保留 AA 点采样，surface 原点对齐像素网格，不使用 bitmap shader 或新增文字 surface；基础、制作人员、地图三种滚动框经同一个适配器修正透明写入/合成；仅描边文字使用独立 SDF 字体，覆盖两个公共 helper、NPC 对白淡出、撤离倒计时及两个 UI 描边类。SDF 描边保留四倍源，GUI/HUD 按输出建字形，世界 bitmap 保留稳定四倍源，布局基线与行框继续补偿，drop shadow 使用 bitmap。普通绘制入口不创建或使用 SDF 字体，覆盖与边界见 [绘制实现](font-patching-and-rendering.md#bitmap-正文与-sdf-描边)。
- 在两个语言构建入口应用配置，由游戏原有构建器创建、删除动态字体句柄；已知直接字体选择也接入语言解析。
- GML helper 由 CSX 创建为独立全局脚本。按 CODE 名称和局部结构改写，避免固定资源 ID 与旧版偏移。
- 保留翻译语言的 CSV、ID 和显示名；不创建翻译、不重建整套内嵌字体 atlas。
- 使用 GMLoader 的本地备份重编译流程，默认写回磁盘 `data.win` 并受版本 hash 检查约束。
- 不依赖 JSON Override Framework 或 LazyDataLib；它们的语言支持、合并语义与加载时机未在本项目确认。

发行构建提供通用 `dist/better-fonts/` 和顶层为并列的 `INSTALL.md` 与 `mods/` 的 `dist/better-fonts.zip`，随包携带中英双语安装说明。GMLoader 是独立依赖，Workshop、Nexus Mods 与 GitHub Releases 按渠道分发同一内容；管理器部署与重新编译要求见 [玩家安装说明](../INSTALL.md)。Workshop 上传/订阅及 MO2、Vortex 端到端流程尚未验收。

构建、安装与卸载共用 Steam 自动定位；`--game-dir` 或 `ZS_GAME_DIR` 为可选覆盖，多安装不自动猜选。

运行时代码以 [src/](../src/) 为准，字体配方见根目录 [font_recipe.py](../font_recipe.py)，构建安装见 [安装说明](build-install-and-test.md#安装)。

## 字体来源与语言选择

根目录 `font_recipe.py` 用普通 Python 定义默认字体构造，`tools/build_fonts.py --recipe` 可执行其他候选；只约定返回所请求的 `sc/tc/jp` 成品路径。来源、格式整理、成员选择、合并和地区复用由脚本决定，不维护字体来源 JSON。共享函数支持原样使用 TTF/OTF、集合选择、可变字体实例化和显式 CFF/UPM 转换；具体格式限制见[构建方法](font-building.md)。生成报告和缓存均是副产物。默认配方不依赖 Fontsource 或 FontForge，保留源版权和许可。

`src/config.json` 和正则状态机已移除。简中精确 ID 使用 sc/cjk，日文使用 jp/cjk，繁中与韩文使用 tc/cjk，其余非空 ID 使用 tc/lgc。不推断翻译 mod ID 的前后缀，不保证非官方命名的翻译模组适配。完整规则与原版繁中条目缺席的边界见[字体配置](font-configuration.md)。发行包自动生成四组计算结果，三份 TTF 各打包一次。

像素字体与多方案切换尚未实现；后续设计见[多字体方案](font-configuration.md#多字体方案与像素字体设计结论)。

## 验证范围

| 项目 | 结论与边界 | 证据 |
| --- | --- | --- |
| 字体配方与构建 | 68 项回归通过，覆盖独立配方、共享压缩包/TTC、纯底本、OTF 复制及显式转换、可变轴、指令处理与共享成品打包。默认三地区成品的完整普通码位、variation sequence、水平度量和字形指令检查通过，27 对源字体栅格样本一致，度量与重构前一致；原始 Noto SC 配方可独立生成单字体/四组度量包和样张，真实 Inter 可变输入可实例化并保留完整 cmap。两种隔离 GMLoader 编译通过；本轮未启动游戏 | [配方验证](../research/evidence/python-font-recipes-2026-12-06.json)、[源字形与栅格验证](../research/evidence/merged-swei-titillium-2026-12-06.json)、[构建方法](font-building.md) |
| 固定语言选择 | 官方 13 份 CSV 按固定策略均无缺字；真实 runner 完成八种 ID / 48 个句柄的路径、原生行框、基线及逻辑高度核对。繁中与非官方 ID 使用克隆原版简中数据，只证明地区和度量选择；玩家目录 22 个文件已恢复并核对，正式安装未覆盖。当前配方重构保持度量数值一致，完整页面与小字视觉仍待验收 | [地区选择实机证据](../research/evidence/fixed-language-policy-2026-12-06.json)、[字体配置](font-configuration.md) |
| SC 缝合字体换算 | 隔离 runner 中中文 cjk、英文 lgc 共 36 组原生行框/基线与模型吻合；两种策略各六档补偿后与 Silver 基线对齐。单/多行、显式行距、surface、SDF、720p/1080p 与异比例样本通过；八组元数据控制吻合。原版 CSV 墨迹可装入原版行距；真实菜单预热后的四阶段各 60 帧无持续字体分配。两个成功探针均恢复并 SHA-256 核对 22 个玩家文件。未进入存档，未验收全部 NPC/PDA/tooltip，计时不代表完整性能评估 | [实机证据](../research/evidence/merged-sc-game-conversion-2026-12-06.json)、[模型解释](font-metrics.md#缝合字体的定标边界) |
| AI until 字段重编译 | 显式结构体读写修复链式 accessor 的整数转换崩溃；真实搜索函数的时间边界和阻塞条件、嵌套/数组字段读写共 10 项运行时断言通过，旧实现复现同一错误；未覆盖完整战局 | [AI 回归证据](../research/evidence/windows-ai-until-2026-12-05.json)、[复现方式](build-install-and-test.md#ai-until-字段回归) |
| 结构重构后的构建与写出 | 原样复制 CSX/GML、独立 JSON 初始化通过隔离 GMLoader 编译、数据写出与 sanity check；字号等计算结果与重构前一致 | [构建与验证](build-install-and-test.md) |
| 字体加载与语言切换 | 中文菜单、设置页及 English/Better Trans 往返通过，六档句柄有效 | [初期日志](../research/evidence/windows-font-runtime-2026-12-03.txt)、[后续日志](../research/evidence/windows-font-baseline-runtime-2026-12-04.txt) |
| 字形采样与地堡名称 | 完成 720p/1080p/1440p 输出检查；1440p 为引擎窗口输出检查，未代表独立显示器验收 | [字号实验记录](../research/evidence/windows-font-sizing-runtime-2026-12-04.txt) |
| 原生正文与透明合成 | 中英文 720p/1080p 固定样本、六档局部 surface 布局一致性与 SDF 源字号/状态检查；runner 读回半覆盖、整体淡出及嵌套合成。真实菜单四阶段各 60 帧，预热后无持续字体分配。55 项自动测试、52 项运行逻辑检查及两种真实 loader 流程通过；已安装重编译并读回，六个发布文件逐字节一致，旧 bitmap shader 缺席。仅保留 `font_sizes` 后，中英六档请求均与理想值一致，runner 返回值仅有浮点精度差异，SDF 源字号也不取整。不同字号 hinting 有宽度变化；尚未完成完整 NPC 任务页或 PDA 验收 | [链路分析](text-rendering-paths.md#无衬线文字的锐利感)、[原生正文证据](../research/evidence/native-bitmap-rendering-2026-12-05.json)、[理想字号验证](../research/evidence/ideal-font-sizes-2026-12-05.json) |

| 公共采样与合成 | 中英文 720p/1080p、1440×900 窗口对照；直接 GUI 与原生 AA 参考一致。bitmap/SDF 的 0–3 次原生 1:1 合成含半像素调用位置，覆盖率/梯度能量不再继续变化。实际构造基础、Credits、Map 容器，三个 surface 的 RGBA 一致，PMA 覆盖率与状态恢复通过。55 项自动测试、52 项运行逻辑及两种真实 loader 流程通过；完整页面仍需试玩确认 | [公共实现](font-patching-and-rendering.md#原生字号正文)、[统一采样验证](../research/evidence/consistent-text-sampling-2026-12-05.json) |
| 全量重复采样审计 | 读取原版 3,284 / 已安装 3,285 个代码根，复核 239 / 250 个绘制相关根，零反编译失败；117 个 UI 文件映射 484 处可能绘字声明，24 个 surface 生产/消费根均分类。实测确认直接 GUI 插值与半像素连续合成会软化边缘，整数复制为恒等；本机 GUI 1:1 缓冲与窗口高度读数存在 1080/1061 差异，诊断阶段发现旧密度估算增加字形缩放，现已由公共输出区域计算替代。保留独立滚动框混合、世界特效、7 个变量加载目标和动态 mod 的证据边界 | [审计结论](text-rendering-paths.md#重复采样与软化排查)、[原始证据](../research/evidence/text-resampling-audit-2026-12-05.json)、[逐声明清单](../research/evidence/text-resampling-ui-sites-2026-12-05.tsv) |
| 基线与行框 | 两种字体六档原生度量、三种控制字体的表选择验证通过；18 处单行基线差为 0 像素，24 组多行/变换样本最大差为 1 像素 | [结构化数据](../research/evidence/font-baseline-metrics-2026-12-04.json) |
| 高度测量 | 六档单行、默认两行、指定行距两行均与参考字体一致 | [基线实验](../research/evidence/font-baseline-metrics-2026-12-04.json) |
| 正文与描边分流 | 八种普通入口不创建 SDF；建立描边缓存后反复绘制 500 个不同汉字仍为 bitmap。编译输出仅有两个描边适配器调用 SDF 核心，旧全量 SDF 输出会被检查器拒绝。已安装重编译，NPC 任务页性能尚未复测 | [分流验证](../research/evidence/outline-only-sdf-2026-12-05.json) |
| 六个 SDF 描边入口 | 离线模拟检查绘制/布局与状态恢复；真实 GMLoader 在保留完整 `GameSpecificData` 的标准/颜色别名流程中均完成 builtin/post/写出，并重新读取输出确认六个唯一接入调用；已复现并修复 `#RRGGBB` 导致的倒计时匹配失败。普通文字的 bitmap 分流与 SDF 描边缓存复用已离线验证；其他新增描边入口仍以编译和离线逻辑验证为主 | [GMLoader 集成验证](build-install-and-test.md#3-检查-gmloader-编译)、[结果](../research/evidence/gmloader-integration-2026-12-05.json) |
| 先前 SDF 描边实机证据 | 仅覆盖扩展前的两个公共入口及 NPC 淡出：720p/1080p/1440p 对照板、六档度量/状态恢复、语言往返及 1080p 地堡名称与快捷键；不代表所有新描边入口均已实机通过 | [先前描边验证](../research/evidence/windows-sdf-outline-2026-12-05.txt) |
| 通用发布包 | ZIP 顶层为并列的 `INSTALL.md` 与 `mods/`，逐文件与发行目录一致，随包安装说明一致；压缩失败保留旧产物；实际 ZIP 在临时目录完成安装两次、卸载两次，游戏数据及其他 mod 哨兵不变；不代表管理器或 Workshop 端到端通过 | [打包测试](../tests/test_package.py)、[开发验证流程](build-install-and-test.md) |
| 安装与卸载 | 清单记录安装文件；安装前先预检、卸载，缺失文件和重复卸载可接受；实际发行包在仓库外临时目录完成安装两次、卸载两次，其他 mod 与 data.win 哨兵保持不变 | [安装卸载测试](../tests/test_install.py) |
| 自动回归 | Python 测试覆盖度量、字体配方、安装、打包及固定语言策略，以及 SDF 注入、颜色别名/格式/坐标验证、GMLoader 错误日志与隔离配置检查；SDF 分支检查需要 Node.js/PowerShell。统一入口 `just test` 依次执行回归、构建与真实 loader 集成检查；全程不启动游戏 | [验证流程](build-install-and-test.md) |

2026-12-05 使用当前构建包重新启动隔离副本完成 SDF 运行探针；这不追认所有历史场景在结构重构后的视觉表现。

历史字形实验截图包含后来撤回的细描边样本。新的 SDF 对照板保持原版逻辑距离，不与历史细描边混用；它不代表所有真实界面和世界绘制路径均已验收。

历史 Noto Sans SC 探针使用的 Fontsource 输入与更早的本地文件不同；这些记录只支持各自的输入，不能作为当前狮尾 / Titillium 成品的验收。字体变更后须重新计算字号与基线，并按候选分别验证。

## 尚未完整验收

- 所有 NPC 对话、tooltip、loading tips、PDA、地图及长文本布局；背包打开尝试没有形成稳定页面验收。
- 相机运动、所有局部 surface、4K、其他字体和其他平台。
- 英文界面中全部语言名称及额外文字系统的布局；当前默认成品具有汉字和假名，其他文字系统不据含有部分码位就认定完整支持。
- mod 刷新、禁用/卸载恢复、更多翻译 mod 并用及加载顺序。
- 覆盖全部字体与布局场景的完整实机测试驱动。描边探针已入库，其他历史完整截图和部分运行脚本仍位于仓库外。

## 证据边界

静态调用点不代表分支实际执行，离线回归不执行 GML，菜单通过不代表所有世界文本和局部 surface 通过。
