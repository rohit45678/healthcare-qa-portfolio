"""Module 6: HIPAA/PHI security & compliance testing helpers (simulated)."""
from __future__ import annotations
import re
from datetime import datetime, timezone

ROLE_FIELDS = {  # minimum-necessary field access by role
    "claims_processor": {"member_id", "claim_id", "status", "payer_payment"},
    "provider": {"member_id", "claim_id", "status"},
    "auditor": {"claim_id", "status", "payer_payment", "audit_ref"},
    "admin": None,  # all fields
}
PHI_PATTERNS = [re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),          # SSN-like
                re.compile(r"\b\d{4}-\d{2}-\d{2}\b")]           # DOB-like dates in free text

def filter_fields(record: dict, role: str) -> dict:
    allowed = ROLE_FIELDS.get(role, set())
    return dict(record) if allowed is None else {k: v for k, v in record.items() if k in allowed}

def redact_phi(text: str) -> str:
    for pat in PHI_PATTERNS: text = pat.sub("[REDACTED]", text)
    return text

class AuditTrail:
    def __init__(self): self.events = []
    def record(self, actor: str, action: str, ref: str):
        self.events.append({"actor": actor, "action": action, "ref": ref,
                            "at": datetime.now(timezone.utc).isoformat()})
    def verify(self, actor=None, action=None) -> bool:
        return any((actor is None or e["actor"] == actor) and (action is None or e["action"] == action)
                   for e in self.events)

def hipaa_checks(record: dict, role: str, log_text: str) -> dict:
    visible = filter_fields(record, role)
    return {"minimum_necessary_ok": set(visible) <= (ROLE_FIELDS.get(role) or set(record)),
            "phi_in_log": redact_phi(log_text) != log_text,
            "visible_fields": sorted(visible)}
