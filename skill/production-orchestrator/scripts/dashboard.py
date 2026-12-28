"""Build a local read-only Slatewright snapshot. Standard library, no network or JS."""
import argparse
from html import escape
import json
import math
from pathlib import Path
import re

UNKNOWN = '<span class="unknown">未知</span>'
STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f6f4ee;color:#202823;font:16px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;overflow-wrap:anywhere}
main,nav{width:min(1180px,92%);margin:auto}header{border-bottom:1px solid #cecfc5;background:#fffef8}
nav,.line,footer{display:flex;gap:12px 24px;flex-wrap:wrap;align-items:center}nav{padding:16px 0;font-size:14px}
nav strong{margin-right:auto;letter-spacing:.14em;font-size:16px}nav strong:before{content:"";display:inline-block;background:repeating-linear-gradient(-60deg,#194d41 0 5px,transparent 5px 8px);width:27px;height:13px;margin-right:10px}
a{color:#175747;text-underline-offset:4px}a:hover{color:#963e15}
section,article{margin:30px 0 42px;scroll-margin-top:14px}
.line{justify-content:space-between}small,.tag,dt,summary,footer{font-size:13px;color:#51615b}
small,.tag{letter-spacing:.06em;font-variant-numeric:tabular-nums}
h1,h2,h3,p,dl,dd,figure{margin:0}h1{font-size:clamp(29px,4vw,51px);letter-spacing:-.035em;margin:6px 0 10px}
h2{font-size:22px}h3{font-size:18px}section>h2,.rule{border-bottom:1px solid #83918a;padding-bottom:8px;margin-bottom:16px}
.tag{background:#dce7de;color:#194d41;padding:4px 10px;border-radius:4px}
.grid,.facts,.refs,.cash,.takes{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr))}
.grid{grid-template-columns:repeat(auto-fill,minmax(min(100%,260px),1fr))}
.cash{gap:12px;grid-template-columns:repeat(auto-fit,minmax(min(100%,125px),1fr));padding:17px 0;border-bottom:1px solid #cecfc5}
.cash dd{font-size:21px;font-weight:600;font-variant-numeric:tabular-nums}
.panel,article{background:#fffefb;border:1px solid #d4d5ca;border-radius:10px;padding:20px}
.panel,.refs,.takes,.facts{margin-top:14px}
.panel{border-left:4px solid #bd642f;display:grid;grid-template-columns:1fr 1fr;gap:12px}
.panel dt{color:#954318}.panel dd{font-size:18px;font-weight:550}
.unknown{color:#746f63;font-weight:400;font-size:14px}
.grid figure{background:#fffefb;border:1px solid #d4d5ca;border-radius:9px;overflow:hidden}
figcaption{padding:12px 15px}figcaption p,figcaption dd{font-size:14px}figcaption dt{margin-top:6px}
img,video,.missing{display:block;width:100%;object-fit:contain;background:#19241f;border-radius:6px}
img,.missing{height:198px}.grid img,.grid .missing{border-radius:0}
.missing{background:repeating-linear-gradient(135deg,#e8e8df,#e8e8df 2px,#efefe9 2px,#efefe9 8px);display:grid;place-items:center;color:#535b55;font-size:14px}
.refs{grid-template-columns:repeat(auto-fill,minmax(min(100%,155px),1fr));gap:12px}.refs img,.refs .missing{height:118px}.refs figcaption{padding:6px 0;font-size:13px}
.takes{grid-template-columns:repeat(2,minmax(0,1fr))}.takes video{height:clamp(230px,30vw,440px)}.takes figure:only-child{grid-column:1/-1}
details{margin-top:14px;padding:12px 0;border-block:1px solid #d9dbd0}summary{cursor:pointer;color:#175747}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;font-size:14px}
.jump{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.jump a{font-size:14px;background:#fffefa;border:1px solid #c8d2c9;border-radius:4px;padding:4px 10px;text-decoration:none}
footer{padding:20px 0 36px;border-top:1px solid #cecfc5}article>h3{margin-top:22px}
@media(max-width:650px){.panel,.takes{grid-template-columns:1fr}article,.panel{padding:14px}.refs{grid-template-columns:repeat(2,minmax(0,1fr))}nav{gap:10px}nav strong{width:100%}.cash{grid-template-columns:1fr 1fr}.line{gap:6px}.takes video{height:320px}}
"""

def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate JSON key")
    return dict(pairs)


def shown(value):
    if isinstance(value, list):
        return "<br>".join(shown(x) for x in value) or UNKNOWN
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        return UNKNOWN
    text = str(value).strip()
    if not text or text.lower() in ("unknown", "null", "n/a", "未知"):
        return UNKNOWN
    # Never embed remote addresses or signed links from notes or prompts.
    return escape(re.sub(r"(?i)(?:[a-z][\w+.-]*://|//)\S+", "[地址已隐藏]", text))


def amount(value, unit):
    if type(value) in (int, float) and value >= 0 and (type(value) is int or math.isfinite(value)):
        return f"{value:,} " + (shown(unit) if unit else "（单位未知）")
    return UNKNOWN if not isinstance(value, str) else shown(value)


def field(title, html):
    return f"<div><dt>{title}</dt><dd>{html}</dd></div>"


def entries(rows):
    if not isinstance(rows, list):
        raise ValueError("expected an array")
    result = {}
    for row in rows:
        key = row.get("id") if isinstance(row, dict) else None
        if not isinstance(key, str) or not key.strip() or key != key.strip() or key in result:
            raise ValueError("missing or duplicate id")
        result[key] = row
    return result


def media(base, row, video=False):
    path = row.get("path")
    missing = '<div class="missing">本地文件未知或不可用</div>'
    if not isinstance(path, str) or not path or re.search(r"[:\\\x00]|^//", path):
        return missing
    allowed = (".mp4", ".m4v", ".webm", ".mov") if video else (".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif")
    try:
        file = (base / path).resolve(strict=True)
        if file.suffix.lower() not in allowed or not file.is_file():
            return missing
    except (OSError, RuntimeError, ValueError):
        return missing
    uri = escape(file.as_uri())
    if video:
        return (f'<video controls playsinline preload="none" src="{uri}"></video>'
                f'<a href="{uri}">打开本地原片</a>')
    return f'<a href="{uri}"><img loading="lazy" src="{uri}" alt="{shown(row.get("id"))}"></a>'


def render(data, base):
    if not isinstance(data, dict) or not isinstance(data.get("project"), str) or not data["project"].strip():
        raise ValueError("project required")
    gus = entries(data.get("gus"))
    assets = entries(data.get("assets", []))
    budget = data.get("budget", {})
    if not isinstance(budget, dict):
        raise ValueError("expected budget object")
    unit = budget.get("unit")
    links, cards, uses = [], [], {key: [] for key in assets}
    for index, (key, gu) in enumerate(gus.items(), 1):
        link = f'<a href="#gu{index}">{shown(key)}</a>'
        links.append(link)
        refs = []
        if gu.get("refs") is not None and not isinstance(gu["refs"], list):
            raise ValueError("expected refs array")
        for pos, ref in enumerate(gu.get("refs") or [], 1):
            if isinstance(ref, str):
                ref = {"id": ref}
            if not isinstance(ref, dict) or not isinstance(ref.get("id"), str):
                raise ValueError("expected reference id")
            rid = ref["id"]
            asset = assets.get(rid, {})
            state = "挂载未知"
            if ref.get("bound") is False:
                state = "未挂载"
            elif ref.get("bound") is True and asset:
                state = "记录已挂载"
            if asset:
                uses[rid].append(f'{link} · {pos:02} {state}')
            refs.append(f'<figure>{media(base,asset)}<figcaption>{pos:02} · {shown(rid)}<br>{state}'
                        f'<br>节点 {shown(ref.get("node"))} · 依据 {shown(ref.get("source"))}</figcaption></figure>')
        takes = [f'<figure><h3>{shown(tid)}</h3>{media(base,t,True)}</figure>'
                 for tid,t in entries(gu.get("takes") or []).items()]
        facts = field("模型",shown(gu.get("model"))) + field("技术核对",shown(gu.get("checks")))
        facts += field("预估 / 实付",amount(gu.get("estimated"),unit)+" / "+amount(gu.get("actual"),unit))
        cards.append(f"""<article id="gu{index}"><div class="line rule"><h2>{shown(key)}</h2>
        <small>场次 {shown(gu.get('scene'))} · 核对 {shown(gu.get('checked_at', data.get('checked_at')))}</small>
        <a href="#units">返回目录 ↑</a></div><dl class="facts">{facts}</dl>
        <h3>文字分镜</h3><pre>{shown(gu.get('storyboard'))}</pre>
        <details><summary>查看 Prompt 与依据</summary><pre>{shown(gu.get('prompt'))}</pre>
        <small>来源 {shown(gu.get('source'))}</small></details>
        <h3>参考图</h3><small>输入顺序 · 挂载以快照记录为准</small><div class="refs">{''.join(refs) or UNKNOWN}</div>
        <h3>原片对比</h3><div class="takes">{''.join(takes) or UNKNOWN}</div></article>""")
    gallery = []
    for key, a in assets.items():
        info = field("版本 / 状态",shown(a.get("version")) + " · " + shown(a.get("status")))
        info += field("来源",shown(a.get("source"))) + field("使用限制",shown(a.get("restrictions")))
        info += field("引用 / 挂载记录","<br>".join(uses[key]) or UNKNOWN)
        gallery.append(f'<figure>{media(base,a)}<figcaption><h3>{shown(key)} · {shown(a.get("name"))}</h3>'
                       f'<dl>{info}</dl></figcaption></figure>')
    cash = "".join(field(title, amount(budget.get(k),unit)) for title,k in
                   [("预算上限","limit"),("预估","estimated"),("实付","actual"),("预留","reserved")])
    blocks = data.get("blockers")
    decisions = field("阻塞原因","已核对，无阻塞" if blocks == [] else shown(blocks))
    decisions += field("下一项导演决定",shown(data.get("next_decision")))
    project = shown(data["project"])
    closeout = ""
    if "closeout" in data:
        row = data["closeout"]
        if not isinstance(row, dict):
            raise ValueError("expected closeout snapshot")
        parts = [field(label,shown(row.get(key))) for key,label in (
            ("status","收官进度"),("restore","恢复验收"),("recovery","复剪入口"),
            ("pending","未解决事项"),("cleanup","清理回读"),("memory","私人记录同步"))]
        closeout = '<section id="closeout"><h2>正式收官</h2><dl class="facts">' + "".join(parts) + "</dl></section>"
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src file:; media-src file:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Slatewright · 本地制作看板</title><style>{STYLE}</style>
<body id="top"><header><nav><strong>SLATEWRIGHT</strong><a href="#top">总览</a>
<a href="#assets">资产 {len(assets)}</a><a href="#units">拍摄单元 {len(gus)}</a></nav></header>
<main><section><div class="line"><span class="tag">本地快照 · 只读</span>
<small>核对时间 {shown(data.get('checked_at'))}</small></div><h1>{project}</h1>
<div class="line rule"><p>当前场次　{shown(data.get('scene'))}</p><p>进度　{shown(data.get('progress'))}</p></div>
<dl class="cash">{cash}</dl><small>预估与预留不计入实付 · 未连接平台流水</small>
<dl class="panel">{decisions}</dl></section>
{closeout}
<section id="assets"><h2>资产　<small>{len(assets):02} / ASSETS</small></h2>
<div class="grid">{''.join(gallery) or UNKNOWN}</div></section>
<section id="units"><h2>逐 GU 制作　<small>{len(gus):02} / TAKES</small></h2>
<div class="jump">{''.join(links) or UNKNOWN}</div>{''.join(cards)}</section>
<footer><a href="#top">回到总览 ↑</a>仅显示提供的记录。请在对话中确认决定。</footer></main></body></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != ".html":
            raise ValueError("output must be a new .html file")
        data = json.loads(args.input.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        page = render(data, args.input.resolve().parent)
        with args.output.open("x", encoding="utf-8") as dest:
            dest.write(page)
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
