<!-- 这个文件是人类写笔记的地方，agent 不要改动 -->

## 做两个 MOD

做两个 mod，better-trans 和 better-fonts
- better-trans 只专注于翻译修正。
- better-fonts 只专注于字体替换。

better-trans:
- 工坊版提供新的语言选项
- GMLoader 版直接替换掉原版的语言

better-fonts:
- 暂时不提供工坊版，只提供 GMLoader 版
- 第一步：只注入一个合适的 sans 字体，手动调整字号，偏移量和行距
- 第二步：为菜单的设置页新增一个「字体」选项，然后添加对 serif/pixel 的支持
- 第三步：自动为字体计算选择合适的属性


## 目前可以公开的情报

部分文本根本没有遵守 mod 提供的字体，原因可能有两个：

- 这个游戏的文本绘制有多条路线
- 文本绘制只有一条路线，但是官方提供的 modding 接口没把字体替换的工作做好

逆向工程的结果：

- 这游戏是 GameMaker 开发的，数据包是 data.win
- languages/ 下面的字体是**外部字体**，比如说原版的 silver.ttf。
  源码使用 `font_add(_file, size, ...)` 把外部字体（的若干字号）加入到 `language_fonts` 数组里面，
  数组元素可以被传入 `draw_set_font(...)` 里
- AI 已经逆向过 data.win，发现里面确实有**内嵌字体**，可直接传入 `draw_set_font(...)` 里面，共 16 个
  - __uiDefaultFont
  - font_credits_32px
  - font_credits_64px
  - font_credits_big
  - font_credits_small
  - font_death_screen
  - font_main_menu
  - font_minuscolo_16px
  - font_munro_12px
  - font_munro_24
  - font_munro_32px
  - font_munro_64px
  - font_munro_8px
  - font_name_speaker
  - font_quest
  - font_quest_32px
- 源码提供 `language_resolve_font(...)` 函数，可以把 `__uiDefaultFont` 以外的内嵌字体解决成一个 `language_fonts` 成员（也即外部字体），结果上就是**把内嵌字体映射为外部字体**

结论：之所以有一些文本在渲染时不受外部字体控制，是因为相关的源代码：

- 没有直接使用 `language_fonts` 数组的成员（直接使用外部字体），
- 也没有调用过 `language_resolve_font(...)`，而是直接把字体名称传入到 `draw_set_font(...)` 
- 或者根本没指定字体，然后从上下文里继承了上面两种情况导致的问题

## 目前的解决方式

CSX 修改目标语言的 `font`、`font_sizes` 和 `font_offset`。游戏原有的 `font_add` 继续运行，因此 `language_fonts[0..5]` 使用 better-fonts 指定的外部 TTF。

CSX 把几乎所有 `draw_set_font(font_xxx)` 替换为 `bf_draw_set_font(font_xxx)`，
它会检查传入的字体是否为未经 resolve 的内嵌字体，若是，则补上 `language_resolve_font` 调用。

`gml_GlobalScript_scr_languages` 不参与全局替换，因为其中的 draw_set_font 是 draw_set_font_language 的内部实现，替换后会造成递归。


## 未解决的问题

1. 字体发虚：大概已经定位到问题了，是因为游戏是强行用低分辨率绘制字体，然后再强行放大，理论上只要修正这个行为即可
2. 字体的尺寸/偏移量需要调整：可以计算我们要注入的字体与 silver.ttf 的字面大小的差距，然后自动算出合适的尺寸

## 理解像素模型

游戏绘制 GUI 时有意使用了一个 270p 的坐标系（1080p 的 1/4）