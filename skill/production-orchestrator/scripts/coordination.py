"""Bounded, local cross-role checks. No thread, timeline, platform or network writes."""
from pathlib import Path
import json
import time
import math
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
    joint_budget(root,d,budgets,requests,issues)
    return dict(packages=len(entries),file_match=matched,paid_hold=bool(issues)),issues,results


def joint_budget(root,d,budgets,requests,issues):
    """Use the same evidence for the daily ledger and every package in this batch."""
    from generation_tracker import reconcile
    scopes={key for key,_ in budgets}
    facts=set()
    reserve={}
    quotes={key:ledger["budget"]["quote"] for key,ledger in budgets}
    def reserve_work(key,cost):
        if key in scopes:
            if quotes[key]!=cost:
                issues.append(dict(reason="batch quote differs from reserve",scope=key))
        elif key in reserve and reserve[key]!=cost:
            issues.append(dict(reason="conflicting reserve",scope=key))
        else:
            reserve[key]=cost
    for scope,ledger in budgets:
        b=ledger["budget"]
        facts.add((ledger["unit"],b["limit"],b["charged"],b["refunded"],b["pending"]))
        for key,cost in ledger["remaining"].items():
            reserve_work(key,cost)
    if len(facts)>1:
        issues.append(dict(reason="different budget snapshots"))
    if facts and sum(quotes.values())+sum(reserve.values())>b["limit"]-b["charged"]+b["refunded"]-b["pending"]:
        issues.append(dict(reason="batch exceeds protected budget"))
    if d.get("record_status")!="open" or d.get("holds")!=[]:
        issues.append(dict(reason="project inactive, on hold or missing current status"))
    if "budget" not in d or "tasks" not in d:
        issues.append(dict(reason="current project ledger required"))
        return
    totals,errors,tasks=reconcile(root,d)
    for error in errors:
        if error.get("reasons")!=["failed_check_before_retry"]:
            issues.append(error)
    if facts and facts!={(totals["unit"],totals["limit"],totals["known_charged"],
                          totals["known_refunded"],totals["pending"])}:
        issues.append(dict(reason="project and package balances differ"))
    for key in sorted(requests.intersection(tasks)):
        issues.append(dict(request=key,reason="request already recorded; reconcile before retry"))
    for row in d["tasks"]:
        if row.get("scope") in scopes:
            issues.append(dict(request=row["request"],reason="take already recorded"))
    for scope,ledger in budgets:
        history=ledger.get("history",{}).get("submitted",{})
        if set(history)!=set(tasks) or any(row.get("scope",history.get(row["request"]))!=history.get(row["request"])
                                           for row in d["tasks"]):
            issues.append(dict(scope=scope,reason="request history differs from project ledger"))
    for key,cost in d["budget"]["remaining"].items():
        reserve_work(key,cost)
    if set(reserve)&(set(tasks)|requests):
        issues.append(dict(reason="reserve overlaps request; key remaining by full scope"))
    if totals["margin"] is None:
        issues.append(dict(reason="cannot verify budget"))
    else:
        available=totals["margin"]+totals["needed"]
        gap=sum(quotes.values())+sum(reserve.values())-available
        if gap>0:
            issues.append(dict(reason="insufficient project budget",shortfall=gap,unit=totals["unit"]))
    if "gus" in d:
        _,problems,_=changes(root,d)
        issues.extend(problems)
        units=index(d["gus"])
        for scope in scopes:
            if scope.split("/")[-2] not in units:
                issues.append(dict(scope=scope,reason="GU outside project plan"))
        for row in d["tasks"]:
            if row["gu"] not in units:
                issues.append(dict(request=row["request"],reason="task outside project plan"))
    elif "assets" in d:
        issues.append(dict(reason="missing GU list"))
    if "handoff" in d:
        summary,problems,_=handoff(root,d)
        issues.extend(problems)
        if summary["stage"]!="RECEIVED":
            issues.append(dict(reason="unconfirmed handoff"))
    if "resume" in d:
        from slate import resume
        issues.extend(resume(root,d)[1])


def gu_evidence(root,d,action):
    """Only read Framewright results. Never create missing evidence while verifying it."""
    import subprocess
    import sys
    tool=Path.home()/".codex/skills/framewright/scripts/gu_plan.py"
    require(tool.is_file(),"Framewright planner required")
    expected={"show":"PROVISIONAL","verify":"CHECKED"}[action]
    p=subprocess.run([sys.executable,"-B",str(tool),action,str(root),"--full"],
                     capture_output=True,text=True,timeout=90)
    require(p.stdout.strip(),"Framewright proposal support required")
    outcome=json.loads(p.stdout)
    require(p.returncode==0 and outcome.pop("status",None)==expected
            and outcome.pop("can_submit",None) is False, outcome.get("reason","check GU evidence"))
    require(outcome["project"]==d["project"],"GU proposal outside project")
    require(checksum(local(root,"gu-proposal.json"))==outcome["proposal_sha256"],
            "GU proposal changed during read")
    return outcome


def proposal(root,d,apply=False):
    """The first director-facing proposal is a replay of the planner's actual rows."""
    first=gu_evidence(root,d,"show")
    rows=first["scenes"]
    require(rows and sum(row["initial"] for row in rows)==first["count"],"GU total mismatch")
    payload={k:first[k] for k in ("project","proposal_sha256","count","scenes")}
    return payload,[],dict(basis_sha256=first["basis_sha256"])


