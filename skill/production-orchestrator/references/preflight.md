# Slatewright 开拍前核对

先查当前委托。全片估算区分首轮、预期总额及不确定性。每场挑最能检验空间、表演、摄影的示范 GU 先拍，导演确认实际表现、朝向、站位、摄影和道具状态后复核依赖，再扩大范围。新的有效明确指示优先。

## 三份证据

1. 从批准依据独立列出本次必需场景、人物、道具、文字限定与禁用项。先按镜号和可见方向核实用途，再核实同一 GU 的顺序。一个角色可以在不同图中承担不同用途。例外只替换明确批准的镜号、Take 和位置。获准等构图副本用其自身内容标识并保留母版关系。
2. 从正式编译件读目标模型、参数、完整提示词与材料角色。手持等硬要求查目标与具体镜头动作。把角色与图序对应，不能因词内节点自洽就认为足够。
3. 从真实待提交对象独立回读画布、模型精确 ID、参数、节点顺序与内容版本。实际提示词与编译件比较前还原可证实的节点占位。无法核实就列未知。禁止用计划或同一对象的副本填充实况。

关键证据不全、错模型、漏挂图、超限或在途不明时，停止全片所有尚未提交的付费动作。保留已提交任务、回执与原片，继续已授权免费核查。查清状态、导演确认恢复、重新核对受影响依赖与报价后再考虑提交。禁止自动降级。超时按原请求查回，不盲重发。重复硬伤或疑似越轴、表演与遮挡问题交导演，明确硬伤也只在已有重拍授权和余量内处理。执行错误先停。实际提交后要核对任务输入和实扣。

## 执行前最后一步

