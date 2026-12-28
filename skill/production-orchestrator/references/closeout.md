# 正式收官与复剪

导演明确确认本片正式收官后，按最近仍有效的决定和项目授权执行。只导出、看进度、通过粗剪、交还工程、暂停、复盘或讨论工具时不启动。已收官作品不追溯。新决定覆盖旧决定，复剪另存版本，保留已有归档。资料缺失时给出具体差异，保留原工程和桌面，不凭名称、日期或 Online 状态推断可恢复。

## 谁来做

- Slatewright 从原项目入口整理本片范围、导演原话、已批准交付、共享依赖和路径。复用现有清单和快照。下列 JSON 由统筹生成，放在私有工作区，导演无需填表。每一步前重读决定和停点。授权充分时直接接续，收到暂停、改版、未决异常或不明归属则停下。
- Cutwright 用实际终剪核对源区间、轨道开关、字幕、尾卡、调色和声音。沿用其终剪快照与复盘，禁用轨或取用片段单列。保留导演手调。按交付约定逐版本核实实测画幅、帧率、片长、编码、字幕、片尾和声画。参数偏离目标先报告，已决定保留原混音时登记差异，禁止擅自修正。测量与试听分开写。
- 只读核对与真实工程动作分开。使用本目录同级安装的 Cutwright 和可连接本机 Resolve 的 Python。离线核对只比较输入，无法证明外部声明真伪。只使用由统筹根据本次现场证据生成的可信输入。没有实际恢复或比较依据，禁止生成通过记录。脚本不替导演批准、不自动发送或发布。

## Python 收官入口

从安装目录运行 `python3 -B scripts/closeout_auto.py plan /PATH/brief.json`，每次只运行当前获准阶段。用本片独占的全新私有目录保存 brief.json 与输出，放在全部受管根目录之外。统筹从已有证据生成 brief，不让导演填写。已有 job、spec、original_review、restored_review 可以直接引用目录外的绝对 JSON 路径，也可内嵌。引用文件单独保存，不用输出文件名覆盖原始证据。仅使用可信的本机数据，防止其他进程同时改写。脚本不会自行查阅对话，执行前由统筹核对导演最新决定、未保存改动和授权。只看短摘要，遇到 HOLD 读 hold.json 和相关差异，不把整张清单、技术日志或校验值复制到对话。当前进展以 status.json 和最近一次命令退出状态为准，保留历次生成的证据供核实。

| brief 字段 | 取得方式 |
| --- | --- |
| job | 下方“统筹输入对照”的现有任务。plan 暂不需要 recovery、manager、manifest。可省略可唯一推导的 keep 项、delivery 内 sha256、framing、duration。人工核对构图和使用版本仍需写入 basis 与 use。保留 discard 的用途、无引用和授权依据 |
| capture、original_review | 可选。capture 取只读采集的文件路径，或在 plan 对当前指定原工程用 current，后续引用保存的 capture.json。original_review 按原时间线 ID 提供 grade、mix。已有完整 job 时可省略 |
| job.sources、job.records | 已确认的额外源文件与制作记录的根键加相对路径数组。媒体池依赖自动保留。复用归档内同类、同名、同哈希唯一文件，否则按 Production 或 Documents 加原相对路径保存。重命名、特殊目录另给 keep。不会从名称推断可丢弃 |
| spec | 按每个批准的 finish 相对路径给规则。视频必需 width、height、fps（可用分数字符串）、frames、video_codec、audio_codec、channels、sample_rate，按需求补充 lufs_min、lufs_max、peak_max。独立 SRT 给 video 对应视频键和 cues 条数 |
| authorized_steps | 缺省空数组。依据已有授权分别列 archive、restore、relink、clean。仅 plan 和 verify 不执行归档与工程写入。缺失权限不能靠补造字段解决 |
| restore、proof | verify 读实际恢复采集文件的绝对路径或 job.recovery。proof 为本次复渲染凭据对象或 JSON 路径，含 path、sha256、drp_sha256、project_id、timeline_id、basis。复渲染文件直接放于私有工作目录，不能复用成片。外部提供的证据仍要独立核实来源 |
| restored_review、restore_review、grade_review、compared_to | 核验各恢复时间线的 grade 和 mix、独立恢复依据、调色核对依据、比较的批准成片键。已有 recovery 可复用，匹配不唯一时人工核实映射 |

