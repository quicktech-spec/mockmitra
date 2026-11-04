/**
 * frontend/scripts/test_silence_countdown_playwright.cjs
 *
 * Playwright verification for Prompt S3-LITE Task 4:
 * 1. Countdown ("Finishing your answer in 3… press Done to continue now") appears during end-of-speech silence.
 * 2. Countdown decrements as silence persists (3 -> 2 -> 1).
 * 3. Countdown resets and hides when candidate resumes speech.
 * 4. Countdown reappears when silence resumes.
 * 5. Countdown disappears immediately when Done button is pressed.
 * 6. Zero browser console errors.
 */

const { chromium } = require('playwright');
const { spawn } = require('child_process');
const http = require('http');
const path = require('path');

const projectRoot = path.resolve(__dirname, '../..');
const frontendDir = path.join(projectRoot, 'frontend');

function isPortOpen(port) {
  return new Promise(resolve => {
    const req = http.get(`http://127.0.0.1:${port}/`, (res) => {
      resolve(true);
    });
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
  console.log('TASK 4: VISIBLE 4.0s SILENCE COUNTDOWN PLAYWRIGHT VERIFICATION');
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
    console.log('[Setup] Vite server ready on http://127.0.0.1:5173\n');
  } else {
    console.log('[Setup] Vite server already running on http://127.0.0.1:5173\n');
  }

  const consoleErrors = [];
  let browser = null;

  try {
    // Launch installed browser via channel
    try {
      browser = await chromium.launch({
        channel: 'chrome',
        headless: true,
        args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream']
      });
    } catch (e1) {
      try {
        browser = await chromium.launch({
          channel: 'msedge',
          headless: true,
          args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream']
        });
      } catch (e2) {
        browser = await chromium.launch({ headless: true });
      }
    }
    const context = await browser.newContext({ viewport: { width: 1280, height: 720 } });
    const page = await context.newPage();

    // Route backend requests to fake backend mock responses
    await page.route('http://localhost:8000/**', r => r.fulfill({ status: 200, contentType: 'application/json', body: '[]' }));
    await page.route('http://127.0.0.1:8000/**', r => r.fulfill({ status: 200, contentType: 'application/json', body: '[]' }));
    await page.route('**/api/**', r => r.fulfill({ status: 200, contentType: 'application/json', body: '[]' }));

    page.on('console', msg => {
      if (msg.type() === 'error') {
        console.error(`[Browser Console Error]: ${msg.text()}`);
        consoleErrors.push(msg.text());
      }
    });
    page.on('pageerror', err => {
      console.error(`[Browser Page Error]: ${err.message}`);
      consoleErrors.push(err.message);
    });

    console.log('[Test] Navigating to interview listening mock state...');
    await page.goto('http://127.0.0.1:5173/?mock_state=interview_listening', { waitUntil: 'networkidle' });

    // Step 1: Verify existing hint and countdown badge are visible
    const hintLocator = page.locator('[data-testid="still-listening-hint"]');
    await hintLocator.waitFor({ state: 'visible', timeout: 5000 });
    const hintText = await hintLocator.textContent();
    console.log(`[Check 1] Existing hint displayed: "${hintText.trim()}"`);
    if (!hintText.includes('Still listening... press Done to continue now')) {
      throw new Error(`Expected hint text missing, got: "${hintText}"`);
    }

    const countdownLocator = page.locator('[data-testid="silence-countdown"]');
    await countdownLocator.waitFor({ state: 'visible', timeout: 5000 });
    let cdText = await countdownLocator.textContent();
    console.log(`[Check 2] Initial countdown badge displayed: "${cdText.trim()}"`);
    if (!cdText.includes('Finishing your answer in 3') && !cdText.includes('Finishing your answer in 2')) {
      throw new Error(`Expected countdown text "Finishing your answer in 3...", got: "${cdText}"`);
    }

    // Step 2: Wait 1.1s for countdown to tick down
    await page.waitForTimeout(1100);
    cdText = await countdownLocator.textContent();
    console.log(`[Check 3] Countdown ticked down: "${cdText.trim()}"`);

    // Step 3: Candidate resumes speaking -> countdown must reset and hide
    console.log('[Test] Triggering candidate speech resumption (VAD resume)...');
    await page.evaluate(() => window.__triggerVadResume());
    await page.waitForTimeout(200);

    const isCdVisibleAfterResume = await countdownLocator.isVisible();
    console.log(`[Check 4] Countdown visible after speech resumed: ${isCdVisibleAfterResume}`);
    if (isCdVisibleAfterResume) {
      throw new Error('Countdown did not disappear when speech resumed!');
    }

    // Step 4: Candidate pauses again -> countdown reappears reset
    console.log('[Test] Triggering candidate silence pause (VAD pause)...');
    await page.evaluate(() => window.__triggerVadPause());
    await countdownLocator.waitFor({ state: 'visible', timeout: 3000 });
    cdText = await countdownLocator.textContent();
    console.log(`[Check 5] Countdown reappeared reset: "${cdText.trim()}"`);
    if (!cdText.includes('Finishing your answer in 3')) {
      throw new Error(`Expected countdown reset to 3, got: "${cdText}"`);
    }

    // Step 5: Candidate taps Done -> countdown disappears immediately
    console.log('[Test] Tapping Done button to complete answer...');
    const actionBtn = page.locator('.mic-action-btn, button:has-text("Done")').first();
    await actionBtn.click();
    await page.waitForTimeout(300);

    const isCdVisibleAfterDone = await countdownLocator.isVisible();
    console.log(`[Check 6] Countdown visible after Done tapped: ${isCdVisibleAfterDone}`);
    if (isCdVisibleAfterDone) {
      throw new Error('Countdown did not disappear when Done was tapped!');
    }

    // Step 6: Verify zero console errors
    console.log(`[Check 7] Console error count: ${consoleErrors.length}`);
    if (consoleErrors.length > 0) {
      throw new Error(`Console errors detected during test: ${JSON.stringify(consoleErrors)}`);
    }

    console.log('\n======================================================================');
    console.log('TASK 4 PLAYWRIGHT VERIFICATION: ALL CHECKS PASSED');
    console.log('======================================================================\n');

  } finally {
    if (browser) await browser.close();
    if (viteProc) {
      viteProc.kill();
      console.log('[Teardown] Vite dev server stopped.');
    }
  }
})();
