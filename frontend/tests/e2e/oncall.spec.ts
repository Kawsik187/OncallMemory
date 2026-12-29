import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

const SHOT_DIR = '../docs/screenshots';

test.describe('OnCall Memory Level 1 & Level 2 Smoke E2E', () => {
  test('Empty startup, Level 1 investigation, citation drawer, dependency graph, Level 2 review gate, refresh persistence, axe-core, and mobile 320px', async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text());
    });
    page.on('pageerror', (err) => consoleErrors.push(err.message));

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto('/', { waitUntil: 'networkidle' });

    // Empty startup + Read-only badge + zero forbidden mutating buttons
    await expect(page.getByText('OnCall Memory', { exact: true })).toBeVisible();
    await expect(page.getByText('Read-only', { exact: true })).toBeVisible();
    await expect(page.getByLabel('Incoming alert signal')).toHaveValue('');
    await expect(page.getByRole('button', { name: /seed|resolve|apply|execute|deploy|auto-fix/i })).toHaveCount(0);

    // Screenshot 1: empty landing screen
    await page.screenshot({ path: `${SHOT_DIR}/01_landing_empty.png`, fullPage: false });

    // axe-core WCAG 2.2 AA on landing
    const axeLanding = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
    expect(axeLanding.violations, JSON.stringify(axeLanding.violations)).toEqual([]);

    // Switch to Level 2 and pick synthetic demo example b-01f4
    await page.getByRole('button', { name: 'Level 2' }).click();
    await page.getByRole('button', { name: /Synthetic demo examples/i }).click();
    await page.getByRole('button', { name: /Regional shipment summary is late \(b-01f4\)/i }).click();
    await page.getByRole('button', { name: 'Investigate (L2)' }).click();

    // Verdict-first summary appears in first viewport
    await expect(page.getByText('INCIDENT', { exact: true })).toBeVisible({ timeout: 10000 });
    await expect(page.getByText('SEV2', { exact: true })).toBeVisible();
    await expect(page.getByText('schema_contract').first()).toBeVisible();
    await expect(page.getByText('AWAITING_HUMAN_APPROVAL', { exact: true })).toBeVisible();
    await page.screenshot({ path: `${SHOT_DIR}/02_level2_verdict.png`, fullPage: false });

    // Open Citation Drawer via exact evidence ID button
    await page.getByRole('button', { name: 'ev-015' }).first().click();
    await expect(page.getByRole('dialog', { name: 'Evidence citation inspector' })).toBeVisible();
    await expect(page.getByText(/hub_region_code/i).first()).toBeVisible();
    await page.screenshot({ path: `${SHOT_DIR}/03_citation_drawer.png`, fullPage: false });
    await page.keyboard.press('Escape');
    await expect(page.getByRole('dialog')).toHaveCount(0);

    // Dependencies tab
    await page.getByRole('button', { name: 'Dependencies' }).click();
    await expect(page.getByRole('img', { name: 'Causal dependency graph' })).toBeVisible();
    await page.screenshot({ path: `${SHOT_DIR}/04_dependencies_graph.png`, fullPage: false });

    // Review gate tab: verify advisory-only & no Apply/Execute/Deploy buttons
    await page.getByRole('button', { name: 'Review gate' }).click();
    await expect(page.getByText('advisory_only: true')).toBeVisible();
    await expect(page.getByText('execution_enabled: false')).toBeVisible();
    await expect(page.getByRole('button', { name: /apply|execute|auto-fix|deploy|resolve/i })).toHaveCount(0);
    await page.screenshot({ path: `${SHOT_DIR}/05_review_gate.png`, fullPage: true });

    // axe-core WCAG 2.2 AA on Review gate view
    const axeReview = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
    expect(axeReview.violations, JSON.stringify(axeReview.violations)).toEqual([]);

    // Refresh browser -> persisted SQLite run history still visible
    await page.reload({ waitUntil: 'networkidle' });
    await expect(page.getByText('Persisted local runs (SQLite)')).toBeVisible();
    await page.getByRole('button', { name: /b-01f4/i }).first().click();
    await expect(page.getByText('AWAITING_HUMAN_APPROVAL', { exact: true })).toBeVisible();

    // Mobile 320px horizontal overflow check
    await page.setViewportSize({ width: 320, height: 568 });
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    expect(overflow).toBe(false);
    await page.screenshot({ path: `${SHOT_DIR}/06_mobile_320.png`, fullPage: false });

    expect(consoleErrors).toEqual([]);
  });
});
