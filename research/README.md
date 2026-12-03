# 研究与逆向资料

这里保存 ZERO Sievert 字体与语言系统的研究资料。研究结论见：

- [逆向结论](reverse-engineering.md)
- [实验步骤](experiments.md)
- [开发路线](roadmap.md)
- [生态工具](ecosystem.md)
- [来源与复现](sources.md)

`evidence/` 保存与输入版本绑定的反汇编、调用路径和 UI 字体映射证据，`sources/` 保存只读的上游源码快照，`tools/` 保存研究工具，`inputs.json` 保存输入标识。

文本路径的生成入口是 [`tools/build_text_evidence.py`](tools/build_text_evidence.py)。它只读取 `ZS_GAME_DIR` 指向的本地游戏目录，不把 `data.win`、字体 atlas 或测试副本写入仓库。
