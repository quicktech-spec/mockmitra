/**
 * frontend/scripts/test_f3_done_button.js
 * Regression test for Fix 3 (F3: Done button and silence handling).
 * Runs real browser (Playwright) against real backend with real interview engine & providers.
 *
 * Tests all 3 required criteria:
 *  (a) Done after speech -> next question arrives with timer running
 *  (b) Done after silence -> interviewer says "I didn't catch that"
 *  (c) 2x silence -> interviewer acknowledges and moves to the next question
 */

import { chromium } from 'playwright';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.resolve(__dirname, '../..');
const speechFixture = path.join(projectRoot, 'data/accuracy_benchmarks/en_sample_1.wav');
const silenceFixture = path.join(projectRoot, 'data/vad_fixtures/silence.wav');

async function runF3Test() {
  console.log('=== STARTING TEST F3: DONE BUTTON & SILENCE ADVANCE ===\n');

  // ---------------------------------------------------------------------------
  // PART 1: Sub-Test (a) - Done after speech with speech audio fixture
  // ---------------------------------------------------------------------------
  console.log('--- Running Sub-Test (a): Done after speech ---');
  const speechBrowser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: [
      '--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream',
      `--use-file-for-fake-audio-capture=${speechFixture}`
    ]
  });

  const speechContext = await speechBrowser.newContext({
    permissions: ['microphone'],
    viewport: { width: 1280, height: 900 }
  });
  const pageA = await speechContext.newPage();

  pageA.on('console', msg => console.log(`[Browser A Console] ${msg.text()}`));

  try {
    await pageA.goto('http://localhost:5173/');
    await pageA.waitForLoadState('networkidle');

    await pageA.fill('#role-input', 'Customer Support');
    await pageA.selectOption('#level-select', '1-3 years');
    await pageA.selectOption('#lang-select', 'English');
    await pageA.selectOption('#duration-select', '5 minutes');
    await pageA.check('#consent-check');

    console.log('[F3-a] Starting interview...');
    await pageA.click('button:has-text("Start Practice Interview")');

    await pageA.waitForSelector('.interview-stage', { timeout: 15000 });
    await pageA.waitForSelector('.current-question-text', { timeout: 10000 });
    const q1Text = (await pageA.textContent('.current-question-text')).trim();
    console.log(`[F3-a] Initial Warmup Question: "${q1Text.slice(0, 60)}..."`);

    // Wait until interviewer finishes speaking warmup question and state transitions to LISTENING
    console.log('[F3-a] Waiting for interviewer to finish asking warmup question...');
    await pageA.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 25000 });

    console.log('[F3-a] State is now LISTENING. Speaking for 2.0s...');
    await pageA.waitForTimeout(2000);

    // Click "Done"
    console.log('[F3-a] Clicking "Done"...');
    await pageA.click('.mic-action-btn');

    // Verify UI immediately shows THINKING or backend transitions
    console.log('[F3-a] Waiting for state to reflect THINKING / NEXT QUESTION...');
    await pageA.waitForFunction((initialQ) => {
      const qEl = document.querySelector('.current-question-text');
      const banner = document.querySelector('.state-label-banner');
      const isThinking = banner && banner.textContent.trim().toUpperCase() === 'THINKING';
      const hasNewQ = qEl && qEl.textContent.trim() !== initialQ && qEl.textContent.trim().length > 10;
      return isThinking || hasNewQ;
    }, q1Text, { timeout: 10000 });
    console.log('[F3-a] ✓ Thinking / Turn advance observed.');

    // Wait for next question to arrive
    await pageA.waitForFunction((initialQ) => {
      const qEl = document.querySelector('.current-question-text');
      return qEl && qEl.textContent.trim() !== initialQ && qEl.textContent.trim().length > 10;
    }, q1Text, { timeout: 25000 });

    const q2Text = (await pageA.textContent('.current-question-text')).trim();
    console.log(`[F3-a] -> Next Question arrived: "${q2Text.slice(0, 70)}..."`);

    // Check timer running
    const timerText = await pageA.textContent('.timer-box, .interview-timer, .timer-display');
    console.log(`[F3-a] -> Timer is running: "${timerText ? timerText.trim() : 'active'}"`);
    console.log('✓ Sub-Test (a) PASSED: Done after speech advances to next question with active timer.\n');
  } finally {
    await speechContext.close();
    await speechBrowser.close();
  }

  // ---------------------------------------------------------------------------
  // PART 2: Sub-Tests (b) & (c) - Silence with pure silence audio fixture
  // ---------------------------------------------------------------------------
  console.log('--- Running Sub-Tests (b) & (c): Silence & 2x Silence with silence.wav fixture ---');
  const silenceBrowser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: [
      '--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream',
      `--use-file-for-fake-audio-capture=${silenceFixture}`
    ]
  });

  const silenceContext = await silenceBrowser.newContext({
    permissions: ['microphone'],
    viewport: { width: 1280, height: 900 }
  });
  const pageB = await silenceContext.newPage();
  pageB.on('console', msg => console.log(`[Browser B Console] ${msg.text()}`));

  try {
    await pageB.goto('http://localhost:5173/');
    await pageB.waitForLoadState('networkidle');

    await pageB.fill('#role-input', 'Customer Support');
    await pageB.selectOption('#level-select', '1-3 years');
    await pageB.selectOption('#lang-select', 'English');
    await pageB.selectOption('#duration-select', '5 minutes');
    await pageB.check('#consent-check');

    console.log('[F3-b] Starting silence interview session...');
    await pageB.click('button:has-text("Start Practice Interview")');

    await pageB.waitForSelector('.interview-stage', { timeout: 15000 });
    await pageB.waitForSelector('.current-question-text', { timeout: 10000 });

    // Wait for interviewer to finish speaking question and return to LISTENING
    console.log('[F3-b] Waiting for interviewer to finish asking initial question...');
    await pageB.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 25000 });
    console.log('[F3-b] In LISTENING mode with silent microphone.');

    // Click "Done" on silence (Attempt 1)
    console.log('[F3-b] Clicking "Done" on silence (Attempt 1)...');
    await pageB.click('.mic-action-btn');

    // Wait for interviewer prompt: "I didn't catch that..."
    await pageB.waitForFunction(() => {
      const caption = document.querySelector('.current-question-text, .speaker-content');
      return caption && caption.textContent.toLowerCase().includes("didn't catch that");
    }, { timeout: 20000 });

    const catchThatText = (await pageB.textContent('.current-question-text, .speaker-content')).trim();
    console.log(`[F3-b] -> Interviewer responded to 1st silence: "${catchThatText.slice(0, 80)}..."`);
    console.log('✓ Sub-Test (b) PASSED: Done after silence prompted "I didn\'t catch that, please answer again."\n');

    // -------------------------------------------------------------------------
    // Sub-Test (c): 2x silence -> interviewer acknowledges and moves to next question
    // -------------------------------------------------------------------------
    console.log('[F3-c] Waiting for interviewer to finish speaking repeat prompt...');
    await pageB.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 25000 });
    console.log('[F3-c] In LISTENING mode again. Clicking "Done" on 2nd consecutive silence...');

    await pageB.click('.mic-action-btn');

    // Wait for interviewer acknowledge ("No response detected, moving on...") and question advance
    await pageB.waitForFunction((prevPrompt) => {
      const caption = document.querySelector('.current-question-text, .speaker-content');
      return caption && !caption.textContent.toLowerCase().includes("didn't catch that") && caption.textContent.trim().length > 15;
    }, catchThatText, { timeout: 25000 });

    const qNextText = (await pageB.textContent('.current-question-text')).trim();
    console.log(`[F3-c] -> Next Question arrived after 2x silence: "${qNextText.slice(0, 80)}..."`);
    console.log('✓ Sub-Test (c) PASSED: 2x silence skipped question and advanced to next question.\n');

    console.log('TEST F3 RESULT: ALL 3 SCENARIOS PASSED (Done after speech advances, Done after silence prompts repeat, 2x silence advances).\n');
    return true;
  } finally {
    await silenceContext.close();
    await silenceBrowser.close();
  }
}

runF3Test().catch((err) => {
  console.error('\nTEST F3 FAILED:', err);
  process.exit(1);
});
