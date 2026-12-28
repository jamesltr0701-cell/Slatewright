"""Private file handoffs for a single film. All irreversible steps retain v1 checks."""
import argparse
from collections import defaultdict
from contextlib import contextmanager
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile
import time

import closeout as c
from closeout import require, label, sha, load, absolute, checksum
import closeout_media as media
import dashboard

STAGES = ("plan","archive","restore","verify","clean")


def persist(path, data):
    text = data if isinstance(data,str) else json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as f:
        f.write(text+"\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)


@contextmanager
def cached_reads():
    """One process, one read-only phase. No reuse across actual cleanup checks."""
    cache = {}
    token = c.READ_CACHE.set(cache)
    try:
        yield
    finally:
        c.READ_CACHE.reset(token)


def match(old, new, signature, key):
    lookup = defaultdict(list)
    for uid,row in new.items():
        lookup[signature(row,False)].append(uid)
    mapping = {}
    for uid,row in old.items():
        ids = lookup[signature(row,True)]
        require(len(ids)==1, f"{key} missing or ambiguous: {uid}")
        mapping[uid] = ids[0]
    require(len(set(mapping.values()))==len(old)==len(new), f"{key} not one-to-one")
    return mapping


def mappings(job, inv):
    recovery = job["recovery"]
    pairs = (("pool", lambda row,src: (inv["source_paths"][row["path"]] if src else row["path"],row["sha256"])),
             ("timelines", lambda row,src:row["edit"]))
    for kind, sig in pairs:
        name = kind+"_map"
        if name not in recovery:
            recovery[name] = match(job["original"][kind],recovery["restored"][kind],sig,kind)


def routes(job, found, roots):
    keep, discard = job.setdefault("keep",{}), job.setdefault("discard",{})
    pool = {r["path"] for r in job["original"]["pool"].values()}
    approved = job["decision"]["approved"]
    targets = {**approved,job["director_backup"]: job["backup_sha256"]}
    for dst,h in targets.items():
        if dst in keep.values():
            continue
        candidates = [k for k,v in found.items() if v==h and not k.startswith("archive/")
                      and Path(k).name==Path(dst).name and k not in discard]
        require(len(candidates)==1, "delivery/backup mapping needs review: "+dst)
        keep[candidates[0]] = dst
    existing = defaultdict(list)
    for key, value in found.items():
        if key.startswith("archive/"):
            dest = key.split("/",1)[1]
            existing[(dest.split("/",1)[0],Path(dest).name,value)].append(dest)
    for key in found:
        root,rel = key.split("/",1)
        if root=="archive" or key in keep or key in discard:
            continue
        path = roots[root]/rel
        source = str(path) in pool or key in job.get("sources",[])
        record = key in job.get("records",[])
        require(not (source and record),"conflicting file roles: "+key)
        if source or record:
            bucket = "Production" if source else "Documents"
            hits = existing[(bucket,path.name,found[key])]
            require(len(hits)<=1, "ambiguous archive copies: "+key)
            keep[key] = hits[0] if hits else bucket+"/"+key
    if "archive/"+job["drp"] in found and job["drp"] not in keep.values():
        keep["archive/"+job["drp"]] = job["drp"]
    known = set(keep)|set(discard)|{"archive/"+dest for dest in keep.values()}
    unknown = sorted(set(found)-known)
    require(not unknown,"unclassified: "+", ".join(unknown))


def measure_deliveries(job, roots, found, rules, folder):
    by_dest = {dst:key for key,dst in job["keep"].items() if not key.startswith("archive/")}
    files, results = {}, {}
    decision = job["decision"]
    approved = decision["approved"]
    c.same_keys(rules,approved,"delivery rules")
    for dst,value in approved.items():
        key = by_dest.get(dst,"archive/"+dst)
        require(found[key]==value, "changed delivery: "+dst)
        root,rel = key.split("/",1)
        files[dst] = roots[root]/rel
    for dst,path in files.items():
        if path.suffix.lower() in c.PICTURE:
            results[dst] = media.measure(path,rules[dst])
    for dst,path in files.items():
        if dst in results:
            continue
        require(path.suffix.lower()==".srt", "manual verification required: "+dst)
        rule = rules[dst]
        results[dst] = media.subtitles(path,results[rule["video"]]["seconds"])
        require(results[dst]["cues"]==rule["cues"],"subtitle count differs: "+dst)
    persist(folder/"measurements.json",results)
    for dst,row in results.items():
        review = job["delivery"][dst]
        require(review["base_sha256"]==decision["base_sha256"],"review refers to another cut")
        if "sha256" in review:
            require(review["sha256"]==approved[dst],"delivery review differs")
        review["sha256"] = approved[dst]
        for k in ("framing","duration"):
            require(review.get(k,True) is True, "review failed: "+k)
            review[k] = True
        exceptions = review.setdefault("exceptions",[])
        for metric,difference in row.get("exceptions",{}).items():
            require(any(e["metric"]==metric and e["difference"]==difference and label(e["reported"])
                        for e in exceptions), f"report {dst} {metric} {difference}")
        require(checksum(files[dst])==approved[dst],"changed during measurement")
    return results


def render(project, timeline, config, target, record, fresh):
    """Submit only the local proof job, never retry an uncertain start."""
    require(config["local_only"] is True and label(config["preset"]),"review local preset first")
    require(target.parent.is_dir() and not target.is_symlink(), "unsafe render path")
    identity = sha([project.GetUniqueId(),timeline.GetUniqueId(),config,str(target)])
    if record.exists():
        receipt = load(record)
        require(receipt["identity"]==identity and receipt.get("validated") is True and "job" in receipt,"reconcile prior render")
        jid = receipt["job"]
    else:
        require(not target.exists() and project.IsRenderingInProgress() is False, "render busy or output exists")
        require(project.SetCurrentTimeline(timeline) and project.LoadRenderPreset(config["preset"]),
                "cannot select proof timeline or preset")
        require(project.SetRenderSettings(dict(TargetDir=str(target.parent),CustomName=target.stem,
                SelectAllFrames=True,ExportVideo=True,ExportAudio=True)), "render settings unavailable")
        fresh()
        persist(record,dict(identity=identity))
        jid = project.AddRenderJob()
        require(label(jid),"no render job")
        persist(record,dict(identity=identity,job=jid))
        jobs = [r for r in project.GetRenderJobList() if r["JobId"]==jid]
        require(len(jobs)==1,"unknown proof job")
        row = jobs[0]
        require(row["TimelineName"]==timeline.GetName() and row["RemoteWorkstation"]==""
                and row["IsExportVideo"] is True and row["IsExportAudio"] is True
                and Path(row["TargetDir"])/row["OutputFilename"]==target
                and row["RenderMode"]=="Single clip" and not row.get("UploadStatus")
                and row.get("ReplaceExistingFilesInPlace") is False, "unexpected proof job settings")
        fresh()
        persist(record,dict(identity=identity,job=jid,validated=True))
        require(not target.exists() and not target.is_symlink() and project.StartRendering([jid],False), "check previous render before retry")
    deadline = time.monotonic()+3600
    while True:
        status = project.GetRenderJobStatus(jid)
        if status["JobStatus"]=="Complete":
            require(status["CompletionPercentage"]==100 and target.is_file(),"incomplete proof")
            break
        require(status["JobStatus"]=="Rendering" and time.monotonic()<deadline,"inspect existing render job")
        time.sleep(2)
    value = checksum(target)
    require(load(record).get("sha256",value)==value,"proof changed")
    persist(record,dict(identity=identity,job=jid,validated=True,sha256=value))
    return value


def compare_proof(job,inv,proof,results,folder):
    recovery = job["recovery"]
    dest = recovery["compared_to"]
    target = absolute(proof["path"])
    master = inv["paths"]["archive"]/dest
    require(dest in job["decision"]["approved"] and proof["drp_sha256"]==recovery["drp_sha256"]
            and proof["project_id"]==recovery["restored"]["project_id"]
            and proof["timeline_id"]==recovery["timelines_map"][job["decision"]["base_id"]],
            "wrong proof provenance")
    require(target.parent==folder and target.suffix.lower() in c.PICTURE and label(proof["basis"]) and checksum(target)==proof["sha256"],
            "proof not pinned or outside work directory")
    diff = media.compare(master,target,results[dest])
    persist(folder/"comparison.json",diff)
    require(diff["render_sha256"]==proof["sha256"] and diff["master_sha256"]==inv["hashes"][dest],
            "proof inputs changed")
    require(not diff["different_frames"],f"picture differs at {len(diff['different_frames'])} frames, first {diff['different_frames'][:5]}")
    persist(folder/"comparison-id.json",dict(sha256=sha(diff)))
    if diff["audio_rms_dbfs"]!="identical" or diff["render_meter"]!=diff["master_meter"]:
        require(job["decision"].get("accepted_audio_comparison")==sha(diff)
                and label(proof.get("audio_review")), "review measured audio difference")
    require(recovery.get("picture_match",True) is True and recovery.get("sound_match",True) is True,
            "unresolved viewing notes")
    recovery.update(method="render",basis=proof["basis"],comparison_sha256=diff["master_sha256"],
                    picture_match=True,sound_match=True,audio_difference=str(diff["audio_rms_dbfs"]),
                    proof=proof,comparison=diff)


def brief(report):
    return dict(status=report["status"],film=report["film"],files=len(report["manifest"]),
                pending_copies=len(report["pending_copies"]),cleanup_candidates=len(report["candidates"]),
                recovery=report["recovery"],details="report.json",**({"proof":report["proof"]} if "proof" in report else {}))


def publish(folder, job, result):
    persist(folder/"report.json",result)
    summary = brief(result)
    status = summary["status"]
    row = dict(status=status,recovery=summary["recovery"],pending="见本地核对记录",
               restore="核验相符" if status in ("EVIDENCE_MATCH","CLEANED") else "待核实",
               cleanup="已回读" if status=="CLEANED" else "未完成",memory="未核实")
    persist(folder/"board.json",dict(project=job["film"],gus=[],closeout=row))
    persist(folder/"board.html",dashboard.render(load(folder/"board.json"),folder))
    lines = ["# "+job["film"],"", "阶段 "+status, "依据 "+job["decision"]["reference"],
             "复剪入口 "+job["drp"], "归档文件数 "+str(summary["files"]),
             "待复制 "+str(summary["pending_copies"]), "清理清单 "+str(summary["cleanup_candidates"]),
             "", "## 批准交付",*["- "+p for p in job["decision"]["approved"]],
             "", "## 例外",json.dumps(job["decision"].get("accepted",{}),ensure_ascii=False),
             "", "外发、公开发布和私人记录同步均另行核对。"]
    persist(folder/"CLOSEOUT.md","\n\n".join(lines))
    persist(folder/"status.json",summary)
    return summary

def decision_guard(job):
    d = job["decision"]
    require(d["action"]=="closeout" and d["film"]==job["film"] and label(d["reference"])
            and job["latest"]==d["reference"] and job["record_status"]=="open"
            and not job.get("closed_at") and job["holds"]==[] and job["shared"]==[]
            and job["unarchived_changes"] is False,"not an active, unblocked closeout")


def prepare(config,folder,*,stage,live=c.check_live_paths,fresh=lambda:None):
    job = deepcopy(config["job"])
    decision_guard(job)
    roots = c.roots(job)
    d = job["decision"]
    if "capture" in config:
        if config["capture"]=="current":
            require(stage in ("plan","verify"),"use saved capture for archive and restore")
            project=c.resolve_manager().GetCurrentProject()
            require(project and project.GetUniqueId()==d["project_id"],"incorrect active film")
            original,inspections=c.capture(project,c.cutwright())
            captured=dict(original=original,inspections=inspections)
            persist(folder/"capture.json",captured)
        else:
            captured = load(absolute(config["capture"]))
        job["original"] = captured["original"]
        job["inspection"] = captured["inspections"][d["base_id"]]
    for uid, review in config.get("original_review",{}).items():
        job["original"]["timelines"][uid].update(grade=review["grade"],mix=review["mix"])
    require(job["original"]["project_id"]==d["project_id"],"wrong capture")
    found = {k+"/"+file:v for k,p in roots.items() for file,v in c.scan(p).items()}
    persist(folder/"inventory.json",found)
    routes(job,found,roots)
    results = measure_deliveries(job,roots,found,config["spec"],folder)
    inv = c.inventory(job,staging=True)
    persist(folder/"plan.json",c.report(job,inv,"PLANNED"))
    persist(folder/"job.json",job)
    if stage=="plan":
        return job,inv,results
    if stage in ("archive","restore"):
        require("archive" in config.get("authorized_steps", []),"archive authority required")
        live(inv)
        fresh()
        if inv["copies"]:
            key=c.READ_CACHE.set(None)
            try:
                inv = c.execute_archive(job,inv["token"])
            finally:
                c.READ_CACHE.reset(key)
    return job,inv,results


def make_proof(config,job,inv,folder,fresh):
    # Only a new, temporary import may be rendered. No automatic save/close of an open cut.
    setup=config["render"]
    require(setup["authorized"] is True and label(setup["basis"]), "proof authorization required")
    pm,cut=c.resolve_manager(),c.cutwright()
    fresh()
    c.check_live_paths(inv)
    require(pm.GetCurrentProjectLibrary()["ProjectLibraryType"]=="Local","need local library")
    record=folder/"import.json"
    identity=sha([job["film"],job["decision"],job["drp"],inv["hashes"][job["drp"]],setup])
    if not record.exists():
        require(not any((folder/k).exists() for k in ("render.json","restore.json","proof.json")),
                "reconcile previous proof")
        project=c.import_drp(pm,inv,job,setup["name"])
        restored,_=c.capture(project,cut)
        evidence=dict(import_path=str(inv["paths"]["archive"]/job["drp"]),
                      drp_sha256=inv["hashes"][job["drp"]],temporary_name=setup["name"],
                      restored=restored,compared_to=setup["master"])
        persist(record,dict(identity=identity,evidence=evidence))
    else:
        saved=load(record)
        require(saved["identity"]==identity,"import inputs changed")
        evidence=saved["evidence"]
        project=pm.GetCurrentProject()
        require(project and project.GetUniqueId()==evidence["restored"]["project_id"],"check existing proof project")
        current,_=c.capture(project,cut)
        require(current==evidence["restored"],"temporary project changed")
    job["recovery"]=evidence
    mappings(job,inv)
    require(all(row["path"]==inv["source_paths"][job["original"]["pool"][key]["path"]]
                and row["sha256"]==job["original"]["pool"][key]["sha256"]
                for key,uid in evidence["pool_map"].items()
                for row in [evidence["restored"]["pool"][uid]]),"unexpected restored media")
    tid=evidence["timelines_map"][job["decision"]["base_id"]]
    timeline=project.GetTimelineFromUniqueId(tid)
    require(timeline and timeline.GetUniqueId()==tid,"proof timeline")
    target=absolute(setup["path"])
    require(target.parent==folder and target.suffix.lower() in c.PICTURE,"use private proof output")
    def still_current():
        fresh()
        require(pm.GetCurrentProject().GetUniqueId()==project.GetUniqueId(),"project changed")
    value=render(project,timeline,setup,target,folder/"render.json",still_current)
    proof=dict(path=str(target),sha256=value,basis=setup["basis"],project_id=project.GetUniqueId(),
               timeline_id=tid,drp_sha256=evidence["drp_sha256"])
    if "audio_review" in config:
        proof["audio_review"]=config["audio_review"]
    persist(folder/"proof.json",proof)
    persist(folder/"restore.json",evidence)
    return proof


def verify_proof(config,job,inv,results,folder):
    if "restore" in config:
        job["recovery"]=load(absolute(config["restore"]))
    r=job["recovery"]
    for uid,review in config.get("restored_review",{}).items():
        r["restored"]["timelines"][uid].update(grade=review["grade"],mix=review["mix"])
    for key in ("restore_review","grade_review","compared_to"):
        if key in config:
            r[key]=config[key]
    mappings(job,inv)
    proof=config["proof"]
    if isinstance(proof,str):
        proof=load(absolute(proof))
    proof=deepcopy(proof)
    if "audio_review" in config:
        proof["audio_review"]=config["audio_review"]
    require(absolute(proof["path"]).parent==folder and
            proof["path"] not in [v["path"] for v in job["original"]["pool"].values()],
            "proof is original media")
    compare_proof(job,inv,proof,results,folder)
    require(job.get("manifest",inv["hashes"])==inv["hashes"],"archive manifest changed")
    require("proof_cleanup" not in job,"put proof cleanup authority in brief")
    if "proof_cleanup" in config:
        policy=config["proof_cleanup"]
        require(policy["sha256"]==proof["sha256"] and policy["unreferenced"] is True
                and label(policy["basis"]) and policy["authorized"] is True,
                "proof cleanup scope")
        job["proof_cleanup"]=policy
    job["manifest"]=inv["hashes"]
    c.verify_restore(job,inv)
    persist(folder/"verified.json",job)
    return c.report(job,inv,"EVIDENCE_MATCH")


def safe_dir(path,folder,job):
    require(path.is_absolute() and path==path.resolve() and path.is_file(),"use absolute brief")
    require(folder.is_dir() and folder==folder.resolve() and path.parent==folder,
            "use a dedicated private work directory")
    for value in job["roots"].values():
        root=absolute(value)
        require(root!=folder and root not in folder.parents and folder not in root.parents,
                "keep private receipts outside managed folders")
    require(path.name=="brief.json","expected private brief.json")
    require(not (folder/"cleanup").is_symlink(),"linked journal")
    bind=folder/"scope.json"
    scope=dict(film=job["film"],project=job["decision"]["project_id"],roots=job["roots"])
    if bind.exists():
        require(load(bind)==scope,"workspace already assigned to another scope")
    else:
        reserved={"report.json","verified.json","cleanup","import.json","status.json","board.html",
                  "inventory.json","job.json","plan.json","measurements.json","seal.json","CLOSEOUT.md",
                  "board.json","hold.json","verified-report.json","copy.json","render.json","comparison.json"}
        require(not any((folder/k).exists() or (folder/k).is_symlink() for k in reserved),
                "existing work without scope receipt")
        c.save_new(bind,scope)


def read_brief(path):
    data=load(path)
    refs={}
    for key in ("job","spec","capture","restore","proof","original_review","restored_review"):
        value=data.get(key)
        if isinstance(value,str) and not (key=="capture" and value=="current"):
            ref=absolute(value)
            before=checksum(ref)
            if key in ("job","spec","original_review","restored_review"):
                data[key]=load(ref)
            require(checksum(ref)==before,"changed input: "+key)
            refs[key]=[value,before]
    return data,sha([data,refs])


def workflow(path,stage,*,permit=None,live=c.check_live_paths):
    path=Path(path).absolute()
    config,guard=read_brief(path)
    folder=path.parent
    decision_guard(config["job"])
    safe_dir(path,folder,config["job"])
    require(stage in STAGES, "invalid stage")
    allowed=config.get("authorized_steps",[])
    require(isinstance(allowed,list) and set(allowed)<=set(STAGES)|{"relink"},"invalid authority list")
    require(stage in ("plan","verify") or stage in allowed,"missing stage authority")
    def fresh():
        require(read_brief(path)[1]==guard,"brief changed")
    if (folder/"cleanup/state.json").exists() or (folder/"cleanup/COMPLETION_SNAPSHOT.json").exists():
        require(stage=="clean","cleanup started, reconcile existing journal")
    if stage=="clean":
        status=load(folder/"status.json")
        require(status["status"]=="EVIDENCE_MATCH" or
                (status["status"]=="CLEANING" and status.get("stage")=="clean"),
                "recheck latest verification")
        seal=load(folder/"seal.json")
        job=load(folder/"verified.json")
        require(seal==dict(brief=guard,verified=c.verified_token(job,job["manifest"]))
                and permit==seal["verified"] and job["cleanup_authorized"] is True,"new verification required")
        require(config["job"]["latest"]==job["latest"],"decision changed")
        journal=folder/"cleanup"
        require(not journal.is_symlink(),"linked journal")
        journal.mkdir(exist_ok=True)
        def current():
            fresh()
            return load(folder/"verified.json")
        current()
        proof=job["recovery"]["proof"]
        source=absolute(proof["path"])
        require(source.parent==folder and source.suffix.lower() in c.PICTURE,"unexpected proof path")
        moved=journal/"proof-trash.json"
        if moved.exists():
            require("proof_cleanup" in job and (journal/"COMPLETION_SNAPSHOT.json").exists()
                    and not source.exists() and load(moved)["token"]==permit and
                    checksum(absolute(load(moved)["path"]))==proof["sha256"],"proof receipt changed")
        else:
            require(checksum(source)==proof["sha256"],"proof changed")
        result=load(folder/"verified-report.json")
        require(result["token"]==permit and result["manifest"]==job["manifest"],"changed report")
        persist(folder/"status.json",dict(status="CLEANING",stage="clean"))
        state=c.cleanup(job,permit,journal,c.resolve_manager(),c.system_trash,current,c.cutwright(),live=live)
        if job.get("proof_cleanup") and not moved.exists():
            require(current()==job and checksum(source)==proof["sha256"],"proof changed before move")
            where=c.system_trash(source)
            require(not source.exists() and checksum(absolute(where))==proof["sha256"],"check proof in Trash")
            c.save_new(moved,dict(path=where,token=permit))
        result.update(status="CLEANED",receipts=state,proof="trashed" if moved.exists() else "retained for review")
        return publish(folder,job,result)
    persist(folder/"status.json",dict(status="RUNNING",stage=stage))
    with cached_reads():
        job,inv,results=prepare(config,folder,stage=stage,live=live,fresh=fresh)
    fresh()
    if stage in ("plan","archive"):
        status="PLANNED" if stage=="plan" else "COPIED"
        return publish(folder,job,c.report(job,inv,status))
    if stage=="restore":
        if job["drp"] not in inv["hashes"]:
            require("relink" in config["authorized_steps"],"relink authority required")
            fresh()
            receipt=c.relink(c.resolve_manager(),inv,job,config["copy_name"],c.cutwright())
            persist(folder/"copy.json",receipt)
            # The saved copy is left open. Do not silently abandon edits.
            return publish(folder,job,c.report(job,inv,"CLOSE_SAVED_COPY"))
        proof=make_proof(config,job,inv,folder,fresh)
        compare_proof(job,inv,proof,results,folder)
        return publish(folder,job,c.report(job,inv,"REVIEW_RESTORE"))
    require(not inv["copies"],"archive incomplete")
    result=verify_proof(config,job,inv,results,folder)
    fresh()
    persist(folder/"verified-report.json",result)
    persist(folder/"seal.json",dict(brief=guard,verified=result["token"]))
    return publish(folder,job,result)


def main():
    import fcntl
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("stage",choices=STAGES)
    parser.add_argument("brief",type=Path)
    parser.add_argument("--token")
    args=parser.parse_args()
    path=args.brief.absolute()
    try:
        fd=os.open(str(path.parent),os.O_RDONLY)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            config,_=read_brief(path)
            decision_guard(config["job"])
            safe_dir(path,path.parent,config["job"])
            folder=path.parent
            if (folder/"status.json").exists() and load(folder/"status.json")["status"]=="CLEANED":
                print(json.dumps(load(folder/"status.json"),ensure_ascii=False))
                return 0
            try:
                result=workflow(path,args.stage,permit=args.token)
            except Exception as error:
                persist(path.parent/"hold.json",dict(status="HOLD",stage=args.stage,reason=str(error)))
                resume=((folder/"cleanup/state.json").exists() or
                        (args.stage=="clean" and (folder/"status.json").exists()
                        and load(folder/"status.json").get("status") in ("EVIDENCE_MATCH","CLEANING")))
                persist(folder/"status.json",dict(status="CLEANING" if resume else "HOLD",
                       stage="clean" if resume else args.stage,details="hold.json"))
                row=dict(project=config["job"]["film"],gus=[],closeout=dict(status="HOLD",
                         pending=str(error)[:240],cleanup="暂停，检查回执"))
                persist(path.parent/"board.json",row)
                persist(path.parent/"board.html",dashboard.render(row,path.parent))
                raise
        finally:
            os.close(fd)
        print(json.dumps(result,ensure_ascii=False))
    except Exception as error:
        print(json.dumps(dict(status="HOLD",stage=args.stage,reason=str(error)[:240]),ensure_ascii=False))
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
