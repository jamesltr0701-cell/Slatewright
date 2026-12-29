# Slatewright

<p align="center"><img src="docs/assets/production-orchestrator-hero-banner.png" alt="Slatewright — 制片统筹与开拍核对" width="100%"></p>

[Wright Family](https://github.com/jamesltr0701-cell/Wright-Family/blob/main/README.zh-CN.md)　·　[English](README.md)

> 从上次停下的地方接着做。查清采用了哪一版、哪些工作可以继续，以及下一次需要导演决定什么。

## 试一场戏

```text
$production-orchestrator 核对第二镜获批的大堂、钥匙牌和实际挂图。缺图或者模型选错就告诉我，别提交。
```

[日常制作](skill/production-orchestrator/references/daily.md) 从已有记录接续，追踪变更影响，汇总任务与费用，批量核对原片。批量检查开拍文件，核实交接回执和实际入剪，生成本地看板。预览新片目录和分工，依据已核实记录统计制作成效。

[联合复核](skill/production-orchestrator/references/daily.md) 把停点、实扣、预留、在途请求与开拍包一起核对。预览后必须读取原回执再查一次。仅给出离线判断，不执行提交。

`v1.5.0` · Codex Skill · 源码可见

统筹先登记导演原话，每个视频初稿自动继承项目摄影要求。[文件核对](skill/production-orchestrator/references/preflight.md)联查批准分镜、素材版本、实际编译、待发记录和重试依据。工具不提交任务。

从选角到正式人物卡，统一交给 [Castwright](https://github.com/jamesltr0701-cell/Castwright)。勘景交给 [Scoutwright](https://github.com/jamesltr0701-cell/Scoutwright)，道具和机械交给 [Propwright](https://github.com/jamesltr0701-cell/Propwright)。三者均可独立使用。

导演想把一个近景里的外套换回上一版，全景不动。声音部门已经拿到了剪辑。Slatewright 会核对近景实际用了哪条素材，找出这次服装修改影响的镜头，让其他工作继续。

## 试一次

在 Codex 里打开影片原有的工作目录，先做一次只读核对。

```text
$production-orchestrator 接着做《末班车》。声音部门收到的是哪一版？
查一下第二场换外套的进度，全景和原声都保留。
只告诉我需要决定的事，先不发消息、不改文件。
```

例如，“声音部门已收到第三版。近景还穿着 B 版外套。剪辑已拿到替换素材，时间线上仍是旧镜头。全景保留，下一步请看新近景能否接上原来的剪点。”

## 第一次想拿到什么？

- **只收原片**。按场拿到原件和核验范围，到此停，不自动开剪。
- **独立首剪**。按约定先看整片。关键实图上传受阻时，全片暂停新增付费，继续已获准的免费准备。
- **修订导演版**。保留原时间线，在新版里试指定的节奏修改，其他表演选择单独交回。

中途可以随时换手。探索另一条表演前，先为剩余必拍内容留足费用。具体做法见[交付、核验与预算](skill/production-orchestrator/references/project-status.md)。

## 选择在哪一步参与

| 协作方式 | 导演审阅的时机 |
| --- | --- |
| Hands-on | 逐镜或逐项决定 |
| Collaborative | 按场次或批次集中审阅 |
| Automated | 关键取舍、首剪与终剪 |
| Delegated | 在约定范围内验收指定成果 |

同一部片可以分阶段切换。你可以自己选主角，把一处字幕修订委托出去。预算上限本身不授权付费，已有的待命要求继续有效。

## 跟进一次交接

- [接续项目](skill/production-orchestrator/references/project-status.md)时，先从原有记录核对范围、采用版本与对方回复。请求发出后可能仍在等接收。
- [安排岗位](skill/production-orchestrator/references/startup-brief.md)时，说清这次改什么、保留什么、做到哪里停。只有明确要求才新建对话。
- [管理素材](skill/production-orchestrator/references/media-management.md)时，按授权存入本地或 LibTV 素材库。分别记录文件已保存、导演已选用和剪辑已入片。

导演保留创作决定。镜头编译可交给 Framewright，审片与选段可交给 Cutwright，具体取决于当前环境。统筹在调用时核对项目进度，不在后台持续监控。

## 看一场戏

每场先拍示范 GU。导演看过实片，确认表演、站位、视线、道具和摄影后再扩大范围。[只读制作看板](skill/production-orchestrator/references/dashboard.md)列出待决定事项、参考图顺序、估算和实付记录。可并排播放本地原片，创作决定留在对话里。

```sh
python3 -B skill/production-orchestrator/scripts/dashboard.py snapshot.json review.html
python3 -B skill/production-orchestrator/scripts/preflight.py --strict < simulation.json
```

可回查已完成任务。当前待发实况与强制拦截均未验证。严格回放只接受模拟数据，离线结果不能授权付费。

## 正式收官

导演确认[正式收官](skill/production-orchestrator/references/closeout.md)后，锁定亲调版与交付要求，保留已确认的混音决定。先从归档盘用临时名导入重连工程，逐条对照时间线、素材池和实际声画。单次导出不会触发清理。

[Python 收官流程](skill/production-orchestrator/scripts/closeout_auto.py)在本地保存文件清单、字幕检查、逐帧差异和声音测量结果，只返回摘要，另附只读看板。媒体核对依赖 FFmpeg 和 ffprobe。操作 Resolve 和同步私人文字分别核实授权。

macOS 流程先预览清单，执行前再查卷标识、文件哈希和工程身份。只从本地工程管理器移除已验证的条目，最后将本片专用桌面目录移入废纸篓，不清空。看板显示恢复和清理进度。外发与投稿另行授权。

## 安装与核对

将完整的 [skill/production-orchestrator](skill/production-orchestrator) 文件夹复制到 `$CODEX_HOME/skills/`，通常是 `~/.codex/skills/`。保留参考文件和脚本的目录结构。已有同名安装时，先比较差异再决定是否替换。新开对话，输入 `$production-orchestrator`。

[Skill 正文](skill/production-orchestrator/SKILL.md)和参考指南使用中文。离线检查使用 Python 3。工程实操依赖本机 Resolve 脚本连接与 Cutwright。[开拍核对](skill/production-orchestrator/references/preflight.md)可离线检查三份证据，尚未接管实际平台提交。[交接检查](skill/production-orchestrator/scripts/check_resume.py)可离线比对提供的证据。[素材归档](skill/production-orchestrator/scripts/file_media.py)默认预览，指定 `--apply` 才执行复制。

[发布清单](release-manifest.json)列出 v1.5.0 快照中除清单自身外所有文件的 SHA-256。镜像使用虚构项目示例。制作文件和私人审阅记录留在各自项目中。

## 许可

© 2026 Tairan Li · Apache License 2.0 附 Commons Clause 1.0。详见 [LICENSE](LICENSE) 与 [NOTICE](NOTICE)。
