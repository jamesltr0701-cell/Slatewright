"""Bounded, local cross-role checks. No thread, timeline, platform or network writes."""
from pathlib import Path
import json
import time
from slate import changes, checksum, index, label, load, local, require, sha, state
from closeout import save_new
import dashboard
import package_gate


def packages(root,d,apply=False):
    entries=index(d["packages"],"scope")
    require(entries,"empty package batch")
    results={}
    validator=Path.home()/".codex/skills/framewright/scripts/validate_framewright.py"
    requests=set()
    expires=[]
    budgets=[]
    snapshots={}
    for scope,item in entries.items():
        try:
            target=local(root,item["path"])
            require(scope.startswith(d["project"]+"/") and len(scope.split("/"))==5,"scope outside version")
            files=[target/name for name in ("plan.json","board.json","trace.json","ledger.json",
                    "direction.json","readback.json","prompt_video.txt")]
            files.extend(local(target,x["path"]) for x in load(target/"board.json")["assets"].values())
            snapshots[scope]={path:checksum(path) for path in files}
            plan=load(target/"plan.json")
            require(plan["approved"]["payload"]["scope"]==scope,"incorrect package scope")
            readback=load(target/"readback.json")
            ledger=load(target/"ledger.json")
            result=package_gate.package(target,item["pin"],validator)
            require(result["request"] not in requests,"duplicate request")
            requests.add(result["request"])
            budgets.append((scope,ledger))
            expires.append((scope,readback["expires"]))
            require(load(target/"plan.json")==plan and load(target/"readback.json")==readback,"package changed")
            results[scope]=result
        except Exception as error:
            results[scope]=dict(status="HOLD",reasons=[str(error)[:160]],can_submit=False)
    for scope,files in snapshots.items():
        if any(checksum(path)!=value for path,value in files.items()):
            results[scope].update(status="HOLD",reasons=["changed during batch"])
    for scope,expiry in expires:
        if time.time()>=expiry:
            results[scope].update(status="HOLD",reasons=["expired during batch"])
    issues=[dict(scope=k,reasons=v["reasons"]) for k,v in results.items() if v["status"]!="FILE_MATCH"]
    matched=len(entries)-len(issues)
    if len(budgets)>1:
        facts=set()
        other={}
        quotes=0
        scopes={scope for scope,_ in budgets}
        for scope,ledger in budgets:
            b=ledger["budget"]
            facts.add((ledger["unit"],b["limit"],b["charged"],b["refunded"],b["pending"]))
            quotes+=b["quote"]
            for key,cost in ledger["remaining"].items():
                if key not in scopes:
                    require(other.get(key,cost)==cost,"inconsistent remaining cost")
                    other[key]=cost
        if len(facts)!=1:
            issues.append(dict(reason="different budget snapshots"))
        elif quotes+sum(other.values())>b["limit"]-b["charged"]+b["refunded"]-b["pending"]:
            issues.append(dict(reason="batch exceeds protected budget"))
    return dict(packages=len(entries),file_match=matched,paid_hold=bool(issues)),issues,results


def handoff(root,d,apply=False):
    _,issues,_=changes(root,d)
    h=d["handoff"]
    required=("scope","target","delivery","next","stop")
    require(all(label(h[k]) for k in required) and h["scope"].startswith(d["project"]+"/"),"invalid handoff")
    require(isinstance(d["holds"],list) and all(map(label,d["holds"])),"holds unknown")
    script=h["script"]
    require(local(root,script["path"]).stat().st_size and checksum(local(root,script["path"]))==script["sha256"] and label(script["version"]),"script differs")
    require(isinstance(h["required"],list) and set(h["required"])==set(index(d["assets"]))
            and len(h["required"])==len(d["assets"]),"check required asset coverage")
    package={k:h[k] for k in required}
    package.update(project=d["project"],script=script,assets=d["assets"],
                   gus=[{k:g[k] for k in ("id","refs","after") if k in g} for g in d["gus"]])
    pin=sha(package)
    confirmed=h.get("confirmation",{})
    stage="STANDBY"
    if not issues:
        stage="ASSETS_READY"
        if confirmed.get("pin")==pin and label(confirmed.get("source")) and confirmed.get("changes") in ("adopted","none"):
            stage="HANDOFF_READY"
            if h.get("receipt") is not None:
                if h["receipt"]==dict(pin=pin,target=h["target"],scope=h["scope"]):
                    stage="RECEIVED"
                else:
                    issues.append(dict(reason="wrong receipt"))
            elif h.get("sent") is not None:
                issues.append(dict(reason="check existing request before sending",sent=h["sent"]))
        else:
            issues.append(dict(reason="script confirmation required"))
    if issues and stage=="HANDOFF_READY":
        stage="REVIEW"
    if d["holds"]:
        stage="STANDBY"
        issues.append(dict(holds=d["holds"]))
    package.update(pin=pin,confirmation=confirmed,stage=stage,holds=d["holds"])
    if not issues and stage=="HANDOFF_READY":
        package["brief"]="\n".join(["职责 "+h["target"],"范围 "+h["scope"],
             "采用稿 "+script["path"]+" "+script["version"],"确认 "+confirmed["source"],
             *[a["id"]+" "+a["version"]+" "+a["path"] for a in d["assets"]],
             "本轮交付 "+h["delivery"],"下一步 "+h["next"],"停点 "+h["stop"],
             "仅限现有授权，不自动开工、生成、付费或发送。"])
    return dict(stage=stage,send=False,work_authorized=False),issues,package


