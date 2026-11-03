/**
 * test_difficulty_chips_playwright.cjs
 *
 * Playwright test for PROMPT N4 Task 2 & Tests (6):
 * - 4-chip difficulty selector visible on start screen (Adaptive, Easy, Medium, Hard).
 * - Default is Adaptive.
 * - Helper text updates when chips are selected.
 * - Selection is sent in the start message ("difficulty": "easy" / "medium" / etc.).
 * - Debug badge works only with ?debug=1.
 *
 * Runs offline with fake WebSocket / providers (zero live tokens).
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

async function waitForServer(port, maxRetries = 25) {
  for (let i = 0; i < maxRetries; i++) {
    const open = await isPortOpen(port);
    if (open) return true;
    await new Promise(r => setTimeout(r, 400));
  }
  return false;
}

(async () => {
  console.log('======================================================================');
  console.log('PROMPT N4 TASK 2 / TEST 6: PLAYWRIGHT DIFFICULTY CHIPS TEST');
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
    viteProc.stdout.on('data', d => console.log('  [Vite stdout]', d.toString().trim()));
    viteProc.stderr.on('data', d => console.log('  [Vite stderr]', d.toString().trim()));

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

  let browser;
  try {
    browser = await chromium.launch({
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

    let sentMessages = [];

    // Intercept WebSocket connections to mock backend cleanly
    await page.routeWebSocket(/\/ws\/interview\//, (ws) => {
      ws.onMessage((message) => {
        try {
          const parsed = JSON.parse(message);
          sentMessages.push(parsed);
          if (parsed.type === 'start_session') {
            // Reply with session initialization and warm-up question
            ws.send(JSON.stringify({
              type: 'session_started',
              session_id: 'test_session_playwright',
              difficulty: parsed.difficulty || 'adaptive'
            }));
            setTimeout(() => {
              ws.send(JSON.stringify({
                type: 'interviewer_turn',
                turn_id: 1,
                state: 'warm_up',
                question_idx: 0,
                difficulty: 2,
                text: 'Welcome to your practice interview. Please introduce yourself.'
              }));
            }, 100);
          }
        } catch (e) {
          // ignore binary / raw audio
        }
      });
    });

    // ---------------------------------------------------------
    // TEST 6.1: Chips Visible & Default Adaptive
    // ---------------------------------------------------------
    console.log('[Test 6.1] Navigating to http://127.0.0.1:5173 ...');
    await page.goto('http://127.0.0.1:5173');
    await page.waitForLoadState('networkidle');

    const chipAdaptive = page.locator('[data-testid="chip-adaptive"]');
    const chipEasy = page.locator('[data-testid="chip-easy"]');
    const chipMedium = page.locator('[data-testid="chip-medium"]');
    const chipHard = page.locator('[data-testid="chip-hard"]');
    const helperText = page.locator('[data-testid="difficulty-helper-text"]');

    await chipAdaptive.waitFor({ state: 'visible' });
    await chipEasy.waitFor({ state: 'visible' });
    await chipMedium.waitFor({ state: 'visible' });
    await chipHard.waitFor({ state: 'visible' });
    console.log('  PASS: All 4 difficulty chips are visible on the start screen.');

    const isAdaptiveSelected = await chipAdaptive.evaluate(el => el.classList.contains('selected'));
    if (!isAdaptiveSelected) throw new Error('Adaptive chip should be selected by default.');
    const initialHelper = await helperText.textContent();
    if (!initialHelper.includes('Dynamically adapts')) {
      throw new Error(`Unexpected default helper text: "${initialHelper}"`);
    }
    console.log('  PASS: Adaptive is selected by default with correct helper text.');

    // ---------------------------------------------------------
    // TEST 6.2: Chip Switching & Helper Text Updates
    // ---------------------------------------------------------
    console.log('[Test 6.2] Testing chip selection...');
    await chipEasy.click();
    const isEasySelected = await chipEasy.evaluate(el => el.classList.contains('selected'));
    if (!isEasySelected) throw new Error('Easy chip was not selected after click.');
    const easyHelper = await helperText.textContent();
    if (!easyHelper.includes('foundational / fresher')) {
      throw new Error(`Unexpected Easy helper text: "${easyHelper}"`);
    }
    console.log('  PASS: Easy chip selected and helper text updated.');

    await chipHard.click();
    const isHardSelected = await chipHard.evaluate(el => el.classList.contains('selected'));
    if (!isHardSelected) throw new Error('Hard chip was not selected after click.');
    const hardHelper = await helperText.textContent();
    if (!hardHelper.includes('advanced / senior')) {
      throw new Error(`Unexpected Hard helper text: "${hardHelper}"`);
    }
    console.log('  PASS: Hard chip selected and helper text updated.');

    await chipMedium.click();
    const isMediumSelected = await chipMedium.evaluate(el => el.classList.contains('selected'));
    if (!isMediumSelected) throw new Error('Medium chip was not selected after click.');
    const mediumHelper = await helperText.textContent();
    if (!mediumHelper.includes('intermediate (1-3 years)')) {
      throw new Error(`Unexpected Medium helper text: "${mediumHelper}"`);
    }
    console.log('  PASS: Medium chip selected and helper text updated.');

    // ---------------------------------------------------------
    // TEST 6.3: Selection Sent in start_session Message
    // ---------------------------------------------------------
    console.log('[Test 6.3] Starting interview with Medium difficulty...');
    sentMessages = [];
    await page.check('#consent-check');
    await page.click('button:has-text("Start Practice Interview")');

    // Wait for start_session message to be recorded
    await page.waitForTimeout(500);
    const startMsg = sentMessages.find(m => m.type === 'start_session');
    if (!startMsg) throw new Error('No start_session message received by mock WebSocket.');
    if (startMsg.difficulty !== 'medium') {
      throw new Error(`Expected start_session to have difficulty="medium", got "${startMsg.difficulty}".`);
    }
    console.log(`  PASS: start_session message correctly sent with difficulty: "${startMsg.difficulty}".`);

    // ---------------------------------------------------------
    // TEST 6.4: Debug Badge Guarding (?debug=1 vs no debug param)
    // ---------------------------------------------------------
    console.log('[Test 6.4] Testing debug badge visibility...');

    // In current screen (started from URL without ?debug=1), debug badge should NOT exist
    const diffBadgeWithoutDebug = page.locator('[data-testid="difficulty"]');
    const countNoDebug = await diffBadgeWithoutDebug.count();
    if (countNoDebug !== 0) {
      throw new Error('Difficulty badge should NOT be visible when debug=1 is not in URL.');
    }
    console.log('  PASS: Difficulty badge is hidden when ?debug=1 is absent.');

    // Open new page with ?debug=1
    const debugPage = await context.newPage();
    await debugPage.routeWebSocket(/\/ws\/interview\//, (ws) => {
      ws.onMessage((message) => {
        try {
          const parsed = JSON.parse(message);
          if (parsed.type === 'start_session') {
            ws.send(JSON.stringify({
              type: 'session_started',
              session_id: 'debug_test_session',
              difficulty: parsed.difficulty || 'adaptive'
            }));
            setTimeout(() => {
              ws.send(JSON.stringify({
                type: 'interviewer_turn',
                turn_id: 1,
                state: 'warm_up',
                question_idx: 0,
                difficulty: 2,
                text: 'Welcome. Please introduce yourself.'
              }));
            }, 100);
          }
        } catch (e) {}
      });
    });

    await debugPage.goto('http://127.0.0.1:5173/?debug=1');
    await debugPage.waitForLoadState('networkidle');
    await debugPage.check('#consent-check');
    await debugPage.click('button:has-text("Start Practice Interview")');

    const diffBadgeWithDebug = debugPage.locator('[data-testid="difficulty"]').first();
    await diffBadgeWithDebug.waitFor({ state: 'visible', timeout: 3000 });
    const badgeText = await diffBadgeWithDebug.textContent();
    console.log(`  PASS: Difficulty badge is visible with ?debug=1 ("${badgeText.trim()}").`);

    console.log('\n======================================================================');
    console.log('ALL PLAYWRIGHT DIFFICULTY CHIP TESTS PASSED (PASS)');
    console.log('======================================================================\n');
  } catch (err) {
    console.error('\nFAIL in Playwright test:', err);
    process.exitCode = 1;
  } finally {
    if (browser) await browser.close();
    if (viteProc) {
      console.log('[Cleanup] Terminating Vite dev server...');
      viteProc.kill();
    }
  }
})();
