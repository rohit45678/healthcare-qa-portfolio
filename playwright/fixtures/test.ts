import { test as base } from '@playwright/test';
import { ClaimsPage } from '../pages/claims.page';
// Custom fixtures: page objects + synthetic test data (no PHI).
export const test = base.extend<{ claimsPage: ClaimsPage; syntheticMember: { id: string } }>({
  claimsPage: async ({ page }, use) => { await use(new ClaimsPage(page)); },
  syntheticMember: async ({}, use) => { await use({ id: 'M000001' }); },
});
export { expect } from '@playwright/test';
