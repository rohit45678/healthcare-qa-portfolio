"""Module 2: Healthcare EDI (X12 5010 subset) validation & reconciliation.

Explicitly documented subset only -- not a certified X12 translator.
Transactions: 834 enrollment, 837 claim, 835 remittance, 270/271 eligibility,
276/277 claim status, 820 premium payment, 278 prior authorization.
"""
from __future__ import annotations
from dataclasses import dataclass, field

REQUIRED = {  # transaction -> required segment tags in this subset
    "834": ["ST", "BGN", "INS", "NM1", "SE"],
    "837": ["ST", "BHT", "NM1", "CLM", "SV1", "SE"],
    "835": ["ST", "BPR", "CLP", "SE"],
    "270": ["ST", "BHT", "NM1", "EQ", "SE"],
    "271": ["ST", "BHT", "NM1", "EB", "SE"],
    "276": ["ST", "BHT", "NM1", "TRN", "SE"],
    "277": ["ST", "BHT", "NM1", "STC", "SE"],
    "820": ["ST", "BPR", "NM1", "SE"],
    "278": ["ST", "BHT", "NM1", "UM", "SE"],
}

def parse(raw: str) -> list[list[str]]:
    return [seg.strip().split("*") for seg in raw.strip().split("~") if seg.strip()]

def build(txn: str, segments: list[list[str]]) -> str:
    body = [s for s in segments if s[0] not in ("ST", "SE")]
    all_segs = [["ST", txn, "0001"]] + body + [["SE", str(len(body) + 2), "0001"]]
    return "~\n".join("*".join(s) for s in all_segs) + "~"

def validate(raw: str) -> dict:
    segs = parse(raw); tags = [s[0] for s in segs]; errors = []
    if not segs or tags[0] != "ST": return {"valid": False, "errors": ["missing ST segment"], "txn": None}
    txn = segs[0][1] if len(segs[0]) > 1 else None
    if txn not in REQUIRED: errors.append(f"unsupported transaction {txn}")
    else:
        for req in REQUIRED[txn]:
            if req not in tags: errors.append(f"missing required segment {req}")
    for s in segs:  # invalid/empty identifiers
        if s[0] == "NM1" and (len(s) < 4 or not s[3]): errors.append("NM1 missing identifier")
        if s[0] == "CLM" and (len(s) < 3 or not s[2].replace(".", "", 1).isdigit()):
            errors.append("CLM missing/invalid charge amount")
    return {"valid": not errors, "errors": errors, "txn": txn, "segments": tags}

@dataclass
class EdiGateway:
    """Idempotent intake with dead-letter queue and replay (fault injection friendly)."""
    processed: set = field(default_factory=set)
    dead_letter: list = field(default_factory=list)
    fail_next: int = 0  # fault injection: next N submissions fail downstream

    def submit(self, control_number: str, raw: str) -> dict:
        if control_number in self.processed:
            return {"status": "DUPLICATE", "control_number": control_number}  # idempotent
        result = validate(raw)
        if not result["valid"]:
            self.dead_letter.append({"control_number": control_number, "raw": raw, "errors": result["errors"]})
            return {"status": "REJECTED_DLQ", "errors": result["errors"]}
        if self.fail_next > 0:
            self.fail_next -= 1
            self.dead_letter.append({"control_number": control_number, "raw": raw, "errors": ["downstream failure"]})
            return {"status": "FAILED_DLQ", "errors": ["downstream failure"]}
        self.processed.add(control_number)
        return {"status": "ACCEPTED", "txn": result["txn"], "control_number": control_number}

    def replay_dlq(self) -> list:
        """Replay dead letters; still-invalid ones return to the DLQ."""
        pending, self.dead_letter = self.dead_letter, []
        return [self.submit(item["control_number"], item["raw"]) for item in pending]

def reconcile(claims: list[dict], remittances: list[dict]) -> list[dict]:
    """SQL-style claims-to-payment reconciliation (join on claim_id)."""
    remit = {r["claim_id"]: r for r in remittances}; issues = []
    for c in claims:
        r = remit.get(c["claim_id"])
        if r is None:
            issues.append({"claim_id": c["claim_id"], "issue": "missing 835 remittance"}); continue
        expected = round(c["allowed"] - c["deductible"] - c["coinsurance"] - c.get("copay", 0), 2)
        if round(float(r["payer_payment"]), 2) != expected:
            issues.append({"claim_id": c["claim_id"], "issue": "payment discrepancy",
                           "expected": expected, "remitted": float(r["payer_payment"])})
    return issues
