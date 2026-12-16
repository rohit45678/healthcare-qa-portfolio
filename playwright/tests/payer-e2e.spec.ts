import { test, expect } from '../fixtures/test';

test('@smoke eligibility API returns active coverage for synthetic member', async ({ request, syntheticMember }) => {
  const res = await request.get(`/api/eligibility/${syntheticMember.id}`);
  expect(res.ok()).toBeTruthy();
  expect((await res.json()).eligible).toBe(true);
});

test('claim submission adjudicates via UI (POM)', async ({ claimsPage, syntheticMember }) => {
  await claimsPage.goto();
  await claimsPage.submitClaim(syntheticMember.id, '5000');
  await claimsPage.expectAdjudicated();
});

test('duplicate claim is denied (negative)', async ({ request, syntheticMember }) => {
  const payload = { memberId: syntheticMember.id, billed: 5000, serviceCode: '99213' };
  await request.post('/api/claims', { data: payload });
  const second = await request.post('/api/claims', { data: payload });
  expect((await second.json()).denialReason).toMatch(/duplicate/);
});
