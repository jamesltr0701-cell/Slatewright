"""Reconcile recorded task facts without polling, generating or paying."""
from collections import Counter
from slate import checksum, index, label, local, natural, require


def reconcile(root,d,apply=False):
    tasks=index(d["tasks"],"request")
    budget=d["budget"]
    unit=budget["unit"]
    require(label(unit),"missing cost unit")
    limit=natural(budget["limit"])
    charged=refunded=pending=0
    errors=[]
    ids=set()
    outputs=set()
    records={}
    counts=Counter()
    for request,row in tasks.items():
        require(row["unit"]==unit and label(row["gu"]),"mixed units or unknown GU")
        require(row.get("project",d["project"])==d["project"],"wrong task project")
        status=row["status"]
        require(status in ("pending","completed","failed","unknown"),"unknown state")
        counts[status]+=1
        reasons=[]
        task=row.get("task_id")
        if task:
            require(label(task) and task not in ids,"duplicate task")
            ids.add(task)
        if not task or status=="unknown":
            reasons.append("unresolved_request")
        if status=="pending" and row.get("reserved") is not None:
            pending+=natural(row["reserved"])
        elif status=="pending" or row.get("reserved") not in (None,0):
            reasons.append("unverified_reservation")
        net=None
        if row.get("charged") is None or row.get("refunded") is None or not label(row.get("cost_source")):
            reasons.append("unverified_cost")
        else:
            debit,credit=natural(row["charged"]),natural(row["refunded"])
            require(debit>=credit,"refund exceeds charge")
            charged+=debit
            refunded+=credit
            net=debit-credit
        delivered=[]
        # Check contradictory upstream evidence even before completion.
        if status!="completed":
            if "task_status" in row:
                seen=row["task_status"]
                aliases={"pending":{"pending","running","queued","processing","in_progress"},
                         "failed":{"failed","error","cancelled","canceled"}}
                if not task or seen.get("task_id")!=task:
                    reasons.append("wrong_binding")
                if ("status" in seen and str(seen["status"]).casefold() not in aliases.get(status,set())) or seen.get("artifacts"):
                    reasons.append("unresolved_request")
            if "read_node" in row:
                observed=row["read_node"]["node"]["data"]
                if not task or observed["taskInfo"]["taskId"]!=task or observed.get("resourceIds"):
                    reasons.append("wrong_binding")
        if status=="completed":
            data=row.get("task_status",{})
            artifacts=data.get("artifacts",[])
            if "read_node" in row:
                node=row["read_node"]["node"]["data"]
                resources=node["resourceIds"]
                if (node["taskInfo"]["taskId"]!=task or not isinstance(resources,list) or
                        not resources or sorted(resources)!=sorted(a["resource_id"] for a in artifacts)):
                    reasons.append("wrong_binding")
            if row.get("expected_outputs") is not None and natural(row["expected_outputs"])!=len(artifacts):
                reasons.append("output_count")
            if "status" in data and str(data["status"]).casefold() not in ("completed","success","succeeded"):
                reasons.append("unresolved_request")
            node=row.get("node")
            if not (task and task==data.get("task_id") and label(node) and artifacts):
                reasons.append("missing_task_evidence")
            else:
                for output in artifacts:
                    resource=output.get("resource_id")
                    if output.get("node_key")!=node or not label(resource):
                        reasons.append("wrong_binding")
                        continue
                    require((node,resource) not in outputs,"duplicate resource")
                    outputs.add((node,resource))
                    file=row.get("files",{}).get(resource)
                    if not file:
                        reasons.append("download_missing")
                        continue
                    try:
                        p=local(root,file["path"])
                        if checksum(p)==file["sha256"] and p.stat().st_size:
                            delivered.append(resource)
                        else:
                            reasons.append("file_changed")
                    except (KeyError,ValueError,OSError):
                        reasons.append("file_unverified")
        if status=="failed":
            reasons.append("failed_check_before_retry")
        if reasons:
            errors.append(dict(request=request,gu=row["gu"],reasons=sorted(set(reasons))))
        records[request]=dict(gu=row["gu"],task=task,status=status,net=net,delivered=delivered)
    remaining=budget["remaining"]
    require(isinstance(remaining,dict) and all(map(label,remaining)) and not (set(tasks)&set(remaining)),
            "remaining work overlaps requests")
    needed=sum(natural(n) for n in remaining.values())
    uncertain=budget.get("confirmed") is not True or any(
        set(e["reasons"]) & {"unresolved_request","unverified_reservation","unverified_cost","missing_task_evidence","wrong_binding","output_count"}
        for e in errors)
    margin=None if uncertain else limit-charged+refunded-pending-needed
    if margin is None or margin<0:
        errors.append(dict(budget="unknown" if uncertain else "protect_required_work"))
    return dict(unit=unit,limit=limit,known_charged=charged,known_refunded=refunded,
                pending=pending,needed=needed,margin=margin,counts=dict(counts),
                delivered=sum(len(r["delivered"]) for r in records.values())),errors,records
