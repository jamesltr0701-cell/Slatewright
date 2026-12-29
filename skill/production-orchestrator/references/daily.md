# 制作期间的本地工具

在 Skill 目录运行 `python3 -B scripts/slate.py state INPUT.json --report NEW.json`。把 state 换为下表命令。输入放在影片根，所有媒体和来源路径相对于该根，拒绝链接与越界。统筹从已有资料临时组装输入，完成后只在原入口增补事实。优先复用已有 JSON 字段，任一字段可写成 `{"$file":"records.json","keys":["current","assets"]}` 引用原记录，可加 sha256 锁定版本。keys 可省略，数组下标用整数。引用不可成环。纯文字决定由接令者先核实，脚本不猜批准意思。

输出只含计数及前三项异常，重复异常可归并并保留范围。--report 指向新文件以保留全量明细，--previous 引用同根、同项目、同命令的上一份报告来压缩未变结果。即使无变化也要看状态。退出 0 表示所提供证据检查完，1 需复核，2 输入或执行异常。任何缺口都不能视为获批。结果始终 can_submit=false。只用私有目录，不填入下载凭据。已有证据按需重读，不能用缓存替代上机前的即时检查。写操作另需 --apply、record_status 为 open、holds 为空数组、authorized_action 等于命令、authority 为本次权限出处。仅传入经核实的本片记录。

| 命令 | INPUT 中的字段 |
| --- | --- |
| resume | project 为含版本的作品键。resume 为 [接续检查](project-status.md) 的数组，亦可直接传旧数组。分开解析每一项的状态、停点和接收事实。可在行内用 source_files 把来源名映射到相对路径，脚本重算实际文件哈希，与 sources 内的原固定 SHA-256 比较。缺件保持未知 |
| changes | project、assets、gus。资产含 id、version、status、path、sha256。仅 approved 可用。GU 含 id、refs，后者逐个标注使用时的 id、version 和 sha256。after 可列上游 GU，stage 和 takes 可保留既有阶段及成果索引。按造型、场次或生效范围分别赋予资产 ID。变更沿明确引用传播，不删除已完成成果 |
| tasks | project、tasks、budget。见下文。只对账，不访问平台 |
| state | project、stage、holds 和已有的 resume、assets 与 gus、tasks 与 budget 组合。可带 mode、delivery、next、stop、owner、as_of、handoff 和 edit。缺失模块为未知。摘要不直接发出新工作 |
| media | project、media 数组。每项为唯一 output（用项目、节点和资源定位）、gu（如 GU03）、order（按原生成顺序从 1 起，含保留号）、path、sha256。高清对应件另给 level 为 1080 gen、original 为原 output。只处理已下载 MP4。先预览，确认分配与原记录相符才 --apply |

任务按 request 唯一，含 gu、task_id、unit、status（pending、completed、failed 或 unknown）、charged、refunded、cost_source。在途另有 reserved 指尚未扣的占用。完成任务提供 node、真实 task_status 回读（task_id 与 artifacts 中的 node_key、resource_id）、files 按资源 ID 给 path 和 sha256。有历史 read_node 原始记录时在任务内直接引用，对照 node.data.taskInfo.taskId 和 resourceIds。expected_outputs 可核对输出条数。budget 给 unit、limit、confirmed 及 remaining（未提交必要任务请求号到金额，不能与在途重叠）。所有金额为同单位非负整数，未知填 null。按已扣、已退、在途和剩余必要预留算余量。来源矛盾先停，不重抽，不替代平台实况。

媒体按原序号落到 gen 和 1080 gen，保留已有前导零。复用同落点同内容，标出相同字节，不抹去不同任务的身份。FFmpeg 解码与 ffprobe 核对帧率、帧数、时长、比例和音轨，高清还要另核实际同源及首尾画面。存在批内冲突不开始复制。中途失败保留已成功项，查文件后用同一分配重跑。目录锁仅约束本命令，外部写入方仍须协调。其他格式、云端入库按[素材管理](media-management.md)操作。

