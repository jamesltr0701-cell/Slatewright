"""Single-film closeout. Read-only by default, never empties Trash or publishes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import plistlib
import shutil
import subprocess
import sys
import unicodedata

from file_media import digest
from contextvars import ContextVar

READ_CACHE = ContextVar("closeout_checksums", default=None)

ROLES = ("validation", "copy", "original")
BUCKETS = {"finish", "Production", "Documents"}
TEMP = {"export", "test_mix", "render"}
PICTURE = {".mov", ".mp4", ".mxf", ".webm", ".mkv", ".m4v"}
SUPPORTED = PICTURE | {".wav", ".aif", ".aiff", ".m4a", ".aac", ".mp3"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def label(value):
    return (isinstance(value, str) and value.strip() == value and value.isprintable()
            and value.casefold() not in ("", "unknown", "?", "pending", "n/a", "未知", "待核实"))


def sha(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "duplicate JSON key")
    return dict(pairs)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def absolute(value):
    p = Path(value)
    require(p.is_absolute() and str(p) == value and p.resolve() == p, "use canonical absolute paths")
    return p


def relative(value):
    p = Path(value)
    require(label(value) and not p.is_absolute() and ".." not in p.parts and len(p.parts) >= 2
            and str(p) == value, "invalid relative path")
    return p


def checksum(p):
    require(not p.is_symlink() and p.is_file() and p.resolve() == p, f"unsafe or missing: {p}")
    start = p.stat()
    require(start.st_nlink == 1, f"shared inode: {p}")
    cache = READ_CACHE.get()
    key = (p,start.st_dev,start.st_ino,start.st_size,start.st_mtime_ns,start.st_ctime_ns)
    if cache is not None and key in cache:
        return cache[key]
    value = digest(p)
    end = p.stat()
    require((start.st_dev, start.st_ino, start.st_size, start.st_mtime_ns) ==
            (end.st_dev, end.st_ino, end.st_size, end.st_mtime_ns), f"changed during read: {p}")
    require(end.st_ctime_ns == start.st_ctime_ns, f"changed during read: {p}")
    if cache is not None:
        cache[key] = value
    return value


def scan(root):
    require(root.is_dir() and root.resolve() == root, f"missing directory: {root}")
    result = {}
    def fail(error):
        raise error
    for folder, dirs, files in os.walk(root, onerror=fail):
        for name in dirs + files:
            path = Path(folder) / name
            require(not path.is_symlink() and not path.is_mount(), f"linked or mounted: {path}")
        for name in files:
            path = Path(folder) / name
            result[str(path.relative_to(root))] = checksum(path)
    return result


def roots(job):
    paths = {key: absolute(path) for key, path in job["roots"].items()}
    require({"desktop", "archive"} <= paths.keys(), "desktop and archive roots required")
    for k, p in paths.items():
        require(re.fullmatch(r"[a-z][a-z0-9_-]*", k) and len(p.parts) >= 3 and p.is_dir()
                and p not in (Path.home(), Path.home()/"Desktop") and not p.is_mount(),
                f"expected a dedicated film folder: {k}")
        require(all(other == k or (q != p and q not in p.parents) for other, q in paths.items()),
                "shared or nested roots")
    return paths


def same_keys(a, b, name):
    delta = sorted(set(a) ^ set(b))
    require(not delta, f"{name} missing or unexpected: {delta}")


def validate_cut(job):
    d = job["decision"]
    require(d["action"] == "closeout" and label(d["reference"]) and label(job["film"])
            and d["film"] == job["film"] and job["latest"] == d["reference"], "formal closeout not current")
    require(job["record_status"] == "open", "do not reopen a closed film")
    require(label(job["volume_uuid"]), "missing volume identity")
    require(all(label(k) and label(v) for k,v in job["root_review"].items())
            and set(job["root_review"]) == set(job["roots"]), "dedicated film roots not confirmed")
    require(not job.get("closed_at") and job["holds"] == [] and job["shared"] == [] and job["unarchived_changes"] is False,
            "hold, shared dependency or unarchived change")
    cut = job["inspection"]
    snap = cut["snapshot"]
    require(cut["status"] == "inspected" and sha(snap) == cut["base_sha256"] == d["base_sha256"]
            and all(label(d[k]) and snap[k] == d[k] for k in ("project_id","base_id"))
            and snap["items"] and snap["tracks"], "changed or unidentified director cut")
    require(job["original"]["project_id"] == d["project_id"]
            and job["original"]["timelines"][d["base_id"]]["inspection"] == d["base_sha256"],
            "all-timeline scan does not match final cut")
    require(job["original"]["complete"] is True and job["original"]["unresolved"] == []
            and set(snap["sources"]) <= set(job["original"]["pool"]), "incomplete source inventory")
    require(label(job["dependency_review"]), "missing cross-project dependency review")
    require(isinstance(d["approved"], dict) and d["approved"], "approved deliverables required")
    require(any(Path(k).suffix.lower() in PICTURE for k in d["approved"]), "missing approved film")
    same_keys(d["approved"], job["delivery"], "delivery variants")
    for path, expected in d["approved"].items():
        require(relative(path).parts[0] == "finish" and not path.lower().endswith(".drp"), "delivery layout")
        actual = job["delivery"][path]
        require(label(actual["basis"]) and actual["base_sha256"] == d["base_sha256"], "delivery provenance")
        require(expected == actual["sha256"], "unapproved delivery: " + path)
        require(all(actual[k] is True for k in ("use","subtitles","end_card","sound","framing","duration")),
                "unverified delivery: " + path)
        require(isinstance(actual["exceptions"], list), "unreported exceptions")
        for exception in actual["exceptions"]:
            require(label(exception["metric"]) and label(exception["reported"])
                    and d["accepted"].get(path, {}).get(exception["metric"]) == exception["difference"]
                    and label(exception["difference"]), "report deviation and check director decision")


def inventory(job, done=None, *, staging=False):
    """Recompute the entire approved set on every pass. Only receipted moves may be absent."""
    validate_cut(job)
    paths = roots(job)
    archive = paths["archive"]
    done = done or {}
    found = {k+"/"+item: value for k, root in paths.items() for item, value in scan(root).items()}
    keep, trash = job["keep"], job["discard"]
    require(isinstance(keep, dict) and keep and isinstance(trash, dict)
            and not set(keep).intersection(trash), "ambiguous classification")
    destinations, copies = {}, {}
    deps = set()
    bindings = {}
    for uid, row in job["original"]["pool"].items():
        require(label(uid) and isinstance(row, dict), "invalid pool row")
        path = absolute(row["path"])
        deps.add(path)
        require(path not in bindings or bindings[path] == row["sha256"], "conflicting source signatures")
        bindings[path] = row["sha256"]
    require(deps, "empty pool")
    require(not any(r["sha256"] == hashlib.sha256(b"").hexdigest()
                    for r in job["original"]["pool"].values()), "empty media")
    targets = set()
    source_paths = {}
    for key, dest in keep.items():
        rel = relative(key)
        where = relative(dest)
        require(where.parts[0] in BUCKETS and rel.parts[0] in paths, "archive layout")
        target = archive / where
        src = paths[rel.parts[0]].joinpath(*rel.parts[1:])
        require(key in found, "missing source: " + key)
        require(rel.parts[0] != "archive" or src == target, "archive-only records must stay in place")
        if src in deps:
            require(where.parts[0] == "Production" and found[key] == bindings[src],
                    "changed source or dependency outside Production: " + key)
        require(dest not in destinations or destinations[dest] == found[key], "conflicting versions: " + dest)
        destinations[dest] = found[key]
        source_paths[str(src)] = str(target)
        targets.add("archive/" + dest)
        if "archive/"+dest in found:
            require(found["archive/"+dest] == found[key], "archive content differs: " + dest)
        else:
            require(not target.exists(), "ambiguous target: " + dest)
            copies[dest] = key
    require(len({unicodedata.normalize("NFC", p).casefold() for p in destinations}) == len(destinations),
            "ambiguous destination spelling")
    require(all(str(p) in source_paths for p in deps), "unmapped media-pool dependency")
    drp = job["drp"]
    require(relative(drp).parts[0] == "finish" and drp.lower().endswith(".drp"), "bad DRP target")
    require(staging or drp in destinations, "missing recovery DRP")
    backup = job["director_backup"]
    require(backup.startswith("Production/") and backup.lower().endswith(".drp")
            and backup in destinations and job["backup_sha256"] == destinations[backup],
            "missing director backup in Production")
    require(all(v != hashlib.sha256(b"").hexdigest() for k,v in destinations.items()
                if k.startswith("finish/") or k == backup), "empty delivery or backup")
    approved = job["decision"]["approved"]
    same_keys([k for k in destinations if k.startswith("finish/")], set(approved) | ({drp} if drp in destinations else set()), "finish")
    for dest, value in approved.items():
        require(destinations[dest] == value, "delivery bytes changed: " + dest)
    require(any(k.startswith("Documents/") for k in destinations), "missing production records")
    require(not set(trash).intersection(targets), "cannot discard retained archive")
    protected = set(bindings.values())
    for key, item in trash.items():
        rel = relative(key)
        path = paths[rel.parts[0]].joinpath(*rel.parts[1:])
        require(item["kind"] in TEMP and path.suffix.lower() in SUPPORTED and label(item["basis"])
                and item["production_source"] is False
                and item["unreferenced"] is True and path not in deps
                and item["sha256"] not in protected,
                "protected or unclassified: " + key)
        if key in done:
            require(key not in found and checksum(absolute(done[key])) == item["sha256"], "trash receipt mismatch")
        else:
            require(found.get(key) == item["sha256"], "changed cleanup candidate: " + key)
    same_keys(found, set(keep) | (set(trash)-set(done)) | (targets & found.keys()), "inventory")
    return dict(paths=paths, source_paths=source_paths, copies=copies, hashes=destinations,
                volume=job["volume_uuid"],
                desktop={k[8:]:found[k] for k in keep if k.startswith("desktop/")},
                token=sha([job, destinations]))


def verify_restore(job, inv):
    require(not inv["copies"] and inv["desktop"], "archive incomplete or no desktop production files")
    require(job["manifest"] == inv["hashes"], "stale archive manifest")
    original = job["original"]
    evidence = job["recovery"]
    restored = evidence["restored"]
    require(evidence["import_path"] == str(inv["paths"]["archive"]/job["drp"])
            and evidence["drp_sha256"] == inv["hashes"][job["drp"]]
            and restored["project_id"] != original["project_id"] and restored["complete"] is True
            and restored["unresolved"] == [], "unverified T9 import")
    require(label(evidence["restore_review"]) and evidence["restore_review"] != job["dependency_review"],
            "independent recovery evidence required")
    require(evidence["method"] in ("playback","render") and label(evidence["basis"])
            and evidence["picture_match"] is True and evidence["sound_match"] is True
            and label(evidence["audio_difference"]) and label(evidence["grade_review"])
            and evidence["compared_to"] in job["decision"]["approved"]
            and Path(evidence["compared_to"]).suffix.lower() in PICTURE
            and evidence["comparison_sha256"] == inv["hashes"][evidence["compared_to"]],
            "missing playback or render comparison")
    for key, fields in (("pool", ("path","sha256")), ("timelines", ("edit","grade","mix"))):
        mapping = evidence[key+"_map"]
        same_keys(mapping, original[key], key)
        same_keys(mapping.values(), restored[key], "restored "+key)
        require(len(set(mapping.values())) == len(mapping), "ambiguous recovery mapping")
        for uid, target in mapping.items():
            left, right = original[key][uid], restored[key][target]
            for name in fields:
                expected = inv["source_paths"][left[name]] if name == "path" else left[name]
                require(label(expected) and expected == right[name], f"{key} {uid} differs: {name}")
            if key == "pool":
                require(checksum(absolute(right["path"])) == right["sha256"], "unreadable restored media")
    m = job["manager"]
    require(set(m["entries"]) == set(ROLES) and label(m["library"]) and (label(m["folder"]) or m["folder"] == "")
            and label(m["saved_review"]), "manager scope or unsaved work")
    rows = m["entries"]
    require(rows["original"]["id"] == original["project_id"]
            and rows["validation"]["id"] == restored["project_id"], "manager identity")
    for key in ("id","name"):
        require(len({r[key] for r in rows.values() if label(r[key])}) == len(ROLES), "ambiguous manager entries")
    for role, row in rows.items():
        require(type(row["modified"]) is int and row["modified"] > 0, "manager timestamp")
        if role != "copy":
            require(row["name"] == (original if role == "original" else restored)["name"], "manager snapshot")
        if role != "original":
            require(row["drp_sha256"] == evidence["drp_sha256"], "manager copy not verified")
    require(rows["validation"]["name"] == evidence["temporary_name"], "wrong import name")


def copy_new(src, target, expected):
    """Exclusive create also works on archive volumes without hard links."""
    target.parent.mkdir(parents=True, exist_ok=True)
    require(target.resolve() == target and checksum(src) == expected, "copy path or content changed")
    with src.open("rb") as source, target.open("xb") as out:
        shutil.copyfileobj(source, out, 1024*1024)
        out.flush()
        os.fsync(out.fileno())
    require(checksum(target) == expected == checksum(src), "copy verification failed")


def save_new(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def execute_archive(job, expected):
    inv = inventory(job, staging=True)
    require(expected == inv["token"], "plan changed")
    for dest, key in inv["copies"].items():
        root, rel = key.split("/",1)
        copy_new(inv["paths"][root]/rel, inv["paths"]["archive"]/dest, inv["hashes"][dest])
    after = inventory(job, staging=True)
    require(not after["copies"] and after["token"] == expected, "archive changed")
    return after


def read_manager(pm, m, removed):
    library = pm.GetCurrentProjectLibrary()
    require(library["ProjectLibraryType"] == "Local" and library["ProjectLibraryName"] == m["library"]
            and pm.GetCurrentFolder() == m["folder"], "wrong library or folder")
    names = pm.GetProjectListInCurrentFolder()
    require(isinstance(names, list), "cannot read Project Manager")
    attributes = pm.GetProjectAttributesInCurrentFolder()
    require(isinstance(attributes, dict), "cannot read collaboration state")
    for role, row in m["entries"].items():
        name = row["name"]
        if role in removed:
            require(name not in names, "manager removal not confirmed")
        else:
            require(attributes[name]["liveCollaborationMode"] == "single_user", "shared project")
            require(names.count(name) == 1 and pm.GetProjectLastModifiedTime(name) == row["modified"],
                    "project changed or absent: " + name)
    return set(names)


def verify_loaded(pm, manager, removed, role, job, cut):
    """Load only a closed, saved entry. Never discard edits from an already open project."""
    row = manager["entries"][role]
    read_manager(pm,manager,removed)
    require(pm.GetCurrentProject() is None, "save and close open projects first")
    project = pm.LoadProject(row["name"])
    require(project is not None and project.GetUniqueId() == row["id"]
            and project.GetName() == row["name"], "wrong loaded project")
    current, _ = capture(project,cut)
    base = job["original"] if role == "original" else job["recovery"]["restored"]
    require(sorted(r["path"] for r in current["pool"].values()) ==
            sorted(r["path"] for r in base["pool"].values()), "live pool differs")
    require(sorted(r["edit"] for r in current["timelines"].values()) ==
            sorted(r["edit"] for r in base["timelines"].values()), "live timelines differ")
    if role == "original":
        require(current["pool"] == base["pool"] and
                {k:v["inspection"] for k,v in current["timelines"].items()} ==
                {k:v["inspection"] for k,v in base["timelines"].items()}, "new director edit")
    read_manager(pm,manager,removed)
    require(pm.CloseProject(project) and pm.GetCurrentProject() is None, "project not closed")


def remove_entry(pm, manager, removed, role, job, cut, fresh, check_files):
    row = manager["entries"][role]
    name = row["name"]
    before = read_manager(pm, manager, removed)
    verify_loaded(pm, manager, removed, role, job, cut)
    require(fresh() == job, "decision changed during review")
    check_files()
    require(read_manager(pm, manager, removed) == before, "manager changed")
    require(pm.GetCurrentProject() is None, "project reopened before removal")
    require(pm.DeleteProject(name), "manager removal failed")
    require(read_manager(pm, manager, removed | {role}) == before - {name}, "manager readback differs")


def system_trash(path):
    """Move one item via macOS Foundation, returning its actual destination."""
    require(sys.platform == "darwin", "macOS system Trash required")
    script = """
    ObjC.import('Foundation')
    function run(argv) {
        const url = $.NSURL.fileURLWithPath(argv[0]), result = Ref(), error = Ref()
        if (!$.NSFileManager.defaultManager.trashItemAtURLResultingItemURLError(url, result, error))
            throw Error('Trash unavailable')
        return ObjC.unwrap(result[0].path)
    }
    """
    return subprocess.check_output(["/usr/bin/osascript","-l","JavaScript","-e",script,"--",str(path)],
                                   text=True).rstrip("\n")


def resolve_manager():
    import DaVinciResolveScript
    resolve = DaVinciResolveScript.scriptapp("Resolve")
    require(resolve is not None, "Resolve unavailable")
    return resolve.GetProjectManager()


def capture(project, cut):
    """Read every timeline and bin without selecting, saving or changing them."""
    from rough_cut import clips_in, timelines, uid
    pool, rows, inspections = {}, {}, {}
    for item in clips_in(project.GetMediaPool().GetRootFolder()):
        props = item.GetClipProperty()
        if props.get("Type") == "Timeline" and not props.get("File Path"):
            continue
        p = absolute(props["File Path"])
        require(not props.get("Proxy Media Path"), "resolve proxy binding first")
        require(uid(item) not in pool, "duplicate media identity")
        pool[uid(item)] = dict(path=str(p), sha256=checksum(p))
    for timeline in timelines(project):
        snap = cut.snapshot(uid(project), timeline)
        require(set(snap["sources"]) <= set(pool), "unresolved timeline binding")
        tid = snap["base_id"]
        require(tid not in rows, "duplicate timeline identity")
        # Resolve may assign new object IDs on import. Compare ordered structure and real content.
        slots = {item["id"]: i for i, item in enumerate(snap["items"])}
        edit = []
        for item in snap["items"]:
            row = {k:v for k,v in item.items() if k not in ("id","links","media")}
            row["links"] = sorted(slots[k] for k in item["links"])
            row["media"] = pool[item["media"]]["sha256"] if item["media"] else None
            edit.append(row)
        signature = {k:v for k,v in snap.items() if k not in ("project_id","base_id","sources","items")}
        rows[tid] = dict(inspection=sha(snap), edit=sha([signature,edit]), grade=None, mix=None)
        inspections[tid] = dict(status="inspected", base_sha256=sha(snap), snapshot=snap)
    return dict(project_id=uid(project),name=project.GetName(),pool=pool,timelines=rows,
                complete=True,unresolved=[]), inspections


def cutwright():
    # Only load a sibling installation, never a path supplied by the job.
    root = Path(__file__).resolve().parents[2] / "cutwright" / "scripts"
    require((root/"director_cut.py").is_file(), "install Cutwright alongside Slatewright")
    sys.path.insert(0,str(root))
    import director_cut
    return director_cut


def relink(pm, inv, job, name, cut):
    """Relink a newly imported copy. No edit, save or relink of the director project."""
    from rough_cut import clips_in
    root = inv["paths"]["archive"]
    target = root/job["drp"]
    backup = root/job["director_backup"]
    require(not inv["copies"] and not target.exists() and not target.is_symlink()
            and backup != target and checksum(backup) == job["backup_sha256"], "stage a verified backup first")
    require(pm.GetCurrentProject() is None and label(name) and name not in pm.GetProjectListInCurrentFolder(),
            "need a new name and closed projects")
    require(pm.GetCurrentProjectLibrary()["ProjectLibraryType"] == "Local", "local library required")
    require(pm.ImportProject(str(backup),name), "backup import failed")
    project = pm.GetCurrentProject() or pm.LoadProject(name)
    require(project is not None and project.GetName() == name
            and project.GetUniqueId() != job["original"]["project_id"], "copy identity")
    current,_ = capture(project,cut)
    old = job["original"]
    def edits(row):
        return sorted(t["edit"] for t in row["timelines"].values())
    require(edits(current) == edits(old) and sorted(r["path"] for r in old["pool"].values()) ==
            sorted(r["path"] for r in current["pool"].values()), "director backup mismatch")
    pool = project.GetMediaPool()
    for clip in clips_in(pool.GetRootFolder()):
        row = current["pool"].get(clip.GetUniqueId())
        if row is None:
            continue
        source = row["path"]
        dest = Path(inv["source_paths"][source])
        require(Path(source).name == dest.name and checksum(dest) == row["sha256"], "unsafe relink")
        if str(dest) != source:
            require(pool.RelinkClips([clip],str(dest.parent)), "relink failed")
        require(clip.GetClipProperty("File Path") == str(dest), "unexpected relink path")
    after,_ = capture(project,cut)
    require(edits(after) == edits(old) and sorted(r["path"] for r in after["pool"].values()) ==
            sorted(inv["source_paths"][r["path"]] for r in old["pool"].values()), "copy differs")
    require(pm.GetCurrentProject().GetUniqueId() == project.GetUniqueId() and pm.SaveProject(),
            "copy save failed")
    require(not target.exists() and not target.is_symlink() and target.resolve() == target
            and pm.ExportProject(name,str(target),True), "copy export failed")
    return dict(id=project.GetUniqueId(),name=name,modified=pm.GetProjectLastModifiedTime(name),
                drp_sha256=checksum(target))


def import_drp(pm, inv, job, name):
    path = inv["paths"]["archive"]/job["drp"]
    require(not inv["copies"] and label(name) and name not in pm.GetProjectListInCurrentFolder()
            and pm.GetCurrentProject() is None, "need complete archive, unused name and closed projects")
    require(checksum(path) == inv["hashes"][job["drp"]], "DRP changed")
    require(pm.GetCurrentProjectLibrary()["ProjectLibraryType"] == "Local", "local library required")
    require(pm.ImportProject(str(path), name), "import failed")
    project = pm.GetCurrentProject() or pm.LoadProject(name)
    require(project is not None and project.GetName() == name
            and project.GetUniqueId() != job["decision"]["project_id"], "temporary import not verified")
    return project


def check_live_paths(inv):
    p = inv["paths"]
    desktop = p["desktop"]
    require(desktop.parent == (Path.home()/"Desktop").resolve() and not desktop.name.startswith("."),
            "not a dedicated Desktop child")
    archive = p["archive"]
    require(sys.platform == "darwin" and len(archive.parts) >= 4 and archive.parts[1] == "Volumes"
            and Path(*archive.parts[:3]).is_mount(), "mounted archive volume required")
    info = plistlib.loads(subprocess.check_output(["/usr/sbin/diskutil","info","-plist",str(Path(*archive.parts[:3]))]))
    require(label(inv["volume"]) and info.get("VolumeUUID") == inv["volume"], "wrong archive volume")


def archive_check(inv):
    root = inv["paths"]["archive"]
    for dest, value in inv["hashes"].items():
        require(checksum(root/dest) == value, "archive changed: "+dest)


def verified_token(job, manifest):
    return sha(["verified",job,manifest])


def cleanup(job, expected, journal, pm, move, fresh, cut, live=check_live_paths):
    """Keep recovery receipts outside any managed root. Never infer success from absence."""
    require(expected == verified_token(job,job["manifest"]), "unverified or stale plan")
    require(job["cleanup_authorized"] is True and job["decision"]["action"] == "closeout",
            "cleanup not authorized")
    journal = absolute(str(journal))
    for value in job["roots"].values():
        p = absolute(value)
        require(p not in journal.parents and journal != p, "keep receipts outside managed roots")
    require(journal.is_dir(), "receipt directory required")
    import fcntl
    require(not any((journal/key).is_symlink() for key in (".lock","next.json","state.json")), "linked journal")
    with (journal/".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        record = journal/"state.json"
        state = load(record) if record.exists() else dict(token=expected, removed=[], moved={}, desktop=None)
        require(state["token"] == expected and list(ROLES[:len(state["removed"])]) == state["removed"]
                and set(state["moved"]) <= set(job["discard"]), "unrelated receipts")
        manager = job["manager"]
        removed = set(state["removed"])
        moved = state["moved"]

        def save():
            tmp = journal/"next.json"
            save_new(tmp,state)
            os.replace(tmp,record)

        def recheck():
            require(fresh() == job, "instructions changed")
            inv = inventory(job, moved)
            live(inv)
            require(verified_token(job,inv["hashes"]) == expected and inv["desktop"], "replan changed or empty folder")
            verify_restore(job,inv)
            read_manager(pm, manager, removed)
            return inv

        if state["desktop"] is None:
            reserved = absolute(job["roots"]["archive"])/"Documents"/("Closeout-"+expected[:16]+".json")
            require(not reserved.exists() and not reserved.is_symlink(), "prior archive receipt")
            require(not (journal/"COMPLETION_SNAPSHOT.json").exists(), "prior closeout found")
            require(not (journal/"next.json").exists(), "unfinished receipt: reconcile before continuing")
            inv = recheck()
            for role in ROLES:
                if role not in removed:
                    verify_loaded(pm,manager,removed,role,job,cut)
            recheck()
            if not record.exists():
                save()
            for key in sorted(job["discard"]):
                if key in moved:
                    continue
                root, rel = key.split("/",1)
                live(inv)
                read_manager(pm, manager, removed)
                require(pm.GetCurrentProject() is None, "project reopened")
                path = inv["paths"][root]/rel
                require(fresh() == job and checksum(path) == job["discard"][key]["sha256"], "candidate changed")
                moved[key] = move(path)
                require(not path.exists() and checksum(absolute(moved[key])) == job["discard"][key]["sha256"],
                        "move not confirmed")
                save()
            for role in ROLES:
                if role in removed:
                    continue
                inv = recheck()
                remove_entry(pm, manager, removed, role, job, cut, fresh, recheck)
                state["removed"].append(role)
                removed.add(role)
                save()
            inv = recheck()
            desktop = inv["paths"]["desktop"]
            require(scan(desktop) == inv["desktop"] and fresh() == job, "desktop changed")
            live(inv)
            require(pm.GetCurrentProject() is None, "project reopened before final move")
            state["desktop"] = move(desktop)
            require(not desktop.exists() and scan(absolute(state["desktop"])) == inv["desktop"],
                    "desktop move not confirmed")
            save()
        live(dict(paths={k:absolute(v) for k,v in job["roots"].items()},volume=job["volume_uuid"]))
        require(removed == set(ROLES) and set(moved) == set(job["discard"])
                and not absolute(job["roots"]["desktop"]).exists(), "incomplete cleanup")
        read_manager(pm, manager, removed)
        expected_files = {k[8:]:job["manifest"][v] for k,v in job["keep"].items() if k.startswith("desktop/")}
        require(scan(absolute(state["desktop"])) == expected_files, "desktop receipt differs")
        archive_check(dict(paths={"archive":absolute(job["roots"]["archive"])},hashes=job["manifest"]))
        receipt = journal/"COMPLETION_SNAPSHOT.json"
        snapshot = dict(film=job["film"], decision=job["decision"], verified_token=expected,
                        delivery=job["delivery"], archive=job["roots"]["archive"], volume_uuid=job["volume_uuid"],
                        recovery=job["drp"], restore_evidence=job["recovery"],
                        manifest=job["manifest"], receipts=state,
                        external_delivery="unknown",publication="unknown",memory="unverified")
        if receipt.exists():
            require(load(receipt) == snapshot, "different closeout snapshot")
        else:
            save_new(receipt,snapshot)
        destination = absolute(job["roots"]["archive"])/"Documents"/("Closeout-"+expected[:16]+".json")
        if destination.exists():
            require(checksum(destination) == checksum(receipt), "archive receipt differs")
        else:
            copy_new(receipt,destination,checksum(receipt))
        return state


def report(job, inv, status):
    return dict(status=status, film=job["film"], decision=job["decision"]["reference"],
                token=verified_token(job,inv["hashes"]) if status == "EVIDENCE_MATCH" else inv["token"],
                manifest=inv["hashes"], pending_copies=inv["copies"],
                candidates=job["discard"], recovery=job["drp"],
                desktop_files=len(inv["desktop"]), desktop=job["roots"]["desktop"],
                manager=job.get("manager",{}).get("entries",{}),
                external_delivery="unknown", publication="unknown")


def run(args):
    job = load(args.job)
    if args.action == "list":
        require(job["decision"]["action"] == "closeout" and job["record_status"] == "open"
                and job["latest"] == job["decision"]["reference"] and job["decision"]["film"] == job["film"],
                "not a current closeout")
        return {k+"/"+rel:v for k,p in roots(job).items() for rel,v in scan(p).items()}
    if args.action == "apply":
        evidence_file = Path(args.job).resolve()
        require(not any(absolute(root) in evidence_file.parents for root in job["roots"].values()),
                "keep job outside all managed folders")
        require(args.journal and args.token, "verified token and private journal required")
        state = cleanup(job,args.token,args.journal,resolve_manager(),system_trash,lambda:load(args.job),cutwright())
        return dict(status="CLEANED",film=job["film"],recovery=job["drp"],receipts=state,
                    external_delivery="unknown",publication="unknown")
    inv = inventory(job, staging=args.action in ("plan","archive","relink"))
    if args.action == "plan":
        return report(job,inv,"PLANNED")
    if args.action == "archive":
        check_live_paths(inv)
        return report(job,execute_archive(job,args.token),"COPIED")
    if args.action == "relink":
        check_live_paths(inv)
        require(args.token == inv["token"], "plan changed before relink")
        return relink(resolve_manager(),inv,job,args.name,cutwright())
    if args.action == "import":
        check_live_paths(inv)
        require(args.token == inv["token"], "review current plan before import")
        cut = cutwright()
        pm = resolve_manager()
        project = import_drp(pm,inv,job,args.name)
        restored, _ = capture(project,cut)
        return dict(import_path=str(inv["paths"]["archive"]/job["drp"]),
                    drp_sha256=inv["hashes"][job["drp"]], temporary_name=args.name, restored=restored)
    verify_restore(job,inv)
    return report(job,inv,"EVIDENCE_MATCH")


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("action",choices=("capture","list","plan","archive","relink","import","verify","apply"))
    parser.add_argument("job",help="job JSON or current project ID for capture")
    parser.add_argument("--token")
    parser.add_argument("--name")
    parser.add_argument("--journal",type=Path)
    args = parser.parse_args()
    try:
        if args.action == "capture":
            project = resolve_manager().GetCurrentProject()
            require(project is not None and project.GetUniqueId() == args.job, "wrong project")
            original, inspections = capture(project,cutwright())
            result = dict(original=original, inspections=inspections)
        else:
            result = run(args)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except Exception as error:
        print(json.dumps(dict(status="HOLD",reason=str(error)),ensure_ascii=False))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
