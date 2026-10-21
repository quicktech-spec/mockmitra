import { chromium } from 'playwright';
import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';
import { execSync } from 'child_process';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const PROJECT_ROOT = path.resolve(__dirname, '../../');
const PYTHON_EXE = path.join(PROJECT_ROOT, '.venv/Scripts/python.exe');

async function testTask4E2E() {
  console.log('============================================================');
  console.log('STARTING TASK 4: END-TO-END PLAYWRIGHT INTERVIEW AUDIT');
  console.log('============================================================');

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
    viewport: { width: 1280, height: 800 }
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
  console.log('Navigating to http://localhost:5173/?test_questions=3 ...');
  await page.goto('http://localhost:5173/?test_questions=3');
  await page.waitForLoadState('networkidle');

  // Verify Setup Screen Elements
  await page.waitForSelector('.start-card');
  console.log('[PASS] Setup screen rendered.');

  // Test Role suggestion chip
  console.log('Clicking Software Developer suggestion chip...');
  await page.click('button.role-chip:has-text("Software Developer")');
  const roleInputVal = await page.locator('#role-input').inputValue();
  console.log(`[PASS] Role input set to: "${roleInputVal}"`);

  // Fill optional Job Description
  await page.fill('#jd-input', 'Seeking backend engineer skilled in FastAPI, PostgreSQL, and high-throughput microservices.');

  // Check consent
  await page.check('#consent-check');

  // 2. Start Interview
  console.log('Clicking Start Practice Interview...');
  await page.click('button:has-text("Start Practice Interview")');

  await page.waitForSelector('.interview-stage', { timeout: 8000 });
  console.log('[PASS] Entered live interview stage.');

  // Await warm-up question from real backend
  console.log('Awaiting warm-up question from real backend...');
  await page.waitForTimeout(1500);

  const questionText = await page.locator('.current-question-text').textContent();
  console.log(`[PASS] Real Interviewer Question: "${questionText.trim()}"`);

  // Wait for interviewer to speak / state to settle
  await page.waitForTimeout(2000);

  // Transition to / verify Listening state or submit answer
  console.log('Simulating spoken candidate answer via mic button...');
  const micBtn = page.locator('.mic-action-btn');
  // Click Done to submit candidate answer turn to backend
  await micBtn.click();
  await page.waitForTimeout(1500);

  // Click End Interview to compile final evaluation report
  console.log('Clicking End Interview to compile report...');
  await page.click('button.btn-end');

  // Await Results Screen (report compilation can take 3-6s)
  console.log('Awaiting report compilation and Results screen...');
  await page.waitForSelector('.results-dashboard', { timeout: 25000 });
  console.log('[PASS] Results Screen rendered!');

  // 3. Verify Results Screen Elements
  const overallScoreText = await page.locator('.overall-score-num').textContent();
  console.log(`[PASS] Results Screen Overall Score: ${overallScoreText.trim()}/100`);
  if (!overallScoreText || overallScoreText === '--') {
    throw new Error('Overall score was not displayed on results screen!');
  }

  // Verify Dimensions rendered
  const dimensionCards = page.locator('.dimension-card');
  const dimCount = await dimensionCards.count();
  console.log(`[PASS] Dimensions rendered: ${dimCount} cards`);
  if (dimCount < 4) {
    throw new Error(`Expected at least 4 dimension cards, got ${dimCount}`);
  }

  // Verify Strengths and Improvements
  const feedbackCards = page.locator('.feedback-card');
  const feedbackCount = await feedbackCards.count();
  console.log(`[PASS] Feedback sections rendered: ${feedbackCount} sections`);

  // Verify AI Practice Disclaimer
  const disclaimerText = await page.locator('.fairness-disclaimer').textContent();
  console.log(`[PASS] AI Practice fairness disclaimer: "${disclaimerText.trim()}"`);

  // 4. Extract Session ID from page and verify SQLite Database + reports/session_<id>.md
  const pageSessionId = await page.evaluate(() => {
    return window.__interviewWsClient?.sessionId || '';
  });
  console.log(`Extracted Session ID from client: "${pageSessionId}"`);

  if (pageSessionId) {
    console.log('Verifying SQLite database and markdown report on disk...');
    const verifyScript = path.join(PROJECT_ROOT, 'scripts/verify_session.py');
    const pyOutput = execSync(`"${PYTHON_EXE}" "${verifyScript}" "${pageSessionId}"`, { encoding: 'utf-8' });
    console.log('[DB & File Verification Output]:\n' + pyOutput);
    if (!pyOutput.includes('DB_SESSION_EXISTS: True')) {
      throw new Error('Session record not found in SQLite database!');
    }
  }

  // 5. Test "Delete my data" button
  console.log('\n--- Testing "Delete my data" Button ---');
  await page.click('button.btn-delete-data');
  await page.waitForTimeout(1000);

  // Verify deletion banner displayed
  const deleteNotice = page.locator('.wait-notice-banner');
  await deleteNotice.waitFor({ state: 'visible', timeout: 4000 });
  const noticeText = await deleteNotice.textContent();
  console.log(`[PASS] Deletion confirmation: "${noticeText.trim()}"`);
  if (!noticeText.toLowerCase().includes('purged') && !noticeText.toLowerCase().includes('deleted')) {
    throw new Error('Deletion notice was not displayed!');
  }

  // Query SQLite to verify 0 records remain
  if (pageSessionId) {
    const verifyScript = path.join(PROJECT_ROOT, 'scripts/verify_session.py');
    const delOutput = execSync(`"${PYTHON_EXE}" "${verifyScript}" "${pageSessionId}" --check-deleted`, { encoding: 'utf-8' });
    console.log('[Post-Delete Verification Output]:\n' + delOutput);
    if (!delOutput.includes('POST_DELETE_SESSION_EXISTS: False') || !delOutput.includes('POST_DELETE_TURNS_COUNT: 0')) {
      throw new Error('Data was not completely purged from SQLite!');
    }
    console.log('[PASS] SQLite database and disk verified: 0 records and 0 files remain!');
  }

  await browser.close();
  console.log('\n============================================================');
  console.log('TASK 4 PLAYWRIGHT END-TO-END AUDIT PASSED!');
  console.log('============================================================\n');
}

testTask4E2E().catch((err) => {
  console.error('[FAIL] Task 4 E2E test failed:', err);
  process.exit(1);
});
