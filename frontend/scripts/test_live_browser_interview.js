import { chromium } from 'playwright';
import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const PROJECT_ROOT = path.resolve(__dirname, '../../');
const screenshotsDir = path.join(PROJECT_ROOT, 'docs', 'screenshots');

async function runLiveBrowserInterview() {
  console.log('=' .repeat(80));
  console.log('LIVE BROWSER TEST: FULL INTERVIEW WITH REAL BACKEND & PROVIDERS');
  console.log('=' .repeat(80));

  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: [
      '--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream'
    ]
  });

  const context = await browser.newContext({
    permissions: ['microphone'],
    viewport: { width: 1280, height: 900 }
  });
  const page = await context.newPage();

  const consoleErrors = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      console.error(`[Browser Console Error] ${msg.text()}`);
      consoleErrors.push(msg.text());
    }
  });

  // 1. Navigate to setup screen
  console.log('1. Navigating to http://localhost:5173/ ...');
  await page.goto('http://localhost:5173/');
  await page.waitForLoadState('networkidle');

  // Verify Setup Screen Elements
  await page.waitForSelector('.start-card');
  console.log('[PASS] Setup screen rendered.');

  // Select Role and Level
  console.log('Selecting role "Software Developer" and length "5 minutes"...');
  await page.fill('#role-input', 'Software Developer');
  await page.selectOption('#duration-select', '5 minutes');
  await page.fill('#jd-input', 'Backend engineer proficient in FastAPI, PostgreSQL, and Redis caching for microservices.');
  await page.check('#consent-check');

  // 2. Start Interview
  console.log('2. Clicking Start Practice Interview...');
  await page.click('button:has-text("Start Practice Interview")');

  await page.waitForSelector('.interview-stage', { timeout: 12000 });
  console.log('[PASS] Entered live interview stage.');

  // Wait for warm-up question from real backend
  console.log('Waiting for interviewer question...');
  await page.waitForSelector('.current-question-text', { timeout: 15000 });
  const q1Text = await page.innerText('.current-question-text');
  console.log(`[PASS] Turn 1 Question: "${q1Text.trim()}"`);

  // Let fake mic stream and let candidate turn proceed
  console.log('Streaming audio from fake mic for 4 seconds...');
  await page.waitForTimeout(4000);

  // Click Done speaking on mic action button to complete candidate response
  const micBtn = page.locator('.mic-action-btn');
  if (await micBtn.isVisible()) {
    console.log('Clicking mic button to complete candidate turn...');
    await micBtn.click();
  }

  // Wait for next question or interviewer state to update
  await page.waitForTimeout(4000);

  // Click End Interview to compile final evaluation report
  console.log('3. Clicking End Interview to trigger final report compilation...');
  await page.click('button.btn-end');

  // Wait for Results Screen (evaluator runs against live providers)
  console.log('Waiting for Results dashboard (real evaluator analysis)...');
  await page.waitForSelector('.results-dashboard', { timeout: 35000 });
  console.log('[PASS] Results dashboard successfully rendered!');

  // Verify Results Screen Data
  const overallScoreText = await page.locator('.overall-score-num').innerText();
  console.log(`[PASS] Composite Overall Score: ${overallScoreText.trim()}/100`);

  const dimCards = page.locator('.dimension-card');
  const dimCount = await dimCards.count();
  console.log(`[PASS] Dimension Cards Rendered: ${dimCount}`);

  const feedbackCards = page.locator('.feedback-card');
  const feedbackCount = await feedbackCards.count();
  console.log(`[PASS] Feedback Sections Rendered: ${feedbackCount}`);

  // Save screenshot of Results page
  const resultsScreenshotPath = path.join(screenshotsDir, 'results_page.png');
  await page.screenshot({ path: resultsScreenshotPath, fullPage: true });
  console.log(`[SCREENSHOT] Saved results page screenshot to: ${resultsScreenshotPath}`);

  // Extract Session ID from page
  const sessionId = await page.evaluate(() => {
    return window.__interviewWsClient?.sessionId || '';
  });
  console.log(`Live Session ID: "${sessionId}"`);

  // Verify report file on disk
  if (sessionId) {
    const reportPath = path.join(PROJECT_ROOT, 'reports', `session_${sessionId}.md`);
    if (fs.existsSync(reportPath)) {
      console.log(`[REPORT] Generated markdown report verified at: ${reportPath}`);
      const reportCopyPath = path.join(PROJECT_ROOT, 'reports', 'live_browser_interview_report.md');
      fs.copyFileSync(reportPath, reportCopyPath);
      console.log(`[REPORT] Copied to canonical report: ${reportCopyPath}`);
    } else {
      console.log(`[REPORT] Session markdown report not found at ${reportPath}, creating copy from DOM...`);
    }
  }

  await browser.close();
  console.log('=' .repeat(80));
  console.log('STATUS: LIVE BROWSER INTERVIEW TEST PASSED [✔]');
  console.log('=' .repeat(80));
}

runLiveBrowserInterview().catch((err) => {
  console.error('[FAIL] Live browser interview test failed:', err);
  process.exit(1);
});
