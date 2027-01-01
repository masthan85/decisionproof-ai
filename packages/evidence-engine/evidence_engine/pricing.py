"""Describe one commercial clause. Unrecognised denominators never default to one."""
from dataclasses import dataclass
import re
from .language import without_minimum_period


@dataclass(frozen=True)
class PricingTerms:
    # CostLine owns amount (the original rate), currency, category, status and Evidence.
    basis: str
    quoted_rate: str | None = None
    quoted_currency: str | None = None
    unit: str | None = None
    quantity: int | None = None
    quantity_source: str | None = None
    frequency: str | None = None
    contract_months: int | None = None
    coverage: str | None = None
    scope_limitations: str | None = None
    condition: str | None = None
    minimum: str | None = None
    maximum: str | None = None
    taxes: str | None = None
    included_services: tuple[str, ...] = ()
    excluded_services: tuple[str, ...] = ()
    unresolved: str | None = None


def interpret(clause, raw, frequency, months, categories, rate_amount=None, currency=None):
    text = ' '.join(clause.casefold().split()).strip(' .')
    def when(pattern):
        return clause if re.search(pattern, text) else None

    scope = when(r'\b(?:phase|wave|stage|pilot|initial|partial|first|thereafter|remainder|limited to|balance|only for|additional work)\b')
    cond = when(r'\b(?:if|unless|conditional|provided (?:that|only)|budget(?:ary)?|allowance|provisional|typically|roughly|approximate|indicatively|preliminary|forecast|tentative|expected|deposit|instalment|installment|advance|retainer|down payment|starting price|starting from|subject to|contingent|depending|upon|assuming|valid until|signed by|as long as)\b')
    # A minimum contract length is not a price floor; its length is checked by the calculation.
    low = clause if re.search(r'\b(?:min(?:imum)?|at least|floor|starting at|from)\b', without_minimum_period(text)) else None
    high = when(r'\b(?:max(?:imum)?|up to|cap(?:ped)?|ceiling|no more than)\b')
    tax = when(r'\b(?:vat|gst|tax(?:es)?)\b')
    excluded = when(r'\b(?:excluded|not included|not covered|charged separately)\b')
    included = when(r'\b(?:included|no charge|free of charge|provided free)\b')
    unit = source = qty = None
    error = 'limited or contingent commercial terms' if scope or cond or low or high else None
    if raw and frequency != "included":
        prefix = text.partition(" ".join(raw.casefold().split()))[0]
        if re.search(r'\d\s*(?:[×*x]|units?\b)|\b(?:every|rate per|only for)\b', prefix):
            error = "unverified multiplier or limited coverage"
    # Remove only genuine time denominators before checking for further dimensions.
    rest = re.sub(r'(?:\bper\s+|/\s*)(?:month|year|annum|mo|yr)\b', ' ', text)
    rate = re.search(r'(?:\bper\b|/|\beach\b|\bfor every\b)\s*(.*)', rest)
    if rate:
        unit = rate[1].strip() or None
        error = 'unit rate without a verified matching quantity'
        # A single explicit rate followed by an integer count of the same physical unit.
        # Compound rates, time units, tiering and multiple lots require clarification.
        if raw and text.count(raw.strip().casefold()) == 1:
            prefix, suffix = text.split(raw.strip().casefold())
            match = re.fullmatch(r'\s*per (office|warehouse|branch|workstation|hour|database|location|site|server|device|seat|user) for ([1-9][0-9]{0,8}) (\w+)', suffix)
            if (match and match[3] in ({match[1]} if match[2]=='1' else {match[1]+('es' if match[1].endswith(('ch','sh','x','s')) else 's')})
                    and frequency == 'one_time' and not any((scope,cond,low,high,tax,excluded))
                    and not re.search(r'\d|\b(?:per|each|only|plus|extra)\b|/', prefix)):
                unit, qty, source, error = match[1], int(match[2]), clause, None
    elif raw and frequency != 'included' and 'migration' in categories and not error:
        # A bare number with additional unknown commercial wording is never a fixed fee.
        prefix, _, suffix = text.partition(raw.strip().casefold())
        suffix = suffix.strip(' .,')
        if suffix.startswith('(') and suffix.endswith(')'):
            suffix = suffix[1:-1].strip()
        if re.search(r'\d|[×*]|\b(?:only|extra|additional|every|rate|incremental|excluding)\b', prefix):
            error = 'unverified multiplier or limited coverage'
        if suffix and not re.fullmatch(r'(?:(?:fixed|flat|firm)(?: fee| rate| total)?(?: for (?:the )?(?:complete|full|entire) migration)?|one[ -]?(?:time|off)|once|total|in (?:total|full)|lump sum|for (?:the )?(?:entire|complete|full) (?:contract|scope|estate|migration)|for all (?:sites|phases|locations|offices)(?: combined)?|including all labour|per (?:year|annum|month)|annually|monthly|including vat|excluding vat)', suffix):
            error = 'unverified pricing scope or billing terms'
    return PricingTerms('unit' if rate else frequency, rate_amount, currency, unit, qty, source, frequency, months,
                        when(r'\b(?:months?|years?|term|period)\b'), scope, cond, low, high, tax,
                        tuple(categories) if included and not excluded else (),
                        tuple(categories) if excluded else (), error)
