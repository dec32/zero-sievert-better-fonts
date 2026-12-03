# GMLoader 目录与 JSON Override Framework

## 已检查的依据

目录与加载机制以仓库保存的 GMLoader 源码 b1ec3471b7467852382694fbdaed32f1021286cc 和 Wiki 快照为依据。本机 loader 已实际验证 post-CSX 执行与重编译，文件版本为 1.1.0.0；未审计 Nexus 发行包的全部内容及其与源码快照的对应关系。

- `research/sources/gmloader/GMLoader/GMLoader.ini`：路径由配置决定，默认 `GMLCodeDirectory=mods/code`、`GMLCodePatchDirectory=mods/config/code_patch`、`ImportPostCSX=mods/csx/post`。
- `Program.cs` 624–639：对阶段目录直接调用 `Directory.GetFiles(..., "*.csx")`，按文件名忽略大小写排序，不递归扫描 mod 子目录。
- `Program.cs` 774–780：isolated mods 处理入口被注释掉。`mods_isolated` 和相关元数据结构的存在不表示该功能实际运行。
- `Program.cs` 867 起：未启用的 isolated metadata 解析读取 `metadata.json`，不是游戏官方 mod 的 `meta.ini`。
- `wiki/ZERO-Sievert-Guide.md`：GMLoader 为 Nexus #34；JSON Override Framework 为 #46，和 LazyDataLib 一起作为额外工具链接。

## 分工

GMLoader 是本机重编译工具。JSON Override Framework 是依赖该生态的另一项 mod，不是已检查 GMLoader 核心源码内实现的 JSON 加载功能。某个专用发行包是否附带 Framework 尚未核对，不能由项目关系推断打包内容。

`mods/csx/post/*.csx` 是 GMLoader 的默认执行入口；`mods/override/<名称>/languages.json` 来自文泉驿包的布局证据。后者的目录扫描、递归字段合并、数组处理及加载时机，仍需取得 Framework 实现后核查。原版 `gamedata_load` 的顶层赋值不提供字段级合并。

任意 `mods/fonts/` 目录不会仅因为存在字体文件就被 GMLoader 自动处理；这里的 TTF 由注入的 GML 通过语言配置路径读取。

## 本项目调整

此前发布树同时放置 `mods/better-fonts/languages.json` 和 `mods/override/better-fonts/languages.json`，属于本项目重复配置，不是 GMLoader 要求。

当前路线不再分发 `languages.json`，也不依赖 JSON Override Framework。构建脚本把 `mod/config.json` 和 GML 辅助代码嵌入 `mods/csx/post/better_fonts.csx`，再由 CSX 在语言字体构建前修改内存中的语言条目。外部字体作为 `mods/fonts/NotoSansSC-Regular.ttf` 随包分发。

本机已通过补丁编译、两个语言根匹配、六档字体句柄创建及游戏运行，详见 [Windows 验证记录](windows-injection-test.md)。这不代表已验证所有发行包、游戏版本或 NPC/tips 路径。
