# Architecture (simulated)
834 enrollment -> 270/271 eligibility -> 837 claim -> adjudication
(pricing, deductible, copay, coinsurance, benefit limits) -> 276/277 status
-> 835 remittance -> reconciliation -> governance Go/No-Go -> HIPAA audit.
Modules 1-6 in src/healthcare_qa/; Playwright TS framework in playwright/.
No FACETS access, no PHI, synthetic data only.
