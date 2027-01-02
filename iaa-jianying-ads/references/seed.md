# Seed Audio 1.5 双节点制作

备稿通用。默认执行入口为 [官方 CLI](cli.md)，本页后半部分只适用于明确选择网页模式的批次。单条创意用两个独立的音频节点。一个生成游戏解说，另一个生成原创无人声 BGM。横竖版使用同一对文件。只在用户指定或本轮授权使用工作台 Seed Audio 1.5 时调用；没有指定音乐模型时先讲明拟用的具体模型和计费范围，不默认换服务。原件可用时优先复用。

## 备稿

每个批次的脚本文件、jobs.json、音频和 edit 清单放在 WORK 同一级。脚本路径相对于 Skill 根目录。示例的 WORK、PAGE、PROJECT、ID、NODE 要替换成当轮实际值，路径加引号。代号和交付序号不参与画布节点定位。

1. 先按 creative.md、copydesk.md 审稿。scripts.txt 每行一条，briefs.json 为对应顺序的数组。每项用 hook、play、joke、cta 逐字引用原文开头、玩法、包袱和完整下载结尾。voice 用 male 或 female，按游戏和目标人群选。direction 可自定声线和节奏，arc 描述这条文案的情绪推进，speed 默认 8。music_prompt 只写原创配乐创意，不填歌词、参考歌曲或台词。十稿十个音乐方向，避免重复。
2. 运行 python scripts/prepare_voice.py WORK/scripts.txt WORK/briefs.json WORK/jobs.json。只备稿，无网络调用。检查两轨最终 prompt，特别是用户锁定文案不变。不要给一条口播按句拆单。自动生成的两个提示词直接填到各自的“音频台词和声音指令”输入框，不能把两轨放在同一节点。
3. 男声基准为二十多岁游戏玩家、明亮稍有颗粒感、近距离跟好友说话。热狗样例的 arc 可写“开头利落抓耳，中间从轻松得意转为慌张搞笑，最后一句笑着挑衅。” 女声应结合题材独立设计。Seed Audio 1.5 用全能配音，音色 ID 留空，描述和台词用明确标签分隔。MP3、44.1 kHz、语速 +8、音量和音调 0、SRT。使用文本朗读模式可能念出指令，不可代替。
4. 配乐也使用 Seed Audio 1.5 全能配音，语速 0、音量和音调 0、字幕关闭。写纯音乐、无人声、无哼唱、不要念提示，时长约 35 秒。给出节奏、乐器、段落转折及口播留白。夜班喜剧可用 116 BPM、拨弦与木琴问答、18 秒附近留半拍、结尾短收。不把这套乐器和时间点机械复制到其他题材。时长只是意图，核对实际文件和听感。

## 旧版网页专用操作（用户明确要求时）

**已经授权整批，就先把整批交给工作台。** 同一画布只用一个控制端，依次操作节点，生成任务允许重叠。上一条进入排队、生成或完成状态，且距离上次点击至少 10 秒，才点击下一条，不等前一条出音频、下载、试听、字幕、混音、首样或导出。不要用全画布的 running 或 failed 字段判定单个节点。不要多个窗口抢同一画布焦点。用户明确要求先试一条时仅提交获准的一条。

**生成间隔是点击到点击，不是完成到点击。** 第一次若没有未满的间隔可立即点击。连续 10 条从第 1 次到第 10 次最少相隔 90 秒。间隔内可以准备下个节点、填稿、查进度和收件。最后一条之后不用空等。平台如要求更长的等待时间，按平台提示执行。

- 单独 submit 和 dispatch 共用同一台电脑、同一系统用户下的生成计时，跨工作目录、重启、配音切换到 BGM 都不清零。仅在本机用户缓存 ~/.cache/iaa-jianying-ads/audio-pacing 保存时间和操作锁，不写入安装包或业务回执。不同设备、人工点击或其他浏览器助手不能共享这个计时，改走其他授权方式时必须自行保证相同间隔，不确定上次时间先等满 10 秒。
- 若发现 generate.lock，暂停并核对原节点和控制端。只有确认前一进程已退出、没有其他生成操作、最后一次可能的点击已过 10 秒，才可将遗留锁移到备份位置。保留 last-click-ms 及各轨请求记录。不得为加速而移除锁或跳过间隔。

1. 先在本地用 python scripts/workbench.py status WORK 对照本批的 jobs.json、原画布、已下载文件和现有订单。进行中的项目若由其他窗口或旧脚本控制，先协调原控制端，不能开第二个提交者。已有回件、已点击、待核及已填稿的任务不可从头补发。补量只列出获准的差额稿号。
2. 已有画布使用 open WORK --project PROJECT 并从 inspect 获取 PAGE。确需创建新项目才用 new。一个 WORK 绑定一个画布，保留 WORK/created-project.json.id 和每轨记录。不靠固定标签或文件编号猜测节点。

    python scripts/workbench.py new WORK --name "产品 · 批次 · 配音和配乐"
    python scripts/workbench.py inspect WORK --page PAGE --project PROJECT

3. 首选批量指令。下例同时适用于十条配音。**不带 --authorized 时仅预览本地清单，不打开浏览器。** 参数 --ids 必须明确列出授权范围，每次 1 到 10 个稿号。大于十条时按十条一组接续提交。不要把“十个音频”自行扩成十条配音加十首音乐。

    python scripts/workbench.py dispatch WORK --page PAGE --project PROJECT --track speech --ids 01 02 03 04 05 06 07 08 09 10
    python scripts/workbench.py dispatch WORK --page PAGE --project PROJECT --track speech --ids 01 02 03 04 05 06 07 08 09 10 --authorized

