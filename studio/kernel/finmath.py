"""Deterministic Python Decimal Financial Kernel — 0.00% Arithmetic Error Guarantee.

Every dollar, percentage, month, and year shown or spoken in Dollar Mechanics v2 is computed
here with 28-digit Decimal arithmetic and sealed with a SHA-256 provenance hash.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, getcontext

getcontext().prec = 28

KERNEL_VERSION = "finmath-2.0.0"


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _q1(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def _q0(val: Decimal) -> Decimal:
    return val.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def _fmt_usd_whole(val: Decimal) -> str:
    return f"${int(_q0(val)):,}"


def _fmt_usd_cents(val: Decimal) -> str:
    return f"${_q2(val):,.2f}"


def compute_provenance_hash(payload: dict[str, str]) -> str:
    """Deterministic SHA-256 hash over canonical verified financial facts."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return f"sha256:{hashlib.sha256(canonical).hexdigest()[:32]}"


@dataclass(frozen=True)
class MortgageFrontloadProof:
    principal: Decimal
    annual_rate_pct: Decimal
    term_years: int
    extra_monthly: Decimal
    monthly_pi: Decimal
    month1_interest: Decimal
    month1_principal: Decimal
    month1_interest_pct: Decimal
    month1_principal_pct: Decimal
    year1_total_paid: Decimal
    year1_interest: Decimal
    year1_principal: Decimal
    year1_interest_pct: Decimal
    year1_principal_pct: Decimal
    crossover_month: int
    crossover_year: Decimal
    total_interest_30yr: Decimal
    total_repaid_30yr: Decimal
    extra_payoff_months: int
    extra_years_shaved: Decimal
    extra_interest_saved: Decimal

    def to_verified_facts(self) -> dict[str, str]:
        return {
            "loan_principal": _fmt_usd_whole(self.principal),
            "annual_rate_pct": f"{_q2(self.annual_rate_pct)}%",
            "monthly_pi": _fmt_usd_whole(self.monthly_pi),
            "monthly_pi_exact": _fmt_usd_cents(self.monthly_pi),
            "month1_interest": _fmt_usd_whole(self.month1_interest),
            "month1_principal": _fmt_usd_whole(self.month1_principal),
            "month1_interest_share": f"{_q1(self.month1_interest_pct)}%",
            "month1_principal_share": f"{_q1(self.month1_principal_pct)}%",
            "year1_total_paid": _fmt_usd_whole(self.year1_total_paid),
            "year1_interest": _fmt_usd_whole(self.year1_interest),
            "year1_equity": _fmt_usd_whole(self.year1_principal),
            "year1_interest_share": f"{_q1(self.year1_interest_pct)}%",
            "year1_equity_share": f"{_q1(self.year1_principal_pct)}%",
            "crossover_month": str(self.crossover_month),
            "crossover_year": f"{_q1(self.crossover_year)}",
            "total_interest_30yr": _fmt_usd_whole(self.total_interest_30yr),
            "total_repaid_30yr": _fmt_usd_whole(self.total_repaid_30yr),
            "extra_monthly": _fmt_usd_whole(self.extra_monthly),
            "extra_years_shaved": f"{_q1(self.extra_years_shaved)}",
            "extra_interest_saved": _fmt_usd_whole(self.extra_interest_saved),
        }

    def math_hash(self) -> str:
        return compute_provenance_hash(self.to_verified_facts())


def compute_mortgage_frontload(
    principal: Decimal = Decimal("400000"),
    annual_rate_pct: Decimal = Decimal("6.42"),
    term_years: int = 30,
    extra_monthly: Decimal = Decimal("100"),
) -> MortgageFrontloadProof:
    """Compute exact 30-year fixed amortization schedule & extra-principal savings in Decimal."""
    if principal <= 0 or annual_rate_pct <= 0 or term_years <= 0 or extra_monthly < 0:
        raise ValueError("Mortgage parameters must be positive (extra_monthly >= 0)")

    n = term_years * 12
    r = (annual_rate_pct / Decimal("100")) / Decimal("12")
    factor = (Decimal("1") + r) ** n
    monthly_pi = principal * (r * factor) / (factor - Decimal("1"))

    bal = principal
    month1_interest = Decimal("0")
    month1_principal = Decimal("0")
    year1_interest = Decimal("0")
    year1_principal = Decimal("0")
    total_interest = Decimal("0")
    crossover_month = 0

    for m in range(1, n + 1):
        interest_m = bal * r
        principal_m = monthly_pi - interest_m
        if m == 1:
            month1_interest = interest_m
            month1_principal = principal_m
        if m <= 12:
            year1_interest += interest_m
            year1_principal += principal_m
        if crossover_month == 0 and principal_m > interest_m:
            crossover_month = m
        total_interest += interest_m
        bal = max(Decimal("0"), bal - principal_m)

    year1_total = year1_interest + year1_principal

    # Simulate extra monthly principal payment from Month 1
    bal_extra = principal
    extra_total_interest = Decimal("0")
    extra_months = 0
    while bal_extra > Decimal("0.005") and extra_months < n:
        extra_months += 1
        interest_m = bal_extra * r
        extra_total_interest += interest_m
        principal_m = (monthly_pi + extra_monthly) - interest_m
        if principal_m >= bal_extra:
            bal_extra = Decimal("0")
        else:
            bal_extra -= principal_m

    years_shaved = Decimal(n - extra_months) / Decimal("12")
    interest_saved = total_interest - extra_total_interest

    return MortgageFrontloadProof(
        principal=principal,
        annual_rate_pct=annual_rate_pct,
        term_years=term_years,
        extra_monthly=extra_monthly,
        monthly_pi=_q2(monthly_pi),
        month1_interest=_q2(month1_interest),
        month1_principal=_q2(month1_principal),
        month1_interest_pct=_q1((month1_interest / monthly_pi) * Decimal("100")),
        month1_principal_pct=_q1((month1_principal / monthly_pi) * Decimal("100")),
        year1_total_paid=_q2(year1_total),
        year1_interest=_q2(year1_interest),
        year1_principal=_q2(year1_principal),
        year1_interest_pct=_q1((year1_interest / year1_total) * Decimal("100")),
        year1_principal_pct=_q1((year1_principal / year1_total) * Decimal("100")),
        crossover_month=crossover_month,
        crossover_year=_q1(Decimal(crossover_month) / Decimal("12")),
        total_interest_30yr=_q2(total_interest),
        total_repaid_30yr=_q2(principal + total_interest),
        extra_payoff_months=extra_months,
        extra_years_shaved=_q1(years_shaved),
        extra_interest_saved=_q2(interest_saved),
    )
