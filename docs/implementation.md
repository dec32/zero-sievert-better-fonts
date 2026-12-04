# 补丁实现

实现以 [CSX](../src/better_fonts.csx)、[GML helper](../src/runtime.gml) 和 [字体声明](../src/config.json) 为准。适用输入及验收范围见 [状态](status.md)。

## 构建与加载

```text
src/config.json + Fontsource 下载/缓存字体 + 本机原版语言/字体度量
  → tools/build.py 计算配置、原样复制 CSX/GML、打包资源
  → dist/gmloader/mods/csx/post/better_fonts.csx
  → dist/gmloader/mods/better-fonts/{runtime.gml,font-config.json,fonts/}
  → GMLoader 执行 CSX、读取 GML/JSON、局部改写并统一导入
  → 写回本机 data.win
```

TTF 复制到 `mods/better-fonts/fonts/<字体>/<字重>-<样式>/`。字体由游戏运行时的 `font_add` 加载，loader 不会自动把这个目录导入为 FONT 资源。

所检查的 GMLoader 默认读取匹配备份，执行 pre / builtin / post CSX，写出数据，再执行 after CSX；受版本 hash 检查约束。它直接写磁盘，有备份不等于事务式写入。关闭或修改 hash 检查不能证明兼容新版本。

post 阶段默认扫描 `mods/csx/post` 第一层，并按文件名排序。`mods/code/*.gml` 是以已有 CODE 名称为文件名的完整替换入口，不能用任意文件名注册 helper。better-fonts 通过 CSX 的 `CodeImportGroup.QueueReplace` 创建独立的 `gml_GlobalScript_better_fonts`，由库注册全局初始化。依据见 [上游快照](sources.md)。

## 修改入口

| 入口 | 处理 |
| --- | --- |
| `gml_GlobalScript_gamedata_build_languages` | 启动字体构建前应用目标语言配置 |
| `gml_GlobalScript_scr_languages` | 切语言构建前应用配置；保留内部原生字体 setter，避免递归 |
| 已知角色的直接 `draw_set_font` | 接入语言解析；恢复动态句柄时同步恢复语言偏移 |
| 八种文字绘制、宽高测量调用 | 应用字形缩放、基线与逻辑行框 |
| 三个 AI 调试根的 `.until` | 改用等价 struct accessor，避开重新编译时的保留字冲突 |

CSX 只向根 CODE 导入，按名称与局部结构检查、排队，满足匹配条件后统一导入。发布包不包含旧版整段游戏对象源码，也不依赖固定字体 ID 或字节偏移。

## 运行时行为

源配置按语言 ID 声明字体；构建为每个声明生成独立的配置。CSX 在补丁阶段读取生成 JSON，追加 `bf_initialize(json_parse(...))` 初始化调用，GML 主体保持合法且与源码一致。helper 按当前语言 ID 选择配置，并修改已注册目标语言的字体路径、字号和偏移，保留 CSV、ID 和显示名。字段改变时使语言构建缓存失效；字体创建、删除仍由原版构建器管理。翻译 mod 晚注册时，首次未命中后需要继续观察到目标语言成功构建。

绘制前确认当前语言和字体句柄属于目标配置，再应用对应档位参数。未知字体、`__uiDefaultFont` 和其他语言保留原生行为。未设置字体的 helper 继承调用者状态，不能凭函数名推断字体档位。

## 高分辨率字形与布局

字体设计单位、建字形字号、逻辑坐标和输出像素是四个不同的量。当前以四倍字号创建字形，再以 `0.25` 绘制；宽高测量、换行宽度和行距同步换算。理想字号与实际栅格字号的含义见 [字体度量](font-metrics.md)。

设字体缩放为 `s`，调用者局部缩放为 `t`，GUI 到输出的倍率为 `g`：

```text
字形纹理到输出的几何倍率 = s × t × g
```

480 宽 GUI 铺满 1920 宽输出时，`g=4`。普通地堡标记的 `s=0.25、t=1`，字形纹理到输出倍率为 1，原有逻辑位置保持不变。GUI 范围不等于 surface 像素尺寸；世界绘制还受相机和动态 application surface 影响，见 [文本路径](text-paths.md)。

基线补偿随局部纵向缩放和旋转变换。默认行距使用参考字体的逻辑行框，显式行距和最后一行 cell 的差异分别处理；绘制与测量必须一致，公式见 [基线与行距](font-metrics.md#基线与行距)。

描边继续使用游戏原版 helper、颜色、距离和局部比例。增加字形采样不会缩小描边；地堡原版 1 GUI 单位描边在 1080p 输出下约为 4 像素。
