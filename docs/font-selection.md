# 字体选型

本页集中记录字体取舍与来源关系。实际启用的原料、成员、可变轴与组合顺序以 [sources.toml](../sources.toml) 和[配方](../recipes/kosugi.toml)为准；其他技术文档按地区底本、补字、韩文和西文覆盖层说明职责，不重复字体清单。换字体时修改配置，选型理由变化时更新本页；验证范围按新证据更新[项目状态](project-status.md)，历史报告保留原输入。

## 出发点

目标是西文方化、中文圆化。西文字母保留较方正的轮廓和开阔字腔，中文采用圆润笔画与规整字框；两者用于小字号正文时，需要清楚、稳定的基线和相近的视觉重量。经过样张比较，我们认为这种组合与原版美术风格契合。

西文选型重点是字形、数字、正文节奏和混排效果，不以装饰性或主题标签排序候选。西文层按 H 高度统一适配。

## 从思源衍生圆体转向小杉家族

我们尝试过对思源黑体进行圆角化、去出脚等二次加工的字体。这类改造会影响笔画端部、转折、字面和重心；本项目比较的部分输入存在框形汉字下沉、字形不均衡等问题，未达到期望的稳定性。因此，当前选择小杉圆体家族作为中日文的主要来源。

旧组合的逐字测量表明，可见高低差已经存在于源字形中；测试范围内，字体合并及游戏正文包装没有额外逐字移动。更换源字体和整体适配由此成为主要解决方向。原始测量保留在[基线归因报告](../research/evidence/glyph-baseline-diagnosis-2026-12-06.json)和[圆体比较报告](../research/evidence/rounded-sc-baseline-candidates-2026-12-06.json)。

小杉、粉圆与寒蝉全圆有明确的继承关系：小杉提供日文圆体基础；粉圆针对台湾补字并修订笔画灰度、比例和标点；糖圆补充简体；寒蝉全圆综合这些来源选字、修订和扩充。它们在相近骨架上分别满足地区需求，仍需检查具体文件，而不依据家族或版本号推断质量。

## 选用字体与理由

| 用途 | 字体 | 选择理由 |
| --- | --- | --- |
| JP | 小杉圆体 / Kosugi Maru | 日文圆体基础及当地字形 |
| TC | jf open 粉圆 | 同谱系、面向台湾的独立地区字形与标点 |
| SC | 寒蝉全圆 / ChillRoundF | 同谱系的简体扩充及修订 |
| 韩文覆盖层 | NanumSquareRound | 圆角无衬线；直接使用官方字形，不增加韩文回退层；有效音节覆盖有限，需按实际文本检查 |
| 西文 | Play | 方化字母与正文节奏；按 H 高度统一适配 |

上游背景：[小杉](https://github.com/googlefonts/kosugi-maru)、[粉圆](https://github.com/justfont/open-huninn-font)、[糖圆](https://github.com/NightFurySL2001/TangYuan-font)、[寒蝉全圆](https://github.com/Warren2060/ChillRound)、[NanumSquareRound](https://campaign.naver.com/nanumsquare_neo/)、[Play](https://fonts.google.com/specimen/Play)。准确下载路径由原料表定义。

TC 必须有独立地区底本；包含繁体字符不能代替当地字形。寒蝉全圆没有独立 TC 发行，因此选择粉圆构造 TC 成品。韩文层与中日文底本不属同一谱系，按圆角搭配选择。

源字体的 cmap 映射不等于可见字符覆盖：空字形需要单独检查，不能仅凭映射数判断完整性；实测统计与验收范围见[项目状态](project-status.md)。

覆盖层采用整层统一变换，不逐字调整。`western` 规则选择原料已映射的拉丁、希腊和西里尔等字符；规则定义见[字体构建](font-building.md)。

## 字体构建的边界

字体构建比最初设想复杂：同谱系仍有不同 UPM、行框和字符覆盖；还要处理地区字形、补字、中西文比例、韩文、字宽、定位表与原有指令。当前配方只对每个输入层使用统一变换，不逐字纠正源字体。

现在字体构建仍与替换模组放在同一项目。构建层采用合入的独立构建项目 TOML 模型；better-fonts 继续负责度量与游戏适配。自动定标移入 GMLoader、是否使用 Rust DLL 均留待后续评估，本次不实施。当前构建接口与处理见[字体构建](font-building.md)。

## 样张与验证

样张使用离线 FreeType，在原生小字号和统一基线下绘制。源字体比较与实际合并成品分别检查；字符覆盖、地区笔形、轮廓保持和栅格底边是不同的验证项目。完整游戏页面的验收范围见[项目状态](project-status.md)。

```powershell
research/.venv/Scripts/python.exe research/tools/select_kosugi_companions.py
research/.venv/Scripts/python.exe research/tools/inspect_kosugi_build.py
```

样张输出到忽略的 `research/.cache/specimens/`；仓库只保留生成工具与测量数据，`research/evidence/` 不保存图片。最后一条命令读取已经构建的成品，可选 `--game-dir` 仅增加只读 CSV 覆盖检查，不启动游戏。
