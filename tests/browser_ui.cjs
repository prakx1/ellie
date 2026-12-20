// Optional browser regression, invoked by unittest with isolated fixture paths.
const {chromium} = require(process.env.ELLIE_PLAYWRIGHT_MODULE);
const assert = require('node:assert/strict');
const fixture = JSON.parse(process.argv[2]);

(async () => {
  const context = await chromium.launchPersistentContext(fixture.profile, {
    headless: true,
    ...(process.env.ELLIE_BROWSER_EXECUTABLE ? {executablePath: process.env.ELLIE_BROWSER_EXECUTABLE} : {}),
    viewport: {width: 1440, height: 1000}, env: {...process.env},
    args: ['--disable-background-networking', '--disable-sync', '--use-mock-keychain', '--password-store=basic'],
  });
  try {
    await context.grantPermissions(['clipboard-read', 'clipboard-write'], {origin: fixture.url});
    const page = context.pages()[0] || await context.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    const counts = async expected => {
      await page.waitForFunction(values => [...document.querySelectorAll('.stat-number')]
        .map(node => node.textContent).join() === values.join(), expected.map(String));
    };
    await page.goto(fixture.url);
    const theme = page.getByRole('button', {name: 'Dark mode'});
    assert.equal(await theme.getAttribute('aria-pressed'), 'false');
    await theme.click();
    await page.reload();
    assert.equal(await theme.getAttribute('aria-pressed'), 'true');
    assert.equal(await page.locator('html').evaluate(n => getComputedStyle(n).colorScheme), 'dark');
    assert.ok(await page.locator('.elephant').evaluate(n => n.naturalWidth > 0));
    await counts([3, 1, 1, 1]);
    await page.getByRole('searchbox', {name: 'Find a project'}).fill('other');
    assert.equal(await page.locator('.project-button').count(), 1);
    await counts([3, 1, 1, 1]);
    await page.getByRole('searchbox', {name: 'Find a project'}).fill('');
    await page.getByRole('tab', {name: 'Overview', exact: true}).focus();
    await page.keyboard.press('ArrowRight');
    assert.equal(await page.getByRole('tab', {name: 'All memories'}).getAttribute('aria-selected'), 'true');
    await page.keyboard.press('End');
    assert.equal(await page.getByRole('tab', {name: 'Activity', exact: true}).getAttribute('aria-selected'), 'true');
    await page.getByRole('tab', {name: 'Conversations', exact: true}).click();
    await page.locator('.conversation-card').filter({hasText: 'Primary route'})
      .getByRole('button', {name: /Use only this conversation/}).click();
    await counts([2, 1, 1, 0]);
    await page.getByRole('button', {name: 'Refresh saved memory'}).click();
    await counts([2, 1, 1, 0]);
    const primary = page.locator('.conversation-card').filter({hasText: 'Primary route'});
    const other = page.locator('.conversation-card').filter({hasText: 'Other conversation only'});
    assert.equal(await other.getByRole('button', {name: /Your messages/}).isDisabled(), true);
    await primary.getByRole('button', {name: /Your messages/}).click();
    await page.waitForFunction(() => document.querySelectorAll('.history-message').length === 50);
    assert.equal(await page.locator('.prompt-number').first().textContent(), 'Prompt 1');
    assert.ok(await page.locator('.history-message time').first().getAttribute('title'));
    await page.getByRole('button', {name: 'Next →', exact: true}).click();
    await page.waitForFunction(() => document.querySelector('#history-page').textContent.startsWith('51'));
    assert.equal(await page.locator('.prompt-number').first().textContent(), 'Prompt 51');
    await page.getByRole('button', {name: 'Copy all messages'}).click();
    await page.waitForFunction(() => document.querySelector('#history-copy-status').textContent.startsWith('Copied 55'));
    const copied = await page.evaluate(() => navigator.clipboard.readText());
    assert.ok(copied.startsWith('1.\nUser prompt 0'));
    assert.ok(copied.endsWith('55.\nUser prompt 54'));
    await page.keyboard.press('Escape');
    assert.equal(await primary.getByRole('button', {name: /Your messages/})
      .evaluate(node => node === document.activeElement), true);
    await page.locator('#fresh-context').click();
    await counts([0, 0, 0, 0]);
    assert.match(await page.locator('#launch-command').textContent(), /--no-history/);
    await page.locator('#clear-conversations').click();
    await counts([3, 1, 1, 1]);
    await page.getByRole('tab', {name: 'Overview', exact: true}).click();
    for (const width of [1024, 768, 390, 320]) {
      await page.setViewportSize({width, height: 844});
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    }
    await page.emulateMedia({reducedMotion: 'reduce'});
    assert.equal(await page.locator('.skeleton i').evaluateAll(nodes => nodes.every(n => getComputedStyle(n).animationName === 'none')), true);
    assert.deepEqual(errors, []);
    console.log('Browser navigation, scoped counts, prompt copy, focus and responsive checks passed.');
  } finally {
    await context.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
