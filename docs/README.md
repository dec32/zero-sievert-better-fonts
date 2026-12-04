# 开发文档

当前状态以 [Windows 注入验证](windows-injection-test.md) 为准：已验证外部字体加载和语言切换。当前生产配置已加入逻辑字号、四倍建字形字号与绘制/测量缩放，Windows 实机校准仍待完成。

- [研究与逆向资料](../research/README.md)
- [开发路线](roadmap.md)
- [Windows 注入验证与故障排查](windows-injection-test.md)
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
