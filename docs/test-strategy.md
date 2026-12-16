# Test strategy
Risk-based: money math (adjudication/reconciliation), eligibility dates,
duplicate/idempotency, malformed EDI + DLQ replay, minimum-necessary PHI
access. Entry: unit suite green. Exit: quality gate PASS (>=95% pass,
0 critical), governance GO. Targets (200+ cases, 100+ E2E, 10k/50k data,
100k EDI) are proposed, not completed results.
