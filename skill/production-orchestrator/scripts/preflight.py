"""Offline comparison only. Never calls a service, grants permission or submits."""
import hashlib
import json
import re
import sys
from check_resume import assess


def label(value):
    return (isinstance(value, str) and value == value.strip() and value.isprintable()
            and value.casefold() not in {"", "?", "-", "unknown", "null", "none", "n/a", "tbd", "未知", "待核实"})


def fields(obj, keys):
    if not isinstance(obj, dict) or set(obj) != set(keys.split()):
        raise ValueError("missing or unexpected fields")


def labels(items):
    if not isinstance(items, list) or not all(map(label, items)) or len(set(items)) != len(items):
        raise ValueError("expected distinct labels")


def compare(plan, observed):
    """Compare one approved unit with a compiler record or a platform readback."""
    keys = "scope project model mode ratio resolution seconds count sound prompt_sha256 images text"
    fields(plan, keys)
    fields(observed, keys)
    issues = []
    for obj in (plan, observed):
        for key in keys.split()[:6]:
            if not label(obj[key]):
                raise ValueError(key)
        if any(type(obj[k]) is not int or obj[k] <= 0 for k in ("seconds", "count")):
            raise ValueError("invalid duration/count")
        if type(obj["sound"]) is not bool:
            raise ValueError("unverified sound")
        digest = obj["prompt_sha256"]
        if not label(digest) or len(digest) != 64 or set(digest) - set("0123456789abcdef"):
            raise ValueError("invalid prompt digest")
        labels(obj["text"])
        if not isinstance(obj["images"], list):
            raise ValueError("missing image list")
        for image in obj["images"]:
            fields(image, "role node content")
            if not all(map(label, image.values())):
                raise ValueError("incomplete binding")
        roles = [image["role"] for image in obj["images"]]
        labels(roles)
        if set(roles).intersection(obj["text"]):
            raise ValueError("conflicting reference mode")
    for k in keys.split():
        if k == "images":
            needed = [i["role"] for i in plan[k]]
            given = [i["role"] for i in observed[k]]
            issues += ["missing:" + role for role in needed if role not in given]
            issues += ["unexpected:" + role for role in given if role not in needed]
            if given != needed:
                issues.append("image_sequence")
            for index, (a, b) in enumerate(zip(plan[k], observed[k]), 1):
                if a != b:
                    issues.append("binding:" + str(index))
        elif plan[k] != observed[k]:
            issues.append(k)
    return issues


def restore_image_slots(prompt, slots):
    """Only restore explicit canvas slots via the ordered, approved source indices."""
    if not isinstance(prompt, str) or not isinstance(slots, list) or any(
            type(n) is not int or n < 1 for n in slots) or len(set(slots)) != len(slots):
        raise ValueError("ambiguous image slots")
    def token(match):
        position = int(match.group(1))
        if position > len(slots):
            raise ValueError("unmapped image slot")
        return "@Image " + str(slots[position - 1])
    if re.search(r"@Image\s*\d", prompt):
        raise ValueError("mixed image syntax")
    restored = re.sub(r"\{\{Image ([1-9][0-9]*)\}\}", token, prompt)
    if "{{" in restored or "}}" in restored:
        raise ValueError("unresolved placeholder")
    return restored


