# 研究来源与证据管理

## 目录边界

`research/` 用于字体选型、度量、渲染验证及逆向实验。可复用代码放在 `research/tools/`，支持结论的测量和日志放在 `research/evidence/`，上游源码快照放在 `research/sources/`。

下载、依赖、缓存、图片和批量导出位于忽略的 `research/.cache/`；完整游戏副本在仓库外准备。研究环境是 `research/.venv/`，由 `research/requirements.txt` 和 `research/justfile` 重建。正式构建使用根目录环境，不依赖研究环境。

**evidence 不保存图片。** 字体和样张工具默认把图像写入 `research/.cache/specimens/`，只保留用于生成它们的代码和必要测量。旧报告中的图像文件名、路径和摘要是当时生成物的记录，不表示仓库仍携带图像。

## 如何解释报告

报告应保留输入标识、版本、算法参数、测量方法和限制。区分源字体比较、实际合并成品、离线栅格与真实 runner；CSV 无缺字不等于所有地区笔形正确，旧字体的实机检查也不等于当前字体通过。

当前结论分别写在对应主题文档中；[项目状态](project-status.md)只记录证据支持的验收范围。替换过时结论，不在文档中追加候选淘汰史或旧计划快照。原始报告保留其测量含义，不为匹配新的默认字体而重写历史数据。

## 游戏与工具输入

[inputs.json](../research/inputs.json)记录游戏原始数据、用户提供的文泉驿输入标识和本机工具版本。游戏文件由本机安装提供，不随仓库分发；反汇编与实机结果须匹配报告中的原始 SHA-256。文泉驿输入只保留分析所需的 diff 和测量，不保存完整 mod 或游戏副本。

游戏自带 Modding Documentation 的 LanguageCreate、LanguageSetFontSizes、LanguageSetFontOffsets、ScriptGet 等提供公开 API 语义；实际文本路径由固定原版数据的反汇编和运行检查补充。复现步骤见[开发验证](build-install-and-test.md#研究复现)。

## 上游源码快照

| 来源 | 用途 | 固定版本 |
| --- | --- | --- |
| [GMLoader](https://github.com/Senjay-id/GMLoader) | CSX/GML 补丁、重编译、备份和 hash 流程 | `b1ec3471b7467852382694fbdaed32f1021286cc` |
| [GMLoader Wiki](https://github.com/Senjay-id/GMLoader/wiki) | 用户、开发及 ZERO Sievert 专用指南 | `5a7f3b1bad02b796567a5bb0c6c2a0cb5dafc2ec` |
| [UndertaleModTool 字体脚本](https://github.com/UnderminersTeam/UndertaleModTool) | 字体 atlas、glyph 和导入格式 | `d73b2cbe89675cc197033f5572c5eb635e67089a` |

准确取得方式见各 `research/sources/` 子目录中的来源说明。最初取得的四个 UndertaleModLib 模型文件未固定提交，只作格式解释，不据此锁定整个工具版本。快照不声明为上游最新版本，第三方二进制与依赖不入库。

字体来源和版本以 [font_recipe.py](../font_recipe.py) 及各报告的输入指纹为准。选型理由集中在[字体选型](font-selection.md)，不另维护候选或文档总目录。
