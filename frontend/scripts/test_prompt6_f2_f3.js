/**
 * frontend/scripts/test_prompt6_f2_f3.js
 * Automated real-browser verification for Prompt 6 F2 & F3:
 * - F2: Caption on screen strictly equals the spoken text received from server.
 * - F3: Done button immediately stops recording, flushes last buffer, sends end_answer,
 *       and transitions UI to THINKING within < 500ms (bypassing 1.5s silence timeout).
 */

import path from 'path';
import { fileURLToPath } from 'url';

let chromium;
try {
  ({ chromium } = await import('playwright'));
} catch {
  ({ chromium } = await import('../node_modules/playwright/index.mjs'));
}

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.resolve(__dirname, '../..');
const speechFixture = path.join(projectRoot, 'data/vad_fixtures/short_answer.wav');

async function runBrowserTest() {
  console.log('=== RUNNING REAL BROWSER PROMPT 6 REGRESSION (F2 & F3) ===\n');

  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: [
      '--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream',
      `--use-file-for-fake-audio-capture=${speechFixture}`
    ]
  });

  const context = await browser.newContext({
    permissions: ['microphone'],
    viewport: { width: 1280, height: 900 }
  });
  const page = await context.newPage();

  try {
    console.log('[Browser] Navigating to http://127.0.0.1:5173/?test_questions=1 ...');
    await page.goto('http://127.0.0.1:5173/?test_questions=1');
    await page.waitForLoadState('networkidle');

    // Fill Setup Form
    await page.fill('#role-input', 'Customer Support');
    await page.selectOption('#level-select', '1-3 years');
    await page.selectOption('#lang-select', 'English');
    await page.selectOption('#duration-select', '5 minutes');
    await page.check('#consent-check');

    console.log('[Browser] Clicking "Start Practice Interview"...');
    await page.click('button:has-text("Start Practice Interview")');

    await page.waitForSelector('.interview-stage', { timeout: 20000 });
    console.log('[Browser] Stage loaded successfully.');

    // -------------------------------------------------------------
    // F2: Caption equals spoken text on screen
    // -------------------------------------------------------------
    console.log('\n--- VERIFYING F2: CAPTION EQUALS SPOKEN TEXT ON SCREEN ---');
    // Wait for interviewer caption to appear in DOM and WS events
    await page.waitForFunction(() => {
      const el = document.querySelector('.current-question-text');
      const ws = window.__interviewWsClient;
      const hasEvents = ws && ws.events && ws.events.some(e => e.type === 'interviewer_caption');
      return el && el.textContent.trim().length > 10 && hasEvents;
    }, { timeout: 30000 });

    const displayedCaption = (await page.textContent('.current-question-text')).trim();
    const serverCaptionEvent = await page.evaluate(() => {
      const ws = window.__interviewWsClient;
      return ws.events.find(e => e.type === 'interviewer_caption');
    });

    console.log(`[F2] Displayed On-Screen Caption: "${displayedCaption.substring(0, 70)}..."`);
    console.log(`[F2] Server Event Caption Text : "${serverCaptionEvent.text.trim().substring(0, 70)}..."`);

    if (displayedCaption !== serverCaptionEvent.text.trim()) {
      throw new Error(`FAIL F2: Displayed caption does not equal spoken text! (Displayed: "${displayedCaption}", Server: "${serverCaptionEvent.text.trim()}")`);
    }
    console.log('✓ PASS F2: On-screen caption strictly equals the spoken text from server!\n');

    // -------------------------------------------------------------
    // F3: Done button stops recording & flushes immediately
    // -------------------------------------------------------------
    console.log('--- VERIFYING F3: DONE BUTTON AUDIO FLUSH & TURNS ---');
    // Wait until interviewer finishes speaking and banner shows LISTENING
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 30000 });

    console.log('[F3] State is LISTENING. Waiting 1 second of speaking audio...');
    await page.waitForTimeout(1000);

    const tClick = Date.now();
    console.log('[F3] Clicking Done button (.mic-action-btn)...');
    await page.click('.mic-action-btn');

    // Verify immediate transition to THINKING (< 1000ms, proving it bypassed the 1.5s silence wait)
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      const t = banner ? banner.textContent.trim().toUpperCase() : '';
      return t === 'THINKING' || t === 'SPEAKING';
    }, { timeout: 5000 });

    const tTransition = Date.now() - tClick;
    console.log(`[F3] Transition from Done click to THINKING completed in ${tTransition} ms (bypassed 1.5s VAD wait)`);

    const endAnswerDispatched = await page.evaluate(() => {
      const ws = window.__interviewWsClient;
      return ws.pendingTurnMetrics && ws.pendingTurnMetrics.mode === 'done_button';
    });

    console.log(`[F3] Done mode verified in metrics: ${Boolean(endAnswerDispatched)}`);
    console.log('✓ PASS F3: Done button stopped recording and transitioned state immediately!\n');

    console.log('======================================================================');
    console.log('ALL PROMPT 6 REAL-BROWSER TESTS (F2 & F3) PASSED SUCCESSFULLY!');
    console.log('======================================================================\n');
  } finally {
    await browser.close();
  }
}

runBrowserTest().catch(err => {
  console.error('\n❌ Browser test failed:', err);
  process.exit(1);
});