单包、批量或看板结果不替代[联合复核](daily.md#联合复核)。每批及重试都要用最新记录生成 dispatch 预览，再以同一回执当场重查。只有 RECHECKED 能证明本次离线证据仍然一致。缺失或冲突时保留原任务、停新增付费。真实上机操作另核授权和实时对象。

## 离线工具

从当前来源自动整理输入，不要求导演填表。用 python3 -B scripts/preflight.py 从标准输入读单个 JSON。退出 1 或任何错误均按 HOLD 处理。OFFLINE_MATCH 仅说明快照相符，can_submit 永远为 false。工具不读取平台、不锁定任务、不验证来源真伪，也不能代替付费授权。任何改动后重读所有证据。无真实回读时不得将测试结论当成实际放行。

- approved、compiled、readback 各含不同的 source 出处和 payload。payload 含 scope（作品、版本、GU、Take）、project、model、mode、ratio、resolution、seconds、count、sound（布尔）、prompt_sha256（批准的完整规范化文本及两处独立比较值）、images 与 text。
- images 按顺序列 role（含镜号、用途或时段的唯一标识）、node、content（核实的版本或散列）。text 列只许文字的角色。forbidden 列禁用的角色、节点或内容标识，包括已知衍生件。顺序、用法、视角和限制先由人或适配器核实。
- control 含同一 scope、本次 request、已发请求标识列表 prior、state（仅 new 或 resuming 可比对）、director_resume（恢复时须含导演确认出处）、dependencies 和 current（依赖已确认、证据与报价仍有效的布尔值）。暂停或超时期间保留原状态，不能靠换请求号恢复。
- budget 以同一单位的非负整数表示 limit、charged、refunded、pending、needed（其余必需费用）、quote（本次总报价），另含 paid_ok（本次范围已有付费许可）、confirmed（预算与报价均已核实）两个布尔值。预算上限不代替权限。

## 能证明什么

- **历史回查**。已完成任务可用 LibTV 的 read_node、get_model 和 task_status 只读核对。按实际返回检查 node.data.params 下的 model、settings、count、imageList[].nodeId、imageListOrder、mixedListOrder、prompt，以及 node.data.resourceIds、taskInfo.taskId 和 mediaPersistence.nodes[].bindingStatus。按任务 ID 对照 task_status 的 task_id 与 artifacts[].node_key、resource_id。节点存在不等于资源已绑定。模型目录只解释精确 ID，不能证明任务采用了它。结果图也不能反推输入版本或实扣。
- **待发回读**。尚未证实能独立获取当前待发对象及有效报价。历史记录、计划、已完成任务和改名的副本均不能填补这个缺口。缺少证据时保留 HOLD。禁止用无费用假设试发。
- **强制拦截**。尚未证实能约束全部提交路径，也未证明比对对象与实际提交对象不可替换。本工具没有执行权限、持久锁或防并发能力。OFFLINE_MATCH 永远只说明离线字段一致，禁止将它接成自动提交信号。人工伪造的来源、遗漏的记录和画面语义无法靠 JSON 鉴真。

## 加严回放

新演练用 `python3 -B scripts/preflight.py --strict < snapshot.json`，或 `check(data, strict=True)`。旧方式保留原三项返回且仅做基础比对。含 audit 时自动启用加严检查。按现有决定、正式编译和模拟记录分别构造，禁止让导演手填。无法证明当下实况时只做标为模拟的演练，不能把未知项编成已知。旧输入不含 audit 时严格模式返回 HOLD。

在基础输入上增加下列内容。所有字段均须出现，除非注明可选。

- 三条记录各增加 identity（对象，含 id、version、variant）、prompt（完整文本）、mapping（与 images 同序的 role、shot、time、view 对象列表）。每个 payload.model 都须是精确 ID。文本按 UTF-8 计算 SHA-256，摄影与表演语义仍由 Framewright 对照分镜。readback 另含 request、unit 和总报价 quote，模拟来源用 mock、simulation 或 fixture，可跟短横线和编号。三份来源独立。真实回查另存，不可借此接口声明待发实况。
- audit.kind 固定为 simulation，audit.scope 与本次范围一致，格式为 作品/版本/场次/GU/Take。audit.model 是独立的批准模型身份，字段同 identity。audit.storyboard 是批准分镜逐项清单，每项含 role、shot、time、view、use、node、content。use 取 image、text 或 forbidden，后两种 node、content 均为 null。禁用节点、内容及衍生件仍列在顶层 forbidden。批准副本只在指定范围以实际副本标识列入，另存母版关系。全部记录都要独立对照这张清单。
- 画布使用 `{{Image N}}` 时按实际图序和批准用途提供可选 audit.slots。例如 [2,5] 表示第一张对应原稿 @Image 2，第二张对应 @Image 5。不能按原稿编号猜实际图序。readback.prompt 保留原占位，摘要按批准映射还原后计算。映射不明、混合媒体顺序无法证明时停下。
- audit.scene 含 id、gu、demo（本场示范 GU）、result（场次/示范 GU/Take）、approval（导演确认实片出处）、baseline（blocking、eyeline、props、camera 四项）、reviewed（按基准复核后的本次 scope）。示范单元单次一条，首拍后四项可为 null。依赖单元需有同版本示范结果历史和四项基准。不能把提案当成确认。
- audit.unit、forecast（含本次费用的项目预计总额）、remaining（其余未提交必需 scope 到费用的映射，合计等于 needed）。不得重复计入已发或本次。预计总额至少覆盖净实扣、在途、本次和剩余必需费用。超限即停，汇报已付、待结、预留、余量和差额。未知报价不用 0 填充。
- audit.history 覆盖全片。submitted 把 control.prior 每个已发请求映射到 scope，同 Take 换请求号仍阻塞。unresolved 是未决问题数组，包括超时、计费不明和其他单元关键缺口。paused、resume_for、rechecked 平时为 null。恢复时依次给出暂停事件 ID、导演同意恢复的事件 ID 和重新核验的当前请求号，另带 control.director_resume 出处和 resuming 状态。不能删除历史伪装成 new。超时后 先查回任务、输入、输出和实际流水，未决清空后才可重核。

## 开始写视频初稿之前

最先接到指令的岗位负责登记。初次登记时立即将适用于本版本的导演原话放入项目版本根目录 director.txt。沿用已有的真实指令，不向导演索要 JSON。仅取相关原话，保留否定、例外、镜号与范围，不拿生成稿倒填。登记数据与平台提示词分开保存在本机。没有原话就停止。工具不会自行读取聊天记录。

项目启动时登记一次，每个初稿、改稿和重拍的独立目录各派生一次。以下命令在本工具目录执行，需要同级安装的 Framewright 5.5 或更新的兼容版本。开发时可传可信的 --validator 路径。

~~~sh
python3 -B scripts/preflight.py register PROJECT_DIR --project film/v1
python3 -B scripts/preflight.py prepare PROJECT_DIR/TAKE_DIR --scope film/v1/S1/G1/T1
~~~

明确要求明显手持时无需写模式，程序从原话识别并登记 visible。没有强手持要求时，核实原话后显式传 --mode none。遇到未覆盖的明确说法可以正向指定 --mode visible。不要把未知填成 none。只有原话明确限定特定 GU 时才使用 --mode scoped 并传 --units。写“仅 G1 明显手持”时，局部表可为 {"S1/G1":{"handheld":"all"}}。

全片明显手持时，固定例外用登记命令的 --units 文件。例如导演说“全片明显手持，G1 的 02 镜固定机位”，则写 {"S1/G1":{"fixed":{"02":"G1 的 02 镜固定机位"}}}。其他镜头和其他 GU 继续继承。逐镜 holds、must 也放在对应单元内。保存文件后程序重读原话及摘要。原话变更先核对适用范围，改动登记时传 --previous 加旧文件摘要，保留历史版本。旧的 direction.json 随即失效。不得将换版、接续或引用他组收据当成授权。

prepare 返回的 direction_sha256 直接进入批准分镜。必须使用实际 Take 的五段 scope。缺少新编译器回执、旧版空摘要、套用其他目录或改写约束均返回 HOLD。入口只核对提供的证据，未送入系统的原话无法靠本地文件证明。

## 当前镜头反馈

谁收到，谁登记。Framewright 与 Slatewright 共用同一套记录。接到“这条手持再明显一点”这样的明确指令时，先在当前可编辑稿上运行 note，再改稿。不要让导演回另一个对话，不要把推断出的镜号塞进原话。

~~~sh
printf '%s\n' '这条手持再明显一点' | python3 -B scripts/preflight.py note TAKE_DIR --scope film/v1/S1/G1/T1
~~~

经办人从当前工作记录取五段范围。程序优先核对当前 trace.json 和 board.json 的 active_shot_id，也可识别唯一镜头。多镜稿中若对话已明确选中一镜，经办人可以从当前分镜取出该镜的实际 ID 并传 --focus。未确定时只用动作或画面区分，不要求报编号。切换稿件后重新定位。不要从列表顺序猜镜头。变更原有固定机位、语义不清、范围冲突或稿件过期时先核对。讨论或举例不触发登记。

命令从标准输入读取原话，追加到 director.txt 末尾，另记范围，更新 director-brief.json 和当前稿 direction.json。全片登记有变化时编辑原文的基础部分，保留末尾局部原话。其他 GU 保持原要求。同一 GU 其他稿件重新 prepare，改稿后重验，按既有授权流程更新分镜摘要。不直接改批准稿、冻结工程或平台对象。全片要求与其他类型调整仍走 register 和逐镜表。

## 视频交接文件检查

Framewright 视频交接必须走文件检查。旧 stdin 和 --strict 仅作历史回放。统筹从现有记录生成以下材料，复用未变数据，不让导演重抄。用具备 PyYAML 的 Python 先检查依赖，再运行。安装版自动找同级 Framewright。开发时只从命令行传可信的 --validator 路径。

```sh
python3 -c "import yaml"
python3 -B scripts/preflight.py --package TAKE_DIR --pin APPROVED_BOARD_SHA256
```

一个 Take 目录保留以下来源。JSON 使用 UTF-8，对文件原字节计算 SHA-256。批准记录单独保存 board.json 摘要。换稿或重新批准时重新核对差异，不能临时用待检文件自己给自己签字。

- plan.json 沿用 Framewright 的 --slate-plan。prompt_video.txt 与 trace.json 直接交给真实 video-prompt --source-review 进程。镜号使用 trace.prompt_shots 的键。所有视频草稿必须带本目录派生的 direction.json。
- board.json 包含 plan_sha256、direction_sha256（必填，禁止 null）、model、storyboard（同上文 audit）、shots、assets、superseded。独立从批准分镜取得逐镜需求。例如 `"shots":{"01":{"cast":["01.actor"],"place":["01.room"],"props":[]}}`。每类必须显式出现，空数组表示确无该类要求。每个用途使用独立角色名，文字限定也列入，禁用项除外。图片角色逐一提供 `"assets":{"01.room":{"path":"room.png","sha256":"…"}}`，路径相对本目录或使用本机绝对路径。superseded 列出已废弃的角色、节点、内容 ID 或文件摘要。当前选图变更要更新批准记录，撤回旧 pin。检查前先确认使用的是最新记录。
- ledger.json 使用上文 control、budget 和 audit 内的 remaining、forecast、unit、scene、history，加 retry。首次为 null。同版本同场同 GU 再拍，必须列 reviewed（该组全部已发 scope）、missing（缺的动作或事实）、edit_alternative（现有镜头和声音为何不能解决）、change（本次改变）、decision（决策依据）。完整核对前不发新任务。
- readback.json 保留独立采集的待发记录，使用上文 readback 的字段，去掉 mapping 与 payload.prompt_sha256，后者由程序计算。source 为 capture/加采集记录 ID，另加 captured、expires 两个 Unix 秒整数，必要时加 slots。不能证明报价有效期或拿不到待发对象就 HOLD。采集层需自行核实真实来源、模型版本和节点对应文件，不可把计划改名充当采集结果。
- 成功只返回 FILE_MATCH、请求和证据摘要等短字段。工具不鉴别人工伪造、并发修改或平台实况，不保存跨进程锁。提交前须在授权范围内复核当前对象及未决事项，任何变化都重新跑。所有结果均为 can_submit=false。缺文件、过期、编译失败、漏图、依赖异常或超支返回非零，按全片暂停规则处理。
