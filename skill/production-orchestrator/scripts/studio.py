"""Plan new workspaces and calculate evidence-scoped production figures."""
from collections import Counter
from fractions import Fraction
import json
from slate import index, label, local, natural, require
from generation_tracker import reconcile
from coordination import usage
import dashboard


ROLES={"script":"核对故事、采用稿及资产阶段的提案。",
       "production":"汇总当前范围、授权、版本与阻塞。",
       "character assets":"核对人物身份、造型、状态和适用范围。",
       "location assets":"核对场景、空间关系与可用视角。",
       "prop assets":"核对道具外观、机制与接触依赖。",
       "asset lead":"核对资产覆盖和版本冲突。",
       "prompt":"等待必需资产齐全及剧本确认，不提前拆镜、编译或生成。",
       "edit":"等待明确的审片或剪辑委托。",
       "sound":"等待指定的声音版本和工作范围。"}


def initialize(root,d,apply=False):
    roles=d.get("roles",["script","prompt"])
    require(isinstance(roles,list) and len(set(roles))==len(roles) and {"script","prompt"}<=set(roles)<=set(ROLES),
            "invalid role plan")
    require(all(label(d[k]) for k in ("series","film","project","folder")) and
            "/" not in d["folder"] and not d["folder"].startswith("."),"new project identity")
    base=local(root,d["folder"])
    require(not base.exists(),"new directory only")
    directories=d.get("directories",["assets","gen","finish"])
    require(isinstance(directories,list) and directories and len(set(directories))==len(directories),"directory plan")
    reserved={"README.md","assets.json","budget.json","board.html"}
    for path in directories:
        local(base,path)
        require(not any(p.startswith(".") or p.casefold() in reserved for p in path.split("/")),"reserved path")
    require(len(set(p.casefold() for p in directories))==len(directories),"directory collision")
    budget=dict(unit=d.get("unit"),limit=d.get("limit"),confirmed=False,remaining={})
    if budget["limit"] is not None:
        natural(budget["limit"])
        require(label(budget["unit"]),"budget unit required")
    prefix=d["series"]+" — "+d["film"]+" — "
    briefs={prefix+role:"仅只读接管。读取 "+d["folder"]+"/README.md。"+ROLES[role]+
            " 不改文件、不发信、不付费。收到后待命。" for role in roles}
    board=dashboard.render(dict(project=d["project"],progress="待命",gus=[],budget=budget),base)
    info=dict(directory=d["folder"],directories=directories,briefs=briefs,budget=budget)
    if apply:
        base.mkdir()
        for path in directories:
            (base/path).mkdir(exist_ok=True,parents=True)
        files={"README.md":"# "+d["film"]+"\n\n"+d["project"]+"\n\n## 计划分工（尚未建组）\n\n"+
               "\n\n".join("### "+k+"\n\n"+v for k,v in briefs.items())+
               "\n\n[资产](assets.json) · [预算](budget.json) · [只读看板](board.html)\n",
               "assets.json":"[]\n","budget.json":json.dumps(budget,ensure_ascii=False,indent=2)+"\n",
               "board.html":board}
        for name,data in files.items():
            with (base/name).open("x",encoding="utf-8") as file:
                file.write(data)
    return dict(folder=base.name,roles=len(roles),created=apply,threads_created=0),[],info


def metrics(root,d,apply=False):
    totals,errors,tasks=reconcile(root,d)
    units=index(d["gus"])
    takes=index(d["takes"])
    require(units and tasks,"empty sample")
    models=Counter()
    reasons=Counter()
    seen=set()
    original=index(d["tasks"],"request")
    rounds={}
    for task in d["tasks"]:
        require(task["gu"] in units and label(task["request"]),"unknown task GU")
        row=tasks[task["request"]]
        if row["net"] is not None:
            models[task.get("model") or "unknown"]+=row["net"]
        if "rework" in task:
            category=task["rework"]
            require(category in ("technical","creative","pickup","unknown") and
                    (category=="unknown" or label(task.get("reason_source"))),"rework needs evidence")
            reasons[category]+=1
    for uid,take in takes.items():
        task=tasks[take["request"]]
        key=(take["request"],take["resource"])
        require(task["gu"]==take["gu"] and key not in seen and
                take["resource"] in task["delivered"],"ambiguous output")
        source=original[take["request"]]["files"][take["resource"]]
        require(source["sha256"]==take["sha256"] and source["path"]==take["path"],"different output")
        seen.add(key)
        require(natural(take["round"])>0,"round starts at 1")
        require(rounds.setdefault(take["request"],take["round"])==take["round"] and
                original[take["request"]].get("round",take["round"])==take["round"],
                "conflicting rounds for one request")
        if take.get("selected") is not None:
            require(type(take["selected"]) is bool and label(take.get("decision")),"selection requires evidence")
    require(len(seen)==totals["delivered"],"incomplete take coverage")
    used=duration=None
    intervals={}
    if "edit" in d:
        cut,problems,intervals=usage(root,d)
        errors.extend(problems)
        if not any(p.get("reason")!="selection and cut differ" for p in problems):
            used=cut["used"]
            snap=d["edit"]["snapshot"]
            duration=float(Fraction(snap["duration"])/Fraction(snap["fps"]))
            require(duration>0,"invalid running time")
    complete=(d.get("coverage_confirmed") is True and not any(
        r["status"] in ("unknown","pending") for r in tasks.values()) and
        len(seen)>0 and not any(e.get("request") and e.get("reasons")!=["failed_check_before_retry"] for e in errors))
    if not complete:
        errors.append(dict(reason="partial evidence, rates withheld"))
    reviewed=complete and all(type(t.get("selected")) is bool and label(t.get("decision")) for t in takes.values())
    first={t["gu"] for t in takes.values() if t["round"]==1}
    selected={t["gu"] for t in takes.values() if t["round"]==1 and t.get("selected") is True}
    cost=totals["known_charged"]-totals["known_refunded"] if complete and totals["margin"] is not None else None
    result=dict(project=d["project"],unit=totals["unit"],gus=len(units),requests=len(tasks),takes=len(takes),
                mean_requests_per_gu=round(len(tasks)/len(units),3) if complete else None,
                first_round_gus=len(first),first_round_selection=len(selected)/len(first) if reviewed and first else None,
                used=used,used_share=used/len(takes) if complete and used is not None else None,
                net=cost,cost_per_second=round(cost/duration,3) if cost is not None and duration else None,
                known_model_net=dict(models),documented_rework=dict(reasons))
    return result,errors,dict(intervals=intervals,tasks=tasks,first_round_selected=sorted(selected))


def compare(root,d,apply=False):
    results={}
    errors=[]
    units={}
    require(len(d["films"])>=2,"compare two or more scopes")
    roots=set()
    for row in d["films"]:
        key=row["project"]
        require(label(key) and key not in results,"duplicate project")
        base=local(root,row["folder"])
        require(base.is_dir() and base not in roots,"missing or duplicate film root")
        roots.add(base)
        result,issues,_=metrics(base,row)
        results[key]=result
        units.setdefault(result["unit"],[]).append(key)
        errors.extend(dict(project=key,issue=issue) for issue in issues)
    return dict(films=len(results),units=list(units),rates={k:v["used_share"] for k,v in results.items()}),errors,results
