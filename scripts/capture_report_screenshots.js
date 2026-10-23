/**
 * scripts/capture_report_screenshots.js
 * Captures Desktop (1280px) and Mobile (390px) screenshots of the new Prompt 8 report.
 */

import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';

let chromium;
try {
  ({ chromium } = await import('playwright'));
} catch {
  ({ chromium } = await import('../frontend/node_modules/playwright/index.mjs'));
}

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.resolve(__dirname, '..');
const screenshotsDir = path.join(projectRoot, 'docs/screenshots');

async function main() {
  console.log('=== CAPTURING REPORT SCREENSHOTS (1280px Desktop & 390px Mobile) ===\n');

  if (!fs.existsSync(screenshotsDir)) {
    fs.mkdirSync(screenshotsDir, { recursive: true });
  }

  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true
  });

  try {
    // 1. Desktop Screenshot (1280px)
    console.log('Capturing Desktop view (1280 x 900)...');
    const desktopContext = await browser.newContext({
      viewport: { width: 1280, height: 900 }
    });
    const desktopPage = await desktopContext.newPage();
    await desktopPage.goto('http://localhost:5173/?demo=1', { waitUntil: 'networkidle' });

    // Check consent checkbox and start interview
    await desktopPage.check('#consent-check');
    await desktopPage.click('button:has-text("Start Practice Interview")');

    // Wait for interview screen and click End Interview
    await desktopPage.waitForSelector('.btn-end', { timeout: 15000 });
    await desktopPage.click('.btn-end');

    // Wait for results dashboard
    await desktopPage.waitForSelector('.results-dashboard', { timeout: 15000 });
    await desktopPage.waitForTimeout(1000);

    const desktopScreenshotPath = path.join(screenshotsDir, 'report_desktop_1280.png');
    await desktopPage.screenshot({ path: desktopScreenshotPath, fullPage: true });
    console.log(`Saved: ${desktopScreenshotPath}`);
    await desktopContext.close();

    // 2. Mobile Screenshot (390px)
    console.log('Capturing Mobile view (390 x 844)...');
    const mobileContext = await browser.newContext({
      viewport: { width: 390, height: 844 },
      isMobile: true,
      hasTouch: true
    });
    const mobilePage = await mobileContext.newPage();
    await mobilePage.goto('http://localhost:5173/?demo=1', { waitUntil: 'networkidle' });

    await mobilePage.check('#consent-check');
    await mobilePage.click('button:has-text("Start Practice Interview")');

    await mobilePage.waitForSelector('.btn-end', { timeout: 15000 });
    await mobilePage.click('.btn-end');

    await mobilePage.waitForSelector('.results-dashboard', { timeout: 15000 });
    await mobilePage.waitForTimeout(1000);

    const mobileScreenshotPath = path.join(screenshotsDir, 'report_mobile_390.png');
    await mobilePage.screenshot({ path: mobileScreenshotPath, fullPage: true });
    console.log(`Saved: ${mobileScreenshotPath}`);
    await mobileContext.close();

    console.log('\nAll report screenshots captured successfully!');
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error('Screenshot capture failed:', err);
  process.exit(1);
});
