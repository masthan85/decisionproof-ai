"""Generate a structured request for quotation from an approved specification."""
from __future__ import annotations

import io

from financial_engine.money import fmt
from evidence_engine.types import CATEGORY_LABEL


def build_rfq(event_title: str, requirement: str, spec: dict, criteria: dict) -> dict:
    term = criteria.get("term_months", 36)
    cats = criteria.get("required_cost_categories", [])
    sections = {
        "Business objectives": requirement.strip(),
        "Scope of work": "\n".join(f"- {r['text']}" for r in spec.get("functional", [])) or "- To be confirmed",
        "Deliverables": "- Implemented and accepted platform\n- Migrated data reconciled to source\n- Documentation and handover",
        "Technical requirements": "\n".join(f"- {r['text']}{' (mandatory)' if r['mandatory'] else ''}"
                                            for r in spec.get("functional", []) + spec.get("non_functional", [])),
        "Commercial requirements": (f"- Prices for a {term}-month term in GBP, or state the currency used\n"
                                    "- Price every line below, or state that it is included. A line left blank is treated as not stated, never as zero.\n"
                                    + "\n".join(f"  - {CATEGORY_LABEL[c]}" for c in cats)),
        "Pricing structure": "- State whether each price is one-off, monthly, annual or for the whole term\n- State any annual price increase, minimum commitment, optional item and exit charge",
        "Service levels": "- Availability target, support hours and response times",
        "Security expectations": "- Evidence of any certification you claim (a certificate, not only a statement)",
        "Implementation milestones": "- Discovery, build, migration, acceptance and go-live, with dates",
        "Acceptance criteria": "- Migrated totals reconcile to source records\n- Agreed reports produce matching figures",
        "Supplier response requirements": "- One priced schedule and one proposal document\n- Clarification questions and answers are shared with all bidders without naming who asked",
        "Evaluation methodology": _method(criteria),
    }
    md = f"# Request for quotation: {event_title}\n\n_Synthetic demonstration document._\n\n" + "\n\n".join(
        f"## {k}\n\n{v}" for k, v in sections.items())
    return {"sections": sections, "markdown": md}


def _method(criteria: dict) -> str:
    if criteria.get("mode") == "weighted":
        w = criteria.get("weights", {})
        return "- Weighted scoring after mandatory checks:\n" + "\n".join(f"  - {k.replace('_', ' ').capitalize()}: {v}%" for k, v in w.items())
    return ("- Mandatory requirements must be met\n- Lowest verified total cost over the term wins\n"
            "- A missing price that could change the result will be clarified before any award")


def rfq_docx(md: str) -> bytes:
    from docx import Document

    d = Document()
    for line in md.splitlines():
        if line.startswith("# "):
            d.add_heading(line[2:], level=1)
        elif line.startswith("## "):
            d.add_heading(line[3:], level=2)
        elif line.strip():
            d.add_paragraph(line.lstrip("- ").strip(), style="List Bullet" if line.lstrip().startswith("- ") else None)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()