1. **plan** 生成 inventory.json、measurements.json、job.json、plan.json。按项目规定报告响度和真峰值超限，保留导演的例外决定。视频按单视频流和单音频流处理，核对帧数、片长、编码等。SRT 检查编号、时间顺序、重叠与范围。多音轨、特殊字幕或无声交付转下方分步核验。技术测量不能判断字幕语义、尾卡、调色或听感。
2. **archive** 检查本地外置卷，逐项复制缺失内容并回读，不覆盖。同一轮盘点内复用未变文件的 SHA-256，实际写入和清理重新读。**restore** 包含 archive，先关闭已保存工程。缺少重连 DRP 时，按 relink 权限和 copy_name 新建并保存副本。遇到 CLOSE_SAVED_COPY 核实保存和关闭后再续。准备 render 对象，指定未用的临时工程 name、批准成片键 master、本机单片输出 preset、新的绝对输出 path、basis、authorized 和 local_only。最后两项均须确认属实。预先核对预设不上传、不覆盖、不用代理且匹配交付规格。只导入实际归档 DRP，核对任务设置后只启动该任务。导入、渲染和输出均留回执，超时后核对原任务，不盲重发。无法读取必要字段则停。REVIEW_RESTORE 后仍须复核全工程、保存状态与独立证据。
3. **verify** 可直接复用已有的 restore.json 和 proof.json。确认 manager 的三个条目及修改时间。用本机 ffprobe、FFmpeg 比较全部解码帧与时间戳，逐样本测声音差值，记录响度和真峰值。comparison.json 中差异帧从 0 计。任何画面差异暂停，音频差异须核实并取得对应决定，再用 comparison-id.json 的 sha256 填 job.decision.accepted_audio_comparison 及 brief 的 audio_review。无法得到严格同帧结果时走独立回放核验，不能靠改写阈值放行。EVIDENCE_MATCH 表示证据相符。审批与清理权限独立。
4. **clean** 在 verify 前写入已有清理授权，并核实临时试渲染的用途。获准移走时给 proof_cleanup 的 authorized、unreferenced 两个真值、basis 与匹配的 sha256，未给则保留并列为待复核。只在核对最近结果及全量清单后向 clean 传 `--token`，值从本地 seal.json 的 verified 读取。指令或证据有变化即停。沿用下方第 7 步检查和清理，最后单独回读试渲染去向。清理中断时核对 cleanup 下的回执后只续 clean。已完成任务只查看快照。工作目录中的 CLOSEOUT.md、report.json 和 board.html 只供本地使用。外发、投稿和私人同步另记。
5. **私人文字同步** 依项目协议先核对允许的文字、提交说明与差异，执行约定校验并准备独立的单个本地提交。仅获授权后，在同一私有目录生成 memory.json，使用 `python3 -B scripts/closeout_memory.py /PATH/memory.json` 检查，允许推送时追加 `--push`。给 film、snapshot_sha256（cleanup 下完成快照）、authorized、authority、review、validator_receipt、root、repo（所属账号加 /creations-memory）、repo_id、owner_id、parent、commit、files（批准的 md 或 txt 相对路径到 SHA-256）。要求干净 main、单一 HTTPS origin、已登录的 gh、身份和私有性匹配。仅同步指定提交，回读远端 main 和文件内容，以 memory-receipt.json 为准。失败只续文字步骤，权限不足或协议不适配则保留待同步。脚本不代写、暂存或提交私人档案。

以下保留逐步命令供兼容与排障。一次只用一种执行流程，已有清理日志不得换入口重做。

## 一次收官的操作顺序

