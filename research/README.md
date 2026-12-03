# 研究与逆向资料

这里保存 ZERO Sievert 字体与语言系统的研究资料。研究结论见：

- [逆向结论](../docs/reverse-engineering.md)
- [实验步骤](../docs/experiments.md)
- [开发路线](../docs/roadmap.md)
- [生态工具](../docs/ecosystem.md)
- [来源与复现](../docs/sources.md)
- [Windows 注入验证](../docs/windows-injection-test.md)
- [NPC 名称模糊研究](../docs/npc-text-blur.md)：480×270 GUI、档位 0 和八方向描边；工具为 `tools/export_world_text.csx`，摘录为 `evidence/world-text-rendering.txt`。
- [各类文本绘制规格统计](../docs/text-rendering-resolutions.md)：全量 CODE 扫描、GUI 切换、局部缩放、世界相机和滚动 surface；证据文件为 `evidence/text-resolution-*`。
- [字体度量与自动配置研究](../docs/font-metrics.md)

历史输入曾标注为 1.4.6；本次核对确认同 hash 的本机数据在菜单显示为 1.4.13，版本依据见 `inputs.json`。静态路径证据和运行时字体诊断应分别解读，不能把菜单验证推广为所有文本已完成验收。

`evidence/` 保存与输入版本绑定的反汇编、调用路径和 UI 字体映射证据，`sources/` 保存只读的上游源码快照，`tools/` 保存研究工具，`inputs.json` 保存输入标识。

文本路径的生成入口是 [`tools/build_text_evidence.py`](tools/build_text_evidence.py)。它只读取 `ZS_GAME_DIR` 指向的本地游戏目录，不把 `data.win`、字体 atlas 或测试副本写入仓库。
