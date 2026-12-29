"""Local evidence adapters. Commands return bounded summaries, never permissions."""
import argparse
import json
from pathlib import Path
import sys

from check_resume import check
from closeout import checksum, load, require, sha, label, save_new


def local(root, rel):
    require(label(rel) and not Path(rel).is_absolute() and ".." not in Path(rel).parts
            and str(Path(rel))==rel and rel!=".", "project relative path required")
    path=root/rel
    require(path.resolve()==path, "linked path: "+rel)
    return path


def resolve(root, data, stack=()):
    if isinstance(data,list):
        return [resolve(root,x,stack) for x in data]
    if not isinstance(data,dict):
        return data
    if "$file" not in data:
        return {k:resolve(root,v,stack) for k,v in data.items()}
    require(set(data)<={"$file","keys","sha256"},"unknown file reference field")
    p=local(root,data["$file"])
    require(p not in stack and len(stack)<16,"cyclic reference")
    value=checksum(p)
    require(data.get("sha256",value)==value,"record changed: "+p.name)
    item=load(p)
    require(checksum(p)==value,"record changed while reading")
    for key in data.get("keys",[]):
        item=item[key]
    return resolve(root,item,stack+(p,))


def index(rows,key="id"):
    require(isinstance(rows,list),"expected rows")
    result={}
    for row in rows:
        uid=row[key]
        require(label(uid) and uid not in result,"missing or duplicate "+key)
        result[uid]=row
    return result


def natural(value):
    require(type(value) is int and value>=0,"expected nonnegative integer")
    return value


def resume(root,d,apply=False):
    items=d if isinstance(d,list) else d["resume"]
    require(items,"empty resume")
    seen=set()
    results=[]
    for row in items:
        if "source_files" in row:
            current=dict(row.get("current",{}))
            for key,path in row["source_files"].items():
                try:
                    current[key]=checksum(local(root,path))
                except (OSError,ValueError):
                    current[key]=None
            row=dict(row,current=current)
        if isinstance(d,dict) and "stop" in d:
            row=dict(row,stop=d["stop"])
        result=check(row)
        identity=(result["scope"],row.get("target"),row.get("next"))
        require(identity not in seen,"duplicate assignment")
        seen.add(identity)
        for k in ("target","next","delivery","action","stop"):
            if k in row:
                result[k]=row[k]
        results.append(result)
    review=[v for v in results if v["status"]!="consistent"]
    return dict(total=len(results),consistent=len(results)-len(review)),review,results


def changes(root,d,apply=False):
    assets=index(d["assets"])
    units=index(d["gus"])
    dirty={}
    for name,row in assets.items():
        reasons=[]
        if row.get("status")!="approved" or not label(row.get("version")):
            reasons.append("not_approved")
        try:
            if checksum(local(root,row["path"]))!=row["sha256"] or not local(root,row["path"]).stat().st_size:
                reasons.append("content_changed")
        except (OSError,ValueError,KeyError):
            reasons.append("missing_or_unreadable")
        if reasons:
            dirty[name]=reasons
    errors=[dict(asset=k,reasons=v) for k,v in dirty.items()]
    resolved={}
    def visit(key,chain):
        if key in resolved:
            return resolved[key]
        require(key not in chain,"dependency cycle: "+key)
        unit=units[key]
        issues=[]
        require(isinstance(unit["refs"],list),"missing GU references")
        require(len({sha(ref) for ref in unit["refs"]})==len(unit["refs"]),"duplicate identical reference: "+key)
        for ref in unit["refs"]:
            name=ref["id"]
            item=assets.get(name)
            if not item or name in dirty or not label(ref.get("version")) or ref["version"]!=item.get("version") or ref.get("sha256")!=item.get("sha256"):
                issues.append(name)
        for parent in unit.get("after",[]):
            if parent not in units or visit(parent,chain+[key]):
                issues.append(parent)
        resolved[key]=sorted(set(issues))
        return resolved[key]
    for key,unit in units.items():
        causes=visit(key,[])
        if causes:
            errors.append(dict(gu=key,dependencies=causes,stage=unit.get("stage"),
                               preserve=unit.get("takes",[])))
    return dict(assets=len(assets),gus=len(units),affected=sum(bool(x) for x in resolved.values())),errors,resolved