## 联合复核

使用已预检能导入 PyYAML 的项目或共享解释器。先运行 `python3 -B scripts/slate.py dispatch INPUT.json --report NEW.json`。再在执行前运行 `python3 -B scripts/slate.py dispatch INPUT.json --receipt NEW.json`。这里的 python3 指刚核实的解释器。只有第二次返回 RECHECKED 才完成离线复核。无预览、旧回执、输入或依据变化、过期均停。检查不锁平台，不发单，不授权。真实提交仍需单独核实最新平台对象和导演授权。没有受控接口时不能宣称平台能强制拦截手动操作。

- 复用本片 state 输入。record_status 为 open，stage 为 generating，holds 为空数组，stop 取本轮停点。提供已接收的 handoff、assets、gus、tasks、budget 和 packages。dispatch 对象含 action 为 generate、authority 为真实权限来源、stop 和 scopes（按完整包范围排序）。片级和接续停点一致。确认稿与必需资产必须在实际使用范围内。未划分 GU 时只做前期交接。
- packages 批量诊断也对照项目状态、任务和预算。没有全片记录时保留单包诊断并暂停新增付费。对照本批请求、历史请求与范围、已扣、已退、未扣在途以及按完整范围登记的剩余预留。预留和同范围报价金额相同只算一次。未决请求先查原任务。未提供额外限制时保持原有免费、只读工作。
- 旧式接续回执也要带当时的 stop（若委托含此项）。未知稿号不能互证。任务在途时若有回读，任务号和状态也须相符。切勿复制申请作为真实回执。

## 跨岗位检查

首轮分组属于独立交接。获准写入后由 Prompt 岗在版本目录先运行 Framewright 的 gu_plan.py suggest。角色自行读取剧本和资产，不请导演报编号。由统筹向导演展示前运行 slate.py proposal INPUT，INPUT 可直接复用同目录含 project 的现有记录。只转述这次 PROVISIONAL 返回的全片场序、初估组数和原因。只读状态不补写。缺少、错版、手改或过期时停在提案前，回到原始资料重算，保留原建议。

正式制片按 Framewright 5.6.1 或兼容版本的计划执行。版本目录与 director.txt、gu-plan.json、gu-review.json 同根。剧本和美术各自交已核实的场序和引用。先由 Prompt 核时并按真实决定登记，再将只含 project 的现有输入交 slate.py plan INPUT --report NEW。按需用 {"$file":"planned.json","keys":["details","gus"]} 和相同方式的 assets 复用新报告，保留原有依赖与停点，补充独立决定和交接凭证。已获批的剧本需匹配原件。新报告不批准交接。

plan 和 dispatch 只读核对首轮回执、核时结果和审定记录，不自动补签。旧项目沿用原决定，先按现有依据重新计算，禁止倒填曾向导演展示的历史。联检 dispatch 在单包与项目事实之外重读当前分组、审定依据和方向回执。仅对当前提交的 GU 比对版本、场次、上传范围和实际场景引用。试写、旧版或缺资料仍可只读诊断，不能充当正式拍摄。使用 Cutwright 的 turnover.py assemble 产出时直接交 usage，按回流清单另核导出与试听；变更后重新组装。

