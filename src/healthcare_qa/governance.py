"""Module 4: QA governance & release intelligence (simulated results)."""
from __future__ import annotations
from datetime import date

def execution_metrics(cases: list[dict]) -> dict:
    total = len(cases)
    by = {s: sum(1 for c in cases if c["status"] == s) for s in ("passed", "failed", "blocked", "not_executed")}
    executed = by["passed"] + by["failed"]
    return {"total": total, **by,
            "execution_progress_pct": round(100 * (total - by["not_executed"]) / total, 1) if total else 0,
            "executed_pass_rate_pct": round(100 * by["passed"] / executed, 1) if executed else 0}

def defect_ageing(defects: list[dict], today: date) -> list[dict]:
    out = []
    for d in defects:
        if d["status"] != "open": continue
        age = (today - d["opened"]).days
        out.append({**d, "age_days": age, "sla_breached": age > {"critical": 2, "major": 7, "minor": 30}.get(d["severity"], 30)})
    return sorted(out, key=lambda x: -x["age_days"])

def traceability(requirements: list[dict], cases: list[dict]) -> dict:
    covered = {c["requirement_id"] for c in cases}
    gaps = [r["id"] for r in requirements if r["id"] not in covered]
    return {"requirements": len(requirements), "covered": len(requirements) - len(gaps),
            "coverage_pct": round(100 * (len(requirements) - len(gaps)) / len(requirements), 1) if requirements else 0,
            "uncovered": gaps}

def go_no_go(metrics: dict, defects: list[dict], risks: list[dict]) -> dict:
    reasons = []
    crit = [d for d in defects if d["status"] == "open" and d["severity"] == "critical"]
    if crit: reasons.append(f"{len(crit)} critical open defect(s)")
    if metrics["executed_pass_rate_pct"] < 95: reasons.append(f"pass rate {metrics['executed_pass_rate_pct']}% < 95%")
    if metrics["execution_progress_pct"] < 90: reasons.append(f"execution {metrics['execution_progress_pct']}% < 90%")
    if any(r["impact"] == "high" and not r["mitigated"] for r in risks): reasons.append("unmitigated high-impact risk")
    return {"recommendation": "GO" if not reasons else "NO-GO", "reasons": reasons}
