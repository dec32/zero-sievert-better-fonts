# 地区字体的存储与加载

## 当前文件与入口

发行包包含三份静态 TTF：SC、TC、JP，分别保留地区底本的字形并按配方合入覆盖层。韩语界面使用 TC 默认配置。实际路径和四组度量配置由[字体配置](font-configuration.md)说明，具体原料见[配方](../recipes/kosugi.toml)。

SC、TC、JP 表示同一码位的当地笔形。字体包含繁体字符并不等于提供独立 TC 地区变体；补入缺失字符也不等于这些字完成当地笔形审校。选型与来源见[字体选型](font-selection.md)。

## 字体格式与接口边界

| 技术 | 能提供什么 | 本项目中的边界 |
| --- | --- | --- |
| 独立静态 TTF/OTF | 明确选择地区文件 | 当前实现采用；字体按实际成品重新定标 |
| TTC/OTC | 集合成员可共享表数据 | 需要调用方能选择成员；简单封装不同字体不自动进行字形去重 |
| OpenType locl | 根据排版语言选择字形 | 需要排版引擎接收语言信息并执行 GSUB |
| 可变字体 | 通过设计轴选择实例 | 需要明确轴值；不自动等价于地区变体 |

本项目调用的 [GameMaker font_add](https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Fonts/font_add.htm)只公开文件路径、字号、粗体/斜体和字符范围参数，没有集合成员、排版语言或设计轴参数。因此当前构建先准备普通静态文件，再由语言路由选择文件；尚未验证直接使用集合或运行时地区替换。

[OpenType 集合](https://learn.microsoft.com/en-us/typography/opentype/spec/otff#font-collections)与 [locl](https://learn.microsoft.com/en-us/typography/opentype/spec/features_ko#tag-locl)具有不同作用，不能用某个语言标签或相同字体名称推断接口已能切换地区。

## 存储实验的适用范围

[历史存储实验](../research/evidence/regional-font-storage-2026-12-05.json)测量的是固定版本的狮尾三地区原始字体，不是当前发行包。直接封装 TTC 只共享完全相同的表；其结果不代表重建共享字形后的体积下限，也不能推算当前组合的收益。保留工具 [measure_regional_font_storage.py](../research/tools/measure_regional_font_storage.py)用于显式输入的重复测量。

当前没有地区解包缓存、共享字形重建或压缩加载机制。是否优化体积应基于实际发行包和加载接口重新评估，不延续历史实验的估算值作为当前计划。
