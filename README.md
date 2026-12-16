# Healthcare QA Portfolio — Integrated Simulated System

> **Simulation disclaimer:** This is a clearly identified **lab/simulation** of healthcare-payer business workflows (FACETS-*style* workflows only). It is **not** Cognizant FACETS, has no authorized FACETS access, uses **synthetic data only (no PHI)**, and does not replace mandatory professional FACETS / healthcare-payer experience or a 10+ years requirement. Targets from the original plan (200+ cases, 100+ E2E, 10,000 members / 50,000 claims, 100,000 EDI transactions) are **proposed targets, not completed results** — the generators can produce those scales, the committed sample data is small.

Six integrated modules, demonstrable independently and together via one end-to-end scenario:

| # | Module | Code | What it proves |
|---|--------|------|----------------|
| 1 | Enterprise Healthcare Payer E2E Platform | `src/healthcare_qa/payer.py` | Enrollment, eligibility, provider, benefits, claims adjudication (deductible/copay/coinsurance/limits), billing, pricing, appeals, payments |
| 2 | Healthcare EDI Validation & Reconciliation | `src/healthcare_qa/edi.py` | X12 5010 subset: 834, 837, 835, 270/271, 276/277, 820, 278; structural validation, duplicates/idempotency, DLQ + replay, claims-to-payment reconciliation |
| 3 | Enterprise Playwright Automation Framework | `src/healthcare_qa/framework.py`, `playwright/` | Page Object Model, fixtures, data-driven, sharding, flaky detection, quality gates; TypeScript Playwright specs |
| 4 | QA Governance & Release Intelligence | `src/healthcare_qa/governance.py` | RTM, execution metrics, defect ageing/severity, risk register, automated Go/No-Go |
| 5 | Test Data Management & Performance | `src/healthcare_qa/test_data.py` | Deterministic synthetic members/claims, PHI masking/tokenization, throughput + percentile benchmark |
| 6 | HIPAA/PHI Security & Compliance Testing | `src/healthcare_qa/security.py` | RBAC, minimum-necessary field filtering, PHI redaction, audit trail, negative security checks |

## Run (no dependencies, Python 3.10+)

```bash
cd healthcare-qa-portfolio
python3 run_all.py            # integrated E2E scenario + summary
python3 -m unittest discover -s tests -v
python3 run_all.py --members 10000 --claims 50000   # scale synthetic generation
```

## Integrated scenario (`run_all.py`)

834 enrollment → 270/271 eligibility → 837 claim → adjudication
($5,000 submitted − $1,500 contractual = $3,500 allowed − $500 deductible
− $600 coinsurance = **$2,400 payer payment**) → 276/277 status →
835 remittance → SQL-style reconciliation → governance Go/No-Go →
HIPAA audit/redaction check. Every step asserts; exit code is non-zero on failure.

## Playwright (TypeScript)

`playwright/` contains a production-style framework (POM, fixtures, API + UI specs,
cross-browser projects, sharding, HTML/JUnit reporters). It needs
`npm install && npx playwright install` and a target app (`BASE_URL`) — it is
**not** run by `run_all.py` and no Playwright pass results are claimed here.

## CI

`.github/workflows/ci.yml`, `azure-pipelines.yml`, and `Jenkinsfile` run the
Python suite + integrated scenario and enforce the quality gate.
`docker-compose.yml` / `Dockerfile` containerize the same run.

See `docs/architecture.md`, `docs/test-strategy.md`, `docs/traceability-matrix.csv`.