- **packages** 读取 packages 数组。每项含 scope（作品/版本/场/GU/Take）、path（实际目录）、pin（批准时的 board.json SHA-256）。逐项调用现有文件关卡，使用本机安装的 Framewright 验证器。批末复查素材和输入是否变化、回读是否过期、请求是否重复。任何异常按开拍规则暂停新增付费。结果无法认证输入来源、实况或跨请求的实时余额。
- **handoff** 复用 changes 数据及 holds。只给本次使用范围的资产和 GU。handoff 对象含 scope（以 project 加斜线起始）、target、delivery、next、stop、required（来自独立必需资产清单的完整 ID 数组）、script（path、version、sha256）。--report 明细包含本次 pin。统筹按实际确认记录填 confirmation 的 pin、source 和 changes（adopted 或 none）。资产、稿件或停点变化重新核对。sent 留真实请求标识，有发送未回先查。receipt 为 pin、target、scope，三者均须与实际接收一致。仅在 HANDOFF_READY 提供短交接稿，正式 Prompt 交接仍需按岗位说明补齐并检查。RECEIVED 只表明接收，不授权开工。
- **usage** 复用 Cutwright 采集。takes 每项含 id、gu、resource、path、sha256、selected（未知留空，有布尔值时提供 decision），可指定 resolution。edit 给 project、project_id、base_id、snapshot 及其独立确认的 snapshot_sha256（按 closeout.sha 的规范 JSON），bindings 按媒体池 ID 给实查的 take、signature、path（真实绝对路径）、proxy（确认无代理才填 false）。从真实快照传递源区间和时间线区间，按轨和片段开关分别记 used 与 disabled。轨上出现不证明可见、可听或已导出。无法唯一匹配的时间线条目逐项复查。
- **board** 复用 state 的 assets、gus、任务及可选 takes、edit。board 指向本片目录下一个未占用的 HTML 文件。可加 next_decision 和 as_of。自动展示本地原片、已核对的入剪区间数量、资产、费用与待核项。只在已有本地报告生成授权下调用，核对完重新生成新文件。页面含私有路径，只供本机浏览。

批量保存前用 prior 引用本片已有分配（以 output 为键，每项含 path、sha256），或用 --previous 指向同一范围上一次已核实的 media 报告。保留旧编号。实际落盘在影片根维护 .slate-media.json，写入前按输出身份预留编号。中断后重跑同一批，旧映射与文件有差异时先对账。旧项目只有同名同内容文件还需查原始分配。历史目录有本批之外的 MP4 而缺少对应分配时停下核实。相同字节但不同任务仍分开保留来源和成本。批量开拍额外合并本批报价及其他必要预留。各包务必使用同一核对时点，remaining 以完整 scope 为键。

## 项目与统计

- **init** 仅供新片。把输入放在获准的父目录。给 project、series、film、folder（新子目录名）。可给 directories、roles、unit、limit。默认仅建 assets、gen、finish，规划 script 和 prompt。可增 production、character assets、location assets、prop assets、asset lead、edit、sound。先读预览报告，核对分工和范围，再在授权下加 --apply。创建入口、空资产索引、未确认预算和离线看板。已有同名目录一律停，失败先盘点已写项。只生成分工草案，不实际建组。使用 Framewright 前按[协调规范](coordination.md)补齐交接。
- **metrics** 给同一版本的 gus、tasks、budget、takes 及可选 edit。每条 take 另给实际 request、resource、round（从 1 起）。按来源核实全部请求和结果后才给 coverage_confirmed 真值。按已知扣费减退款计算模型净额。每 GU 请求数按请求计，多输出任务只算一次。首轮采用率以有首轮产出的 GU 为分母，分子是其中至少一个首轮 take 获选的 GU 数。选用不明留空。入剪占比用出现于已启用轨道和片段的不同 take 数除以完整样本 take 总数。每秒成本按受核时间线长度和实际净额计算。任务可附 model 及有 reason_source 的 rework（technical、creative、pickup 或 unknown），仅汇总已记录分类。
- **compare** 仅在明确的样本范围内使用。父目录输入给 project、films，每项是含独立 project 和 folder 的 metrics 输入。文件引用从输入目录解析，片内媒体路径相对于各自 folder。报告逐片保留单位及未知数，不跨币种合计。不追溯处理已收官项目。

### 最小只读样例

```json
{
  "project": "sample/v1",
  "stage": "planning",
  "holds": ["示范镜头待看"],
  "assets": [],
  "gus": [{"id":"GU01","refs":[]},{"id":"GU02","refs":[],"after":["GU01"]}],
  "board": "review-01.html"
}
```

对同一个输入运行 state 查状态，board 生成只读看板。例中保留导演停点，两条命令都返回 REVIEW。实际项目没有引用证据时不可用空清单填补。
