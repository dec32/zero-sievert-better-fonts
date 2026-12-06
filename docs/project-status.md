# 项目状态

本页只记录证据支持的验证范围。字体取舍见[字体选型](font-selection.md)，使用和构建见[字体配置](font-configuration.md)与[开发验证](build-install-and-test.md)。

## 固定输入

| 输入 | 已核对的版本 |
| --- | --- |
| 游戏 | ZERO Sievert 1.4.13 / Mod API 3 |
| Windows runner | 2026.0.0.23 |
| GMLoader | 文件版本 1.1.0.0，Senjay-id 路线 |
| 原版数据 | SHA-256 和输入标识见 [inputs.json](../research/inputs.json) |

这些结论不推广到其他版本、平台或任意 mod 组合。

## 验证范围

| 项目 | 已验证范围 | 证据 |
| --- | --- | --- |
| 字体与语言入口 | `sc.ttf`、`tc.ttf`、`jp.ttf` 三份成品，内部名称为 sc/tc/jp，KR/JP 共享文件。TC 为独立粉圆地区底本。配置以真实游戏语言 ID 列出四项 `languages`，其他语言走 `default`；每项仅输出六个有运行时用途的字段。精确路由与共享文件打包通过自动测试，五组布局数值与字体文件保持一致 | [名称核对](../research/evidence/font-names-2026-12-06.json)、[配置结构核对](../research/evidence/font-config-schema-2026-12-06.json) |
| 字符与原地区字形 | 原版 13 份 CSV 均无缺字；三份字体各有 11172 个非空现代韩文音节。原地区汉字、假名、东亚标点的轮廓与字宽保持；补入的额外字符未据此完成当地笔形审校 | [成品检查](../research/evidence/kosugi-regional-build-2026-12-06.json) |
| 统一变换与离线栅格 | 韩文和西文整层适配，已测轮廓边界误差小于 1 字体单位。检查 62 个字母/数字；HEILMN 与十个数字在 12/14/16/20/24/32 em px、灰度阈值 128 下的主要墨迹底行一致 | [成品检查](../research/evidence/kosugi-regional-build-2026-12-06.json) |
| 构建与安装 | 72 项回归、Python lint、JavaScript 语法、发行构建通过；实际安装七个文件与发行包逐字节一致，GMLoader 重编译完成。此过程未启动游戏 | [配置与安装核对](../research/evidence/font-config-schema-2026-12-06.json) |
| GMLoader 集成 | 新配置结构的标准与颜色别名两种隔离编译通过；重新读取序列化输出，检查补丁入口与共享 helper。独立 SDF 描边、bitmap 字体构建和滚动 surface 入口在编译产物中存在 | [当前集成结果](../research/evidence/font-config-schema-2026-12-06.json)、[检查工具](../tests/check_gmloader.py) |

## 支持当前实现的专项证据

| 项目 | 已验证范围与限制 | 证据 |
| --- | --- | --- |
| 字号与行框模型 | Silver/Noto 的六档以及控制字体实验支持 96/72 换算和 hhea/OS/2 选择；其他输入仍存在未覆盖的取整边界，不能据此验收当前字体的 runner 换算 | [基线度量](../research/evidence/font-baseline-metrics-2026-12-04.json)、[度量方法](font-metrics.md) |
| 逐字高低归因 | 旧狮尾/Titillium 的源字体与合并、原生绘制与公共包装在记录样本中一致；已观察到的逐字差异来自源字形。该结果不构成当前成品的实机验收 | [简中诊断](../research/evidence/glyph-baseline-diagnosis-2026-12-06.json)、[英文诊断](../research/evidence/glyph-baseline-diagnosis-tc-lgc-2026-12-06.json) |
| 正文与描边分流 | 旧输入实机验证普通正文不创建 SDF、描边缓存可复用；新增描边和 surface 路径另有离线及编译检查。并非所有实际页面均已验收 | [分流记录](../research/evidence/outline-only-sdf-2026-12-05.json)、[实现与边界](font-patching-and-rendering.md) |
| runner 错误捕捉 | 文本采样驱动捕捉过 Steam 未运行的完整错误及调用栈，玩家文件恢复核对通过；SDF 菜单和 AI 驱动仅确认共用钩子接入，未独立复测异常场景 | [错误捕捉记录](../research/evidence/runtime-probe-error-capture-2026-12-06.json) |
| 安装与发布结构 | 清单安装、重复安装/卸载、共享资源保护及 ZIP/目录一致性由自动回归覆盖；Workshop、MO2、Vortex 未完成端到端验收 | [安装测试](../tests/test_install.py)、[打包测试](../tests/test_package.py) |

## 尚未验收

- 当前地区成品在真实 runner 中的全部六档换算，以及 NPC、PDA、tooltip、地图和长文本页面。
- 所有局部 surface、相机运动、4K、其他平台及翻译 mod 组合。
- 繁中实际翻译文本：原版没有繁中条目，字体地区验证不等于翻译验收。
- mod 刷新、禁用/卸载后的完整游戏恢复，以及管理器、Workshop 的实际发布流程。

历史实机报告只支持其记录的字体与输入；更换字体后不继承视觉验收。样张图片不保存到 evidence，生成方法见[字体选型](font-selection.md#样张与验证)。
