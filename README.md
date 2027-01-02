# IAA 游戏剪辑 · V1.9.1

**[下载 V1.9.1 安装包](https://github.com/sunueeng/iaa-jianying-ads/releases/download/v1.9.1/iaa-jianying-ads-v1.9.1.zip)** · [首次使用](组员首次使用.txt) · [连接排查](iaa-jianying-ads/references/connect.md) · [模型与音效](iaa-jianying-ads/references/performance.md)

由 Codex 写口播、混剪、配字幕、设计音效和导出横竖版。安装名沿用 iaa-jianying-ads。无需剪映或 MCP，默认走动能工作台官方 CLI，无需控制 Chrome。首次设备配对或登录过期可能需要本人在官方窗口确认。

## 第一次使用

把安装包交给 Codex，按 [首次使用](组员首次使用.txt) 安装到本人技能目录。更新前保留原工作目录和个人范文。新开对话发送

> $iaa-jianying-ads 首次自检。请按 references/connect.md 检查本机工具和工作台 CLI 连接。只做检查，不创建项目、不生成素材、不启动旧队列。

推荐 Python 3.11+、Node.js 22+、FFmpeg 和 ffprobe。工具、字体、编码、配对、项目与独立执行器分开检查。首次缺客户端可由 Codex 用 onboard.py --install-client 下载与本版摘要一致的官方文件。授权只在[动能官方连接页](https://dn-img.vigame.cn/api/canvas-v2/cli/index.html)及其官方授权窗口完成。无需共享凭据、私有项目或本机配置。

## 先试写稿

> $iaa-jianying-ads 按住蓄力，松手跳到下一个平台，按得越久跳得越远。写三条不同笑点的完整口播，约 30 秒，只给文案。

只写稿无需配对。先看[同玩法不同写法](iaa-jianying-ads/references/first-draft.md)，先让人想玩，中段用一个关键选择讲出玩家的误判、得意或窘态，最后把包袱接成下载邀请。配音前检查动作堆叠、通用口号和同批重复，定稿后才选镜。

## 做片与续作

> $iaa-jianying-ads 用我给的素材做一条约 30 秒的游戏广告，横竖各一版。我的代号是【填写】。先核对画布和音频报价，保留分轨工程，遇到不明状态查原单。

- [官方 CLI 流程](iaa-jianying-ads/references/cli.md)适配 r436。可分别准备 Seed Audio 1.5 口播、指定的原创器乐和短拟音。六种表演方向用于写提示词，不能保证每条都有独立音色。MiniMax 2.8 HD、Turbo 列作候选，本版不向其发送生成请求。
- 生成按本人账户实际用量计费。每类轨道单独核价、授权和提交。共用至少 10 秒间隔，每条等受理即可。超时只查原单，不跨通道重提。归档文件按项目、素材和摘要核对。原件未归档时可查同单本机备份或原执行器。首次实单需试听，申请 SRT 仍须验证内容。
- 每个创意默认共用音轨，横竖版分开编号。交付日期文件夹只包含 720x1280 和 1280x720 两个子目录，成片为 H.264、恒定 30 fps、AAC。工程与审片材料留在外层。发行包内含字体和许可，未附工作台客户端、账号、私稿或素材。

## 本地测试

从仓库根目录使用同一解释器执行。离线测试不验证线上计费和生成质量。

    python -m pip install -r iaa-jianying-ads/requirements.txt
    python iaa-jianying-ads/scripts/onboard.py work
    python -m unittest discover -s tests
    node tests/check_canvas.mjs
    node tests/check_dispatch.mjs

[剪辑规则](iaa-jianying-ads/SKILL.md) · [原片清洁](iaa-jianying-ads/references/safety.md) · [字体和许可](iaa-jianying-ads/references/fonts.md) · [分轨重导](iaa-jianying-ads/references/run.md)

投放前请确认产品素材和生成音频在目标地区与渠道的使用权限。
