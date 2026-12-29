"""File pinned local rushes under a stable generation order. No remote mutations."""
from fractions import Fraction
import fcntl
import json
import os
import re
import subprocess
import tempfile
from closeout import load

from slate import checksum, index, label, local, natural, require
from closeout_media import run
from file_media import file_media


def probe(path):
    data=json.loads(run("ffprobe",["-protocol_whitelist","file","-count_frames",
        "-show_streams","-show_format","-of","json",path],stdout=subprocess.PIPE).stdout)
    video,=[s for s in data["streams"] if s["codec_type"]=="video"]
    require("mp4" in data["format"]["format_name"].split(",") and
            data["format"].get("tags",{}).get("major_brand","").strip() not in ("qt","") and
            int(video["nb_read_frames"])>0 and Fraction(video["avg_frame_rate"])>0,"invalid video")
    run("ffmpeg",["-xerror","-protocol_whitelist","file","-i",path,"-map","0:v:0",
                  "-map","0:a?","-f","null","-"],stdout=subprocess.DEVNULL)
    return dict(width=video["width"],height=video["height"],fps=str(Fraction(video["avg_frame_rate"])),
                frames=int(video["nb_read_frames"]),duration=video["duration"],codec=video["codec_name"],
                audio=[s["channels"] for s in data["streams"] if s["codec_type"]=="audio"])


def letters(n):
    result=""
    while n:
        n,r=divmod(n-1,26)
        result=chr(97+r)+result
    return result


def batch(root,d,apply=False):
    rows=index(d["media"],"output")
    require(rows,"empty batch")
    fd=os.open(str(root),os.O_RDONLY)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return file_batch(root,d,rows,apply)
    finally:
        os.close(fd)


def file_batch(root,d,rows,apply):
    allocated={}
    proposed={}
    errors=[]
    seen={}
    journal=local(root,".slate-media.json")
    record=load(journal) if journal.exists() else None
    prior=dict(d.get("prior",{}))
    if record is not None:
        require(record["project"]==d["project"],"media journal outside current project")
        for key,pinned in record["outputs"].items():
            supplied=prior.setdefault(key,pinned)
            require(all(supplied[k]==pinned[k] for k in ("path","sha256")),"journal and supplied prior differ")
    reserved={}
    for key,row in prior.items():
        path=row["path"]
        require(label(key) and path not in reserved,"ambiguous prior assignments")
        dest=local(root,path)
        require(label(row.get("sha256")) and path.startswith(("gen/","1080 gen/")),"invalid prior assignment")
        if dest.exists() or key not in rows:
            require(dest.is_file() and checksum(dest)==row["sha256"],"prior media changed or missing: "+path)
        reserved[path]=key
        if row.get("sha256"):
            seen[row["sha256"]]=key
    for key,row in rows.items():
        gu=row["gu"]
        require(re.fullmatch(r"(?:GU)?[0-9]+[A-Z]?",gu) and natural(row["order"])>0,"GU or ordinal")
        level=row.get("level","gen")
        require(level in ("gen","1080 gen"),"unknown tier")
        name=gu.removeprefix("GU")+"-"+letters(row["order"])+".mp4"
        dest=level+"/"+name
        require(dest not in allocated,"duplicate generation slot")
        require(reserved.get(dest,key)==key,"take already assigned")
        if key in prior:
            require(prior[key]["path"]==dest and prior[key].get("sha256",row["sha256"])==row["sha256"],
                    "output already assigned elsewhere or changed")
        allocated[dest]=key
        local(root,dest)
        proposed[key]=dict(path=dest,gu=gu,order=row["order"])
    for level in ("gen","1080 gen"):
        folder=local(root,level)
        if folder.is_dir():
            existing={str(p.relative_to(root)) for p in folder.iterdir() if p.suffix.lower()==".mp4"}
            require(existing<=set(reserved)|set(allocated),"supply existing output assignments")
    for key,row in rows.items():
        line=proposed[key]
        try:
            path=local(root,row["path"])
            require(path.suffix.lower()==".mp4" and checksum(path)==row["sha256"],"source changed or unsupported")
            info=probe(path)
            require(checksum(path)==row["sha256"],"changed while decoding")
            line.update(info=info,sha256=row["sha256"])
            if line["path"].startswith("1080 gen/"):
                base=proposed[row["original"]]
                require(base["path"]=="gen/"+line["path"].split("/",1)[1],"wrong counterpart")
                require(min(info["width"],info["height"])==1080,"not 1080")
            if row["sha256"] in seen and seen[row["sha256"]]!=key:
                line["duplicate_content"]=seen[row["sha256"]]
            seen[row["sha256"]]=key
            line["status"]=file_media(path,root,local(root,line["path"]).relative_to(root),False)["status"]
            require(line["status"]!="already_present" or key in prior,"existing output needs an independent assignment")
        except (ValueError,KeyError,OSError,subprocess.SubprocessError) as error:
            errors.append(dict(output=key,error=str(error)[:180]))
    for key,row in rows.items():
        if row.get("level")!="1080 gen" or "status" not in proposed[key]:
            continue
        info=proposed[key]["info"]
        base=proposed[row["original"]].get("info")
        if not base or any(info[k]!=base[k] for k in ("fps","frames","audio","duration")) or (
                base["width"]*info["height"]!=info["width"]*base["height"]):
            errors.append(dict(output=key,error="counterpart mismatch"))
        proposed[key]["visual_check_required"]=True
    if apply and not errors:
        # Reserve stable output IDs before copying. Repeat the same input on interruption.
        outputs={k:dict(path=v["path"],sha256=v["sha256"]) for k,v in {**prior,**proposed}.items()}
        with tempfile.NamedTemporaryFile("w",dir=root,encoding="utf-8",delete=False) as f:
            tmp=f.name
            json.dump(dict(project=d["project"],outputs=outputs),f,ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        try:
            require((load(journal) if journal.exists() else None)==record,"media journal changed")
            os.replace(tmp,journal)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        for key,row in rows.items():
            line=proposed[key]
            src=local(root,row["path"])
            require(checksum(src)==line["sha256"],"changed before filing")
            dest=local(root,line["path"])
            result=file_media(src,root,dest.relative_to(root),True)
            require(result["sha256"]==checksum(dest)==line["sha256"],"filing mismatch")
            line["status"]=result["status"]
    for key,row in prior.items():
        proposed.setdefault(key,row)
    return dict(outputs=len(rows),applied=apply and not errors,
                duplicates=sum("duplicate_content" in x for x in proposed.values())),errors,proposed