def state(root,d,apply=False,*,include_packages=True):
    from generation_tracker import reconcile
    require(label(d["project"]) and label(d["stage"]),"project and stage")
    summary=dict(project=d["project"],stage=d["stage"])
    for k in ("mode","delivery","next","stop","owner","holds","as_of"):
        if k in d:
            summary[k]=d[k]
    require(isinstance(d["holds"],list) and all(map(label,d["holds"])),"unknown holds")
    issues=[dict(hold=h) for h in d["holds"]]
    details={}
    for key,fn in (("resume",resume),("gus",changes),("tasks",reconcile)):
        if key not in d:
            summary[key]=None
            continue
        totals,errors,rows=fn(root,d)
        summary[key]=totals
        issues.extend(errors)
        details[key]=rows
    if "assets" in d and "gus" not in d:
        issues.append(dict(reason="assets supplied without GU coverage"))
    if "gus" in d:
        known=index(d["gus"])
        for row in d.get("tasks",[]):
            if row["gu"] not in known:
                issues.append(dict(request=row["request"],reason="task outside GU list"))
    if d.get("record_status","open")!="open":
        issues.append(dict(reason="inactive project"))
    if include_packages and "packages" in d:
        from coordination import packages
        totals,errors,rows=packages(root,d)
        summary["packages"]=totals
        details["packages"]=rows
        issues.extend(e for e in errors if e not in issues)
    if "handoff" in d or "edit" in d:
        from coordination import handoff,usage
        for name,op in (("handoff",handoff),("edit",usage)):
            if name in d:
                totals,errors,rows=op(root,d)
                summary[name]=totals
                details[name]=rows
                issues.extend(e for e in errors if e not in issues)
    require(details or issues,"no evidence")
    return summary,issues,details


def commands():
    from generation_tracker import reconcile
    from media_manager import batch
    from coordination import packages, handoff, usage, board, dispatch, plan, proposal
    from studio import initialize,metrics,compare
    return dict(proposal=proposal,plan=plan,dispatch=dispatch,init=initialize,metrics=metrics,compare=compare,packages=packages,handoff=handoff,usage=usage,board=board,resume=resume,state=state,changes=changes,tasks=reconcile,media=batch)


def compact(issues):
    # Preserve every exception field and its affected scopes, including duplicates.
    grouped={}
    for row in issues:
        if "scope" not in row:
            return None
        item={k:v for k,v in row.items() if k!="scope"}
        group=grouped.setdefault(sha(item),dict(item,scopes=[]))
        group["scopes"].append(row["scope"])
    return list(grouped.values()) if len(grouped)<len(issues) else None


