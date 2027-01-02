# 动能画布 CLI · V1.9.1

## 默认入口

音频先使用官方 Node.js 客户端。不要控制 Chrome 填稿、点击生成或下载。独立执行器由工作台提供，首次配对和登录过期时需要用户本人完成授权。登录后检查 worker status。网页登录、CLI 配对、桌面执行器 ready、画布已领取、生成成功、原件已下载是不同阶段。Chrome 页面被关闭后，只能依赖已就绪的独立执行器。

安装检查只查本机与 info、worker status，不触发恢复旧队列或生成。用户只要文案时不做连接检查。普通创意以现有录屏混剪为主，授权音频不能自动延伸到图片、视频、音乐或额外变体。

## 客户端和配对

1. Windows 上确认 Node.js 22+。默认缓存位于本人主目录 .cache/iaa-jianying-ads/cli/dn.cjs。由 scripts/onboard.py WORK --install-client 在本人缓存安装。使用独立目录，不去同事项目里找凭据。对已安装客户端核对 SHA-256，未知版本不执行。此版验证的客户端为 1.2.1-r436，摘要为 541eee86d7b0f9bf61816180c00391dec1243c15244f737b83873299c4615f8a。安装包不分发客户端。
2. 首次缺客户端时由 Codex 从 https://dn-img.vigame.cn/api/canvas-v2/cli/index.html 核对当前 Codex 接入指引，使用官方 https://dn-img.vigame.cn/api/canvas-v2/cli/v2/dn.cjs 下载到隔离目录，按接入页和本版摘要双重核对后使用。官方版本有变化须先核实命令、计费与回执兼容性，不改摘要强行放行。不能覆盖用户现有配置。
3. 在客户端目录执行 node dn.cjs codex info。PAIR_REQUIRED 才执行 connect --web，把本次配对码给用户并同时执行 wait。用户自行选账号、项目、权限和计费范围。只查价用只读权限。生成仅需目标项目，不默认请求所有项目。已有授权直接复用，不要求用户交出凭据。桌面端提示 login_required 时，经用户授权运行 node dn.cjs codex login，提示本人在独立登录窗口（可能是 Edge）登录同一账号；等待确认。Chrome 已登录不能证明执行器已登录。仅有网页模式时说明限制，不自动切换到网页。
4. 使用 node dn.cjs codex worker status 和 python scripts/seed_cli.py info WORK 核实权限、目标和桌面执行器。多项目用 node dn.cjs codex projects --search "标题" 匹配，目标不明确时确认，再用 select PROJECT。不能擅自切项目或唤醒未知付费队列。当前已选项目与计划不符时立即停下。只有本次授权允许制作且确认没有其他待执行的扣费任务时，才按官方帮助启动停用的执行器。
5. 生成前用 node dn.cjs codex schema voice doubao-seed-audio-1-5-261128 --project PROJECT 核对模型、creative、MP3、采样率和参数，按返回的 requestId 用 status 查看真实结果。仅执行本地 model ls --type audio --local 不能证明线上有权限。

## 按轨执行

WORK 是当前批次独立绝对路径，PROJECT 为已确认的画布编号。命令从 Skill 根目录执行。先按 seed.md 的备稿部分生成 jobs.json，再运行以下指令。命令由 Codex 执行，不让组员粘贴脚本或填写回执。

    python scripts/workbench.py status WORK
    python scripts/seed_cli.py info WORK
    python scripts/seed_cli.py quote WORK --project PROJECT --track speech --ids 01
    python scripts/seed_cli.py dispatch WORK --project PROJECT --track speech --ids 01
    python scripts/seed_cli.py dispatch WORK --project PROJECT --track speech --ids 01 --authorized
    python scripts/seed_cli.py collect WORK --project PROJECT --track speech --ids 01

- quote 是独立的免费核价。再次执行 quote 仅查询已有报价请求。等待原单成功后核对报价，再判断授权。没有 --authorized 的 dispatch 仅预览本地计划。本人明确同意本次模型、数量和费用才可带 --authorized。若 priced=false，只能在明确同意按实际账单执行时再加 --accept-unpriced。用户设定硬性金额上限时本助手不能保证封顶，不能以报价替代封顶。未完成、失败、过期或设备变更时先核实原单。
- 同一轨可列 1–10 个明确稿号。每个生成动作前排他写入 request，间隔至少 10 秒，口播、配乐与音效共用本机计时。每条只等受理，不等出片。用户另行指定 Seed Audio 1.5 生成原创背景音乐时，以 music 执行独立核价和授权，检查无歌词、无人声、无提示词朗读。此版本只实测了一条 CLI 男声。CLI 纯音乐沿用全能配音提示方式，首次使用必须试听，不能宣称已通过音乐实单。
- queued 只表示排队。collect 只查询当前稿号的原始 requestId，完成后核对项目、模型、参数、原件绑定、素材 ID、长度、摘要、格式和解码。先用设备权限 download 取归档，执行器未登录也可查已归档的文件。未完成的继续按原编号 status 或 collect，未知、超时、登录失效和下载失败均禁止重提。严禁清除记录、换网页或换项目补发。只需一条配音时在下载核对后交付，不强求配乐。
- 完整两轨按 start.md 的 receipt 绑定。请求带 SRT 不代表 CLI 能直接下载字幕。旧版实测原件转 SRT 返回 FORMAT_UNAVAILABLE，优先按本地语音识别、实际停顿与原稿生成 ID.srt，再用 align.py。保存原声和时间码，不能拿旧配音、旧字幕或其他项目替代。

## 缺文件先救原单

1. status、collect 只读原任务。记录已完整时检查已有文件。不要删除原工作目录、request 或 download 来触发重新生成。恢复到新目录应先复制原 jobs.json 与对应 request.json，保留原文件字节，绝对禁止在恢复目录执行 dispatch。
2. 归档收件出现 ORIGINAL_UNAVAILABLE 时，先查同一用户有无与本次请求完全一致的备份，存在则用以下命令恢复，核对请求摘要、画布、资产、文件摘要和完整解码。明确标记来源为本机备份，不声称远端已下载。

       python scripts/seed_cli.py restore WORK --project PROJECT --track speech --ids 01 --backup ORIGINAL_WORK

3. 缺备份再核实原独立执行器 ready，用同一资产和原目录执行下式。桌面收件等待或失败仍只查原任务。若已存在孤立音频或残留回执，先保护副本并单独核对，不自动覆盖。

       python scripts/seed_cli.py collect WORK --project PROJECT --track speech --ids 01 --desktop

4. **字幕单独验收**。申请 SRT 不等于拿到字幕。先核对文件类型、真实时间码、全文与原声，字幕不可用走 [本地对时](start.md)。仅下载缺失时不重新支付生成费用。

## 可选的图片和视频测试

仅在用户明确授权对应媒体时执行。用模型目录和当前 schema 确认参数并按次 quote。已验证的工作台命令为 image 配 GPT Image 2.6，参数 aspect 为 9:16、resolution 为 1K、outputFormat 为 png。获得原图 nodeId 后，视频可以使用 happywan、mode 为 firstframe，references 只引用该 nodeId 并设 role 为 first，ratio 为 9:16、resolution 为 720P、duration 为 5、generate_audio 为 false。不要自动使用整批或 sequence。每单先保存唯一 requestId，再用 generate、status、download。校验原件尺寸、音轨和计费结果，成片按本地 H.264、30 fps 交付规范单独合成。
