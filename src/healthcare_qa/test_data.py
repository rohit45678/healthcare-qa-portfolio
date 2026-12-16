"""Module 5: Test data management & performance (synthetic data only)."""
from __future__ import annotations
import hashlib, random, statistics, time
from datetime import date, timedelta
from decimal import Decimal
from .payer import BenefitPlan, Member, Provider

def synthetic_members(n: int, seed: int = 42) -> list[Member]:
    rng = random.Random(seed)
    plan = BenefitPlan("PLAN-PPO", Decimal("500"), Decimal("0"), Decimal("0.20"), Decimal("100000"))
    return [Member(f"M{i:06d}", f"Synthetic Member {i}", plan,
                   date(2026, 1, 1) - timedelta(days=rng.randint(0, 365))) for i in range(n)]

def synthetic_claim_rows(n: int, members: int, seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    return [{"claim_id": f"C{i:06d}", "member_id": f"M{rng.randrange(members):06d}",
             "billed": round(rng.uniform(50, 5000), 2),
             "service_code": rng.choice(["99213", "99214", "70553", "80053"])} for i in range(n)]

def mask_phi(record: dict) -> dict:
    """Mask direct identifiers before use in lower environments."""
    out = dict(record)
    for k in ("name", "ssn", "dob", "member_id"):
        if k in out and out[k]:
            out[k] = "TOK-" + hashlib.sha256(str(out[k]).encode()).hexdigest()[:12]
    return out

def benchmark(fn, iterations: int = 200) -> dict:
    latencies = []
    start = time.perf_counter()
    for _ in range(iterations):
        t0 = time.perf_counter(); fn(); latencies.append((time.perf_counter() - t0) * 1000)
    elapsed = time.perf_counter() - start
    latencies.sort()
    pct = lambda p: round(latencies[min(len(latencies) - 1, int(p * len(latencies)))], 3)
    return {"iterations": iterations, "throughput_per_sec": round(iterations / elapsed, 1),
            "p50_ms": pct(0.50), "p95_ms": pct(0.95), "mean_ms": round(statistics.mean(latencies), 3)}