def main():
    ops=commands()
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument("action",choices=ops)
    p.add_argument("input",type=Path)
    p.add_argument("--report",type=Path)
    p.add_argument("--previous",type=Path)
    p.add_argument("--apply",action="store_true")
    p.add_argument("--receipt",type=Path,help="recheck a prior joint dispatch report immediately before use")
    args=p.parse_args()
    try:
        require(not args.apply or args.action in ("media","init"),"read only")
        path=args.input.absolute()
        root=path.parent
        require(path.resolve()==path,"use canonical input")
        d=resolve(root,load(path))
        sha(d)
        require(isinstance(d,list) and args.action=="resume" or
                isinstance(d,dict) and label(d.get("project")),"project required")
        if args.apply:
            require(d.get("record_status")=="open" and d.get("holds")==[] and
                    label(d.get("authority")) and d.get("authorized_action")==args.action,
                    "active scope and operation authority required")
        if args.report:
            require(not args.report.exists() and not args.report.is_symlink()
                    and args.report.parent.is_dir(),"use a fresh report")
        identity=dict(action=args.action,root=str(root),project=d.get("project") if isinstance(d,dict) else None)
        old=load(args.previous) if args.previous else None
        if args.previous:
            require(old["identity"]==identity and identity["project"] is not None,"different scope")
        if args.apply:
            require(resolve(root,load(path))==d,"scope changed")
        if args.action=="media" and old:
            d=dict(d,prior={**old["details"],**d.get("prior",{})})
            for key,row in old["details"].items():
                require(d["prior"][key]==row,"prior assignments conflict")
        require(not args.receipt or args.action=="dispatch","receipt requires dispatch")
        require(args.action!="dispatch" or args.receipt or args.report,
                "use --report for a preview or --receipt to recheck it")
        totals,issues,details=ops[args.action](root,d,args.apply)
        if args.action in ("dispatch","packages","handoff") or args.action=="state" and "packages" in d:
            require(resolve(root,load(path))==d,"project records changed during check")
        if args.action=="dispatch":
            import time
            if args.receipt:
                receipt=load(args.receipt)
                require(not issues and receipt["identity"]==identity and receipt["input_sha256"]==sha(d)
                        and receipt["issues"]==[] and receipt["details"]==details
                        and receipt["summary"]["phase"]=="PREVIEW"
                        and receipt["summary"]["binding"]==totals["binding"]
                        and receipt["can_submit"] is False,"missing, different or stale dispatch preview")
                totals.update(phase="RECHECKED")
            if not issues:
                require(totals["expires"]>time.time(),"expired during review")
        report=dict(identity=identity,input_sha256=sha(d),summary=totals,issues=issues,details=details,can_submit=False)
        if args.report:
            save_new(args.report,report)
        result=dict(status="REVIEW" if issues else "CHECKED",can_submit=False,summary=totals,
                    review=len(issues),issues=issues[:3])
        if args.action=="proposal":
            result["status"]="PROVISIONAL"
        if args.action in ("resume","state") and len(issues)>1:
            groups=compact(issues)
            if groups and len(groups)<=3 and len(json.dumps(groups))<len(json.dumps(issues)):
                result.pop("issues")
                result["groups"]=groups
        if old:
            result["changed"]=[k for k in ("summary","issues","details","input_sha256") if report[k]!=old[k]]
            if result["changed"] and isinstance(details,dict) and isinstance(old["details"],dict):
                delta=[]
                def diff(a,b,prefix):
                    if isinstance(a,dict) and isinstance(b,dict):
                        for k in sorted(set(a)|set(b)):
                            if k not in a or k not in b:
                                delta.append(prefix+[k])
                            elif a[k]!=b[k]:
                                diff(a[k],b[k],prefix+[k])
                    elif isinstance(a,list) and isinstance(b,list) and all(
                            isinstance(r,dict) and "scope" in r for r in a+b):
                        diff({str(i)+" "+r["scope"]:r for i,r in enumerate(a)},
                             {str(i)+" "+r["scope"]:r for i,r in enumerate(b)},prefix)
                    else:
                        delta.append(prefix)
                diff(old["details"],details,[])
                result.update(changed_fields=len(delta),examples=delta[:3])
            if not result["changed"] and args.action not in ("proposal","dispatch"):
                result.pop("issues",None)
                result.pop("groups",None)
                result.pop("summary")
        text=json.dumps(result,ensure_ascii=False,allow_nan=False)
        if len(text)>1600 and args.action!="proposal":
            text=json.dumps(dict(status=result["status"],can_submit=False,review=len(issues),
                                 details="use --report",preview=text[:480]),ensure_ascii=False)
        print(text)
        return int(bool(issues))
    except Exception as exc:
        result=dict(status="HOLD",reason=str(exc)[:240],can_submit=False)
        if args.action in ("packages","dispatch"):
            result.update(paid_hold=True)
        print(json.dumps(result,ensure_ascii=False))
        return 2


if __name__=="__main__":
    # Use the same module for the adapters when executed as a script.
    sys.modules["slate"]=sys.modules[__name__]
    sys.exit(main())
