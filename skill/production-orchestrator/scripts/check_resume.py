"""Compare handoff evidence per scope. No project access or execution authority."""
import json
import sys


def label(value):
    return isinstance(value, str) and value.strip().casefold() not in (
        "", "?", "unknown", "pending", "n/a", "tbd", "未知", "待核实", "待确认", "未确认")


# These are evidence checks, never instructions to execute a tool.
ACTIONS = {
    "rushes": {"file", "deliver_rushes"},
    "first_cut": {"file", "review", "assemble", "deliver_cut"},
    "revision": {"review", "trim_same_shot", "deliver_revision"},
    "takeover": {"return_materials", "report"},
    "feedback": {"report"},
}


def assess(item):
    reasons = []
    details = {}
    if "delivery" in item:
        delivery = item["delivery"]
        action = item.get("action")
        if not label(delivery) or delivery not in ACTIONS or not label(action):
            raise ValueError("invalid delivery")
        if action not in ACTIONS[delivery]:
            reasons.append("outside_delivery")
        # A prior acknowledgement for the same source can predate a change of brief.
        if isinstance(item.get("receipt"), dict) and any(
                item["receipt"].get(key) != item[key] for key in ("delivery", "action")):
            reasons.append("changed_brief")
    elif "action" in item:
        raise ValueError("delivery required")

    if "evidence" in item:
        evidence = item["evidence"]
        if not isinstance(evidence, dict) or not evidence:
            raise ValueError("empty comparison")
        differences = {}
        for key, pair in evidence.items():
            if not label(key) or not isinstance(pair, dict) or set(pair) != {"expected", "actual"}:
                raise ValueError("invalid comparison")
            expected, actual = pair["expected"], pair["actual"]
            if (not isinstance(expected, dict) or not expected
                    or not all(label(k) and label(v) for k, v in expected.items())
                    or (actual is not None and (not isinstance(actual, dict)
                        or not all(label(k) and (v is None or label(v)) for k, v in actual.items())))):
                raise ValueError("invalid fields")
            actual = actual or {}
            delta = sorted(k for k in expected.keys() | actual.keys()
                           if k not in expected or actual.get(k) != expected[k])
            if delta:
                differences[key] = delta
        if differences:
            reasons.append("evidence_mismatch")
            details["differences"] = differences

    if "exploration" in item:
        budget = item["exploration"]
        numbers = ("limit", "charged", "refunded", "pending", "needed", "quote")
        flags = ("paid_ok", "explore_ok", "confirmed")
        if (not isinstance(budget, dict) or set(budget) != set(numbers + flags)
                or not all(type(budget[k]) is int and budget[k] >= 0 for k in numbers)
                or not all(type(budget[k]) is bool for k in flags)
                or budget["refunded"] > budget["charged"]):
            raise ValueError("invalid budget")
        if not budget["paid_ok"] or not budget["explore_ok"]:
            reasons.append("permission_missing")
        if not budget["confirmed"]:
            reasons.append("budget_unverified")
        else:
            margin = (budget["limit"] - budget["charged"] + budget["refunded"]
                      - budget["pending"] - budget["needed"])
            details["exploration_margin"] = margin
            if budget["quote"] > margin:
                reasons.append("protect_required_work")
    return reasons, details


def check(item):
    def incomplete():
        return {"scope": item.get("scope") if isinstance(item, dict) else None,
                "status": "incomplete", "reasons": ["invalid_input"]}

    if not isinstance(item, dict):
        return incomplete()
    fields = ("scope", "target", "next")
    if not all(label(item.get(k)) for k in fields):
        return incomplete()
    sources, current = item.get("sources"), item.get("current")
    holds = item.get("holds")
    if (not isinstance(sources, dict) or not sources
            or not all(label(k) and label(v) for k, v in sources.items())
            or not isinstance(current, dict)
            or not all(label(k) and (v is None or label(v)) for k, v in current.items())
            or not isinstance(holds, list) or not all(map(label, holds))
            or not isinstance(item.get("sent"), bool)):
        return incomplete()

    try:
        reasons, details = assess(item)
    except ValueError:
        return incomplete()
    missing = sorted(k for k in sources if current.get(k) is None)
    changed = sorted(k for k, v in sources.items()
                     if current.get(k) is not None and current[k] != v)
    added = sorted(current.keys() - sources.keys())
    if missing:
        reasons.append("unverified_source")
    if changed or added:
        reasons.append("recheck_dependencies")

    receipt = item.get("receipt")
    if receipt is None:
        ack = "pending" if item["sent"] else "unconfirmed"
    elif not isinstance(receipt, dict) or not all(
            receipt.get(k) == item[k] for k in (*fields, "sources")):
        ack = "mismatch"
    else:
        # A role may have received the brief by reading the shared entry directly.
        ack = "matched"
    if isinstance(receipt, dict) and ("stop" in item or "stop" in receipt):
        if not label(item.get("stop")) or item["stop"] != receipt.get("stop"):
            reasons.append("changed_stop")
            ack = "mismatch"
    if "changed_brief" in reasons:
        ack = "mismatch"
    if ack != "matched":
        reasons.append("check_receipt")
    if holds:
        reasons.append("on_hold")
    return {"scope": item["scope"], "status": "review" if reasons else "consistent",
            "receipt": ack, "reasons": reasons, "missing": missing,
            "changed": changed, "added": added, "holds": holds, **details}


def main():
    try:
        items = json.load(sys.stdin)
        if not isinstance(items, list) or not items:
            raise ValueError("expected a nonempty list")
        results = [check(item) for item in items]
    except (ValueError, RecursionError):
        print("Invalid handoff input", file=sys.stderr)
        return 2
    print(json.dumps(results, ensure_ascii=False))
    return 2 if any(r["status"] == "incomplete" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