入口为 [closeout.py](../scripts/closeout.py)。下列命令从 Slatewright 安装目录运行。所有输出留在工程专用目录之外的私有工作区。先读每条返回，不能把整组命令作为批处理运行。错误退出或 HOLD 时停止后续清理。

1. 确认工程和终剪时间线 ID，保存导演原版并备份。先用 `python3 -B scripts/closeout.py capture PROJECT_ID` 只读采集已打开的指定工程。取 original 和 inspections 中导演指定的时间线，核对实际版本。代理绑定、无法定位的复合素材或无法读取的项目先解决。确认所有时间线和媒体池之外的 LUT、字体、插件、外部声音、图像序列与共享工程依赖。漏项不能以空数组代替。
2. 按本片已有归档约定定位外置卷和影片专用根，核对卷 UUID。T9 的 finish 只放批准成片、字幕和重连 DRP，Production 放源素材、必要依赖、原工程备份，Documents 放制作记录和校验清单。保留剪辑使用的 WAV，即便名字像试混。列出本片桌面、工作区、临时渲染和已有归档的专用目录。共用目录不整目录纳入，不能确认归属时留在原处。
3. `python3 -B scripts/closeout.py list JOB.json` 生成各根下相对路径和 SHA-256。用批准记录、用途与依赖填写 keep 和 discard，包含隐含文件。运行 `python3 -B scripts/closeout.py plan JOB.json` 查看拟复制、待清理及保留内容。只有本片已确认无依赖的过程导出、试混与临时渲染可进入清理项。先处理占位、同名冲突、链接、共享引用和未知内容。
4. `python3 -B scripts/closeout.py archive JOB.json --token PLAN` 仅复制缺少的已核实文件，逐个检查，不覆盖。首轮可以尚无重连 DRP。确认导演原工程保存并关闭，其他工程也已关闭后，`python3 -B scripts/closeout.py relink JOB.json --name NEW_COPY --token PLAN` 从 Production 的导演备份新建副本，按原文件名逐项重连，输出全新的 finish 工程。不得改原工程。已有同名文件或工程时先查已完成步骤，不能盲重试。若已有经核实的重连副本，可跳过此步。
5. 新 DRP 加入 keep，使用 `archive/finish/edit.drp` 对应 `finish/edit.drp`。重新 plan，保存本次 manifest 和 token。关闭已保存的副本，用 `python3 -B scripts/closeout.py import JOB.json --name NEW_PROOF --token PLAN` 从真实 finish 路径导入新临时工程。若 Resolve 能列盘却无法读取内容，先在系统文件选择框选中影片目录，复查实际读取。不得用桌面工程或已有副本顶替恢复。
6. 对原版和临时工程的每条时间线、每个媒体引用建立一对一映射。核实剪点、源区间、各轨开关、字幕、调色、特效、音量、淡化和声音路由。在恢复工程实际回放或试渲染，与批准成片对比，记录覆盖、差异及依据。允许有经核准的微小音频差异，不能把听感相同写成字节一致。试渲染也加入待清理清单。无法验证的调色、合成或混音须留在 HOLD。补齐恢复依据并重新 plan 后运行 `python3 -B scripts/closeout.py verify JOB.json`。返回 EVIDENCE_MATCH 仅代表所提供的核验结果一致。
7. 回读最新指示、未归档改动和专用范围，写明已有清理授权。关闭已保存项目，不自动放弃未保存改动。在 macOS 本地单用户工程库使用 `python3 -B scripts/closeout.py apply JOB.json --token VERIFIED --journal PRIVATE_DIR`。只用 verify 返回值，不能用 plan 代替。PRIVATE_DIR 为已有空的本片私有目录，不能放在任一待处理根下。先重开并核对三个已关闭条目的身份和实际依赖再清理。先将清单内的过程文件移入系统废纸篓，再从 Project Manager 依次移除验证工程、归档副本和原工程条目，每次核对列表。最后按相对路径及 SHA-256 全量复查本片桌面目录，移入系统废纸篓并回读。绝不清空废纸篓，不直接删除数据库或外置主文件。
8. 保留私有 state.json、COMPLETION_SNAPSHOT.json 与 Documents 下的校验快照。原项目入口补记实际交付、恢复路径、保留的例外、清理结果和未决项。复剪时连接原盘，从该片 finish 下的 DRP 打开或导入，修改另存新版。按项目既有授权与协议，只向私人 creations-memory 同步必要文字，先核实目标、检查差异、执行约定校验，再核对远端 main 提交及回读内容。未授权或失败时标明未同步，只续接文字步骤。不要把本地快照、媒体或个人路径带入公开发行。作品与制作各复盘一次。外发和公开投稿单独记录。

