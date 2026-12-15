"""Executive decision report, built only from the stored decision snapshot."""
from __future__ import annotations


def build_report(ev, lv, versions: list, approvals: list) -> dict:
    s = lv.snapshot
    d = s["decision"]
    rec = d.get("recommended")
    sup = s["suppliers"]
    return {
        "title": ev.title,
        "event_id": ev.id,
        "decision_version": lv.version,
        "state": d["state"], "state_label": d["state_label"],
        "recommended": rec,
        "verified_total": sup[rec]["display"] if rec else None,
        "explanation": d["explanation"],
        "next_action": d["next_action"],
        "comparison": [{"supplier": r["supplier"], "total": r["display"], "complete": r["complete"]} for r in d["ranking"]],
        "headline_findings": d["headline_findings"],
        "conditions_that_change_it": [t["explanation"] for t in d["thresholds"] if t["can_change_winner"]],
        "gaps_that_cannot_change_it": [t["explanation"] for t in d["thresholds"] if not t["can_change_winner"]],
        "missing_information": [f"{n}: {', '.join(x['unknowns'])}" for n, x in sup.items() if x["unknowns"]],
        "assumptions": [f"{n}: {a}" for n, x in sup.items() for a in x["assumptions"]],
        "risks": [f["detail"] for f in s["findings"] if f["severity"] in ("critical", "major")],
        "alternatives": [r["supplier"] for r in d["ranking"] if r["supplier"] != rec],
        "evidence": [{"supplier": l["supplier"], "cost": l["label"], "document": l["evidence"]["document_name"],
                      "location": l["evidence"]["locator"], "quote": l["evidence"]["quote"], "gate": l["evidence"]["gate"]}
                     for l in s["lines"] if l["evidence"]],
        "approvals": approvals,
        "history": versions,
        "award": ev.award,
        "rates_version": s.get("rates_version"),
        "synthetic": bool(ev.is_demo),
    }


def _loc(loc: dict) -> str:
    if "page" in loc:
        return f"page {loc['page']}"
    if "cell" in loc:
        return f"{loc.get('sheet', 'sheet')} {loc['cell']}"
    if "paragraph" in loc:
        return f"paragraph {loc['paragraph']}"
    if "line" in loc:
        return f"line {loc['line']}"
    return ", ".join(f"{k} {v}" for k, v in loc.items())


def to_markdown(r: dict) -> str:
    out = [f"# Decision report: {r['title']}", "",
           "_Synthetic demonstration data._" if r["synthetic"] else "",
           f"**Status:** {r['state_label']} (decision version {r['decision_version']})", "",
           f"**Recommended supplier:** {r['recommended'] or 'None justified yet'}"
           + (f" at {r['verified_total']}" if r["verified_total"] else ""), "", r["explanation"], "",
           f"**Next action:** {r['next_action']}", "", "## Commercial comparison", "", "| Supplier | Total over the term |", "| --- | --- |"]
    out += [f"| {c['supplier']} | {c['total']} |" for c in r["comparison"]]
    for title, key in [("Headline prices that mislead", "headline_findings"), ("What would change the recommendation", "conditions_that_change_it"),
                       ("Gaps checked that cannot change it", "gaps_that_cannot_change_it"), ("Missing information", "missing_information"),
                       ("Assumptions", "assumptions"), ("Material risks", "risks")]:
        if r[key]:
            out += ["", f"## {title}", ""] + [f"- {x}" for x in r[key]]
    out += ["", "## Evidence", "", "| Supplier | Cost | Source | Quote | Check |", "| --- | --- | --- | --- | --- |"]
    out += [f"| {e['supplier']} | {e['cost']} | {e['document']}, {_loc(e['location'])} | {e['quote'].replace('|', '/')} | {e['gate']} |" for e in r["evidence"]]
    out += ["", "## Human approvals", ""] + [f"- {a['gate']}: {a['outcome']} by {a['actor']} ({a['role']}){' · ' + a['reason'] if a['reason'] else ''}" for a in r["approvals"]]
    out += ["", "## Decision history", ""] + [f"- v{h['version']} ({h['trigger']}): {h['state_label']}, recommended {h['recommended'] or 'none'}" for h in r["history"]]
    out += ["", f"_Currency conversions use {r['rates_version']} demonstration rates._"]
    return "\n".join(out)