仅当工作台模型、轨道和数量已获得用户本轮明确授权时执行第二条。只需一遍正式提交，不重复确认已获授权的范围。若明确还要十首音乐，按同样方式用 --track music 单独提交，不必等待配音全部完成。上述做法同样适用于其他已授权的网页操作方式。禁止用每条 submit 后反复 inspect 到完成的串行循环。

4. 提交后核对 DISPATCH_RESULT。SUBMITTED 表示当前节点已受理，不代表成功或已扣费。遇到真实上限、余额不足、权限、确认弹窗、页面异常或未知结果时停止继续点击。已写入 request 的项目只查原单，核实容量恢复后用同一 WORK 继续尚未提交的稿号。上限以平台为准，不另开账号或项目绕过限制。

5. 所有获准的提交轮次结束后统一收件。collect 对照本机 request 记录和当前节点，一轮扫完，已完成的先下载，未完成的留待下一轮。它不会提交。等待期间可做选镜、素材清洁、海报和已完成稿的字幕。音乐同理，另用 music 收件。未在视口的原节点先用画布定位，再按原记录取回。

    python scripts/workbench.py collect WORK --page PAGE --project PROJECT --track speech --ids 01 02 03 04 05 06 07 08 09 10

按状态复查，不能把第一条完成当成整批完成。只有音频原件可解码、稿件对应、实际试听无误才可绑定。声轨与音乐分别记账，横竖两版只复用同一对原件。检查完原单和回件后再结束任务空间。

## 单条或人工复核

单条需要单独设置参数或接续已填稿节点时可以按以下顺序操作。多个稿号走上面的批量指令。

    python scripts/workbench.py add WORK --page PAGE --project PROJECT --id ID --track speech
    python scripts/workbench.py fill WORK --page PAGE --project PROJECT --id ID --track speech
    python scripts/workbench.py submit WORK --page PAGE --project PROJECT --id ID --track speech --authorized
    python scripts/workbench.py inspect WORK --page PAGE --project PROJECT
    python scripts/workbench.py download WORK --page PAGE --project PROJECT --id ID --track speech

- add 仅添加空音频节点。如果已选中本条空节点，不重复添加。若默认未选 Seed Audio 1.5 和全能配音，用同一浏览器的可见菜单选择后再填，核实音色 ID 留空。不要动已有内容。fill 只填稿、校对并保存节点标识。切换画布或节点后不可跳过检查。
- **submit 和带 --authorized 的 dispatch 可能触发生成和扣费。** --authorized 只是调用方已核实授权的声明。实际确认按用户与页面要求办理。用户只要求试连接、看成本或备稿时不得传。明确一条创意的双音轨生成授权可覆盖一对，不自动扩到重试或整批。十条默认最多二十个新节点生成，每支的横竖版共用。额度受限或只有部分授权时先处理已授权范围。
- 画布出现生成中、计费确认、异常或网络超时后，先看原节点与历史记录。inspect 以适当间隔复查。NOT_READY 只说明下载入口尚未出现。完成时下载控件必须是当前唯一目标，保存的文件须能完整解码。工作台提供 SRT 时优先从原节点获取并核对，缺失时本机转写并按实际停顿校正，不能用字数均分替代。
- 换成 --track music 重复该流程，提示词取 music.prompt。语音和音乐下载后逐条试听。音乐只要有旁白、误读提示或夹杂明显人声，就不能作为纯音乐交付。实际用量以工作台账单为准。

## 批次与中断恢复

配音、音乐分别按批次核对。先核实工作目录及原项目，按请求记录中的 node 查对应音频节点，不用整个画布的生成图标或时长来判断。一次仅执行本轮获准的条数。出现等待、连接中断或结果异常时，先保存当前进度，不自动补发。口播完成后可运行 python scripts/workbench.py subtitles WORK --page PAGE --id ID 获取原始字幕。同一任务的两版共用音频与字幕时间轴。

- 若 N 条里已有 K 条获认可，只做 N−K 条。比如同产品已交付到 22，补九条创意时用 first_serial=23，新片编到 40。合并审片时将已认可成品放在当日日期文件夹内相应尺寸子目录，核对内容哈希，保留其编号。原批和追加批使用各自的画布记录。不要把旧成品重新投入生成。

- 每轨 *.request.json 在点击前排他写入，即便没有返回成功也是待核。禁止删除记录重投或通过新目录、换号或换模型绕过。填稿成功时 *.filled.json 保留原节点；只填未提交时可回到该节点核对后继续。status 显示 check_original_no_resubmit 时只能查询、取回已有结果。原单明确失败且已确认未扣费、用户允许另一次生成时，另立有记录的修订任务。
- 浏览器关闭后用同一 WORK 重新 connect，再执行 python scripts/workbench.py open WORK --project PROJECT。查看 inspect 中的节点列表，原单在本机已有请求记录用 download；已知线上成品且本机没有记录时用 python scripts/workbench.py recover WORK --project PROJECT --page PAGE --id ID --track speech --node NODE。该命令只会选中原节点、比对原始提示和模型、下载已完成的音频。音乐传 music。两条音轨不能依赖文件名、时长或排序盲配。
- 下载后进程中断，已有完整文件时用 verify WORK --id ID --track speech 或 music。保留损坏文件作证据，单独隔离后只重取原单。若之前已下载并验证，不重复传输。结果不明确时报告受阻的稿号和轨道，先做其他可用环节。
- 网页改版、无权限、费用状态不明、节点不唯一或账号变更时停止该轨。只对当轮页面重新定位控件，不通过隐藏接口、复制凭据或改变工作台设置规避。原始媒体和订单记录放在 WORK，不带入组员安装包。
