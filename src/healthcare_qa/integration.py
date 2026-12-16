"""Integrated E2E: 834 -> 270/271 -> 837 -> adjudication -> 276/277 -> 835
-> reconciliation -> governance -> HIPAA audit. All simulated/synthetic."""
from __future__ import annotations
from datetime import date
from decimal import Decimal
from .payer import BenefitPlan, Claim, Member, PayerPlatform, Provider
from . import edi, governance, security

def run_scenario() -> dict:
    steps = []
    def check(name, cond, detail=""):
        steps.append({"step": name, "passed": bool(cond), "detail": detail})
        assert cond, f"{name} failed: {detail}"

    platform = PayerPlatform()
    plan = BenefitPlan("PLAN-PPO", Decimal("500"), Decimal("0"), Decimal("0.20"),
                       Decimal("100000"), excluded_codes={"COSMETIC"})
    member = Member("M000001", "Synthetic Member 1", plan, date(2026, 1, 1))
    provider = Provider("P000001", "Synthetic Provider", True, Decimal("0.70"))  # 70% contracted
    platform.add_provider(provider)
    gateway = edi.EdiGateway(); audit = security.AuditTrail()

    # 1) 834 enrollment
    raw834 = edi.build("834", [["BGN", "00", "REF1"], ["INS", "Y", "18"], ["NM1", "IL", "1", "M000001"]])
    r = gateway.submit("CTRL-834-1", raw834); platform.enroll(member); audit.record("qa", "834", "M000001")
    check("834 enrollment accepted", r["status"] == "ACCEPTED", str(r))
    check("834 duplicate is idempotent", gateway.submit("CTRL-834-1", raw834)["status"] == "DUPLICATE")

    # 2) 270/271 eligibility
    raw270 = edi.build("270", [["BHT", "0022", "13"], ["NM1", "IL", "1", "M000001"], ["EQ", "30"]])
    check("270 valid", edi.validate(raw270)["valid"])
    elig = platform.check_eligibility("M000001", date(2026, 6, 1))
    raw271 = edi.build("271", [["BHT", "0022", "11"], ["NM1", "IL", "1", "M000001"],
                               ["EB", "1" if elig["eligible"] else "6"]])
    check("271 active coverage", elig["eligible"] and edi.validate(raw271)["valid"], str(elig))

    # 3) 837 claim: billed $5,000 -> allowed $3,500 -> deductible $500 -> coinsurance $600 -> payer $2,400
    raw837 = edi.build("837", [["BHT", "0019", "00"], ["NM1", "IL", "1", "M000001"],
                               ["CLM", "C000001", "5000"], ["SV1", "99213"]])
    check("837 accepted", gateway.submit("CTRL-837-1", raw837)["status"] == "ACCEPTED")
    claim = platform.submit_claim(Claim("C000001", "M000001", "P000001", "99213",
                                        Decimal("5000"), date(2026, 6, 1)))
    check("adjudication allowed $3,500", claim.allowed == Decimal("3500.00"), str(claim.allowed))
    check("deductible $500 / coinsurance $600",
          claim.member_deductible == Decimal("500") and claim.member_coinsurance == Decimal("600.00"))
    check("payer payment $2,400", claim.payer_payment == Decimal("2400.00"), str(claim.payer_payment))

    # 4) 276/277 status, 5) 835 remittance + reconciliation
    raw277 = edi.build("277", [["BHT", "0085", "08"], ["NM1", "IL", "1", "M000001"],
                               ["STC", claim.status], ["TRN", "1", "C000001"]])
    # 277 subset requires STC; TRN extra is allowed
    check("277 status valid", edi.validate(raw277)["valid"], str(edi.validate(raw277)))
    remit = platform.remittance("C000001")
    raw835 = edi.build("835", [["BPR", "I", remit["payer_payment"]], ["CLP", "C000001", "1"]])
    check("835 valid", edi.validate(raw835)["valid"])
    issues = edi.reconcile([{"claim_id": "C000001", "allowed": 3500, "deductible": 500, "coinsurance": 600}],
                           [remit])
    check("claims-to-payment reconciliation clean", issues == [], str(issues))
    check("overpayment detection", len(platform.reconcile_payments({"C000001": "2500"})) == 1)

    # 6) Negative paths: malformed EDI -> DLQ -> replay still rejected; duplicate claim denied
    bad = edi.build("837", [["BHT", "0019", "00"], ["NM1", "IL", "1", ""]])  # missing CLM/SV1, empty id
    check("malformed 837 to DLQ", gateway.submit("CTRL-BAD-1", bad)["status"] == "REJECTED_DLQ")
    check("DLQ replay re-rejects invalid", gateway.replay_dlq()[0]["status"] == "REJECTED_DLQ")
    dup = platform.submit_claim(Claim("C000002", "M000001", "P000001", "99213",
                                      Decimal("5000"), date(2026, 6, 1)))
    check("duplicate claim denied", dup.denial_reason == "duplicate claim")

    # 7) Governance + HIPAA
    cases = [{"status": s, "requirement_id": f"REQ-{i}"}
             for i, s in enumerate(["passed"] * 19 + ["failed"])]
    metrics = governance.execution_metrics(cases)
    decision = governance.go_no_go(metrics, [], [{"impact": "high", "mitigated": True}])
    check("governance GO", decision["recommendation"] == "GO", str(decision))
    visible = security.filter_fields({"member_id": "M000001", "ssn": "000-00-0000", "status": "ADJUDICATED"}, "provider")
    check("minimum-necessary filtering", "ssn" not in visible)
    check("PHI redaction", "[REDACTED]" in security.redact_phi("ssn 123-45-6789"))
    audit.record("qa", "835", "C000001")
    check("audit trail", audit.verify(action="835"))
    return {"steps": steps, "passed": sum(s["passed"] for s in steps), "total": len(steps),
            "remittance": remit, "metrics": metrics, "decision": decision}
