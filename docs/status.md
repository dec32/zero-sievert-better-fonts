# 项目状态

更新于 2026-12-04。这里统一记录当前实现、验收范围和已知限制；算法细节与原始证据从下方链接查阅。

## 适用输入

| 项目 | 已核对的本机环境 |
| --- | --- |
| 游戏 | ZERO Sievert 1.4.13 / Mod API 3 |
| Windows runner | 2026.0.0.23 |
| GMLoader | 文件版本 1.1.0.0，Senjay-id/GMLoader 路线 |
| 原版数据 | 输入大小、SHA-256、loader hash 见 [inputs.json](../research/inputs.json) |

游戏版本依据上述固定输入的 Windows 菜单确认。验证结果不能推广到所有游戏版本、平台或 mod 组合。

## 当前实现与决策

- 使用外部 Noto Sans SC，以六档高分辨率字形配合逻辑缩放绘制；同步处理宽高测量、默认行框和显式行距。
- 从字体数据选择 hhea 或 OS/2 typo 度量，计算与原版对齐的基线补偿。字段、公式与控制实验见 [字体度量](font-metrics.md)。
- 保留全部文字的原版描边方式、颜色、距离与局部缩放。
- 在两个语言构建入口应用配置，由游戏原有构建器创建、删除动态字体句柄；已知直接字体选择也接入语言解析。
- GML helper 由 CSX 创建为独立全局脚本。按 CODE 名称和局部结构改写，避免固定资源 ID 与旧版偏移。
- 保留翻译语言的 CSV、ID 和显示名；不创建翻译、不重建整套内嵌字体 atlas。
- 使用 GMLoader 的本地备份重编译流程，默认写回磁盘 `data.win` 并受版本 hash 检查约束。
- 不依赖 JSON Override Framework 或 LazyDataLib；它们的语言支持、合并语义与加载时机未在本项目确认。

源码与配置以 [mod/](../mod/) 为准，构建安装见 [安装说明](development.md#安装)。

## 语言配置

当前只支持单个 `language_id` 精确匹配，不自动识别翻译 mod 的语言变体。

| 环境 | ID 示例 |
| --- | --- |
| 本机 Better Trans | `chinese_simplified_modded`，当前默认配置 |
| 原版简体中文 | `chinese_simplified`，需修改配置后重新构建 |

翻译语言可能晚于初次字体构建注册；日志短暂出现 `target language not registered` 后，应继续看到目标语言构建成功。无法仅凭补丁编译成功判断当前语言已使用新字体。

## 验证范围

| 项目 | 结论与边界 | 证据 |
| --- | --- | --- |
| 补丁构建与写出 | 当前输入通过 CSX/GML 编译及数据写出；正式包不含临时测试驱动 | [基线运行摘录](../research/evidence/windows-font-baseline-runtime-2026-12-04.txt) |
| 字体加载与语言切换 | 中文菜单、设置页及 English/Better Trans 往返通过，六档句柄有效 | [初期日志](../research/evidence/windows-font-runtime-2026-12-03.txt)、[后续日志](../research/evidence/windows-font-baseline-runtime-2026-12-04.txt) |
| 字形采样与地堡名称 | 完成 720p/1080p/1440p 输出检查；1440p 为引擎窗口输出检查，未代表独立显示器验收 | [字号实验记录](../research/evidence/windows-font-sizing-runtime-2026-12-04.txt) |
| 基线与行框 | 两种字体六档原生度量、三种控制字体的表选择验证通过；18 处单行基线差为 0 像素，24 组多行/变换样本最大差为 1 像素 | [结构化数据](../research/evidence/font-baseline-metrics-2026-12-04.json) |
| 高度测量 | 六档单行、默认两行、指定行距两行均与参考字体一致 | [基线实验](../research/evidence/font-baseline-metrics-2026-12-04.json) |
| 恢复原版描边 | 撤回后重新编译，反编译核对两个描边 helper 及两处名称调用，原参数和几何关系保留 | [描边恢复记录](../research/evidence/windows-original-outline-2026-12-04.txt) |
| 自动回归 | 5 项 Python 测试覆盖保存的运行度量、表选择和生成器边界；不启动游戏 | [验证流程](development.md) |

三种分辨率的完整截图来自字形实验阶段，其中包含后来撤回的细描边样本。恢复原描边后的最后一步是编译及反编译核对，没有新增完整视觉矩阵。

## 尚未完整验收

- 所有 NPC 对话、tooltip、loading tips、PDA、地图及长文本布局；背包打开尝试没有形成稳定页面验收。
- 相机运动、所有局部 surface、4K、其他字体和其他平台。
- mod 刷新、禁用/卸载恢复、更多翻译 mod 并用及加载顺序。
- 脱离临时目录即可重复运行的完整实机测试驱动。当前仓库有原始度量与回归测试，部分完整截图和运行脚本仍位于仓库外。

## 证据边界

静态调用点不代表分支实际执行，离线回归不执行 GML，菜单通过不代表所有世界文本和局部 surface 通过。
