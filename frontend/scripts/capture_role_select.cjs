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
  
  // Route backend endpoints to avoid connection errors if needed
  await page.route(/(^|\/|:8000\/)roles/, async route => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        roles: [
          { role_id: 'software_engineer', display_name: 'Software Developer', is_draft: false }
        ]
      })
    });
  });

  await page.goto('http://127.0.0.1:5173', { waitUntil: 'networkidle' });
  await page.waitForTimeout(1000);

  const outDir = path.resolve(__dirname, '../../docs/overnight/screens');
  if (!fs.existsSync(outDir)) {
    fs.mkdirSync(outDir, { recursive: true });
  }

  const outPath = path.join(outDir, 'role_select_screen.png');
  await page.screenshot({ path: outPath, fullPage: true });
  console.log(`Screenshot saved to ${outPath}`);

  // Also copy to brain artifact directory if accessible
  const artifactDir = 'C:\\Users\\shubh\\.gemini\\antigravity\\brain\\ef41d1eb-ed9a-4154-b576-a8663bb48fea';
  if (fs.existsSync(artifactDir)) {
    const artifactPath = path.join(artifactDir, 'role_select_screen.png');
    fs.copyFileSync(outPath, artifactPath);
    console.log(`Copied screenshot to ${artifactPath}`);
  }

  await browser.close();
})();
