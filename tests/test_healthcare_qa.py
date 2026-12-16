import sys, unittest
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from healthcare_qa.payer import BenefitPlan, Claim, Member, PayerPlatform, Provider
from healthcare_qa import edi, framework, governance, security, test_data
from healthcare_qa.integration import run_scenario

def platform():
    p = PayerPlatform()
    plan = BenefitPlan("PPO", Decimal("500"), Decimal("25"), Decimal("0.20"), Decimal("100000"), {"COSMETIC"})
    p.enroll(Member("M1", "Synthetic", plan, date(2026, 1, 1)))
    p.add_provider(Provider("P1", "Synthetic Provider", True, Decimal("0.70")))
    return p

class TestPayer(unittest.TestCase):
    def test_adjudication_math(self):
        c = platform().submit_claim(Claim("C1", "M1", "P1", "99213", Decimal("5000"), date(2026, 6, 1)))
        self.assertEqual((c.allowed, c.member_copay, c.payer_payment),
                         (Decimal("3500.00"), Decimal("25"), Decimal("2380.00")))
    def test_eligibility_retroactive_and_termination(self):
        p = platform(); p.terminate("M1", date(2026, 3, 31))
        self.assertTrue(p.check_eligibility("M1", date(2026, 2, 1))["eligible"])
        self.assertFalse(p.check_eligibility("M1", date(2026, 4, 1))["eligible"])
        p.reinstate("M1"); self.assertTrue(p.check_eligibility("M1", date(2026, 4, 1))["eligible"])
    def test_denials_and_appeal(self):
        p = platform()
        bad = p.submit_claim(Claim("C1", "M1", "P1", "COSMETIC", Decimal("100"), date(2026, 6, 1)))
        self.assertEqual(bad.denial_reason, "excluded benefit")
        fixed = p.appeal("C1", corrected_code="99213")
        self.assertEqual(fixed.status, "ADJUDICATED")
        self.assertEqual(p.submit_claim(Claim("C2", "NOPE", "P1", "99213", Decimal("1"), date(2026, 6, 1))).denial_reason,
                         "invalid member identifier")
    def test_premium_overdue(self):
        self.assertTrue(platform().bill_premium("M1", 300, 100)["overdue"])

class TestEdi(unittest.TestCase):
    def test_all_transactions_validate(self):
        samples = {
            "834": [["BGN", "00"], ["INS", "Y"], ["NM1", "IL", "1", "M1"]],
            "837": [["BHT", "0019"], ["NM1", "IL", "1", "M1"], ["CLM", "C1", "100"], ["SV1", "99213"]],
            "835": [["BPR", "I", "80"], ["CLP", "C1", "1"]],
            "270": [["BHT", "0022"], ["NM1", "IL", "1", "M1"], ["EQ", "30"]],
            "271": [["BHT", "0022"], ["NM1", "IL", "1", "M1"], ["EB", "1"]],
            "276": [["BHT", "0010"], ["NM1", "IL", "1", "M1"], ["TRN", "1", "C1"]],
            "277": [["BHT", "0085"], ["NM1", "IL", "1", "M1"], ["STC", "ADJUDICATED"]],
            "820": [["BPR", "I", "300"], ["NM1", "PR", "2", "EMPLOYER"]],
            "278": [["BHT", "0072"], ["NM1", "IL", "1", "M1"], ["UM", "HS"]],
        }
        for txn, segs in samples.items():
            self.assertTrue(edi.validate(edi.build(txn, segs))["valid"], txn)
    def test_invalid_duplicate_dlq_replay(self):
        g = edi.EdiGateway(); raw = edi.build("835", [["BPR", "I", "1"], ["CLP", "C1", "1"]])
        self.assertEqual(g.submit("A", raw)["status"], "ACCEPTED")
        self.assertEqual(g.submit("A", raw)["status"], "DUPLICATE")
        g.fail_next = 1
        self.assertEqual(g.submit("B", raw)["status"], "FAILED_DLQ")
        self.assertEqual(g.replay_dlq()[0]["status"], "ACCEPTED")
    def test_reconciliation_discrepancy(self):
        issues = edi.reconcile([{"claim_id": "C1", "allowed": 3500, "deductible": 500, "coinsurance": 600}],
                               [{"claim_id": "C1", "payer_payment": "2000"}])
        self.assertEqual(issues[0]["expected"], 2400)

class TestOtherModules(unittest.TestCase):
    def test_framework(self):
        self.assertEqual(sorted(sum(framework.shard(["a", "b", "c"], 2), [])), ["a", "b", "c"])
        self.assertEqual(framework.flaky_tests([{"test": "t", "passed": True}, {"test": "t", "passed": False}]), ["t"])
        self.assertEqual(framework.quality_gate([{"passed": True}] * 20)["gate"], "PASS")
    def test_governance(self):
        cases = [{"status": "passed", "requirement_id": "R1"}] * 19 + [{"status": "failed", "requirement_id": "R2"}]
        m = governance.execution_metrics(cases)
        self.assertEqual(m["executed_pass_rate_pct"], 95.0)
        self.assertEqual(governance.traceability([{"id": "R1"}, {"id": "R9"}], cases)["uncovered"], ["R9"])
        aged = governance.defect_ageing([{"id": "D1", "status": "open", "severity": "critical",
                                          "opened": date(2026, 1, 1)}], date(2026, 1, 10))
        self.assertTrue(aged[0]["sla_breached"])
    def test_test_data_and_security(self):
        self.assertEqual(len(test_data.synthetic_members(10)), 10)
        self.assertNotIn("Synthetic", str(test_data.mask_phi({"name": "Synthetic Member 1"})))
        self.assertGreater(test_data.benchmark(lambda: None, 10)["throughput_per_sec"], 0)
        self.assertNotIn("ssn", security.filter_fields({"ssn": "x", "status": "y"}, "provider"))
    def test_integration(self):
        r = run_scenario(); self.assertEqual(r["passed"], r["total"])
        self.assertEqual(r["remittance"]["payer_payment"], "2400.00")

if __name__ == "__main__":
    unittest.main()
