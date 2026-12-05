# 研究资料与证据

| 位置 | 内容 |
| --- | --- |
| [inputs.json](inputs.json) | 原版输入大小、hash 和版本依据 |
| [evidence/](evidence/) | 反汇编、调用表、运行摘录与小型字体度量数据 |
| [tools/](tools/) | 原版扫描、导出与度量工具 |
| [sources/](sources/) | 只读上游源码及文档快照 |

当前验收见 [状态](../docs/project-status.md)，结论见 [文本路径](../docs/text-rendering-paths.md) 与 [字体度量](../docs/font-metrics.md)，来源和证据索引见 [来源](../docs/research-sources-and-evidence.md)，复现步骤见 [开发验证](../docs/build-install-and-test.md)。

原版输入的早期 1.4.6 标签已纠正，同 hash 的 Windows 菜单显示为 1.4.13。扫描必须使用匹配原版，不能将打过补丁的数据标成原版证据。

完整游戏数据、atlas、备份、测试副本和实机产物留在仓库外，通过 `ZS_GAME_DIR` 指定。导出 CSX 只读不代表 GMLoader 不会写出测试副本。部分完整运行探针仍在仓库外，离线度量回归不能代替实机复现。