def audit_snapshot(data, issues, recorded=False):
    """Extra offline fixtures. No provider is trusted to certify a live request."""
    audit = data["audit"]
    fields(audit, "kind scope model storyboard scene history remaining forecast unit" +
           (" slots" if isinstance(audit, dict) and "slots" in audit else ""))
    if audit["kind"] != ("recorded" if recorded else "simulation"):
        issues.append("platform_readback_unavailable")
    control = data["control"]
    budget = data["budget"]
    scope = control["scope"]
    if not label(scope):
        raise ValueError("scope")
    if audit["scope"] != scope:
        issues.append("storyboard:scope")
    if not label(audit["unit"]):
        issues.append("budget_unit")
    model = audit["model"]
    fields(model, "id version variant")
    if not all(map(label, model.values())):
        raise ValueError("model identity")
    if ("flash" in re.split("[._/-]", model["id"].casefold())
            and model["variant"].casefold() in ("standard", "normal", "普通版")):
        issues.append("model_variant_conflict")
    if not isinstance(audit["storyboard"], list) or not audit["storyboard"]:
        raise ValueError("storyboard")
    required, written, excluded = [], [], []
    for row in audit["storyboard"]:
        fields(row, "role shot time view use node content")
        if not all(label(row[k]) for k in ("role", "shot", "time", "view")):
            raise ValueError("unscoped storyboard role")
        if row["use"] == "image":
            if not label(row["node"]) or not label(row["content"]):
                raise ValueError("unidentified reference")
            required.append(row)
        elif row["use"] in ("text", "forbidden") and row["node"] is None and row["content"] is None:
            (written if row["use"] == "text" else excluded).append(row["role"])
        else:
            raise ValueError("reference use")
    labels([r["role"] for r in audit["storyboard"]])
    slots = audit.get("slots")
    if "slots" in audit:
        if not isinstance(slots, list) or len(slots) != len(required):
            raise ValueError("image slot count")
        tokens = re.findall(r"@Image ([1-9][0-9]*)\b", str(data["approved"]["prompt"]))
        if set(map(int,tokens)) != set(slots):
            issues.append("approved:slot_map")
    for name in ("approved", "compiled", "readback"):
        rec = data[name]
        p = rec["payload"]
        if rec["identity"] != model or p["model"] != model["id"]:
            issues.append(name + ":model_identity")
        prompt = rec["prompt"]
        if name == "readback" and slots is not None:
            prompt = restore_image_slots(prompt, slots)
        elif isinstance(prompt, str) and "{{Image" in prompt:
            issues.append(name + ":unmapped_placeholder")
        if (not isinstance(prompt, str) or not prompt.strip()
                or hashlib.sha256(prompt.encode()).hexdigest() != p["prompt_sha256"]):
            issues.append(name + ":prompt_digest")
        if not isinstance(rec["mapping"], list) or len(rec["mapping"]) != len(p["images"]):
            raise ValueError(name + ":mapping")
        present = []
        for img, use in zip(p["images"], rec["mapping"]):
            fields(use, "role shot time view")
            if use["role"] != img["role"]:
                issues.append(name + ":role_order")
            present.append(dict(use, **img, use="image"))
        if present != required:
            issues.append(name + ":storyboard_binding")
        roles = [i["role"] for i in present]
        issues.extend(name + ":missing:" + r["role"] for r in required if r["role"] not in roles)
        if p["text"] != written or set(excluded).intersection(roles + p["text"]):
            issues.append(name + ":storyboard_usage")
    observed = data["readback"]
    if (observed["request"] != control["request"] or observed["unit"] != audit["unit"]
            or type(observed["quote"]) is not int or observed["quote"] != budget["quote"]):
        issues.append("readback:request_or_quote")
    # Compare each other necessary commitment once, outside pending and this request.
    costs = audit["remaining"]
    if not isinstance(costs, dict) or scope in costs or any(
            not label(k) or type(v) is not int or v < 0 for k, v in costs.items()):
        raise ValueError("remaining work")
    if sum(costs.values()) != budget["needed"]:
        issues.append("reserve_mismatch")
    forecast = audit["forecast"]
    total = budget["charged"] - budget["refunded"] + budget["pending"] + budget["quote"] + sum(costs.values())
    if type(forecast) is not int or not total <= forecast <= budget["limit"]:
        issues.append("forecast_unknown_or_outside_budget")
    scene = audit["scene"]
    fields(scene, "id gu demo result approval baseline reviewed")
    parts = scope.split("/")
    if (not all(label(scene[k]) for k in ("id", "gu", "demo"))
            or len(parts) < 5 or not all(map(label, parts)) or parts[-3:-1] != [scene["id"], scene["gu"]]):
        issues.append("scene_scope")
    if scene["gu"] == scene["demo"]:
        if data["approved"]["payload"]["count"] != 1:
            issues.append("demo_single_only")
    else:
        base = scene["baseline"]
        fields(base, "blocking eyeline props camera")
        if (not all(map(label, base.values())) or not label(scene["result"])
                or not label(scene["approval"]) or scene["reviewed"] != scope
                or scene["result"].split("/")[:-1] != [scene["id"], scene["demo"]]
                or not label(scene["result"].split("/")[-1])):
            issues.append("demo_unconfirmed")
    history = audit["history"]
    fields(history, "paused unresolved submitted resume_for rechecked")
    if history["unresolved"] != []:
        issues.append("unresolved_project_tasks")
    submitted = history["submitted"]
    if not isinstance(submitted, dict) or set(submitted) != set(control["prior"]) or not all(map(label, submitted.values())):
        raise ValueError("incomplete request history")
    if scene["gu"] != scene["demo"] and "/".join(parts[:-3] + [str(scene["result"])]) not in submitted.values():
        issues.append("demo_result_not_in_history")
    if set(costs).intersection(submitted.values()):
        issues.append("already_submitted_reserve")
    if scope in submitted.values():
        issues.append("duplicate_scope")
    if history["paused"] is not None or control["state"] == "resuming":
        if (not label(history["paused"]) or control["state"] != "resuming"
                or history["resume_for"] != history["paused"] or history["rechecked"] != control["request"]):
            issues.append("resume_requires_fresh_checks")
    elif history["resume_for"] is not None or history["rechecked"] is not None or control["director_resume"] is not None:
        issues.append("stale_resume")


