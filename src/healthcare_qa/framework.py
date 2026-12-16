"""Module 3 (Python core): automation-framework utilities.

The TypeScript Playwright framework lives in ../../playwright/. These helpers
implement the same ideas executably here: sharding, flaky detection, quality gates.
"""
from __future__ import annotations
from collections import defaultdict

def shard(test_names: list[str], workers: int) -> list[list[str]]:
    """Deterministic round-robin sharding for parallel execution."""
    shards = [[] for _ in range(max(1, workers))]
    for i, name in enumerate(sorted(test_names)): shards[i % len(shards)].append(name)
    return shards

def flaky_tests(history: list[dict]) -> list[str]:
    """history: [{test, passed}] across runs; flaky = both outcomes observed."""
    outcomes = defaultdict(set)
    for run in history: outcomes[run["test"]].add(bool(run["passed"]))
    return sorted(t for t, o in outcomes.items() if o == {True, False})

def quality_gate(results: list[dict], min_pass_rate=0.95, max_critical_open=0) -> dict:
    total = len(results); passed = sum(1 for r in results if r["passed"])
    critical = sum(1 for r in results if not r["passed"] and r.get("severity") == "critical")
    rate = passed / total if total else 0.0
    reasons = []
    if rate < min_pass_rate: reasons.append(f"pass rate {rate:.1%} < {min_pass_rate:.0%}")
    if critical > max_critical_open: reasons.append(f"{critical} critical failures")
    return {"gate": "PASS" if not reasons else "FAIL", "pass_rate": round(rate, 4),
            "total": total, "passed": passed, "reasons": reasons}

class PageObject:
    """Minimal POM base mirroring playwright/pages/*.ts (locators kept in one place)."""
    locators: dict = {}
    def __init__(self, driver=None): self.driver = driver
    def locator(self, name: str) -> str:
        if name not in self.locators: raise KeyError(f"unknown locator {name}")
        return self.locators[name]
