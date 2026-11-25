const { chromium } = require('playwright');
const { useVerifiedCache } = require('./capture_source.cjs');
const path = require('node:path');

async function main() {
  const url = new URL(process.argv[2] || 'http://127.0.0.1:8024/map.html');
  url.searchParams.set('poster', '');
  const browser = await chromium.launch({
    executablePath: process.env.DAY24_CHROME,
    args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 3840, height: 2160 },
      deviceScaleFactor: 1, reducedMotion: 'reduce',
    });
    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));
    page.on('console', (message) => {
      if (message.type() === 'error') errors.push(message.text());
    });
    await useVerifiedCache(page);
    await page.goto(url.href);
    await page.locator('html[data-poster="ready"]').waitFor({ timeout: 15000 });
    const fits = await page.evaluate(() =>
      document.documentElement.scrollWidth === innerWidth && document.documentElement.scrollHeight === innerHeight);
    if (errors.length) throw new Error(errors.join('\n'));
    if (!fits || !(await page.locator('#canvas canvas').isVisible())) {
      throw new Error('The finished WebGL poster did not fit the export viewport.');
    }
    await page.screenshot({ path: path.join(__dirname, 'poster.png'), animations: 'disabled' });
    console.log('Wrote poster.png (3840 × 2160)');
  } finally {
    await browser.close();
  }
}

main().catch((error) => { console.error(error); process.exitCode = 1; });
