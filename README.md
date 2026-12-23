# IAA 信息流游戏剪辑 · V1.5

面向 Codex 的游戏试玩口播视频制作技能。由 Codex 看片、写稿和选镜，用本地 Python 与 FFmpeg 剪辑，按需配合剪映专业版。适合处理已获授权的游戏录屏与 CP 素材。

**[下载 V1.5 安装包](https://github.com/sunueeng/iaa-jianying-ads/releases/download/v1.5.0/iaa-jianying-ads-v1.5.0.zip)** · [技能规则](iaa-jianying-ads/SKILL.md) · [镜头与查重](iaa-jianying-ads/references/footage.md) · [剪辑清单](iaa-jianying-ads/references/run.md)

## 在 Windows 安装

1. 解压安装包，把里面的 iaa-jianying-ads 文件夹放到用户主目录的 .codex/skills 下。使用自定义 CODEX_HOME 的设备改用它的 skills 目录。确认 SKILL.md 直接位于技能目录中。已有同名技能请先备份本地修改。
2. 安装 Python 3.11 或 3.12、带 libx264 和 libass 的 FFmpeg，并确保 ffmpeg 和 ffprobe 在 PATH 中。需要原生音色和草稿编辑时准备剪映专业版及对应权限。建议在 PowerShell 里为工具单独建立环境。

~~~powershell
$skill = "$HOME\.codex\skills\iaa-jianying-ads"
$venv = "$HOME\.venvs\iaa-jianying-ads"
py -3.12 -m venv $venv
$python = "$venv\Scripts\python.exe"
& $python -m pip install -r "$skill\requirements.txt"
& $python -X utf8 "$skill\scripts\footage.py" --help
ffmpeg -version
ffprobe -version
~~~

3. 在 Codex 新会话中使用下面的提示词，告知它 Python 环境所在位置。如未发现技能，重启客户端再试。macOS、Linux 的剪映联动未验证。

> 请用 $iaa-jianying-ads 分析我的游戏录屏文件夹，先生成候选开场图和时间码，暂时不配音、不操作电脑。请使用用户主目录 .venvs/iaa-jianying-ads 下的 Python。

> 请用 $iaa-jianying-ads 制作 3 条中文试玩口播创意。制作代号为 A，每条约 30 秒，横竖双版，共 6 个 MP4。先批次预检和首样自查。使用前台剪映前先征得我同意。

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
