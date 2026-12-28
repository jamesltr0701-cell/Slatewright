# 制作期间的本地工具

在 Skill 目录运行 `python3 -B scripts/slate.py state INPUT.json --report NEW.json`。把 state 换为下表命令。输入放在影片根，所有媒体和来源路径相对于该根，拒绝链接与越界。统筹从已有资料临时组装输入，完成后只在原入口增补事实。优先复用已有 JSON 字段，任一字段可写成 `{"$file":"records.json","keys":["current","assets"]}` 引用原记录，可加 sha256 锁定版本。keys 可省略，数组下标用整数。引用不可成环。纯文字决定由接令者先核实，脚本不猜批准意思。

输出只含计数及前三项异常。--report 指向新文件以保留全量明细，--previous 引用同根、同项目、同命令的上一份报告来压缩未变结果。即使无变化也要看状态。退出 0 表示所提供证据检查完，1 需复核，2 输入或执行异常。任何缺口都不能视为获批。结果始终 can_submit=false。只用私有目录，不填入下载凭据。已有证据按需重读，不能用缓存替代上机前的即时检查。写操作另需 --apply、record_status 为 open、holds 为空数组、authorized_action 等于命令、authority 为本次权限出处。仅传入经核实的本片记录。

| 命令 | INPUT 中的字段 |
| --- | --- |
| resume | project 为含版本的作品键。resume 为 [接续检查](project-status.md) 的数组，亦可直接传旧数组。分开解析每一项的状态、停点和接收事实 |
| changes | project、assets、gus。资产含 id、version、status、path、sha256。仅 approved 可用。GU 含 id、refs，后者逐个标注使用时的 id、version 和 sha256。after 可列上游 GU，stage 和 takes 可保留既有阶段及成果索引。按造型、场次或生效范围分别赋予资产 ID。变更沿明确引用传播，不删除已完成成果 |
| tasks | project、tasks、budget。见下文。只对账，不访问平台 |
| state | project、stage、holds 和已有的 resume、assets 与 gus、tasks 与 budget 组合。可带 mode、delivery、next、stop、owner、as_of。缺失模块为未知。摘要不直接发出新工作 |
| media | project、media 数组。每项为唯一 output（用项目、节点和资源定位）、gu（如 GU03）、order（按原生成顺序从 1 起，含保留号）、path、sha256。高清对应件另给 level 为 1080 gen、original 为原 output。只处理已下载 MP4。先预览，确认分配与原记录相符才 --apply |

任务按 request 唯一，含 gu、task_id、unit、status（pending、completed、failed 或 unknown）、charged、refunded、cost_source。在途另有 reserved 指尚未扣的占用。完成任务提供 node、真实 task_status 回读（task_id 与 artifacts 中的 node_key、resource_id）、files 按资源 ID 给 path 和 sha256。budget 给 unit、limit、confirmed 及 remaining（未提交必要任务请求号到金额，不能与在途重叠）。所有金额为同单位非负整数，未知填 null。按已扣、已退、在途和剩余必要预留算余量。来源矛盾先停，不重抽，不替代平台实况。

媒体按原序号落到 gen 和 1080 gen，保留已有前导零。复用同落点同内容，标出相同字节，不抹去不同任务的身份。FFmpeg 解码与 ffprobe 核对帧率、帧数、时长、比例和音轨，高清还要另核实际同源及首尾画面。存在批内冲突不开始复制。中途失败保留已成功项，查文件后用同一分配重跑。目录锁仅约束本命令，外部写入方仍须协调。其他格式、云端入库按[素材管理](media-management.md)操作。
