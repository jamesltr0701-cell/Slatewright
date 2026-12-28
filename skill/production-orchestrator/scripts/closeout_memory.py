"""Check a pre-reviewed, text-only private commit. No staging or approval here."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote

from closeout import absolute, checksum, label, load, require
from closeout_auto import persist


def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),"--no-replace-objects",*args],
                                   stderr=subprocess.PIPE,timeout=120)


def api(repo,suffix):
    return json.loads(subprocess.check_output(["gh","api","--hostname","github.com",
        "repos/"+repo+suffix],stderr=subprocess.PIPE,timeout=60))


def remote(plan):
    repo=plan["repo"]
    info=api(repo,"")
    require(info["private"] is True and info["visibility"]=="private"
            and info["id"]==plan["repo_id"] and info["owner"]["id"]==plan["owner_id"]
            and info["full_name"]==repo and info["default_branch"]=="main",
            "check private repository identity")
    return api(repo,"/git/ref/heads/main")["object"]["sha"]


def check(plan,folder):
    snapshot=folder/"cleanup/COMPLETION_SNAPSHOT.json"
    require(checksum(snapshot)==plan["snapshot_sha256"] and load(snapshot)["film"]==plan["film"]
            and load(folder/"status.json")["status"]=="CLEANED","check closeout receipt")
    root=absolute(plan["root"])
    repo=plan["repo"]
    require(re.fullmatch(r"[A-Za-z0-9-]+/creations-memory",repo),"unexpected repository")
    url="https://github.com/"+repo+".git"
    def query(*args):
        return git(root,*args).decode().strip()
    require(query("rev-parse","--show-toplevel")==str(root) and query("branch","--show-current")=="main"
            and not query("status","--porcelain") and query("remote","get-url","--all","origin")==url
            and query("remote","get-url","--push","--all","origin")==url,"check worktree and origin")
    head=plan["commit"]
    require(re.fullmatch("[a-f0-9]{40}",head) and query("rev-parse","HEAD")==head
            and query("show","-s","--format=%P",head)==plan["parent"]
            and re.fullmatch("[a-f0-9]{40}",plan["parent"]),"requires one pinned commit")
    paths=git(root,"diff","--no-renames","--name-only","-z",plan["parent"],head).decode().split("\0")[:-1]
    require(paths and set(paths)==set(plan["files"]) and label(plan["validator_receipt"]),
            "check text allowlist and project validation")
    for path in paths:
        require(all(p and not p.startswith((".","-")) for p in Path(path).parts)
                and Path(path).suffix in (".md",".txt") and not Path(path).is_absolute()
                and query("ls-tree",head,"--",":(literal)"+path).startswith("100644 blob "),"text only")
        data=git(root,"show",head+":"+path)
        require(len(data)<=1000000 and b"\0" not in data and data.decode("utf-8").strip()
                and hashlib.sha256(data).hexdigest()==plan["files"][path]==checksum(root/path),
                "unapproved content")
    return root,url,head


def sync(path,send=False):
    plan=load(path)
    require(path.name=="memory.json" and path.resolve()==path and plan["authorized"] is True
            and label(plan["authority"]) and label(plan["review"]),"private text approval required")
    folder=path.parent
    root,url,head=check(plan,folder)
    current=remote(plan)
    require(current in (plan["parent"],head),"remote main changed")
    if current!=head and not send:
        return dict(status="PENDING",files=len(plan["files"]))
    if current!=head:
        require(load(path)==plan and check(plan,folder)==(root,url,head),"instructions changed")
        git(root,"-c","push.followTags=false","push","--recurse-submodules=no",
            url,head+":refs/heads/main")
    require(remote(plan)==head,"verify main before retry")
    for name,value in plan["files"].items():
        row=api(plan["repo"],"/contents/"+quote(name)+"?ref="+head)
        require(row["type"]=="file" and row["encoding"]=="base64" and
                hashlib.sha256(base64.b64decode(row["content"])).hexdigest()==value,"remote text differs")
    require(remote(plan)==head and load(path)==plan,"recheck main and scope")
    receipt=dict(status="VERIFIED",commit=head,files=len(plan["files"]))
    persist(folder/"memory-receipt.json",receipt)
    return receipt


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("plan",type=Path)
    parser.add_argument("--push",action="store_true")
    args=parser.parse_args()
    try:
        print(json.dumps(sync(args.plan.absolute(),args.push)))
    except Exception as error:
        print(json.dumps(dict(status="PENDING",reason=str(error)[:200] if isinstance(error,ValueError)
                              else type(error).__name__)))
        sys.exit(1)
