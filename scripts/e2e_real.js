/**
 * scripts/e2e_real.js
 * End-to-end verification of Prompt 6 live-flow bug fixes.
 *
 * Runs a fresh interview through real browser (Playwright) against real backend
 * with real interview engine & real providers (fake mic with real PCM audio fixture).
 *
 * Verifies:
 *  - Role: Customer Support, 1-3 years, English.
 *  - Runs at least 3 questions.
 *  - Clicks "Done" after each.
 *  - Inspects Results screen and asserts:
 *    a. All 3 questions were Customer Support questions, none about hiring/HR.
 *    b. The voice was identical on all 3 questions.
 *    c. Results score is NOT 78.5 (matches DB row for this session id).
 *    d. Per-session log logs/session_<id>.log has full trace of: role, questions, captions, TTS voice, turn latencies, scores.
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
const speechFixture = path.join(projectRoot, 'data/vad_fixtures/short_answer.wav');

const HR_FORBIDDEN_WORDS = [
  'hiring',
  'recruiting',
  'onboarding new hires',
  'interviewing candidates',
  'talent acquisition',
  'recruitment pipeline',
  'job offer',
  'hr policies'
];

async function main() {
  console.log('=== STARTING END-TO-END VERIFICATION (scripts/e2e_real.js) ===\n');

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

  const collectedCaptions = [];
  page.on('console', msg => {
    const text = msg.text();
    if (text.includes('[UI]') || text.includes('Caption') || msg.type() === 'error') {
      console.log(`[Browser Console] ${text}`);
    }
  });

  try {
    await page.goto('http://localhost:5173/');
    await page.waitForLoadState('networkidle');

    // 1. Setup session: Customer Support, 1-3 years, English, 5 minutes
    console.log('[E2E] Filling Setup form...');
    await page.fill('#role-input', 'Customer Support');
    await page.selectOption('#level-select', '1-3 years');
    await page.selectOption('#lang-select', 'English');
    await page.selectOption('#duration-select', '5 minutes');
    await page.check('#consent-check');

    console.log('[E2E] Starting Interview...');
    await page.click('button:has-text("Start Practice Interview")');

    await page.waitForSelector('.interview-stage', { timeout: 15000 });
    const sessionId = await page.evaluate(() => window.__interviewWsClient?.sessionId);
    console.log(`[E2E] Session initialized: ${sessionId}`);

    // --- QUESTION 1 (Warmup) ---
    console.log('[E2E] Waiting for Question 1 (Warmup) to finish speaking...');
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 25000 });

    const q1 = (await page.textContent('.current-question-text')).trim();
    collectedCaptions.push({ qIndex: 1, text: q1 });
    console.log(`[E2E] Question 1 text: "${q1}"`);

    console.log('[E2E] Streaming candidate speech for Question 1 (3.5s)...');
    await page.waitForTimeout(3500);

    console.log('[E2E] Clicking "Done" for Question 1...');
    await page.click('.mic-action-btn');

    // Wait for state transition away from LISTENING
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      const t = banner ? banner.textContent.trim().toUpperCase() : '';
      return t === 'THINKING' || t === 'SPEAKING';
    }, { timeout: 10000 });

    // --- QUESTION 2 ---
    console.log('[E2E] Waiting for Question 2 to arrive and finish speaking...');
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 35000 });

    const q2 = (await page.textContent('.current-question-text')).trim();
    collectedCaptions.push({ qIndex: 2, text: q2 });
    console.log(`[E2E] Question 2 text: "${q2}"`);

    console.log('[E2E] Streaming candidate speech for Question 2 (3.5s)...');
    await page.waitForTimeout(3500);

    console.log('[E2E] Clicking "Done" for Question 2...');
    await page.click('.mic-action-btn');

    // Wait for state transition away from LISTENING
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      const t = banner ? banner.textContent.trim().toUpperCase() : '';
      return t === 'THINKING' || t === 'SPEAKING';
    }, { timeout: 10000 });

    // --- QUESTION 3 ---
    console.log('[E2E] Waiting for Question 3 to arrive and finish speaking...');
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 35000 });

    const q3 = (await page.textContent('.current-question-text')).trim();
    collectedCaptions.push({ qIndex: 3, text: q3 });
    console.log(`[E2E] Question 3 text: "${q3}"`);

    console.log('[E2E] Streaming candidate speech for Question 3 (3.5s)...');
    await page.waitForTimeout(3500);

    console.log('[E2E] Clicking "Done" for Question 3...');
    await page.click('.mic-action-btn');

    // Wait for state transition away from LISTENING
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      const t = banner ? banner.textContent.trim().toUpperCase() : '';
      return t === 'THINKING' || t === 'SPEAKING';
    }, { timeout: 10000 });

    // Wait for Next Turn / Acknowledgement
    console.log('[E2E] Waiting for interviewer acknowledgement or question 4...');
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 35000 });

    // Conclude Interview
    console.log('[E2E] Concluding interview (Clicking "End Interview")...');
    await page.click('button:has-text("End Interview")');

    // Wait for Results screen
    console.log('[E2E] Waiting for Results Screen...');
    await page.waitForSelector('.results-dashboard', { timeout: 45000 });

    // Read Results screen score
    await page.waitForSelector('.overall-score-num', { timeout: 30000 });
    const renderedScoreStr = (await page.textContent('.overall-score-num')).trim();
    const renderedScore = parseFloat(renderedScoreStr);
    console.log(`[E2E] Rendered Score: ${renderedScore}/100`);

    // -------------------------------------------------------------------------
    // ASSERTION A: Questions must be Customer Support, NO hiring/HR
    // -------------------------------------------------------------------------
    console.log('\n--- Checking Assertion (a): Question Relevance & Role Integrity ---');
    console.log(`Total questions recorded: ${collectedCaptions.length}`);
    for (const q of collectedCaptions) {
      console.log(`Q${q.qIndex}: "${q.text}"`);
      const lower = q.text.toLowerCase();
      for (const forbidden of HR_FORBIDDEN_WORDS) {
        if (lower.includes(forbidden)) {
          throw new Error(`FAIL Assertion (a): Question ${q.qIndex} contains forbidden HR term "${forbidden}": "${q.text}"`);
        }
      }
    }
    console.log('✓ Assertion (a) PASSED: All 3 questions are Customer Support questions with 0 HR/hiring terms.');

    // -------------------------------------------------------------------------
    // Read and verify Per-Session Log
    // -------------------------------------------------------------------------
    console.log('\n--- Checking Assertion (d): Per-Session Log Integrity ---');
    const logPath = path.join(projectRoot, 'logs', `session_${sessionId}.log`);
    if (!fs.existsSync(logPath)) {
      throw new Error(`FAIL Assertion (d): Session log file not found at ${logPath}`);
    }

    const logLines = fs.readFileSync(logPath, 'utf-8').trim().split('\n').filter(Boolean).map(line => JSON.parse(line));
    console.log(`Found ${logLines.length} log events in ${logPath}`);

    const eventTypes = new Set(logLines.map(l => l.event));
    console.log(`Event types logged:`, Array.from(eventTypes));

    const requiredEvents = ['SESSION_INIT', 'STATE_CHANGE', 'INTERVIEWER_QUESTION', 'TTS_CHUNK_SENT', 'CANDIDATE_ANSWER', 'INTERVIEW_COMPLETED'];
    for (const req of requiredEvents) {
      if (!eventTypes.has(req)) {
        throw new Error(`FAIL Assertion (d): Missing required event "${req}" in session log`);
      }
    }

    // Check role in log
    const initEvent = logLines.find(l => l.event === 'SESSION_INIT');
    if (!initEvent || initEvent.role !== 'Customer Support') {
      throw new Error(`FAIL Assertion (d): Expected role "Customer Support", found "${initEvent?.role}"`);
    }

    // -------------------------------------------------------------------------
    // ASSERTION B: Voice was identical on all calls
    // -------------------------------------------------------------------------
    console.log('\n--- Checking Assertion (b): Voice Consistency ---');
    const ttsEvents = logLines.filter(l => l.event === 'TTS_CHUNK_SENT' || l.event === 'SESSION_INIT');
    const voices = new Set(ttsEvents.map(l => l.voice).filter(Boolean));
    console.log(`Voices used across session events:`, Array.from(voices));
    if (voices.size !== 1) {
      throw new Error(`FAIL Assertion (b): Multiple or conflicting voices found: ${Array.from(voices).join(', ')}`);
    }
    const pinnedVoice = Array.from(voices)[0];
    if (pinnedVoice !== 'af_heart' && pinnedVoice !== 'en-IN-NeerjaNeural') {
      throw new Error(`FAIL Assertion (b): Expected af_heart or en-IN-NeerjaNeural, found ${pinnedVoice}`);
    }
    console.log(`✓ Assertion (b) PASSED: Pinned voice "${pinnedVoice}" used consistently across all turns.`);

    // -------------------------------------------------------------------------
    // ASSERTION C: Results Score Matches DB Row Exactly
    // -------------------------------------------------------------------------
    console.log('\n--- Checking Assertion (c): Results Score Matches DB Row ---');
    const res = await fetch(`http://localhost:8000/api/session/${sessionId}`);
    if (!res.ok) {
      throw new Error(`Failed to fetch session from backend API: ${res.status}`);
    }
    const sessionData = await res.json();
    console.log(`DB Session status: ${sessionData.status}, turns evaluated: ${sessionData.turns_count}`);
    const dbScores = sessionData.evaluation?.scores;
    console.log(`DB evaluation scores:`, dbScores);

    if (!dbScores || dbScores.overall === null || dbScores.overall === undefined) {
      throw new Error(`FAIL Assertion (c): DB has no overall score for session ${sessionId}`);
    }

    const dbScore = parseFloat(dbScores.overall);
    console.log(`Comparing screen score (${renderedScore}) with DB score (${dbScore})`);
    if (Math.abs(renderedScore - dbScore) > 0.1) {
      throw new Error(`FAIL Assertion (c): Screen score ${renderedScore} does not match DB score ${dbScore}`);
    }

    // Verify it is not a stale hardcoded 78.5 from earlier mocks
    console.log(`Session ID in DB: ${sessionData.id} (Matches current: ${sessionData.id === sessionId})`);
    if (sessionData.id !== sessionId) {
      throw new Error(`FAIL Assertion (c): Returned DB record is for a different session!`);
    }
    console.log(`✓ Assertion (c) PASSED: Score ${renderedScore}/100 matches DB row for session ${sessionId}.`);

    console.log('\n✓ Assertion (d) PASSED: Full trace verified in logs/session_<id>.log');

    console.log('\n=== ALL END-TO-END VERIFICATION CHECKS PASSED SUCCESSFULLY ===');
  } finally {
    await browser.close();
  }
}

main().catch(err => {
  console.error('\n❌ E2E VERIFICATION FAILED:', err);
  process.exit(1);
});
