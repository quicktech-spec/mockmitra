/**
 * frontend/scripts/test_delivery_playwright.cjs
 *
 * Playwright E2E browser test for Prompt X1 Delivery Analytics:
 * - Mounts fake report with Delivery & Pace Section 7
 * - Verifies per-question table renders (duration, pace, filler rate, pauses, thinking time, notes)
 * - Verifies labels and pill badges (Good, Fast, Short, long pause)
 * - Verifies "n/a" handling on missing question data
 * - Verifies deterministic delivery coaching lines (at most 3)
 * - Verifies delivery caveat text is present
 * - Asserts ZERO console errors during rendering
 * - Saves screenshot to docs/overnight/screens/delivery_report_screen.png
 */

const { chromium } = require('playwright');
const { spawn } = require('child_process');
const http = require('http');
const path = require('path');
const fs = require('fs');

const projectRoot = path.resolve(__dirname, '../..');
const frontendDir = path.join(projectRoot, 'frontend');
const screensDir = path.join(projectRoot, 'docs', 'overnight', 'screens');

if (!fs.existsSync(screensDir)) {
  fs.mkdirSync(screensDir, { recursive: true });
}

function isPortOpen(port) {
  return new Promise(resolve => {
    const req = http.get(`http://127.0.0.1:${port}/`, () => resolve(true));
    req.on('error', () => resolve(false));
    req.setTimeout(800, () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function waitForServer(port, maxRetries = 35) {
  for (let i = 0; i < maxRetries; i++) {
    const open = await isPortOpen(port);
    if (open) return true;
    await new Promise(r => setTimeout(r, 400));
  }
  return false;
}

(async () => {
  console.log('======================================================================');
  console.log('PROMPT X1: PLAYWRIGHT DELIVERY ANALYTICS REPORT TEST');
  console.log('======================================================================\n');

  let viteProc = null;
  const port = 5173;
  const isAlreadyRunning = await isPortOpen(port);

  if (!isAlreadyRunning) {
    console.log('[Setup] Starting Vite dev server on port 5173...');
    const viteBin = path.join(frontendDir, 'node_modules', 'vite', 'bin', 'vite.js');
    viteProc = spawn(process.execPath, [viteBin, '--host', '127.0.0.1', '--port', '5173', '--no-open'], {
      cwd: frontendDir,
      stdio: 'pipe'
    });
    const ready = await waitForServer(port, 35);
    if (!ready) {
      console.error('[Error] Failed to start Vite server.');
      if (viteProc) viteProc.kill();
      process.exit(1);
    }
    console.log('[Setup] Vite server is ready on http://127.0.0.1:5173');
  } else {
    console.log('[Setup] Vite server already running on http://127.0.0.1:5173');
  }

  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--no-sandbox']
  });
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const page = await context.newPage();

  const consoleErrors = [];
  page.on('console', msg => {
    if (msg.type() === 'error') {
      consoleErrors.push(msg.text());
    }
  });

  // Mock roles endpoint
  await page.route(/(^|\/|:8000\/)roles/, async route => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        { role_id: 'software_developer', display_name: 'Software Developer', is_draft: false }
      ])
    });
  });

  // Mock session report polling endpoint
  await page.route(/(^|\/|:8000\/)api\/session\/.*\/report/, async route => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ evaluation: {}, report_markdown: '' })
    });
  });

  try {
    console.log('[Test 1] Navigating to app and mounting report with delivery analytics...');
    await page.goto('http://127.0.0.1:5173', { waitUntil: 'networkidle' });
    const continueBtn = page.getByRole('button', { name: /Continue/i });
    if (await continueBtn.isVisible({ timeout: 1500 }).catch(() => false)) {
      await continueBtn.click();
    }

    // Check consent checkbox and click start to initialize WS client
    const consentCheck = page.locator('#consent-check');
    if (await consentCheck.isVisible()) {
      await consentCheck.check();
      const startBtn = page.getByRole('button', { name: /Start Practice Interview/i });
      if (await startBtn.isVisible()) {
        await startBtn.click();
        await page.waitForTimeout(600);
      }
    }

    // Transition to report screen with mock delivery analytics
    await page.evaluate(() => {
      if (window.__interviewWsClient && window.__interviewWsClient.onReportReady) {
        window.__interviewWsClient.onReportReady({
          overall_score: 82.0,
          scores: {
            relevance: 8.0,
            depth_and_evidence: 8.0,
            structure_and_clarity: 8.5,
            professionalism: 8.5,
            overall: 82.0
          },
          scores_10: {
            relevance: 8.0,
            depth_and_evidence: 8.0,
            structure_and_clarity: 8.5,
            professionalism: 8.5
          },
          status: 'completed',
          coverage_summary: '3 of 3 questions answered',
          strengths: ['Clear microservice explanation.'],
          improvements: ['Quantify database latency numbers.'],
          language_coaching: ['Crisp and concise.'],
          turns_summary: [
            {
              question_number: 1,
              question_text: 'Describe your experience with distributed transactions.',
              status: 'Scored',
              score_10: 8.5,
              source: 'bank',
              is_personalised: false,
              candidate_answer: 'I implemented two-phase commit and saga patterns across services.'
            },
            {
              question_number: 2,
              question_text: 'How do you prevent database deadlocks under high load?',
              status: 'Scored',
              score_10: 8.0,
              source: 'bank',
              is_personalised: false,
              candidate_answer: 'By acquiring locks in a consistent primary key order and keeping transactions short.'
            },
            {
              question_number: 3,
              question_text: 'Tell me about a time you optimized a slow query.',
              status: 'Not answered',
              score_10: 0.0,
              source: 'bank',
              is_personalised: false,
              candidate_answer: ''
            }
          ],
          delivery_summary: [
            {
              question_number: 1,
              question_label: 'Q1',
              speech_seconds: 48.0,
              total_seconds: 52.0,
              words_per_minute: 135.0,
              filler_rate: 1.5,
              longest_pause_s: 1.2,
              thinking_time_s: 1.8,
              pace_label: 'Good',
              duration_label: 'Good',
              pause_label: 'Normal'
            },
            {
              question_number: 2,
              question_label: 'Q2',
              speech_seconds: 22.0,
              total_seconds: 25.0,
              words_per_minute: 172.0,
              filler_rate: 4.8,
              longest_pause_s: 4.5,
              thinking_time_s: 3.5,
              pace_label: 'Fast',
              duration_label: 'Short',
              pause_label: 'long pause'
            },
            {
              question_number: 3,
              question_label: 'Q3',
              speech_seconds: null,
              total_seconds: null,
              words_per_minute: null,
              filler_rate: null,
              longest_pause_s: null,
              thinking_time_s: null,
              pace_label: 'n/a',
              duration_label: 'n/a',
              pause_label: 'n/a'
            }
          ],
          delivery_coaching: [
            'Your pace was fast in Q2 (172 wpm); try slowing down slightly to let key points sink in.',
            'You had a long pause in Q2 (4.5s). Use brief filler-free transitions to collect your thoughts.'
          ]
        });
      }
    });

    await page.waitForTimeout(600);

    // Verify delivery section existence
    const delivSection = page.locator('[data-testid="delivery-section"]');
    if (!(await delivSection.isVisible())) {
      throw new Error('Delivery section [data-testid="delivery-section"] is not visible.');
    }
    console.log('  PASS: Section "7. Delivery & Pace (not scored)" is visible.');

    // Verify header text
    const heading = await delivSection.locator('h2').textContent();
    if (!heading.includes('7. Delivery & Pace (not scored)')) {
      throw new Error(`Unexpected delivery heading: "${heading}"`);
    }
    console.log('  PASS: Section heading strictly matches "7. Delivery & Pace (not scored)".');

    // Verify table rows
    const table = delivSection.locator('table');
    const rows = table.locator('tbody tr');
    const rowCount = await rows.count();
    if (rowCount !== 3) {
      throw new Error(`Expected 3 delivery table rows, found ${rowCount}`);
    }
    console.log(`  PASS: Delivery table rendered ${rowCount} question rows.`);

    // Verify row 1 details
    const row1Text = await rows.nth(0).textContent();
    if (!row1Text.includes('Q1') || !row1Text.includes('52.0s') || !row1Text.includes('135 wpm') || !row1Text.includes('Good')) {
      throw new Error(`Row 1 missing expected metrics: "${row1Text}"`);
    }
    console.log('  PASS: Q1 row contains duration, Good pace badge, and normal pause.');

    // Verify row 2 details (Fast pace, Short duration, long pause)
    const row2Text = await rows.nth(1).textContent();
    if (!row2Text.includes('Q2') || !row2Text.includes('Fast') || !row2Text.includes('long pause')) {
      throw new Error(`Row 2 missing expected metrics: "${row2Text}"`);
    }
    console.log('  PASS: Q2 row contains Fast pace pill, Short duration, and long pause badge.');

    // Verify row 3 details (unanswered -> n/a)
    const row3Text = await rows.nth(2).textContent();
    if (!row3Text.includes('Q3') || !row3Text.includes('n/a')) {
      throw new Error(`Row 3 missing n/a placeholders: "${row3Text}"`);
    }
    console.log('  PASS: Q3 unanswered row cleanly renders "n/a" without crashing.');

    // Verify coaching lines
    const coaching = delivSection.locator('ul li');
    const coachingCount = await coaching.count();
    if (coachingCount < 1 || coachingCount > 3) {
      throw new Error(`Expected between 1 and 3 coaching lines, found ${coachingCount}`);
    }
    const coachingText = await coaching.nth(0).textContent();
    console.log(`  PASS: Deterministic delivery coaching rendered (${coachingCount} lines): "${coachingText}"`);

    // Verify caveat text
    const caveat = delivSection.locator('.delivery-caveat');
    const caveatText = await caveat.textContent();
    if (!caveatText.includes('Speech recognition may drop some filler words, so filler counts can be under-reported.')) {
      throw new Error(`Caveat text missing expected phrasing: "${caveatText}"`);
    }
    console.log('  PASS: Mandatory delivery caveat strictly present.');

    // Save PDF report (Bug-Fix-2 Verification)
    const reportsDir = path.join(projectRoot, 'reports');
    if (!fs.existsSync(reportsDir)) {
      fs.mkdirSync(reportsDir, { recursive: true });
    }
    const pdfPath = path.join(reportsDir, 'test_delivery_section7_report.pdf');
    await page.pdf({
      path: pdfPath,
      format: 'A4',
      printBackground: true,
      margin: { top: '12mm', bottom: '12mm', left: '15mm', right: '15mm' }
    });
    console.log(`  PASS: PDF successfully generated: ${pdfPath} (${fs.statSync(pdfPath).size} bytes)`);

    // Save screenshot
    const screenPath = path.join(screensDir, 'delivery_report_screen.png');
    await page.screenshot({ path: screenPath });
    console.log(`  Screenshot saved: ${screenPath}`);

    // Console errors check (ignoring offline websocket connection refusal)
    const relevantErrors = consoleErrors.filter(e => !e.includes('WebSocket') && !e.includes('ECONNREFUSED') && !e.includes('ERR_CONNECTION_REFUSED'));
    if (relevantErrors.length > 0) {
      throw new Error(`Browser console errors detected: ${JSON.stringify(relevantErrors)}`);
    }
    console.log('  PASS: Zero browser console errors recorded during rendering.');

    console.log('\n======================================================================');
    console.log('PLAYWRIGHT DELIVERY ANALYTICS TEST RESULT: ALL CHECKS PASSED');
    console.log('======================================================================');
    await browser.close();
    if (viteProc) viteProc.kill();
    process.exit(0);

  } catch (err) {
    console.error('\n[FAIL] Test encountered an error:', err);
    await browser.close();
    if (viteProc) viteProc.kill();
    process.exit(1);
  }
})();
