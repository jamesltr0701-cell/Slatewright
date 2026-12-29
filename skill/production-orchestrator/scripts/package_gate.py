"""Validate one saved production package. No network, submission or authorization."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

from preflight import fields, inspect, labels, label, unique, restore_image_slots


def require(ok, code):
    if not ok:
        raise ValueError(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


DEFAULT_VALIDATOR = (Path(__file__).resolve().parents[2] /
                     "framewright/scripts/validate_framewright.py")


def intake(argv):
    """Use one implementation for intake, first-draft checking and revalidation."""
    parser = argparse.ArgumentParser(add_help=False,allow_abbrev=False)
    parser.add_argument("--validator",type=Path,default=DEFAULT_VALIDATOR)
    args,rest = parser.parse_known_args(argv)
    tool = args.validator.resolve().with_name("direction_intake.py")
    if not tool.is_file() or not args.validator.is_file() or args.validator.name!="validate_framewright.py":
        print(json.dumps(dict(status="HOLD",reason="framewright_intake_missing",can_submit=False)))
        return 1
    return subprocess.run([sys.executable,"-B",str(tool),*rest]).returncode


def check_board(board, trace, root, plan, files):
    fields(board, "plan_sha256 direction_sha256 model storyboard shots assets superseded")
    require(board["plan_sha256"] == digest(files["plan.json"]), "plan_changed")
    direction = files["direction.json"]
    require(board["direction_sha256"] == digest(direction),
            "direction_changed")
    require(isinstance(board["shots"],dict) and board["shots"]
            and set(board["shots"]) == set(trace["prompt_shots"]), "shot_coverage")
    by_shot = {key:set() for key in board["shots"]}
    image_roles = set()
    labels(board["superseded"])
    banned = set(board["superseded"]) | set(plan["forbidden"])
    for row in board["storyboard"]:
        shot, role = row["shot"], row["role"]
        require(shot in by_shot, "unmapped_shot")
        if row["use"] == "forbidden":
            continue
        by_shot[shot].add(role)
        require(role not in banned, "retired_role:" + role)
        if row["use"] == "image":
            image_roles.add(role)
            asset = board["assets"][role]
            fields(asset,"path sha256")
            path = root / asset["path"]
            require(path.is_file() and path.stat().st_size > 0, "missing_asset:" + role)
            actual = hashlib.sha256()
            with path.open("rb") as f:
                for chunk in iter(lambda:f.read(1024*1024), b""):
                    actual.update(chunk)
            require(asset["sha256"] == actual.hexdigest(), "asset_changed:" + role)
            require(not banned.intersection([row["node"],row["content"],actual.hexdigest()]),
                    "superseded:" + role)
    require(isinstance(board["assets"],dict) and image_roles == set(board["assets"]), "asset_coverage")
    for key, needs in board["shots"].items():
        fields(needs,"cast place props")
        roles = []
        for group in needs.values():
            labels(group)
            roles.extend(group)
        labels(roles)
        require(set(roles) == by_shot[key], "role_coverage:" + key)


def check_retry(ledger):
    scope = ledger["control"]["scope"]
    submitted = list(ledger["history"]["submitted"].values())
    previous = {s for s in submitted if s.rsplit("/",1)[0] == scope.rsplit("/",1)[0]}
    retry = ledger["retry"]
    if not previous:
        require(retry is None, "unexpected_retry")
        return
    fields(retry, "reviewed missing edit_alternative change decision")
    labels(retry["reviewed"])
    require(set(retry["reviewed"]) == previous and all(
        label(retry[k]) for k in ("missing","edit_alternative","change","decision")), "retry_not_reviewed")


def compile_files(root, validator, plan):
    require(validator.is_file() and validator.name=="validate_framewright.py","validator_missing")
    import importlib.util
    require(importlib.util.find_spec("yaml") is not None,
            "PyYAML unavailable: use the declared project or shared YAML interpreter")
    target = plan["target_model"]
    require(label(target), "target_model")
    cmd = [sys.executable,"-B",str(validator.resolve()),"--json","video-prompt",str(root/"prompt_video.txt"),
           "--target-model",target,"--serialization-owner","framewright_adapter_"+target,
           "--adapter-id",target,"--profile-contract",target,"--source-review",
           "--trace",str(root/"trace.json"),"--slate-plan",str(root/"plan.json")]
    result = subprocess.run(cmd,capture_output=True,text=True,timeout=60)
    require(result.stdout, "compiler_unavailable")
    report = json.loads(result.stdout,object_pairs_hook=unique)
    require(result.returncode==0 and report["status"]=="COMPILE_MATCH" and report["can_submit"] is False,
            "compiler:" + ",".join(e["code"] for e in report.get("errors",[])[:6]))
    require(report.get("direction_sha256") == digest((root/"direction.json").read_bytes())
            and report.get("direction_scope") == plan["approved"]["payload"]["scope"],
            "compiler_direction_unverified")
    return report["compiled"]


def package(root, pin, validator):
    root = root.resolve()
    names = ("board.json","plan.json","trace.json","prompt_video.txt","ledger.json","readback.json")
    def snapshot():
        return {k:(root/k).read_bytes() for k in names + ("direction.json",)}
    files = snapshot()
    require(pin == digest(files["board.json"]), "board_pin")
    board, plan, trace, ledger, observed = [
        json.loads(files[k+".json"],object_pairs_hook=unique)
        for k in ("board","plan","trace","ledger","readback")]
    check_board(board, trace, root, plan, files)
    fields(ledger,"control budget remaining forecast unit scene history retry")
    check_retry(ledger)
    fields(observed,"source request unit quote identity prompt payload captured expires" +
           (" slots" if "slots" in observed else ""))
    require(all(type(observed[k]) is int for k in ("captured","expires"))
            and observed["captured"] <= time.time() < observed["expires"], "stale_readback")
    require(label(observed["source"]) and observed["source"].startswith("capture/")
            and label(observed["source"][8:]),"pending_capture_required")
    compiled = compile_files(root,validator,plan)
    require(snapshot() == files, "package_changed")
    prompt = files["prompt_video.txt"].decode("utf-8")
    mapping = [{k:r[k] for k in ("role","shot","time","view")} for r in board["storyboard"]
               if r["use"] == "image"]
    def expand(record):
        return dict(record, identity=board["model"], prompt=prompt, mapping=mapping)
    # Shot labels come from the board. Only ordered bindings come from the capture.
    observed.pop("captured")
    expires = observed.pop("expires")
    observed["mapping"] = mapping
    actual = observed["prompt"]
    audit = {k:ledger[k] for k in ("remaining","forecast","unit","scene","history")}
    if "slots" in observed:
        audit["slots"] = observed.pop("slots")
        actual = restore_image_slots(actual,audit["slots"])
    require(isinstance(actual,str) and "prompt_sha256" not in observed["payload"], "readback_prompt")
    observed["payload"]["prompt_sha256"] = digest(actual.encode())
    audit.update(kind="recorded",scope=plan["approved"]["payload"]["scope"],
                 model=board["model"],storyboard=board["storyboard"])
    data = dict(approved=expand(plan["approved"]), compiled=expand(compiled),readback=observed,
                control=ledger["control"],budget=ledger["budget"],forbidden=plan["forbidden"],audit=audit)
    issues = inspect(data,recorded=True)
    if expires <= time.time():
        issues.append("stale_readback")
    return dict(status="HOLD" if issues else "FILE_MATCH", reasons=issues, can_submit=False,
                request=observed["request"], evidence_sha256=digest(json.dumps(
                    {k:digest(v) for k,v in files.items()},sort_keys=True).encode()))


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--package",type=Path,required=True)
    parser.add_argument("--pin",required=True)
    parser.add_argument("--validator",type=Path,default=DEFAULT_VALIDATOR)
    args = parser.parse_args()
    try:
        result = package(args.package,args.pin,args.validator)
    except (ValueError, KeyError, TypeError, AttributeError, IndexError, OSError,
            subprocess.SubprocessError, RecursionError, OverflowError) as exc:
        result = dict(status="HOLD",reasons=[str(exc)],can_submit=False)
    print(json.dumps(result,ensure_ascii=False))
    return int(bool(result["reasons"]))
