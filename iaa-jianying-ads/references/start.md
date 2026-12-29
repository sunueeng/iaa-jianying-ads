# 从首次使用到交付

由 Codex 主剪并执行以下检查。组员负责本人登录和确有必要的计费确认，不要求他们操作命令行、整理回执或手动选节点。

1. 连接检测和首次使用按 [连接指引](connect.md)。只有写稿时直接读 creative.md。实际做片先确认本轮制作代号、产品和数量，检查已有创意与工作目录，素材不变时复用已审结果。
2. 按 [双节点操作](seed.md) 先备稿、再生成或恢复原件。每条创意仅生成一次配音、一次原创配乐，横竖版共用。先确认样片的文案、音色和音乐再跑同批其余创意。用户已授权全批时可由 Codex 自检首条，不重复请求同意。
3. 先试听工作台原始人声和纯音乐。口播按实际内容校准，核对首句、玩法、包袱、结尾下载引导、是否把指令念出和有无串稿。实际听到的内容与原稿核对后记录在 WORK/ID.txt。单纯技术检测不算试听。只有两轨试听通过才能运行以下步骤。若无法试听，保留原件，说明听感待核。

    python scripts/workbench.py receipt WORK --id ID --transcript WORK/ID.txt --listened
    python scripts/mixprep.py WORK --id ID

4. mixprep 保留原声正常速度，输出独立目录及 settings.json。取 voice、bgm 的实际路径和 frames 排时间线。配乐按原件长度做小幅节奏适配，严重短缺时先复听和处理乐句，不重复发单。音乐在 studio 混音时统一降低 8 dB。按真实语音设置字幕、speech_spans、action_spans 和音效，见 [制作手册](run.md)。edit 文件、回执和 jobs.json 放在同一级目录。先绑定再做片。

    python scripts/receive.py WORK/jobs.json WORK/ID.receipt.json WORK/ID.edit.json WORK/ID.bound.json
    python scripts/batch.py WORK/batch.json WORK/build --draft --plan-only
    python scripts/batch.py WORK/batch.json WORK/build --draft --first
    python scripts/batch.py WORK/batch.json WORK/build --draft

batch.json 中的条目 id 对应 jobs 中的字符串稿号，edit 指向 ID.bound.json。music.original 指向 ID-music.mp3 原件，source_id 取回执 music_ref。只做一条时 --first 产物完整可直接复核，不必重复执行。V1.8 的 --draft 只写本地 timeline.json、ASS、独立音轨和镜头，不依赖外部编辑软件。按 safety.md 复查两版，使用 review.py 收集，按需用 recompose.py 在副本重导。交付时说明实际音色、配乐、字体、检查边界及授权待核项。

## 已有原件与其他受支持浏览器

优先用 recover 取回原单。使用受支持的其他浏览器时，按 seed.md 的页面控件、两个最终 prompt 和费用边界操作。不得重发已有任务。由 Codex 以相同路径和格式记录实际来源。手动导入回执须按工作台及已下载原件逐项核对，不得伪造成功。

- id、text_sha256 对应 jobs，status 为 completed，voice_model 和 music_model 为实际 Seed Audio 1.5，voice_control 为 prompt，applied_direction 为送入全能配音的 speech.direction，music_prompt 为 music.prompt。voice_ref、music_ref 分别记录可追溯的项目、节点或原单引用。不得使用临时签名网址或将文件摘要当作订单号。
- raw_voice、raw_music 为原件路径，voice_sha256、music_sha256 由下载文件计算。transcript 是实际内容，检查完成后 preflight_checked 为 true，实听确认 audio_review 为 listened。普通导入回执可自行规范化声音后绑定，无需伪造工作台助手的点击记录。mixprep 仅接受助手记录。音轨匹配、试听和授权不能由哈希代替。