def inspect(data, *, recorded=False):
    extended = isinstance(data, dict) and "audit" in data
    fields(data, "approved compiled readback forbidden control budget" + (" audit" if extended else ""))
    issues = []
    records = []
    for name in ("approved", "compiled", "readback"):
        record = data[name]
        extra = " identity mapping prompt" if extended else ""
        if extended and name == "readback":
            extra += " request unit quote"
        fields(record, "source payload" + extra)
        records.append(record)
    labels([r["source"] for r in records])
    labels([r["source"].casefold() for r in records])
    if len({id(r["payload"]) for r in records}) < 3:
        issues.append("copied_evidence")
    if re.search(r"^(plan|approved|decision|compiler|compiled|copy|expected|live|real|计划|编译|复制|实况)(?:$|[ /:_-])",
                 records[2]["source"], re.I):
        issues.append("unverified_readback")
    if extended and not recorded and not re.fullmatch(r"(mock|simulation|fixture)(?:[/:_-].+)?", records[2]["source"], re.I):
        issues.append("simulation_source_required")
    labels(data["forbidden"])
    banned = set(data["forbidden"])
    for name in ("compiled", "readback"):
        issues += [name + ":" + x for x in compare(data["approved"]["payload"], data[name]["payload"])]
    for record in records:
        for image in record["payload"]["images"]:
            if banned.intersection((image["role"], image["node"], image["content"])):
                issues.append("forbidden:" + image["role"])
    control = data["control"]
    fields(control, "scope request prior state dependencies current director_resume")
    if not label(control["request"]) or control["scope"] != records[0]["payload"]["scope"]:
        issues.append("request_scope")
    labels(control["prior"])
    if control["request"] in control["prior"]:
        issues.append("duplicate")
    if control["state"] not in ("new", "resuming"):
        issues.append("paused_or_unresolved")
    if control["state"] == "resuming" and not label(control["director_resume"]):
        issues.append("resume_unconfirmed")
    if control["dependencies"] is not True or control["current"] is not True:
        issues.append("stale_or_pending")
    budget = data["budget"]
    fields(budget, "limit charged refunded pending needed quote paid_ok confirmed")
    reasons, _ = assess({"exploration": dict(budget, explore_ok=True)})
    issues += reasons
    if extended:
        audit_snapshot(data, issues, recorded)
    return sorted(set(issues))


def check(data, *, strict=False):
    try:
        problems = inspect(data)
        if strict and "audit" not in data:
            problems.append("audit_required")
    except (KeyError, TypeError, ValueError) as exc:
        problems = ["invalid_input:" + str(exc)]
    return dict(status="HOLD" if problems else "OFFLINE_MATCH", reasons=problems, can_submit=False)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate field")
    return dict(pairs)


if __name__ == "__main__":
    if sys.argv[1:2] in (["register"], ["prepare"], ["note"]):
        from package_gate import intake
        sys.exit(intake(sys.argv[1:]))
    if "--package" in sys.argv[1:]:
        from package_gate import main
        sys.exit(main())
    try:
        if sys.argv[1:] not in ([], ["--strict"]):
            raise ValueError("invalid option")
        result = check(json.load(sys.stdin, object_pairs_hook=unique), strict=bool(sys.argv[1:]))
    except (ValueError, RecursionError):
        result = dict(status="HOLD", reasons=["invalid_json"], can_submit=False)
    print(json.dumps(result))
    sys.exit(1 if result["reasons"] else 0)
