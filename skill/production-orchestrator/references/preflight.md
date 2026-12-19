# Slatewright 开拍前核对

先查当前委托。全片估算区分首轮、预期总额及不确定性。每场挑最能检验空间、表演、摄影的示范 GU 先拍，导演确认实际表现、朝向、站位、摄影和道具状态后复核依赖，再扩大范围。新的有效明确指示优先。

## 三份证据

1. 从批准依据独立列出本次必需场景、人物、道具、文字限定与禁用项。先按镜号和可见方向核实用途，再核实同一 GU 的顺序。一个角色可以在不同图中承担不同用途。例外只替换明确批准的镜号、Take 和位置。获准等构图副本用其自身内容标识并保留母版关系。
2. 从正式编译件读目标模型、参数、完整提示词与材料角色。手持等硬要求查目标与具体镜头动作。把角色与图序对应，不能因词内节点自洽就认为足够。
3. 从真实待提交对象独立回读画布、模型精确 ID、参数、节点顺序与内容版本。实际提示词与编译件比较前还原可证实的节点占位。无法核实就列未知。禁止用计划或同一对象的副本填充实况。

关键证据不全、错模型、漏挂图、超限或在途不明时，停止全片所有尚未提交的付费动作。保留已提交任务、回执与原片，继续已授权免费核查。查清状态、导演确认恢复、重新核对受影响依赖与报价后再考虑提交。禁止自动降级。超时按原请求查回，不盲重发。重复硬伤或疑似越轴、表演与遮挡问题交导演，明确硬伤也只在已有重拍授权和余量内处理。执行错误先停。实际提交后要核对任务输入和实扣。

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
