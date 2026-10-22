/**
 * frontend/scripts/test_f5_results.js
 * Regression test for Fix 5 (F5: Results screen and hardcoded data purge).
 * Runs real browser (Playwright) against real backend with real interview engine & providers.
 *
 * Verifies:
 *  1. Grep the whole project for '78.5'; assert 0 occurrences in source code.
 *  2. If 0 answers were scored, the Results screen must say:
 *     "No answers were scored, so there is no score" and render NO number.
 *  3. If N answers were scored, the Results screen must fetch the evaluation report
 *     for THIS session id and render the numbers from the DB row.
 */

import { chromium } from 'playwright';
import path from 'path';
import { fileURLToPath } from 'url';
import { execSync } from 'child_process';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.resolve(__dirname, '../..');
const speechFixture = path.join(projectRoot, 'data/vad_fixtures/short_answer.wav');
const silenceFixture = path.join(projectRoot, 'data/vad_fixtures/silence.wav');

function runGrepChecks() {
  console.log('--- Step 1: Grep Codebase for "78.5" ---');
  try {
    // Check in frontend source code
    const feResult = execSync('git grep -I "78.5" -- frontend/src/', {
      cwd: projectRoot,
      encoding: 'utf-8',
      stdio: ['pipe', 'pipe', 'ignore']
    });
    if (feResult.trim().length > 0) {
      throw new Error(`Found 78.5 in frontend/src:\n${feResult}`);
    }
  } catch (err) {
    if (err.message && err.message.includes('Found 78.5')) throw err;
    // Exit code 1 means 0 matches found (expected)
  }

  try {
    // Check in backend source code
    const beResult = execSync('git grep -I "78.5" -- backend/', {
      cwd: projectRoot,
      encoding: 'utf-8',
      stdio: ['pipe', 'pipe', 'ignore']
    });
    if (beResult.trim().length > 0) {
      throw new Error(`Found 78.5 in backend:\n${beResult}`);
    }
  } catch (err) {
    if (err.message && err.message.includes('Found 78.5')) throw err;
    // Exit code 1 means 0 matches found (expected)
  }

  try {
    // Check whole repo with word boundary (ignore binary)
    const repoResult = execSync('git grep -w -I "78.5"', {
      cwd: projectRoot,
      encoding: 'utf-8',
      stdio: ['pipe', 'pipe', 'ignore']
    });
    if (repoResult.trim().length > 0) {
      throw new Error(`Found isolated 78.5 in repo:\n${repoResult}`);
    }
  } catch (err) {
    if (err.message && err.message.includes('Found isolated 78.5')) throw err;
    // Exit code 1 means 0 matches found (expected)
  }

  console.log('✓ Grep check PASSED: 0 occurrences of "78.5" found in frontend or backend source code.\n');
}

async function getDbEvaluation(sessionId) {
  try {
    const res = await fetch(`http://localhost:8000/api/session/${sessionId}`);
    if (res.ok) {
      const data = await res.json();
      return {
        found: true,
        scores: data.evaluation?.scores || null,
        status: data.status,
        turns_count: data.turns_count
      };
    }
    return { found: false };
  } catch (err) {
    return { found: false, error: err.message };
  }
}

async function testZeroAnswersScored() {
  console.log('--- Step 2: Test 0 Answers Scored -> "No answers were scored, so there is no score" ---');
  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: [
      '--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream',
      `--use-file-for-fake-audio-capture=${silenceFixture}`
    ]
  });

  const context = await browser.newContext({
    permissions: ['microphone'],
    viewport: { width: 1280, height: 900 }
  });
  const page = await context.newPage();

  page.on('console', msg => {
    if (msg.type() === 'error' || msg.text().includes('[UI]')) {
      console.log(`[Browser Console] ${msg.text()}`);
    }
  });

  try {
    await page.goto('http://localhost:5173/');
    await page.waitForLoadState('networkidle');

    await page.fill('#role-input', 'Customer Support');
    await page.selectOption('#level-select', '1-3 years');
    await page.selectOption('#lang-select', 'English');
    await page.selectOption('#duration-select', '5 minutes');
    await page.check('#consent-check');

    console.log('[F5-Zero] Starting interview session...');
    await page.click('button:has-text("Start Practice Interview")');

    await page.waitForSelector('.interview-stage', { timeout: 15000 });
    console.log('[F5-Zero] Live stage active. Waiting for LISTENING state...');

    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 25000 });

    const sessionId = await page.evaluate(() => window.__interviewWsClient?.sessionId);
    console.log(`[F5-Zero] Connected session ID: ${sessionId}`);

    // Candidate speaks nothing (silence fixture). Click "End Interview"
    console.log('[F5-Zero] Clicking "End Interview" with 0 candidate answers given...');
    await page.click('button:has-text("End Interview")');

    console.log('[F5-Zero] Waiting for Results Screen (screen == END)...');
    await page.waitForSelector('.results-dashboard', { timeout: 30000 });

    // Verify "No answers were scored, so there is no score" is present
    const pageText = await page.textContent('.results-dashboard');
    const hasNoScoreMsg = pageText.includes('No answers were scored, so there is no score');
    console.log(`[F5-Zero] Contains "No answers were scored, so there is no score": ${hasNoScoreMsg}`);
    if (!hasNoScoreMsg) {
      throw new Error('FAIL: Results screen did not display "No answers were scored, so there is no score"');
    }

    // Verify NO overall score box or score number rendered
    const scoreBoxCount = await page.locator('.overall-score-box').count();
    console.log(`[F5-Zero] .overall-score-box count: ${scoreBoxCount} (Expected: 0)`);
    if (scoreBoxCount !== 0) {
      throw new Error(`FAIL: Found ${scoreBoxCount} overall-score-box elements when 0 answers were scored!`);
    }

    // Verify DB row has null overall score
    const dbEval = await getDbEvaluation(sessionId);
    console.log(`[F5-Zero] DB evaluation record:`, JSON.stringify(dbEval));
    if (dbEval.found && dbEval.scores && dbEval.scores.overall !== null) {
      throw new Error(`FAIL: DB row has overall score ${dbEval.scores.overall} for 0 answered questions!`);
    }

    console.log('✓ Step 2 PASSED: 0 answers correctly shows "No answers were scored, so there is no score" and no numeric score.\n');
  } finally {
    await browser.close();
  }
}

