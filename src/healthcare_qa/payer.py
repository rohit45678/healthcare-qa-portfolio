"""Module 1: Simulated healthcare payer core administration.

FACETS-style workflows only -- a simulation, not FACETS. Synthetic data only.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

D = lambda x: Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

@dataclass
class BenefitPlan:
    plan_id: str; deductible: Decimal; copay: Decimal
    coinsurance_rate: Decimal  # member share, e.g. 0.20
    annual_limit: Decimal; excluded_codes: set = field(default_factory=set)

@dataclass
class Member:
    member_id: str; name: str; plan: BenefitPlan
    effective: date; termination: date | None = None
    dependents: list = field(default_factory=list)
    deductible_met: Decimal = Decimal("0"); benefits_used: Decimal = Decimal("0")
    def eligible_on(self, day: date) -> bool:  # retroactive eligibility supported
        return self.effective <= day and (self.termination is None or day <= self.termination)

@dataclass
class Provider:
    provider_id: str; name: str; in_network: bool; contracted_rate: Decimal  # % of billed
    contract_active: bool = True
    def validate(self):
        if not self.contract_active: raise ValueError(f"provider {self.provider_id} contract inactive")

@dataclass
class Claim:
    claim_id: str; member_id: str; provider_id: str; service_code: str
    billed: Decimal; service_date: date; status: str = "SUBMITTED"
    allowed: Decimal = Decimal("0"); member_deductible: Decimal = Decimal("0")
    member_coinsurance: Decimal = Decimal("0"); member_copay: Decimal = Decimal("0")
    payer_payment: Decimal = Decimal("0"); denial_reason: str = ""

class PayerPlatform:
    """Enrollment, eligibility, adjudication, billing, appeals, payments."""
    def __init__(self):
        self.members, self.providers, self.claims = {}, {}, {}
        self._claim_keys = set(); self.premiums = {}; self.audit = []

    def enroll(self, member: Member):
        if member.member_id in self.members: raise ValueError("duplicate enrollment")
        self.members[member.member_id] = member; self._log("ENROLL", member.member_id); return member

    def terminate(self, member_id, on: date):
        self.members[member_id].termination = on; self._log("TERMINATE", member_id)

    def reinstate(self, member_id):
        self.members[member_id].termination = None; self._log("REINSTATE", member_id)

    def add_provider(self, p: Provider): self.providers[p.provider_id] = p; return p

    def check_eligibility(self, member_id, on: date) -> dict:
        m = self.members.get(member_id)
        if m is None: return {"eligible": False, "reason": "member not found"}
        ok = m.eligible_on(on)
        return {"eligible": ok, "reason": "active coverage" if ok else "coverage not active on service date",
                "plan_id": m.plan.plan_id, "deductible_remaining": str(max(Decimal(0), m.plan.deductible - m.deductible_met))}

    def submit_claim(self, claim: Claim) -> Claim:
        key = (claim.member_id, claim.provider_id, claim.service_code, claim.service_date, claim.billed)
        if key in self._claim_keys:
            claim.status, claim.denial_reason = "DENIED", "duplicate claim"
            self.claims[claim.claim_id] = claim; return claim
        self._claim_keys.add(key); self.claims[claim.claim_id] = claim
        return self.adjudicate(claim.claim_id)

    def adjudicate(self, claim_id: str) -> Claim:
        c = self.claims[claim_id]; m = self.members.get(c.member_id); p = self.providers.get(c.provider_id)
        if m is None: return self._deny(c, "invalid member identifier")
        if p is None: return self._deny(c, "invalid provider identifier")
        if not m.eligible_on(c.service_date): return self._deny(c, "member not eligible on service date")
        if c.service_code in m.plan.excluded_codes: return self._deny(c, "excluded benefit")
        try: p.validate()
        except ValueError as e: return self._deny(c, str(e))
        # Pricing: contract-based reimbursement / fee schedule
        c.allowed = D(c.billed * p.contracted_rate) if p.in_network else D(c.billed)
        remaining_limit = m.plan.annual_limit - m.benefits_used
        if remaining_limit <= 0: return self._deny(c, "annual benefit limit exhausted")
        payable = min(c.allowed, remaining_limit)
        c.member_copay = min(m.plan.copay, payable)
        after_copay = payable - c.member_copay
        c.member_deductible = min(max(Decimal(0), m.plan.deductible - m.deductible_met), after_copay)
        after_deductible = after_copay - c.member_deductible
        c.member_coinsurance = D(after_deductible * m.plan.coinsurance_rate)
        c.payer_payment = D(after_deductible - c.member_coinsurance)
        m.deductible_met += c.member_deductible; m.benefits_used += payable
        c.status = "ADJUDICATED"; self._log("ADJUDICATE", c.claim_id); return c

    def _deny(self, c, reason):
        c.status, c.denial_reason, c.payer_payment = "DENIED", reason, Decimal("0")
        self._log("DENY", c.claim_id); return c

    def appeal(self, claim_id: str, corrected_code: str | None = None) -> Claim:
        """Appeal / adjustment: optionally correct the code, then reprocess."""
        c = self.claims[claim_id]
        if corrected_code: c.service_code = corrected_code
        c.status, c.denial_reason = "APPEALED", ""
        self._log("APPEAL", claim_id); return self.adjudicate(claim_id)

    def bill_premium(self, member_id, monthly_premium, paid):
        balance = D(monthly_premium) - D(paid)
        self.premiums[member_id] = {"due": str(D(monthly_premium)), "paid": str(D(paid)),
                                    "balance": str(balance), "overdue": balance > 0}
        return self.premiums[member_id]

    def remittance(self, claim_id) -> dict:
        c = self.claims[claim_id]
        return {"claim_id": c.claim_id, "billed": str(c.billed), "allowed": str(c.allowed),
                "contractual_adjustment": str(D(c.billed - c.allowed)),
                "deductible": str(c.member_deductible), "coinsurance": str(c.member_coinsurance),
                "copay": str(c.member_copay), "payer_payment": str(c.payer_payment), "status": c.status}

    def reconcile_payments(self, paid: dict) -> list:
        """Detect over/under-payment vs adjudicated payer_payment."""
        issues = []
        for cid, amount in paid.items():
            expected = self.claims[cid].payer_payment if cid in self.claims else None
            if expected is None: issues.append({"claim_id": cid, "issue": "payment for unknown claim"})
            elif D(amount) != expected:
                issues.append({"claim_id": cid, "issue": "overpayment" if D(amount) > expected else "underpayment",
                               "expected": str(expected), "paid": str(D(amount))})
        return issues

    def _log(self, action, ref): self.audit.append({"action": action, "ref": ref})
