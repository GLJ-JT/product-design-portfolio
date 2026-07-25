import { expect, test } from '@playwright/test';

const publicPages = [
  { path: '/index.html', title: /Joe Tao - Product Designer/i },
  { path: '/case-study.html', title: /StairAid Case Study/i },
  { path: '/depology-design-system-case-study.html', title: /Depology Design System Case Study/i },
  { path: '/property-nlp-case-study.html', title: /Explainable Property Search Case Study/i },
  { path: '/recent-mobile-work-case-study.html', title: /Recent Mobile Product Work/i },
  { path: '/travel-to-qin-case-study.html', title: /Travel to Qin Case Study/i },
  { path: '/tutu-future-case-study.html', title: /TUTU Future Case Study/i },
  { path: '/worldover-case-study.html', title: /Worldover Case Study/i },
  { path: '/worldschooling-case-study.html', title: /Worldschooling Case Study/i }
];

for (const publicPage of publicPages) {
  test(`${publicPage.path} loads cleanly at desktop and mobile widths`, async ({ page }) => {
    const browserErrors: string[] = [];
    const failedLocalRequests: string[] = [];

    page.on('console', (message) => {
      if (message.type() === 'error') browserErrors.push(message.text());
    });
    page.on('pageerror', (error) => browserErrors.push(error.message));
    page.on('requestfailed', (request) => {
      const url = new URL(request.url());
      if (url.origin === 'http://127.0.0.1:4273') {
        failedLocalRequests.push(url.pathname);
      }
    });
    page.on('response', (response) => {
      const url = new URL(response.url());
      if (url.origin === 'http://127.0.0.1:4273' && response.status() >= 400) {
        failedLocalRequests.push(`${url.pathname} (${response.status()})`);
      }
    });

    for (const viewport of [
      { width: 1440, height: 900 },
      { width: 390, height: 844 }
    ]) {
      await page.setViewportSize(viewport);
      const response = await page.goto(publicPage.path, { waitUntil: 'networkidle' });

      expect(response?.status()).toBe(200);
      await expect(page).toHaveTitle(publicPage.title);
      await expect(page.locator('h1').first()).toBeVisible();
      const horizontalOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth
      );
      expect(horizontalOverflow).toBeLessThanOrEqual(1);
    }

    expect(failedLocalRequests).toEqual([]);
    expect(browserErrors).toEqual([]);
  });
}

test('homepage tabs support keyboard navigation', async ({ page }) => {
  await page.goto('/index.html');
  const firstTab = page.locator('#hero-tab-who');
  const secondTab = page.locator('#hero-tab-care');

  await firstTab.focus();
  await page.keyboard.press('ArrowRight');

  await expect(secondTab).toBeFocused();
  await expect(secondTab).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('#hero-panel-care')).toBeVisible();
});

test('mobile work lightbox opens, navigates, closes, and restores focus by keyboard', async ({ page }) => {
  await page.goto('/recent-mobile-work-case-study.html');
  const trigger = page.locator(
    '[data-ticker-group]:not([data-ticker-duplicate]) [data-open-lightbox][data-slide-index="2"]'
  );
  const lightbox = page.locator('[data-lightbox]');

  await trigger.focus();
  await page.keyboard.press('Enter');
  await expect(lightbox).toHaveAttribute('aria-hidden', 'false');
  await expect(lightbox.getByRole('heading', { name: 'Sushi Code: mobile decision wireflow' })).toBeVisible();

  await page.keyboard.press('ArrowRight');
  await expect(lightbox.getByRole('heading', { name: 'Sushi Code: interface direction' })).toBeVisible();

  await page.keyboard.press('Escape');
  await expect(lightbox).toHaveAttribute('aria-hidden', 'true');
  await expect(trigger).toBeFocused();
});

test('homepage exposes the retained public case-study routes', async ({ page }) => {
  await page.goto('/index.html#work');
  const caseLinks = await page.locator('#work a[href$=".html"]').evaluateAll((links) =>
    links.map((link) => link.getAttribute('href')).filter(Boolean)
  );

  expect(new Set(caseLinks)).toEqual(
    new Set([
      'recent-mobile-work-case-study.html',
      'depology-design-system-case-study.html',
      'worldover-case-study.html',
      'property-nlp-case-study.html',
      'worldschooling-case-study.html',
      'travel-to-qin-case-study.html',
      'tutu-future-case-study.html'
    ])
  );
});
