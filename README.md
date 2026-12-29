# IAA 信息流游戏剪辑 · V1.6.1

面向 Codex 的游戏试玩口播视频制作技能。由 Codex 看片、写稿和选镜，用本地 Python 与 FFmpeg 剪辑，按需配合剪映专业版。适合处理已获授权的游戏录屏与 CP 素材。

**[下载 V1.6.1 安装包](https://github.com/sunueeng/iaa-jianying-ads/releases/download/v1.6.1/iaa-jianying-ads-v1.6.1.zip)** · [技能规则](iaa-jianying-ads/SKILL.md) · [镜头与查重](iaa-jianying-ads/references/footage.md) · [剪辑清单](iaa-jianying-ads/references/run.md)

## V1.6.1 原片清洁与音效

[查看迁移和审核步骤](iaa-jianying-ads/references/safety.md)。英文标题与字幕、国旗、品牌及商店标逐段记录，背景填补后做带羽化的局部模糊。纯游戏音效可选独立保留，原解说和音乐整轨弃用。新增音效要指明具体动作。旧剪辑清单需将 mask 移至 screen，并为每镜补 source_audio、每项音效补 event。交付前必须完成双版 final-review.json 的实际视听复核。工具不自动识别所有旗帜或语种，不保证平台过审。

## V1.6.0 先写人话，再混剪

**建议从一次纯写稿测试开始。** 开一个新会话，点名技能，给玩法或素材即可，不需要复制旧对话。示例：

> 请用 $iaa-jianying-ads 为这个游戏写三条约 30 秒的中文试玩口播。我只要能直接念的稿，不配音。玩法是点击小车让它沿车头方向开，前面有车要先让路，清空停车场就过关。

先按游戏机制写，不照录屏顺序报幕。写稿时先读[完整示范](iaa-jianying-ads/references/creative.md)和[开场策略](iaa-jianying-ads/references/hooks.md)，配音前过[本地稿件检查](iaa-jianying-ads/references/copydesk.md)，定稿后再[按段落混剪](iaa-jianying-ads/references/montage.md)。检查脚本不负责写稿，也不能判断幽默或预测转化率。它提示逐镜复述、只换开头、广告套话和收尾缺少参与感等问题。保留原生配音、双版编号、源片复用和关键动作保护。

旧版本升级后可以直接沿用 UTF-8 文稿。新增 prepare_voice.py 过稿检查。需要保留锁定稿时见上面的检查说明。只查稿使用 Python 标准库即可，正式制作再按下文安装全部依赖。

## 制作分工

**Codex 是唯一剪辑者。剪映 MCP 可选。** 剪映专业版用于原生朗读、字体字效和需要的其他资源。接好 MCP 不代表允许把任务发给剪映 Agent。没接 MCP 也能由 Codex 在授权后直接操作剪映的文本朗读。已有逐稿核实的剪映原声可以复用，不必反复打开客户端。无原声、无操作权限或缺少资源时，暂停成片，不可替代配音或发起智能剪辑。

[首次安装检查、朗读准备和来源绑定](iaa-jianying-ads/references/start.md) · [批量流程](iaa-jianying-ads/references/batch.md)

旧版用户请备份并替换整个技能目录，移出重复副本，重开 Codex 会话，确认读到 V1.6.1。旧配置不会自动更新。首次请明确点名本技能，避免误选通用剪辑插件。

> 请使用 $iaa-jianying-ads V1.6.1，先只做首次环境检查，分别报告本地依赖、剪映专业版、MCP、电脑操作能力、音色和字体。不要启动剪映，不生成视频。

## 在 Windows 安装

1. 解压安装包，把里面的 iaa-jianying-ads 文件夹放到用户主目录的 .codex/skills 下。使用自定义 CODEX_HOME 的设备改用它的 skills 目录。确认 SKILL.md 直接位于技能目录中。已有同名技能请先备份本地修改。
2. 安装 Python 3.11 或 3.12、带 libx264 和 libass 的 FFmpeg，并确保 ffmpeg 和 ffprobe 在 PATH 中。制作口播片需准备剪映专业版与音色权限，或提供可核实的剪映原生音轨和字体资源。建议在 PowerShell 里为工具单独建立环境。

~~~powershell
$skill = "$HOME\.codex\skills\iaa-jianying-ads"
$venv = "$HOME\.venvs\iaa-jianying-ads"
py -3.12 -m venv $venv
$python = "$venv\Scripts\python.exe"
& $python -m pip install -r "$skill\requirements.txt"
& $python -X utf8 "$skill\scripts\footage.py" --help
ffmpeg -version
ffprobe -version
& $python -B -X utf8 "$skill\scripts\doctor.py" "$HOME\IAA-work"
~~~

3. 自检只探测本地程序，不验证登录和音色。先读 [开工检查](iaa-jianying-ads/references/start.md)。制作时请在剪辑清单中记录经核实的来源并用 provenance.py 绑定，原始素材及记录只保存在本地。

4. 在 Codex 新会话中使用下面的提示词，告知它 Python 环境所在位置。如未发现技能，重启客户端再试。macOS、Linux 的剪映联动未验证。

> 请用 $iaa-jianying-ads 分析我的游戏录屏文件夹，先生成候选开场图和时间码，暂时不配音、不操作电脑。请使用用户主目录 .venvs/iaa-jianying-ads 下的 Python。

> 请用 $iaa-jianying-ads 由 Codex 独立剪辑，不用剪映 Agent。使用剪映原生配音和字体，缺少时先报告。制作 3 条中文试玩口播创意。制作代号为 A，每条约 30 秒，横竖双版，共 6 个 MP4。先批次预检和首样自查。使用前台剪映前先征得我同意。

## V1.5 新增

- 以镜头变化、画面运动、灰度对比和静止比例排序，输出开场候选图和源片时间码。候选分数仅用于筛选，不能预测广告点击率。
- 在渲染前检查源片区间、开头类型、主卖点和结尾反馈。渲染后对比不同创意的原生画面，提供疑似重复的两侧时间码。重复提示由剪辑者复核。
- 按内容缓存采样结果，不必每次重新解码同一素材。横竖版不会互相判重。

已按前文配置环境后，可单独在本地运行。将示例路径改为已授权的游戏素材目录。

~~~powershell
$clips = (Get-ChildItem -LiteralPath "D:\GameClips" -File | Where-Object Extension -In '.mp4','.mov','.webm','.mkv').FullName
& $python -X utf8 "$skill\scripts\footage.py" index .\work $clips --count 10
~~~

成片对比用 compare 代替 index，并去掉 --count 10。只提供每个创意的一份原生 MP4，至少两条。退出码 2 表示有需复核内容。源码仓库自检可在仓库根目录执行以下命令，测试只用本地合成视频。

~~~powershell
& $python -X utf8 -m unittest discover -s tests -v
~~~

## 使用边界

- 正式制作需要准备实际素材、字体、配音、音乐、音效和海报。仓库不含商业资源、密钥或任何用户视频。原生朗读可能需要授权前台操作，接入已有账号可能发生计费。脚本本身不会操作剪映界面。
- 默认输出竖版 720×1280、横版 1280×720，H.264、恒定 30 fps、AAC。每对创意先竖后横连续编号，换产品重新从 01 开始。[双版与命名](iaa-jianying-ads/references/dual.md) · [批处理](iaa-jianying-ads/references/batch.md)
- 剪映草稿依赖第三方库及本地媒体，客户端版本变化可能影响兼容性。部分视觉效果预渲染进镜头。音乐、字体、录屏和海报的使用范围需自行核实。
- 工作目录可能含绝对路径、文案、缩略图和媒体。请在仓库之外生成。反馈问题请先脱敏，勿上传未授权素材、账号或私密目录。
