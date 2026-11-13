const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

(async () => {
  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true
  });
  const context = await browser.newContext({
    viewport: { width: 1200, height: 800 },
    deviceScaleFactor: 2
  });
  const page = await context.newPage();
  
  await page.goto('http://127.0.0.1:5173', { waitUntil: 'networkidle' });
  await page.waitForTimeout(500);

  const continueBtn = page.getByRole('button', { name: /Continue/i });
  if (await continueBtn.isVisible({ timeout: 1500 }).catch(() => false)) {
    await continueBtn.click();
    await page.waitForTimeout(800);
  }

  const outDir = path.resolve(__dirname, '../../docs/overnight/screens');
  const outPath = path.join(outDir, 'setup_screen.png');
  await page.screenshot({ path: outPath, fullPage: true });
  console.log(`Setup screen screenshot saved to ${outPath}`);

  const artifactDir = 'C:\\Users\\shubh\\.gemini\antigravity\\brain\\ef41d1eb-ed9a-4154-b576-a8663bb48fea';
  if (fs.existsSync(artifactDir)) {
    fs.copyFileSync(outPath, path.join(artifactDir, 'setup_screen.png'));
  }

  await browser.close();
})();
