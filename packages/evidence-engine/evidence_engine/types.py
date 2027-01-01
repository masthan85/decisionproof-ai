from __future__ import annotations

from dataclasses import asdict, dataclass, field
from decimal import Decimal
from typing import Optional
from .pricing import PricingTerms

CATEGORIES = ["licence", "implementation", "support", "migration", "hosting", "training", "exit", "discount", "other"]
CATEGORY_LABEL = {
    "licence": "Licence", "implementation": "Implementation", "support": "Support", "migration": "Migration",
    "hosting": "Hosting", "training": "Training", "exit": "Exit charges", "discount": "Discount", "other": "Other",
}
# Evidence status vocabulary shown in the product
STATUSES = ["verified", "calculated", "missing", "assumed", "contradictory", "unreadable",
            "requires_clarification", "human_verified"]
BASES = ["one_time", "per_month", "per_year", "per_term", "included", "excluded", "unknown"]


@dataclass
class Evidence:
    document_id: str
    document_name: str
    document_version: int
    locator: dict
    quote: str
    method: str
    gate: str = "pending"  # passed | failed | pending
    gate_reason: str = ""

    def to_dict(self):
        return asdict(self)


@dataclass
class CostLine:
    supplier: str
    category: str
    basis: str
    amount: Optional[Decimal]          # as stated, in `currency`
    currency: str
    qualifiers: list[str] = field(default_factory=list)  # estimated, optional, conditional, from, escalation:3
    evidence: Optional[Evidence] = None
    term_months: Optional[int] = None  # stated term for per_term lines
    escalation_pct: Optional[Decimal] = None
    min_months: Optional[int] = None  # shortest contract the supplier will accept at this price
    status: str = "verified"
    note: str = ""
    duplicate_of: Optional[int] = None
    id: int = 0
    pricing: PricingTerms | None = None

    @property
    def key(self) -> str:
        return f"{self.supplier}::{self.category}"