### 出错后恢复

复制中断后按原清单重算，复用已有同内容文件，冲突文件先查清。导入或重连异常时保留原件，查回实际工程身份和已有输出。清理每步记录结果，已完成步骤凭回执核对。使用原任务、原 verify 值和同一 journal 恢复。实况变化、回执未写完、同名条目重现、介质断开或旧授权不再适用时停止，人工核实前不重放。已移走的项目从保存的 DRP 或废纸篓恢复，禁止假报未执行。收官完成后不再调用 apply。

## 统筹输入对照

所有路径按本机实际路径解析。使用规范化绝对根和相对文件名，JSON 内的标识、依据与差异均用非空字符串。核对时保持磁盘可读，关闭其他写入方。按当前实际数据组装，禁止将示例直接用于生产。

| 字段 | 取值依据 |
| --- | --- |
| film、record_status、latest | 唯一影片键、open、最新有效决定出处。已有收官快照先停 |
| decision | action 为 closeout，同一 film 和 reference，再带 project_id、base_id、base_sha256、approved 和 accepted。approved 按 finish 相对文件名映射到批准版本的 SHA-256。accepted 按文件与指标映射到导演已接受的差异原文 |
| inspection、original | 取 capture 的对应终剪 inspection 和全工程 original。每条 timelines 补入 grade 和 mix，来自可复核的调色与声音比对标识。保留实际 edit、inspection 指纹和媒体池路径 |
| delivery | 每个 approved 文件一项。含 sha256、base_sha256、basis 及 use、subtitles、end_card、sound、framing、duration 的核实布尔值。独立字幕沿用对应成片核对依据。exceptions 为逐项 metric、difference、reported 记录列表 |
| roots、volume_uuid、root_review | desktop 是用户桌面直接下属专用目录，archive 是已挂载外置卷上的本片目录。可加 work、renders 等独立根。逐根提供专用范围核对依据。根不得重叠，卷 UUID 与实际设备核对 |
| holds、shared、unarchived_changes、dependency_review | 未决和共享风险列表均已查清才给空数组，未归档改动确认为 false，并记录全工程和其他项目引用的排查依据 |
| keep、discard | keep 从根键加相对路径映射到归档相对路径。discard 按同样的源键列 kind（export、test_mix、render）、basis、sha256、unreferenced 为 true、production_source 为 false |
| director_backup、backup_sha256、drp、manifest | Production 内原版 DRP 与其哈希，finish 内重连 DRP 的相对路径，以及 plan 返回的已复核文件哈希表 |
| recovery | 从 import 取得 import_path、drp_sha256、temporary_name、restored。补全部时间线的 grade、mix 和原 ID 到新 ID 的 timelines_map、pool_map。另给独立 restore_review、method（playback 或 render）、basis、picture_match、sound_match、audio_difference、grade_review、compared_to 和 comparison_sha256 |
| manager、cleanup_authorized | 真实本地 library、folder、saved_review，entries 下的 original、copy、validation 各含 name、id、modified（关闭后实际修改时间整数），后两项带对应 drp_sha256。清理权限独立核实后才设为 true |

看板只接收[可展示字段](dashboard.md#收官进度)。清理工具依赖 macOS、已挂载的归档卷、本地 Resolve 和同级 Cutwright。其他环境可离线盘点与核验，保留不能实际完成的步骤。
