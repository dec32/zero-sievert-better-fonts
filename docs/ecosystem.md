# GMLoader与数据修改生态

## Senjay-id/GMLoader

项目：https://github.com/Senjay-id/GMLoader 。基于UndertaleModLib重编译非YYC GameMaker游戏，Credits引用GMLML。提供ZERO Sievert专用指南及发行链接，配套Vortex/MO2支持说明。当前作为本项目首选工具。

源码快照：[gmloader](../research/sources/gmloader/)，commit `b1ec3471b7467852382694fbdaed32f1021286cc`。Wiki 中 1.2.47 的脚本示例不作为本机兼容证据。本机 loader 文件版本为 1.1.0.0，游戏菜单显示 1.4.13，已完成的测试见 [Windows 记录](windows-injection-test.md)。

### 实际运行流程

仓库源码快照中的默认设置（专用发行包可能不同，本机原配置的 AutoGameStart 为 true，测试后已改为 false）：

```ini
BackupData=backup.win
GameData=data.win
CheckHash=true
AutoDeleteBackup=true
AutoGameStart=false
```

```text
检查输入/备份hash
 -> 首次创建backup.win，后续优先读取匹配备份
 -> UndertaleIO.Read
 -> pre / builtin / post CSX处理
 -> UndertaleIO.Write写回GameData
 -> after CSX检查
 -> 可选启动游戏
```

这是一种本地备份重编译流程。默认修改磁盘data.win，不是纯内存注入；用户增删依赖它的mod后运行一次即可。

### 可用扩展点

| 能力 | 接入位置 | 本项目用途 |
| --- | --- | --- |
| GML整段替换 | mods/code/*.gml | 可选能力；当前发布包不使用 |
| 局部代码补丁 | mods/config/code_patch/*.yaml | 可选能力；当前发布包不使用 |
| 自定义CSX | mods/csx/pre或post | 当前使用 post：按根 CODE 名称反编译、局部改写并导入，嵌入 GML helper |
| 写出后的CSX | mods/csx/after | 文件检查；此时仅改内存Data不会自动写回 |

支持findreplace、trimmed匹配、prepend、append、findprepend/findappend和regex。ImportGML设置ThrowOnNoOpFindReplace=true；仍需检查唯一命中和语义正确性。

CSX可访问Data及UndertaleModLib.Models/Util/Compiler、ImageMagick等。没有看到现成的专用字体导入功能，但具备编写FONT/TPAG/TXTR/TGIN修改脚本的扩展点。不要把通用sprite导入直接当字体导入。

### 更新与原始文件保留

SupportedDataHash默认限制输入版本；游戏更新后可能需要更新适配配置。旧backup.win不能继续用于新游戏。关闭CheckHash不等于完成兼容验证。

按CODE/资源名与局部语句定位可减少更新维护，无需绑定旧文件偏移。若目标代码、runner或序列化格式变更，仍需适配。

默认源码直接以FileMode.Create写GameData，不能仅因为有备份就承诺写出失败不影响该文件。若最终要求原始物理data.win保持不变，需要另适配原版只读输入、本地缓存输出与加载方式；默认AutoGameStart没有添加-game参数。runner替代数据启动与MO2 VFS写入行为均需实测。不要把真实原版配置成可能被自动删除的BackupData。

关键源码位置（上述commit）：Program.cs 670–736为hash/备份/读取，772为CSX处理，782–784为写出，786–799为after阶段，824–834为启动，1014起为YAML处理，1070起为补丁类型，2266起为CSX执行，2319起为脚本环境。

## JSON Override Framework

链接：https://www.nexusmods.com/zerosievert/mods/46 。GMLoader的ZERO Sievert指南将其列为直接编辑ZS_vanilla/gamedata的替代工具；用途是用JSON覆盖数据。

对本项目的理想作用：翻译只改某官方语言的csv，字体只改font/sizes/offset，最终组成同一个官方语言条目。

**尚未核实具体实现。** Nexus详情页返回403，未取得对应源码。不能断言已支持languages数据、递归字段合并、某个固定目录或数组处理策略。

需要验证：

1. 是否识别languages，加载路径是否为文泉驿包所用的mods/override/<mod>/languages.json。
2. 单改font能否保留csv、display_name与其他语言。
3. 对象是递归合并、整条目替换还是顶层替换；数组怎样处理。
4. 加载顺序是否在字体构建之前，切语言/mod刷新是否重应用。
5. 与目标游戏版本及官方 LanguageCreate 注册机制的兼容性。

## LazyDataLib

链接：https://www.nexusmods.com/zerosievert/mods/96 。GMLoader指南展示了安装此库后追加GML数据修改代码，再运行loader：

```gml
item_set("my_item_id", "basic", "name", "my modded item");
item_set("my_item_id", "basic", "value", 100);
trader_set("bar", "items", 100, "my_item_id", 0, 1);
```

### 对 better-fonts 的判断

better-fonts 只需更新配置指定语言的字体字段，并修补若干字体绘制路径。当前 CSX 路线已通过本机菜单及语言切换测试，因此没有必要把 LazyDataLib 加入正式依赖。字体补丁保留目标条目的 CSV、ID 和显示名；当前目标是翻译 mod 注册的 chinese_simplified_modded，多个 mod 争写同一条目时的行为仍需专门测试。

当前资料只确认了 LazyDataLib 的物品和商人 API 示例，没有确认以下能力：

- 修改目标语言条目的 `font`、`font_sizes`、`font_offset`；
- 在语言 JSON 加载后、`gamedata_build_languages` 之前运行 setter；
- 触发 `language_fonts` 和 `language_font_offset_array` 重建；
- 和当前 GMLoader / Mod API 3 字体补丁共存。

因此它暂时不应成为 better-fonts 的安装前置依赖。后续可以单独做一个 LazyDataLib 探针：只写入一个不会影响存档的临时语言字段，确认通用 struct setter 和执行时机；探针成功后，再判断是否值得用它替代当前的 GMLoader 注入入口。

## 本项目的组合方式

当前采用纯 GMLoader 路线：

```text
mod/config.json + mod/gml/better_fonts.gml
    ↓ tools/build.py 嵌入
mods/csx/post/better_fonts.csx
    ↓ GMLoader 修改 CODE
游戏原有语言表加载与字体构建流程
    ↓
外部 TTF + 六档 language_fonts
```

JSON Override Framework 和 LazyDataLib 不作为当前依赖。本机 CSX 注入和语言字体重建已通过测试；只有出现实际需求时再评估替代方案。

若调查运行时hook作为后续备选，Aurie/YYToolkit具备GameMaker函数/变量访问，但YYToolkit对VM runner的支持标为不够可靠；GMML已归档，GS2ML有本地生成数据再以-game启动的源码。这些是候选技术事实，尚未对ZERO Sievert验证，不是当前开发依赖。
