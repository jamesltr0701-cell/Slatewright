# 资产探索与 Midjourney 参数

用于人物、道具和空间资产的视觉探索。到具体外观设计时主动给出下列两部分。仅接管、核对状态或归档时沿用本轮交付。导演指定其他工具或格式时按当前指示。

## 交付格式

- **MJ 主 Prompt**。每个方向一条可单独复制的英文主文，默认无参数。只保留资产主体和当前确需探索的可见特征，例如轮廓、材料、发型或空间结构。只想探索一位东亚女生时，`an East Asian girl` 就够了。不写不可见的背景故事。已指定人物卡、肖像或场景与道具的观看方向时，保留必要的版式、空间关系和可见线索。旧版参数不外推到新模型。
- **可选参数**。按目标挑少量有用途的参数，分别写可复制的后缀、预期效果和必要的版本或平台条件。更完整的选项可从下表查。需要做对照时先跑原词作基准，再单独加一项。另给带参数的试验版时，保留独立的主 Prompt，把选中的参数放在试验版末尾。

例如造型还很开放时，主 Prompt 给 `an East Asian girl`。参数可单列 `--c 15` 看同一批的造型差异，或在支持的版本用 `--exp 5` 看美学和细节变化。保留用户当前选择的模型与个人化设置。版本未知时先交短 Prompt，并标明各建议的适用条件。

## 参数选择

以下数值是可分别试的起点。参数置于文本末尾，以空格分隔。按用户实际使用的模型和平台核对官方支持。版本对照与功能专页有出入时，查看该功能的最新说明或更新公告。 [官方参数列表](https://docs.midjourney.com/hc/en-us/articles/32859204029709-Parameter-List) · [官方版本对照](https://docs.midjourney.com/hc/en-us/articles/32199405667853-Version)

| 想看什么 | 参数与尝试方式 |
| --- | --- |
| 看一批更不同的造型 | `--chaos`／`--c` 增加同批差异，可试 `--c 15` 或 `--c 30`。 |
| 调整模型的艺术发挥 | `--stylize`／`--s`，例如分别试 `--s 50` 和 `--s 250`。低值更贴近字面，高值留更多发挥空间。 |
| 减少默认造型风格 | `--raw` 单独跑一组，观察主体是否更贴近描述。 |
| 尝试更怪异的设计 | `--weird`／`--w`，可从 `--w 100` 尝试。大幅增加时可改变整体造型。 |
| 探索实验性美学和细节 | `--exp`，官方版本表列 V7、V8.1、V8.2 支持。V7 发布范围为 0–100，默认 0。先分别试 `--exp 5`、`--exp 10`，再视结果试 `--exp 25`。官方还列了 50 和 100，高值可能减弱对文字的遵循，并压过 `--s` 或 `--p` 的影响。 [官方 `--exp` 公告](https://www.midjourney.com/updates/v7-update-editor-and-exp) |
| 比较单项变化 | `--seed` 可固定随机起点来做同模型的对照，例如 `--seed 12345`。同一 seed 不锁角色身份。 |
| 调整图幅或排除明确元素 | `--aspect`／`--ar` 用于比例，例如空间探索时 `--ar 3:2`。`--no` 用于明确需要排除的可见元素。 |
| 借参考图的内容或构图 | 使用 Image Prompt，再按对应模型核对 `--iw`（Image Weight）。这个参数需要实际的图像提示。 |
| 探索参考图的视觉风格 | `--sref` 加真实参考图或风格码，`--sw` 调整风格参考强度，`--sv` 在兼容版本中选择风格参考算法。可用 `--sref random` 探索随机风格，先核对模型支持。 [官方 Style Reference](https://docs.midjourney.com/hc/en-us/articles/32180011136653-Style-Reference) |
| 用已选个人风格 | `--profile`／`--p` 选用用户实际的 Personalization profile 或 Moodboard。启用中的个人化也会影响无参数的基准。 |
| 参考某个已定角色或物体 | V7 使用 Omni Reference（`--oref`、`--ow`）。V8.1／V8.2 用 Edit Model，网页挂载参考，Discord 可用 `--edit` 加真实参考图链接。 [官方 Edit Model](https://docs.midjourney.com/hc/en-us/articles/48495453462797-Edit-Model) |
| 对比模型本身 | `--version`／`--v` 或 `--niji`。仅在需要对比模型时建议明确的版本切换。 |
| 快速看更多草稿 | `--draft`。V7 有普通 Draft。V8.1／V8.2 的 Draft 为网页端功能，一次出 24 张低分辨率图，Discord 暂不支持该模式。 [官方 Draft 专页](https://docs.midjourney.com/hc/en-us/articles/35577175650957-Draft-Conversational-Modes) |
| 调整质量或输出分辨率 | `--quality`／`--q` 在 V6／V7 可用，值随版本变化。V8.1／V8.2 支持 `--sd`／`--hd` 选择分辨率，版本表未列 `--q` 支持。需要细看或交付时再考虑这些设置。 [官方版本对照](https://docs.midjourney.com/hc/en-us/articles/32199405667853-Version) |
| 探索连续纹理 | `--tile` 用于可平铺的面料、墙面等材质。V8.1／V8.2 的 Edit Model 不兼容 `--tile`。 [官方 Edit Model](https://docs.midjourney.com/hc/en-us/articles/48495453462797-Edit-Model) |

官方列表还收录批量重复（`--repeat`／`--r`）、速度（`--fast`、`--relax`、`--turbo`）、可见性（`--public`、`--stealth`）、视频（`--video`、`--motion`、`--loop`、`--end`、`--bs`）和旧版入口。按实际需求查阅。这里交付文本和试验建议，生成和设置由实际任务的授权决定。 [官方完整参数列表](https://docs.midjourney.com/hc/en-us/articles/32859204029709-Parameter-List)
