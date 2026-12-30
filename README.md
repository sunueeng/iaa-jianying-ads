# IAA 游戏剪辑 · V1.8.5 素材工作台版

**[下载最新安装包](https://github.com/sunueeng/iaa-jianying-ads/releases/latest/download/iaa-jianying-ads-v1.8.5.zip)** · [组员首次使用](组员首次使用.txt) · [连接检查](iaa-jianying-ads/references/connect.md) · [配音与 BGM](iaa-jianying-ads/references/seed.md)

由 Codex 看素材、写游戏口播、选镜头和完成横竖版剪辑。使用动能素材工作台的 Seed Audio 1.5 生成游戏解说和原创器乐配乐。沿用历史安装名 iaa-jianying-ads，**不需要剪映、剪映 MCP 或剪映字体缓存**。

V1.8.5 加大横竖版口播字幕，限制缩字并按实机区域独立排版。写稿时先脱离画面写玩家的念头与包袱，配音前复查物件罗列、连续指路和重复的中段。

将两次“生成音频”点击间隔设为至少 10 秒。单条与批量、口播与 BGM 共用本机计时。仍可重叠生成，查询、下载和收件不受该间隔限制。

成片集中到交付日文件夹，按北京时间命名。例如 261229 里只有 720x1280 和 1280x720 两个文件夹。审片页、工程和其他资料留在外层。加 --zip 可生成可直接分发的同结构压缩包。

支持先提交整批配音，再统一收件。上一条受理且间隔已满后，即使仍在排队也可提交下一条。配乐按独立授权分批处理。平台实际并发数由工作台决定。见 [批量音频操作](iaa-jianying-ads/references/seed.md)。已认可的成片保留原件，只生成缺少的创意。升级到新窗口后可先做一次免生成自检。

## 第一次使用

把上面的发行版 ZIP 原样交给 Codex，并发送这句话。

> 请安装或升级附件里的 iaa-jianying-ads，备份同名旧版，保留个人范文。读取新版 SKILL.md 和 references/connect.md，检查本地渲染环境并连接动能素材工作台。只做连接自检，不新建项目、不付费生成。如果需要登录，把工作台官方页面交给我操作。

首次登录请在 [动能素材工作台](https://dn-img.vigame.cn/) 使用本人账号。登录信息不要发给 Codex。首页可用、画布权限、音频入口和真实生成分别核验。随包助手操作浏览器可见界面，需要 ego-browser 或有相同能力的授权浏览器。画布 CLI 0.3.0 无独立音频命令，无需为配音配对。

## 开始制作

> 请用 $iaa-jianying-ads 处理我提供的游戏素材，先写 3 个有反差的吸量开头，选出最好的一条写完整稿。梗要能讲明白玩法，结尾引导下载。先只给文案。

> 请用 $iaa-jianying-ads 制作一条约 30 秒的游戏广告，横竖各一版。我的制作代号是【填写】。授权本批在素材工作台调用 Seed Audio 1.5 生成一条配音和一首原创纯音乐。由 Codex 剪辑，保留分轨工程。提交结果不明只查原单。

生成按本人工作台实际用量计费。同一创意两版共用一对音轨。片内实机原速优先，按完整语意和动作混剪。交付为 MP4、H.264、恒定 30 fps、AAC，包含 720×1280 与 1280×720。分轨项目使用 timeline.json 和 ASS，局部效果预渲染。发行包包含开源字体及许可，不包含账号、原画布、团队素材、音频或私人原稿。

## 环境与验证

推荐 Windows、Python 3.11+、Pillow、NumPy、带 libass、libx264 和 AAC 的 FFmpeg 与 ffprobe。纯写稿不需要浏览器登录。只在独立环境安装依赖。

```sh
python -m pip install -r iaa-jianying-ads/requirements.txt
python iaa-jianying-ads/scripts/doctor.py work
python -m unittest discover -s tests
node tests/check_canvas.mjs
node tests/check_dispatch.mjs
```

[剪辑规则](iaa-jianying-ads/SKILL.md) · [原片清洁](iaa-jianying-ads/references/safety.md) · [字体和许可](iaa-jianying-ads/references/fonts.md) · [分轨重导](iaa-jianying-ads/references/run.md)

投放前请核对产品素材和生成音频在目标地区与渠道的使用权限。
