import { Page, Locator, expect } from '@playwright/test';
export class ClaimsPage {
  readonly submitButton: Locator; readonly status: Locator;
  constructor(private page: Page) {
    this.submitButton = page.getByRole('button', { name: 'Submit claim' });
    this.status = page.getByTestId('claim-status');
  }
  async goto() { await this.page.goto('/claims'); }
  async submitClaim(memberId: string, amount: string) {
    await this.page.getByLabel('Member ID').fill(memberId);
    await this.page.getByLabel('Billed amount').fill(amount);
    await this.submitButton.click();
  }
  async expectAdjudicated() { await expect(this.status).toHaveText(/ADJUDICATED/); }
}