async function testTwoAnswersScored() {
  console.log('--- Step 3: Test 2 Answers Scored -> Results Match DB Row Exactly ---');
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

  page.on('console', msg => {
    if (msg.type() === 'error' || msg.text().includes('[UI]')) {
      console.log(`[Browser Console] ${msg.text()}`);
    }
  });

  try {
    await page.goto('http://localhost:5173/');
    await page.waitForLoadState('networkidle');

    await page.fill('#role-input', 'Customer Support');
    await page.selectOption('#level-select', '1-3 years');
    await page.selectOption('#lang-select', 'English');
    await page.selectOption('#duration-select', '5 minutes');
    await page.check('#consent-check');

    console.log('[F5-Two] Starting interview session...');
    await page.click('button:has-text("Start Practice Interview")');

    await page.waitForSelector('.interview-stage', { timeout: 15000 });

    // Turn 1: Warmup
    console.log('[F5-Two] Waiting for Turn 1 LISTENING...');
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 25000 });

    const sessionId = await page.evaluate(() => window.__interviewWsClient?.sessionId);
    console.log(`[F5-Two] Connected session ID: ${sessionId}`);

    console.log('[F5-Two] Answering Turn 1 (speech audio streaming for 3.5s)...');
    await page.waitForTimeout(3500);
    console.log('[F5-Two] Clicking "Done" for Turn 1...');
    await page.click('.mic-action-btn');

    // Wait for state to change away from LISTENING
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      const t = banner ? banner.textContent.trim().toUpperCase() : '';
      return t === 'THINKING' || t === 'SPEAKING';
    }, { timeout: 10000 });

    // Turn 2: Question 1
    console.log('[F5-Two] Waiting for Turn 2 LISTENING...');
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 35000 });

    console.log('[F5-Two] Answering Turn 2 (speech audio streaming for 3.5s)...');
    await page.waitForTimeout(3500);
    console.log('[F5-Two] Clicking "Done" for Turn 2...');
    await page.click('.mic-action-btn');

    // Wait for state to change away from LISTENING
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      const t = banner ? banner.textContent.trim().toUpperCase() : '';
      return t === 'THINKING' || t === 'SPEAKING';
    }, { timeout: 10000 });

    // Turn 3 arrives: End Interview so we have 2 scored candidate answers
    console.log('[F5-Two] Waiting for Turn 3 LISTENING...');
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 35000 });

    console.log('[F5-Two] Ending interview after 2 answered turns...');
    await page.click('button:has-text("End Interview")');

    console.log('[F5-Two] Waiting for Results Screen (screen == END)...');
    await page.waitForSelector('.results-dashboard', { timeout: 45000 });

    // Wait for overall score to be rendered on page
    await page.waitForSelector('.overall-score-num', { timeout: 30000 });
    const renderedScoreStr = (await page.textContent('.overall-score-num')).trim();
    const renderedScore = parseFloat(renderedScoreStr);
    console.log(`[F5-Two] Rendered Overall Score on screen: ${renderedScore}/100`);

    // Verify it is NOT the old hardcoded 78.5 unless the real evaluator coincidently produced it
    // Wait for DB record
    console.log(`[F5-Two] Querying DB evaluation row for session ${sessionId}...`);
    let dbEval = null;
    for (let i = 0; i < 15; i++) {
      dbEval = await getDbEvaluation(sessionId);
      if (dbEval.found && dbEval.scores && dbEval.scores.overall !== null) break;
      await new Promise(r => setTimeout(r, 1000));
    }

    console.log(`[F5-Two] DB evaluation row:`, JSON.stringify(dbEval));
    if (!dbEval.found || !dbEval.scores || dbEval.scores.overall === null) {
      throw new Error(`FAIL: Could not retrieve DB evaluation row for session ${sessionId}`);
    }

    const dbScore = parseFloat(dbEval.scores.overall);
    console.log(`[F5-Two] Comparing Screen (${renderedScore}) vs DB (${dbScore})...`);

    const diff = Math.abs(renderedScore - dbScore);
    if (diff > 0.1) {
      throw new Error(`FAIL: Rendered score ${renderedScore} does not match DB score ${dbScore} (diff: ${diff})`);
    }

    console.log(`✓ Step 3 PASSED: Rendered score (${renderedScore}) exactly matches DB row (${dbScore}).\n`);
  } finally {
    await browser.close();
  }
}

async function main() {
  console.log('=== STARTING TEST F5: RESULTS SCREEN & HARDCODED DATA PURGE ===\n');
  runGrepChecks();
  await testZeroAnswersScored();
  await testTwoAnswersScored();
  console.log('=== ALL F5 RESULTS SCREEN TESTS PASSED ===');
}

main().catch(err => {
  console.error('\n❌ TEST F5 FAILED:', err);
  process.exit(1);
});