def plan(root,d,apply=False):
    """Derive slate inputs from the exact plan Framewright verified. No new approvals."""
    import hashlib
    from slate import resolve
    outcome=gu_evidence(root,d,"verify")
    require(checksum(local(root,"gu-check.json"))==outcome["check_sha256"],
            "GU timing check changed during read")
    review=load(local(root,"gu-review.json"))
    require(review==outcome and review["project"]==d["project"],"GU review missing, changed or outside project")
    doc=resolve(root,load(local(root,"gu-plan.json")))
    raw=(json.dumps(doc,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
    require(hashlib.sha256(raw).hexdigest()==review["input_sha256"],"plan changed during read")
    assets=list(doc.get("assets",[]))
    for source in doc.get("asset_indexes",[]):
        assets.extend(source["approved"])
    catalog=index(assets)
    used={}
    units=[]
    for scene in doc["scenes"]:
        for block in scene["blocks"]:
            refs=[]
            for key in block["locations"]+block.get("refs",[]):
                item=catalog[key]
                used[key]=item
                refs.append({name:item[name] for name in ("id","version","sha256")})
            for unit in block["units"]:
                key=scene["id"]+"/"+unit["id"]
                checked=review["units"][key]
                units.append(dict(id=unit["id"],scene=scene["id"],refs=refs,
                                  locations=block["locations"],model=checked["model"],
                                  planned_seconds=checked["seconds"]))
    require(len(units)==review["count"],"incomplete GU list")
    return dict(scenes=len(doc["scenes"]),gus=len(units),assets=len(used)),[],dict(
        project=doc["project"],script=doc["script"],gus=units,assets=list(used.values()),
        units=review["units"],plan_sha256=review["input_sha256"],
        proposal_sha256=review["proposal_sha256"],check_sha256=review["check_sha256"])


def match_plan(root,d):
    data=plan(root,d)[2]
    expected=index(data["gus"])
    current=index(d["gus"])
    require(d["handoff"]["script"]["sha256"]==data["script"]["sha256"],"different approved screenplay")
    for pkg in d["packages"]:
        directory=local(root,pkg["path"])
        scope=pkg["scope"]
        _,_,scene,gu,_=scope.split("/")
        planned=expected[gu]
        receipt=load(directory/"direction.json")
        require(receipt.get("gu")==data["units"][scene+"/"+gu] and
                receipt["scope"]==scope and receipt["directory"]==pkg["path"],
                "production GU not bound to the current direction")
        refs=index(planned["refs"])
        now=index(current[gu]["refs"])
        require(current[gu].get("scene",scene)==scene and set(now)==set(refs)
                and all(all(now[k][field]==v for field,v in item.items()) for k,item in refs.items()),
                "production references differ from the GU handoff")
        submitted={a["sha256"] for a in load(directory/"board.json")["assets"].values()}
        allowed={ref["sha256"] for ref in refs.values()}
        locations={refs[key]["sha256"] for key in planned["locations"]}
        require(submitted<=allowed and submitted & locations,"unplanned upload or missing location")
    return {k:data[k] for k in ("plan_sha256","proposal_sha256","check_sha256")}


def dispatch(root,d,apply=False):
    """Return an expiring, action-bound comparison. Never submit or grant authority."""
    summary,issues,results=packages(root,d)
    check=d.get("dispatch",{})
    scopes={p["scope"] for p in d["packages"]}
    if not (check.get("action")=="generate" and label(check.get("authority")) and
            label(d.get("stop")) and check.get("stop")==d["stop"] and
            check.get("scopes")==sorted(scopes) and d.get("stage")=="generating"):
        issues.append(dict(reason="check authorized generation scopes, stage and current stop"))
    if not d.get("gus") or "assets" not in d:
        issues.append(dict(reason="current GU and asset list required"))
    if "handoff" not in d:
        issues.append(dict(reason="confirmed handoff required"))
    else:
        h=d["handoff"]
        if not all(key.startswith(h["scope"]+"/") or key==h["scope"] for key in scopes):
            issues.append(dict(reason="outside acknowledged handoff"))
    if not issues:
        try:
            grouping=match_plan(root,d)
        except (OSError,KeyError,ValueError,TypeError,AttributeError,IndexError) as error:
            issues.append(dict(reason="review production GU: "+str(error)[:160]))
    if issues:
        return dict(summary,phase="BLOCKED",paid_hold=True),issues,results
    expires=min(load(local(root,p["path"])/"readback.json")["expires"] for p in d["packages"])
    binding=sha(dict(input=d,grouping=grouping,results=results,expires=expires,root=str(root)))
    return dict(summary,phase="PREVIEW",binding=binding,expires=expires),[],results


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
    if d.get("record_status","open")!="open" or "stop" in d and d["stop"]!=h["stop"]:
        stage="STANDBY"
        issues.append(dict(reason="inactive project or conflicting project stop"))
    if d["gus"]:
        unbound=set(h["required"])-{r["id"] for g in d["gus"] for r in g["refs"]}
        if unbound:
            issues.append(dict(reason="unbound required assets",assets=sorted(unbound)))
            stage="STANDBY"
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
        rec,src=clip["rec"],clip["src"]
        frames=snap["sources"][mid].get("frames")
        # Bounds are independent of speed and direction. Never assume a 1:1 edit.
        if (not all(math.isfinite(x) for x in rec+src) or rec[0]<0 or rec[1]>snap["duration"]
                or min(src)<0 or frames is not None and
                (type(frames) is not int or frames<=0 or max(src)>frames or min(src)>=frames)):
            issues.append(dict(item=iid,reason="interval outside known timeline or source bounds"))
            continue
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
