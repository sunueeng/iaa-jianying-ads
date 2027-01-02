# 首次连接与日常复用

## 给组员的第一句话

“我会先在后台检查工作台连接，不生成素材、不消耗模型额度。第一次可能需要你在工作台官方页面登录自己的账号。不要把密码、验证码或 Cookie 发到聊天里。”

只有登录或本人确认真的出现时才请组员操作。用户只做连接检查时，不问代号、不新建画布、不填稿、不提交生成。实际做片时先沿用本轮明确给出的代号，未给再问。只写文案连浏览器也不需要。

## 由 Codex 执行，组员只负责本人登录、目标和计费范围

1. 定位本次加载的 iaa-jianying-ads/SKILL.md，确认 V1.9.1。使用本人独立工作目录 WORK，续作沿用原目录。命令从 Skill 根目录执行，WORK 换成实际绝对路径并加引号。纯写稿直接跳过。
2. 先检查 Python 3.11+（优先 Codex 自带）、Node 22+ 和 PATH。Windows 可在本人主目录的 .cache/codex-runtimes/codex-primary-runtime/dependencies 下核实 python/python.exe 与 node/bin/node.exe，将可用二进制目录加入本进程 PATH。缺解释器时先补官方运行时，不改同事配置。先执行以下本地检查。

       python -B -X utf8 scripts/onboard.py WORK

3. 按 blocking_local 补齐。Pillow、NumPy 缺失时在 WORK 建 .venv，用同一个解释器 -m pip install -r requirements.txt。检查 ffmpeg 与 ffprobe 都能运行，需支持 libass、libx264、AAC。优先复用本机工具，缺失按设备权限从官方渠道安装。字体或许可缺失时从同版完整包恢复 assets，不能用默认字体顶替。目录要可写、留足中间文件空间。只缺渲染依赖时仍可独立检查连接。需要本地语音识别时先查可用工具和模型，缺少时按实听逐句标时并校验，不能按字数假造发声时间。
4. 缺客户端或仍是旧 r422 时按 [官方接入说明](cli.md) 核对版本后加 --install-client，由 Codex 下载官方文件，校验本版摘要，备份已知旧版，其他版本停留原状。收到版本变化时重新核实兼容性。已有已验客户端直接用下式，不反复安装。

       python -B -X utf8 scripts/onboard.py WORK --online

5. 看 workbench.next。仅设备未配对时才走官方配对，已有授权不扩大。首次只查连接到此即可。做片先核实目标，补 --project PROJECT 再检查。archive_access 只说明设备和项目已核对，不能保证某个原件存在。worker 未就绪时仍可取归档。awaiting_approval 请本人查看独立授权窗口，不要连续拉起。ready 后再按项目查看模型和核价。generation_permission 是设备权限，计费仍按本轮用户范围。ready_for_production 在环境检查时恒为 false，不能当成登录失败。
6. 完成后只报可用的部分、缺哪一步、下一步由谁操作。首次试剪依次做一条无画面口播、授权轨道、原件试听、校时、清洁、首样、双版复核。已经授权整批时按批发单，首样不阻塞提交。断点续做先按 workbench.py status WORK 核对。

## 以下仅限用户明确选择网页模式

如果用户允许网页模式且确认没有对应未知原单，再执行以下网页专用步骤。不能因 CLI 异常自动改用网页重发。

4. 有 ego-browser 时先读本机对应 Skill 和 ego-browser skill 的当前操作说明。确认宿主准许这类网页操作。检查随包 canvas.mjs 后再通过 workbench.py 调用。只从可信安装目录运行。采用 Windows 本轮验证的 Node 脚本入口，无需另开桌面或模拟系统键鼠。助手将每轮脚本写入 WORK/.rounds，可能含文案，只供本机，禁止上传或复用提交脚本。
5. 运行 python scripts/workbench.py connect WORK。只访问工作台首页，必要时点击“开始设计”。不提交需求，不开新项目。核实当前账号属于操作者，勿输出个人资料。若首页显示“个人中心”和本人项目区，记录 HOME_READY。首次账号没有历史项目时同时检查“新建项目/项目列表”。不要以显示登录页、连接成功的浏览器或账号有余额推断能生成。

## 按实际状态处理

- LOGIN_REQUIRED 或需要扫码、验证码、SSO 同意时，先运行 python scripts/workbench.py handoff WORK。请组员在刚打开的官方页面用本人账号登录，按页面选择飞书等可用方式；完成后回复“已登录”。不代办认证。得到回复再执行 python scripts/workbench.py resume WORK；不要创建第二个任务空间。已经在画布则用 inspect 复核项目。遇到不属于官方流程的域名或异常跳转先停下核实。
- HOME_UNVERIFIED 或 CANVAS_UNVERIFIED 先等页面完成加载，用原 WORK 再执行 connect 或 inspect。若仍不确定，读取当前界面的导航和提示，不能盲点或重复创建。ACCESS_REQUIRED 时先读工作台实际提示。如果只显示“项目不存在或当前账号无权访问”，说明两种原因尚未区分。停止该画布的新增和提交，先核对账号及项目归属，保留现有本地回件。余额不足只提示，不能替用户充值或换账号。
- HOME_READY 可结束纯连接检查。仅在制作任务中通过新画布或用户指定画布确认 CANVAS_READY、seedControls、按钮与可用余额。未选节点时 seedControls=false 很常见。只有选中空音频节点看到 Seed Audio 1.5、全能配音、声音参数、生成音频，才能报告具备提交入口。权限与真正回件仍要分开说。
- BROWSER_MISSING 时，先检查宿主是否已有能在后台操作该站的受支持浏览器工具。若有，用可见界面走同一流程，遵守宿主登录接管规则。无可用工具时按本机 ego-browser 的安装说明或 https://lite.ego.app/ 处理安装和首次设置，完成后重新检测。安装权限或登录必须由本人完成时只请求这个步骤。不要把本机专有路径、登录凭据、已填模板或不受支持的默认浏览器当连接方案。
- 若使用其他受支持的浏览器，在 [双节点操作](seed.md) 中用相同的两个 prompt、模式与参数。只对用户授权的本人项目操作。不能直接运行本助手时记录真实项目和节点、点击前保存请求意图、下载原件并核对格式与摘要，按 [回件](start.md) 的人工导入字段绑定。不可为了绕开不明订单切换浏览器再提交。
- 若任务结束，python scripts/workbench.py finish WORK 结束本任务的网页空间，保留工作台已保存项目。任务处于用户接管、未决错误或订单待核时先保留。下一批新建工作目录，可直接复用本人浏览器登录态，但先重新检查权限。共用设备须核对账号，不清除用户浏览器数据。

仅报告本地环境、首页连接、画布音频能力、订单与回件这几项的实际进度。无需给组员一张命令清单。
