# 正式收官与复剪

导演明确确认本片正式收官后，按最近仍有效的决定和项目授权执行。只导出、看进度、通过粗剪、交还工程、暂停、复盘或讨论工具时不启动。已收官作品不追溯。新决定覆盖旧决定，复剪另存版本，保留已有归档。资料缺失时给出具体差异，保留原工程和桌面，不凭名称、日期或 Online 状态推断可恢复。

## 谁来做

- Slatewright 从原项目入口整理本片范围、导演原话、已批准交付、共享依赖和路径。复用现有清单和快照。下列 JSON 由统筹生成，放在私有工作区，导演无需填表。每一步前重读决定和停点。授权充分时直接接续，收到暂停、改版、未决异常或不明归属则停下。
- Cutwright 用实际终剪核对源区间、轨道开关、字幕、尾卡、调色和声音。沿用其终剪快照与复盘，禁用轨或取用片段单列。保留导演手调。按交付约定逐版本核实实测画幅、帧率、片长、编码、字幕、片尾和声画。参数偏离目标先报告，已决定保留原混音时登记差异，禁止擅自修正。测量与试听分开写。
- 只读核对与真实工程动作分开。使用本目录同级安装的 Cutwright 和可连接本机 Resolve 的 Python。离线核对只比较输入，无法证明外部声明真伪。只使用由统筹根据本次现场证据生成的可信输入。没有实际恢复或比较依据，禁止生成通过记录。脚本不替导演批准、不自动发送或发布。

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
