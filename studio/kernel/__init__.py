"""Deterministic Python Decimal Financial Kernel (Rule 2 — Zero LLM Vibe Math)."""

from .finmath import MortgageFrontloadProof, compute_mortgage_frontload, compute_provenance_hash

__all__ = [
    "MortgageFrontloadProof",
    "compute_mortgage_frontload",
    "compute_provenance_hash",
]