def usage(root,d,apply=False):
    cut=d["edit"]
    snap=cut["snapshot"]
    require(snap["project_id"]==cut["project_id"] and snap["base_id"]==cut["base_id"]
            and label(cut["project_id"]) and label(cut["base_id"])
            and cut["project"]==d["project"] and sha(snap)==cut["snapshot_sha256"],"wrong edit")
    takes=index(d["takes"])
    issues=[]
    rows={}
    linked={}
    for uid,t in takes.items():
        require(label(t["gu"]) and (t.get("selected") is None or label(t.get("resource"))),"missing GU or resource")
        selected=t.get("selected")
        require(selected is None or type(selected) is bool and label(t.get("decision")),"selection needs evidence")
        p=local(root,t["path"])
        delivered=p.is_file() and p.stat().st_size>0 and checksum(p)==t["sha256"]
        rows[uid]=dict(gu=t["gu"],generated=label(t.get("resource")),delivered=delivered,
                       selected=selected,used=[],disabled=[])
        if not delivered:
            issues.append(dict(take=uid,reason="unverified file"))
    for mid,b in cut["bindings"].items():
        t=takes[b["take"]]
        src=snap["sources"][mid]
        if (not label(b["signature"]) or src["signature"]!=b["signature"] or
                src["online"] is not True or not rows[b["take"]]["delivered"]
                or b["path"]!=str(local(root,t["path"])) or b["proxy"] is not False
                or "resolution" in t and t["resolution"]!=src["resolution"]):
            issues.append(dict(media=mid,reason="source, proxy or resolution mismatch"))
        else:
            linked[mid]=b["take"]
    require(snap["tracks"] and snap["items"],"empty edit")
    for iid,clip in index(snap["items"]).items():
        track=snap["tracks"][clip["track"]]
        if clip["kind"]=="subtitle":
            continue
        mid=clip["media"]
        if mid not in linked:
            issues.append(dict(item=iid,reason="unmapped timeline source"))
            continue
        uid=linked[mid]
        require(type(track["enabled"]) is bool and type(clip["enabled"]) is bool,"track status unknown")
        lane="used" if clip["enabled"] and track["enabled"] else "disabled"
        require(all(isinstance(clip[k],list) and len(clip[k])==2 and
                    all(type(n) in (int,float) for n in clip[k]) for k in ("src","rec"))
                and clip["rec"][1]>clip["rec"][0],"unknown intervals")
        rows[uid][lane].append({k:clip[k] for k in ("id","src","rec","track")})
    for uid,r in rows.items():
        if r["selected"] is not None and r["selected"]!=bool(r["used"]):
            issues.append(dict(take=uid,reason="selection and cut differ"))
    return dict(takes=len(rows),delivered=sum(r["delivered"] for r in rows.values()),
                used=sum(bool(r["used"]) for r in rows.values()),selected=sum(r["selected"] is True for r in rows.values())),issues,rows


def board(root,d,apply=False):
    summary,issues,details=state(root,d)
    allowed=("id","scene","storyboard","source","model","estimated","prompt")
    units={u["id"]:{k:u[k] for k in allowed if k in u} for u in d["gus"]}
    assets=[]
    for a in d["assets"]:
        entry={k:a[k] for k in ("id","name","version","status","restrictions") if k in a}
        if any(x.get("asset")==a["id"] for x in issues):
            entry["status"]="待核实"
        else:
            entry["path"]=str(local(root,a["path"]))
        assets.append(entry)
    for row in d["gus"]:
        key=row["id"]
        units[key].update(refs=[r["id"] for r in row["refs"]],takes=[],
                          checks=["需复核 "+r for r in details["gus"][key]])
    for name,take in index(d.get("takes",[])).items():
        p=local(root,take["path"])
        unit=units[take["gu"]]
        if p.is_file() and p.stat().st_size and checksum(p)==take["sha256"]:
            unit["takes"].append(dict(id=name,path=str(p)))
        else:
            issues.append(dict(take=name,reason="missing take"))
        if "edit" in details:
            row=details["edit"][name]
            unit["checks"].append(name+" · "+{None:"选用未知",True:"选用",False:"未选用"}[row["selected"]]
                                  +" · 已核实入剪区间 "+str(len(row["used"])))
    cash={}
    if summary["tasks"]:
        b=summary["tasks"]
        cash=dict(limit=b["limit"],unit=b["unit"])
        if b["margin"] is not None:
            cash.update(actual=b["known_charged"]-b["known_refunded"],reserved=b["pending"]+b["needed"])
    progress=d["stage"]
    if "handoff" in summary:
        progress+=" · "+summary["handoff"]["stage"]
    content=dict(project=d["project"],progress=progress,checked_at=d.get("as_of"),assets=assets,
                 next_decision=d.get("next_decision"),budget=cash,gus=list(units.values()),
                 blockers=[json.dumps(e,ensure_ascii=False)[:180] for e in issues])
    path=local(root,d["board"])
    require(path.suffix==".html" and not path.exists(),"new local HTML required")
    html=dashboard.render(content,root)
    with path.open("x",encoding="utf-8") as f:
        f.write(html)
    return dict(board=d["board"],units=len(units)),issues,details
