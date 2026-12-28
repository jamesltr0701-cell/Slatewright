# Slatewright 本地制作看板

从已授权的项目记录汇总，只选择可以给导演看的字段。输入是一次性快照，不增加导演填表或审批。打开 HTML 即可查看，断网可用。项目入口仍是事实来源。请在对话或语音里作决定。

从安装目录运行 `python3 -B scripts/dashboard.py INPUT.json OUTPUT.html`。输出到已有目录中的**新**文件，不覆盖旧版。最小输入可用 `{"project":"末班车","gus":[{"id":"GU01"}]}`。可选字段见下例。

```json
{
  "project":"末班车", "scene":"02", "progress":"示范 GU 待看",
  "checked_at":"2026-01-01 12:00 +08:00",
  "blockers":["反向图未核实"], "next_decision":"确认视线和调度",
  "budget":{"limit":1000,"estimated":830,"actual":null,"reserved":300,"unit":"积分"},
  "assets":[{"id":"A01","name":"站台","path":"boards/platform.jpg","source":"选图记录 02",
             "status":"已批准","version":"v2","restrictions":"限第二场"}],
  "gus":[{"id":"GU01","scene":"02","storyboard":"她停下脚步，望向检票口。",
          "prompt":"Locked wide shot.","source":"编译稿 v2","model":"示例普通版",
          "checks":["时长已核对","费用未知"],"estimated":200,"actual":null,
          "refs":[{"id":"A01","bound":true,"node":"slot-a","source":"完成任务回查"}],
          "takes":[{"id":"T01","path":"rushes/a.mp4"},{"id":"T02","path":"rushes/b.mp4"}]}]
}
```

- 素材每个版本独立 ID，GU 和同一 GU 的 Take 各用不重复的字符串 ID。按实际顺序填 refs，重复使用一张图可重复列出。明确已核才写 bound 为 true，明确缺失为 false。只有计划时只列 ID，并在 checks 注明尚无实况。回查仅证明当时记录，不能给待发任务背书。节点和证据可填简短定位。点资产下的 GU 跳到对应镜头。
- 费用按同一单位，估算、已实扣、预留分开。未知用 null 或省略，不能用 0 代替。预算不自动相加，也不从 Take 数推算实付。blockers 未提供时未知，明确核实无阻塞才填空数组。可按 GU 覆盖 checked_at。文字字段用字符串或字符串列表。
- 使用本地绝对路径或相对 JSON 文件的路径。支持常见图片、MP4、MOV、WebM 和 M4V，实际解码取决于浏览器。视频可分别播放、拖动或打开原片。浏览器不支持编码时由本机播放器打开。引用原文件，不复制媒体，不写回，移动素材后需重建。页面含本地路径和可见正文，仅供本机。避免加入签名 URL、凭据、导演私人资料或尚未交换的审美意见，外传另核授权与可用性。
- 先保留 AI 独立意见与审看覆盖，导演先看原片。看板只展示技术核对，不将审美判断混入 checks 或来源。交给 Cutwright 按可用区间和时间基准审片，对照导演最终时间线，区分原片、区间采用、资产批准、导出和发布。收官分别复盘作品与流程，数据注明依据，未经导演确认不写长期偏好。

## 收官进度

按[正式收官](closeout.md)的当前记录，可选增加顶层 closeout 对象。status 为当前步骤，restore 写实际恢复比对结果，recovery 只给相对复剪入口，pending 列未决事项，cleanup 仅填已回读结果，memory 仅显示同步状态。缺项保持未知。禁止把私人记录、授权、凭据或清理指令写入看板。网页只读。

```json
{"project":"末班车","gus":[],"closeout":{"status":"待验收","restore":"已导入，声音待比对","recovery":"finish/edit.drp","pending":["核对尾卡淡出"],"cleanup":"未开始","memory":"待核授权"}}
```
