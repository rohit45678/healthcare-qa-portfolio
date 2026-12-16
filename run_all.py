#!/usr/bin/env python3
"""Run the integrated simulated healthcare QA scenario. Synthetic data only."""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))
from healthcare_qa.integration import run_scenario
from healthcare_qa import test_data

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--members", type=int, default=100)
    ap.add_argument("--claims", type=int, default=500)
    args = ap.parse_args()
    result = run_scenario()
    for s in result["steps"]:
        print(f"{'PASS' if s['passed'] else 'FAIL'}  {s['step']}")
    members = test_data.synthetic_members(args.members)
    claims = test_data.synthetic_claim_rows(args.claims, args.members)
    bench = test_data.benchmark(lambda: test_data.synthetic_claim_rows(100, args.members), 50)
    print(json.dumps({"scenario": f"{result['passed']}/{result['total']} steps passed",
                      "remittance": result["remittance"], "decision": result["decision"],
                      "synthetic_members": len(members), "synthetic_claims": len(claims),
                      "benchmark_100_claim_rows": bench}, indent=2))
    return 0 if result["passed"] == result["total"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
