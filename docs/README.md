# 开发文档

第一次阅读建议先看 [字体绘制模型：从字体到屏幕像素](font-rendering-model.md)。它把字体选择、六档映射、坐标系、缩放、基线、行距和补丁实现串成一条完整链路，并注明证据边界。

当前四倍建字形、菜单、语言往返切换及地堡名称已实测，见 [Windows 字号与清晰度验证](windows-sizing-test.md)。按用户要求，局部名称细描边实验已撤回，所有文字保留原版描边。完整文本场景与 4K 验收仍待完成。初期加载故障另见 [Windows 注入验证](windows-injection-test.md)。

最新补充：[基线与行距校准](font-baseline.md) 从字体数据自动计算基线与逻辑行框，已完成六档 × 三种垂直对齐的像素对照。

- [研究与逆向资料](../research/README.md)
- [开发路线](roadmap.md)
- [Windows 注入验证与故障排查](windows-injection-test.md)
- [Windows 字号映射与清晰度验证](windows-sizing-test.md)
- [NPC 名称模糊：绘制链路、原因与对照方案](npc-text-blur.md)
- [各类文本的 GUI、世界与 surface 绘制规格统计](text-rendering-resolutions.md)
- [字体尺寸、基线与自动配置研究](font-metrics.md)
- [字体配置生成工具](../tools/generate_font_config.py)
- [GMLoader 目录约定](gmloader-layout.md)
- [逆向结论](reverse-engineering.md)
- [实验步骤](experiments.md)
- [生态工具](ecosystem.md)
- [来源与复现](sources.md)
- [质量审计](audit.md)
- [文本绘制路径总览](text-paths.md)
- [用户笔记](note.md)

实现源文件在 [../mod/](../mod/)，构建入口是 [../tools/build.py](../tools/build.py)。
