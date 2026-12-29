# 本地字幕

默认正文为资源圆体 CN Bold，重音为站酷快乐体。原字库和许可随包保存在 assets/fonts。运行 python scripts/typography.py 检查。内置字体只从包内读取，不扫描其他软件，不安装到操作系统。coverage.json 根据原始字体 cmap 构建并按文件摘要查找。缺少正文用字时停止，强调样式缺字时该句退回正文的字形并保留颜色和动效。换自有字体时填 font 与 accent_font，核对授权并安装 fonttools。原始字库与许可证应一并保留。

正文白字深描边。重点优先 2–5 字，一条用几个清晰重音即可。喜剧包袱选 comic，反差揭晓选 smash，意外反问选 snap，奖励反馈选 lime。不要逐字闪动。按 visual.md 和 run.md 编写 captions，在竖版和横版中心实机区分别实测宽度。横版能放下不代表易读，太长就按口播停顿拆成两句。超出画面或没读完先修字幕和节奏。

字体来源
- https://github.com/CyanoHao/Resource-Han-Rounded/releases/tag/v0.990 ，RHR-CN-0.990.7z 中的 ResourceHanRoundedCN-Bold.ttf，见 RHR-OFL.txt。
- https://github.com/google/fonts/tree/main/ofl/zcoolkuaile ，ZCOOLKuaiLe-Regular.ttf，见 ZCOOL-OFL.txt。

