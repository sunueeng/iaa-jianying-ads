# Seed Audio 1.5 双节点制作

以下是 Codex 操作指引。先读 connect.md。单条创意用两个独立的音频节点。一个生成游戏解说，另一个生成原创无人声 BGM。横竖版使用同一对文件。只在用户指定或本轮授权使用工作台 Seed Audio 1.5 时调用；没有指定音乐模型时先讲明拟用的具体模型和计费范围，不默认换服务。原件可用时优先复用。

## 备稿

每个批次的脚本文件、jobs.json、音频和 edit 清单放在 WORK 同一级。脚本路径相对于 Skill 根目录。示例的 WORK、PAGE、PROJECT、ID、NODE 要替换成当轮实际值，路径加引号。代号和交付序号不参与画布节点定位。

1. 先按 creative.md、copydesk.md 审稿。scripts.txt 每行一条，briefs.json 为对应顺序的数组。每项用 hook、play、joke、cta 逐字引用原文开头、玩法、包袱和完整下载结尾。voice 用 male 或 female，按游戏和目标人群选。direction 可自定声线和节奏，arc 描述这条文案的情绪推进，speed 默认 8。music_prompt 只写原创配乐创意，不填歌词、参考歌曲或台词。十稿十个音乐方向，避免重复。
2. 运行 python scripts/prepare_voice.py WORK/scripts.txt WORK/briefs.json WORK/jobs.json。只备稿，无网络调用。检查两轨最终 prompt，特别是用户锁定文案不变。不要给一条口播按句拆单。自动生成的两个提示词直接填到各自的“音频台词和声音指令”输入框，不能把两轨放在同一节点。
3. 男声基准为二十多岁游戏玩家、明亮稍有颗粒感、近距离跟好友说话。热狗样例的 arc 可写“开头利落抓耳，中间从轻松得意转为慌张搞笑，最后一句笑着挑衅。” 女声应结合题材独立设计。Seed Audio 1.5 用全能配音，音色 ID 留空，描述和台词用明确标签分隔。MP3、44.1 kHz、语速 +8、音量和音调 0、SRT。使用文本朗读模式可能念出指令，不可代替。
4. 配乐也使用 Seed Audio 1.5 全能配音，语速 0、音量和音调 0、字幕关闭。写纯音乐、无人声、无哼唱、不要念提示，时长约 35 秒。给出节奏、乐器、段落转折及口播留白。夜班喜剧可用 116 BPM、拨弦与木琴问答、18 秒附近留半拍、结尾短收。不把这套乐器和时间点机械复制到其他题材。时长只是意图，核对实际文件和听感。

## 网页助手

同一个 WORK 只配一个项目。不要并发操作同一画布。先运行 python scripts/workbench.py status WORK 看全批。逐条只处理未完成的稿号和轨道。制作时允许新建项目才执行 new。只做连接检查到 HOME_READY 即止。

    python scripts/workbench.py status WORK --id ID
    python scripts/workbench.py new WORK --name "产品 · 批次 · 配音和配乐"
    python scripts/workbench.py inspect WORK --page PAGE --project PROJECT

从返回的 PROJECT_CREATED 或 WORK/created-project.json.id 读取真实 project 和 page。页面可能是新标签。项目已创建但重命名未成功时核对现有标签，勿再建。已有项目用 open WORK --project PROJECT 打开。每次以 inspect 返回的 page 为准。先做第一条 speech，然后 music；其余条目按相同方式。每次只操作一条轨。

    python scripts/workbench.py add WORK --page PAGE --project PROJECT --id ID --track speech
    python scripts/workbench.py fill WORK --page PAGE --project PROJECT --id ID --track speech
    python scripts/workbench.py submit WORK --page PAGE --project PROJECT --id ID --track speech --authorized
    python scripts/workbench.py inspect WORK --page PAGE --project PROJECT
    python scripts/workbench.py download WORK --page PAGE --project PROJECT --id ID --track speech

- add 仅添加空音频节点。如果已选中本条空节点，不重复添加。若默认未选 Seed Audio 1.5 和全能配音，用同一浏览器的可见菜单选择后再填，核实音色 ID 留空。不要动已有内容。fill 只填稿、校对并保存节点标识。切换画布或节点后不可跳过检查。
- **只有 submit 可能触发生成和扣费。** --authorized 只是调用方已核实授权的声明。实际确认按用户与页面要求办理。用户只要求试连接、看成本或备稿时不得传。明确一条创意的双音轨生成授权可覆盖一对，不自动扩到重试或整批。十条默认最多二十个新节点生成，每支的横竖版共用。额度受限或只有部分授权时先处理已授权范围。
- 画布出现生成中、计费确认、异常或网络超时后，先看原节点与历史记录。inspect 以适当间隔复查。NOT_READY 只说明下载入口尚未出现。完成时下载控件必须是当前唯一目标，保存的文件须能完整解码。工作台提供 SRT 时优先从原节点获取并核对，缺失时本机转写并按实际停顿校正，不能用字数均分替代。
- 换成 --track music 重复该流程，提示词取 music.prompt。语音和音乐下载后逐条试听。音乐只要有旁白、误读提示或夹杂明显人声，就不能作为纯音乐交付。实际用量以工作台账单为准。

## 批次与中断恢复

每条依次处理 speech 和 music。先核实工作目录及原项目，按请求记录中的 node 查对应音频节点，不用整个画布的生成图标或时长来判断。一次仅执行本轮获准的条数。出现等待、连接中断或结果异常时，先保存当前进度，不自动补发。口播完成后可运行 python scripts/workbench.py subtitles WORK --page PAGE --id ID 获取原始字幕。同一任务的两版共用音频与字幕时间轴。

- 若 N 条里已有 K 条获认可，只做 N−K 条。比如同产品已交付到 22，补九条创意时用 first_serial=23，新片编到 40。合并审片时复制已认可的成品，核对内容哈希，保留其编号。原批和追加批使用各自的画布记录。不要把旧成品重新投入生成。

- 每轨 *.request.json 在点击前排他写入，即便没有返回成功也是待核。禁止删除记录重投或通过新目录、换号或换模型绕过。填稿成功时 *.filled.json 保留原节点；只填未提交时可回到该节点核对后继续。status 显示 check_original_no_resubmit 时只能查询、取回已有结果。原单明确失败且已确认未扣费、用户允许另一次生成时，另立有记录的修订任务。
- 浏览器关闭后用同一 WORK 重新 connect，再执行 python scripts/workbench.py open WORK --project PROJECT。查看 inspect 中的节点列表，原单在本机已有请求记录用 download；已知线上成品且本机没有记录时用 python scripts/workbench.py recover WORK --project PROJECT --page PAGE --id ID --track speech --node NODE。该命令只会选中原节点、比对原始提示和模型、下载已完成的音频。音乐传 music。两条音轨不能依赖文件名、时长或排序盲配。
- 下载后进程中断，已有完整文件时用 verify WORK --id ID --track speech 或 music。保留损坏文件作证据，单独隔离后只重取原单。若之前已下载并验证，不重复传输。结果不明确时报告受阻的稿号和轨道，先做其他可用环节。
- 网页改版、无权限、费用状态不明、节点不唯一或账号变更时停止该轨。只对当轮页面重新定位控件，不通过隐藏接口、复制凭据或改变工作台设置规避。原始媒体和订单记录放在 WORK，不带入组员安装包。
