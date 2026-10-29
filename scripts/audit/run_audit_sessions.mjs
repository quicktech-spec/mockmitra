/**
 * scripts/audit/run_audit_sessions.mjs
 * Runs the 3 real-browser sessions for Prompt A Acceptance Audit:
 * Session A: Customer Support, 4 main questions, all answered with Done.
 * Session B: Sales, 4 main questions, 2 answered by VAD end, 2 skipped or unanswered.
 * Session C: HR, zero answers, end the interview.
 */

import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.resolve(__dirname, '../..');

let chromium;
try {
  ({ chromium } = await import('../../frontend/node_modules/playwright/index.mjs'));
} catch {
  ({ chromium } = await import('playwright'));
}

const fixtures = {
  strong: path.join(projectRoot, 'data/voice_fixtures/customer_support/cs_strong.wav'),
  mediocre: path.join(projectRoot, 'data/voice_fixtures/customer_support/cs_mediocre.wav'),
  weak: path.join(projectRoot, 'data/voice_fixtures/customer_support/cs_weak.wav'),
  offtopic: path.join(projectRoot, 'data/voice_fixtures/customer_support/cs_offtopic.wav'),
};

const outputDir = path.join(projectRoot, 'data/audit_runs');
if (!fs.existsSync(outputDir)) {
  fs.mkdirSync(outputDir, { recursive: true });
}

async function streamFixtureAudio(page, fixturePath, useDoneButton) {
  // Prevent browser mic capture interference
  await page.evaluate(() => {
    window.__interviewAudioRecorder?.setMuted(true);
    window.__interviewAudioRecorder?.setStreaming(false);
  });

  const wavBytes = fs.readFileSync(fixturePath);
  const pcmBytes = wavBytes.subarray(44);
  const chunkSize = 4096; // 128ms chunks at 16kHz 16-bit mono
  const b64Chunks = [];
  for (let offset = 0; offset < pcmBytes.length; offset += chunkSize) {
    const slice = pcmBytes.subarray(offset, Math.min(offset + chunkSize, pcmBytes.length));
    b64Chunks.push(slice.toString('base64'));
  }

  await page.evaluate(async (chunks) => {
    for (const c of chunks) {
      window.__interviewWsClient?.sendAudioChunk(c);
      await new Promise(r => setTimeout(r, 20));
    }
  }, b64Chunks);

  if (!useDoneButton) {
    // VAD Mode: stream silence frames in real time until VAD detects end-of-speech
    const silenceB64 = Buffer.alloc(4096, 0).toString('base64');
    await page.evaluate(async (sChunk) => {
      const startT = Date.now();
      while (Date.now() - startT < 8000) {
        const banner = document.querySelector('.state-label-banner');
        const curState = banner ? banner.textContent.trim().toUpperCase() : '';
        if (curState && curState !== 'LISTENING') break;
        window.__interviewWsClient?.sendAudioChunk(sChunk);
        await new Promise(r => setTimeout(r, 100));
      }
    }, silenceB64);
  }
}

async function waitForInterviewerSpeakingDone(page, lastSeenText = '') {
  await page.waitForFunction((prev) => {
    const banner = document.querySelector('.state-label-banner');
    const isListening = banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    const curText = (document.querySelector('.current-question-text')?.textContent || '').trim();
    return isListening && curText.length > 0 && curText !== prev;
  }, lastSeenText, { timeout: 60000 });

  const qText = (await page.textContent('.current-question-text')).trim();
  const diffBadge = await page.evaluate(() => {
    const b = document.querySelector('.difficulty-tag, [data-testid="difficulty"]');
    return b ? b.textContent.trim() : 'Unknown';
  });
  return { qText, diffBadge };
}

async function answerUtterance(page, label, lastSeenText, fixturePath, useDoneButton) {
  console.log(`[Audit] Waiting for ${label} to reach LISTENING state...`);
  const { qText, diffBadge } = await waitForInterviewerSpeakingDone(page, lastSeenText);
  console.log(`[Audit] ${label} on screen: "${qText.substring(0, 70)}..." (${diffBadge})`);

  if (fixturePath && fs.existsSync(fixturePath)) {
    console.log(`[Audit] Streaming audio fixture for ${label} (mode: ${useDoneButton ? 'Done' : 'VAD'})...`);
    await streamFixtureAudio(page, fixturePath, useDoneButton);
  } else {
    console.log(`[Audit] Short pause for ${label}...`);
    await page.waitForTimeout(2000);
  }

  if (useDoneButton) {
    console.log(`[Audit] Clicking "Done" for ${label}...`);
    try {
      await page.click('.mic-action-btn', { timeout: 5000 });
    } catch {
      await page.evaluate(() => window.__interviewWsClient?.sendEndAnswer());
    }
  } else {
    console.log(`[Audit] Waiting for VAD silence end for ${label}...`);
  }

  // Allow server turn processing to begin
  await page.waitForTimeout(1500);

  return qText;
}

async function runSessionA(browser) {
  console.log('\n================================================================================');
  console.log('STARTING SESSION A: CUSTOMER SUPPORT (4 MAIN QUESTIONS, ALL ANSWERED WITH DONE)');
  console.log('================================================================================\n');

  const context = await browser.newContext({ permissions: ['microphone'], viewport: { width: 1280, height: 900 } });
  const page = await context.newPage();

  await page.goto('http://127.0.0.1:5173/?test_questions=4&debug=1');
  await page.waitForLoadState('networkidle');

  await page.fill('#role-input', 'Customer Support');
  await page.selectOption('#level-select', '1-3 years');
  await page.selectOption('#lang-select', 'English');
  await page.selectOption('#duration-select', '5 minutes');
  await page.check('#consent-check');

  await page.click('button:has-text("Start Practice Interview")');
  await page.waitForSelector('.interview-stage', { timeout: 30000 });
  const sessionId = await page.evaluate(() => window.__interviewWsClient?.sessionId);
  console.log(`[Session A] Initialized with session_id: ${sessionId}`);

  // Take screenshot of question screen during warmup
  const questionScreenPath = path.join(outputDir, 'session_a_question.png');
  await page.screenshot({ path: questionScreenPath });
  console.log(`[Session A] Saved question screen screenshot: ${questionScreenPath}`);

  let lastCaption = '';

  // 1. Warmup
  lastCaption = await answerUtterance(page, 'Warmup', lastCaption, fixtures.strong, true);

  const exchanges = [
    { num: 1, label: 'Q1 (Strong)', fixture: fixtures.strong },
    { num: 2, label: 'Q2 (Mediocre)', fixture: fixtures.mediocre },
    { num: 3, label: 'Q3 (Weak)', fixture: fixtures.weak },
    { num: 4, label: 'Q4 (Offtopic)', fixture: fixtures.offtopic }
  ];

  const capturedTurns = [];

  for (const ex of exchanges) {
    console.log(`\n--- [Session A] Main Question ${ex.num} ---`);
    const mainQ = await answerUtterance(page, `Main Q${ex.num}`, lastCaption, ex.fixture, true);
    lastCaption = mainQ;

    console.log(`--- [Session A] Cross Question ${ex.num} ---`);
    const crossQ = await answerUtterance(page, `Cross Q${ex.num}`, lastCaption, ex.fixture, true);
    lastCaption = crossQ;

    capturedTurns.push({ qNum: ex.num, mainQ, crossQ });
    // Pace calls under rate limits
    await page.waitForTimeout(1500);
  }

  // Click End Interview after 4 main questions
  console.log('\n[Session A] Concluding interview: clicking "End Interview"...');
  await page.waitForSelector('button:has-text("End Interview")', { timeout: 15000 });
  await page.click('button:has-text("End Interview")');

  console.log('[Session A] Waiting for Results Dashboard...');
  await page.waitForSelector('.results-dashboard', { timeout: 60000 });
  await page.waitForSelector('.overall-score-num', { timeout: 20000 });
  await page.waitForSelector('.per-answer-table tbody tr', { timeout: 20000 });

  const reportScreenPath = path.join(outputDir, 'session_a_report.png');
  await page.screenshot({ path: reportScreenPath });
  console.log(`[Session A] Saved report screen screenshot: ${reportScreenPath}`);

  const serverEvents = await page.evaluate(() => window.__interviewServerEvents || []);
  const reportReadyEvent = serverEvents.find(e => e.type === 'report_ready');

  const mdReportPath = path.join(projectRoot, 'reports', `session_${sessionId}.md`);
  let mdContent = '';
  if (fs.existsSync(mdReportPath)) {
    mdContent = fs.readFileSync(mdReportPath, 'utf-8');
  }

  const sessionData = {
    session_id: sessionId,
    role: 'Customer Support',
    total_planned: 4,
    capturedTurns,
    serverEvents,
    report: reportReadyEvent,
    report_markdown: mdContent
  };

  fs.writeFileSync(path.join(outputDir, 'session_a_data.json'), JSON.stringify(sessionData, null, 2));
  fs.writeFileSync(path.join(outputDir, 'session_a_report.md'), mdContent);
  console.log(`[Session A] Saved session data and report markdown to data/audit_runs/`);

  await context.close();
  return sessionData;
}

async function runSessionB(browser) {
  console.log('\n================================================================================');
  console.log('STARTING SESSION B: SALES (4 MAIN QUESTIONS, 2 ANSWERED BY VAD, 2 UNANSWERED)');
  console.log('================================================================================\n');

  const context = await browser.newContext({ permissions: ['microphone'], viewport: { width: 1280, height: 900 } });
  const page = await context.newPage();

  await page.goto('http://127.0.0.1:5173/?test_questions=4&debug=1');
  await page.waitForLoadState('networkidle');

  await page.fill('#role-input', 'Sales');
  await page.selectOption('#level-select', '1-3 years');
  await page.selectOption('#lang-select', 'English');
  await page.selectOption('#duration-select', '5 minutes');
  await page.check('#consent-check');

  await page.click('button:has-text("Start Practice Interview")');
  await page.waitForSelector('.interview-stage', { timeout: 30000 });
  const sessionId = await page.evaluate(() => window.__interviewWsClient?.sessionId);
  console.log(`[Session B] Initialized with session_id: ${sessionId}`);

  const questionScreenPath = path.join(outputDir, 'session_b_question.png');
  await page.screenshot({ path: questionScreenPath });
  console.log(`[Session B] Saved question screen screenshot: ${questionScreenPath}`);

  let lastCaption = '';

  // 1. Warmup (answered with VAD mode)
  lastCaption = await answerUtterance(page, 'Warmup', lastCaption, fixtures.strong, false);

  const capturedTurns = [];

  // Q1: Answered with VAD mode
  console.log('\n--- [Session B] Main Question 1 (VAD Mode) ---');
  const mainQ1 = await answerUtterance(page, 'Main Q1', lastCaption, fixtures.strong, false);
  lastCaption = mainQ1;

  console.log('--- [Session B] Cross Question 1 (VAD Mode) ---');
  const crossQ1 = await answerUtterance(page, 'Cross Q1', lastCaption, fixtures.strong, false);
  lastCaption = crossQ1;
  capturedTurns.push({ qNum: 1, mainQ: mainQ1, crossQ: crossQ1 });

  await page.waitForTimeout(1500);

  // Q2: Answered with VAD mode
  console.log('\n--- [Session B] Main Question 2 (VAD Mode) ---');
  const mainQ2 = await answerUtterance(page, 'Main Q2', lastCaption, fixtures.mediocre, false);
  lastCaption = mainQ2;

  console.log('--- [Session B] Cross Question 2 (VAD Mode) ---');
  const crossQ2 = await answerUtterance(page, 'Cross Q2', lastCaption, fixtures.mediocre, false);
  lastCaption = crossQ2;
  capturedTurns.push({ qNum: 2, mainQ: mainQ2, crossQ: crossQ2 });

  await page.waitForTimeout(1500);

  // Q3 arrives in LISTENING state: leave Q3 and Q4 UNANSWERED / SKIPPED
  console.log('\n[Session B] Waiting for Question 3 to arrive in LISTENING state before ending session...');
  const { qText: q3Text } = await waitForInterviewerSpeakingDone(page, lastCaption);
  console.log(`[Session B] Question 3 arrived: "${q3Text.substring(0, 60)}...". Leaving Q3 and Q4 UNANSWERED.`);

  console.log('[Session B] Clicking "End Interview" to leave Q3 and Q4 unanswered...');
  await page.waitForSelector('button:has-text("End Interview")', { timeout: 15000 });
  await page.click('button:has-text("End Interview")');

  console.log('[Session B] Waiting for Results Dashboard...');
  await page.waitForSelector('.results-dashboard', { timeout: 60000 });
  await page.waitForSelector('.overall-score-num', { timeout: 20000 });
  await page.waitForSelector('.per-answer-table tbody tr', { timeout: 20000 });

  const reportScreenPath = path.join(outputDir, 'session_b_report.png');
  await page.screenshot({ path: reportScreenPath });
  console.log(`[Session B] Saved report screen screenshot: ${reportScreenPath}`);

  const serverEvents = await page.evaluate(() => window.__interviewServerEvents || []);
  const reportReadyEvent = serverEvents.find(e => e.type === 'report_ready');

  const mdReportPath = path.join(projectRoot, 'reports', `session_${sessionId}.md`);
  let mdContent = '';
  if (fs.existsSync(mdReportPath)) {
    mdContent = fs.readFileSync(mdReportPath, 'utf-8');
  }

  const sessionData = {
    session_id: sessionId,
    role: 'Sales',
    total_planned: 4,
    capturedTurns,
    serverEvents,
    report: reportReadyEvent,
    report_markdown: mdContent
  };

  fs.writeFileSync(path.join(outputDir, 'session_b_data.json'), JSON.stringify(sessionData, null, 2));
  fs.writeFileSync(path.join(outputDir, 'session_b_report.md'), mdContent);
  console.log(`[Session B] Saved session data and report markdown to data/audit_runs/`);

  await context.close();
  return sessionData;
}

async function runSessionC(browser) {
  console.log('\n================================================================================');
  console.log('STARTING SESSION C: HR (ZERO ANSWERS, IMMEDIATE END)');
  console.log('================================================================================\n');

  const context = await browser.newContext({ permissions: ['microphone'], viewport: { width: 1280, height: 900 } });
  const page = await context.newPage();

  await page.goto('http://127.0.0.1:5173/?test_questions=4&debug=1');
  await page.waitForLoadState('networkidle');

  await page.fill('#role-input', 'HR');
  await page.selectOption('#level-select', '1-3 years');
  await page.selectOption('#lang-select', 'English');
  await page.selectOption('#duration-select', '5 minutes');
  await page.check('#consent-check');

  await page.click('button:has-text("Start Practice Interview")');
  await page.waitForSelector('.interview-stage', { timeout: 30000 });
  const sessionId = await page.evaluate(() => window.__interviewWsClient?.sessionId);
  console.log(`[Session C] Initialized with session_id: ${sessionId}`);

  // Wait for warmup question to be on screen
  await page.waitForSelector('.current-question-text', { timeout: 15000 });
  const warmupText = (await page.textContent('.current-question-text')).trim();
  console.log(`[Session C] Warmup question on screen: "${warmupText.substring(0, 60)}..."`);

  const questionScreenPath = path.join(outputDir, 'session_c_question.png');
  await page.screenshot({ path: questionScreenPath });
  console.log(`[Session C] Saved question screen screenshot: ${questionScreenPath}`);

  // Immediately click End Interview with zero answers
  console.log('[Session C] Ending interview immediately with ZERO answers...');
  await page.waitForSelector('button:has-text("End Interview")', { timeout: 15000 });
  await page.click('button:has-text("End Interview")');

  console.log('[Session C] Waiting for Results Dashboard...');
  await page.waitForSelector('.results-dashboard', { timeout: 60000 });
  await page.waitForSelector('.overall-score-num', { timeout: 20000 });

  const reportScreenPath = path.join(outputDir, 'session_c_report.png');
  await page.screenshot({ path: reportScreenPath });
  console.log(`[Session C] Saved report screen screenshot: ${reportScreenPath}`);

  const serverEvents = await page.evaluate(() => window.__interviewServerEvents || []);
  const reportReadyEvent = serverEvents.find(e => e.type === 'report_ready');

  const mdReportPath = path.join(projectRoot, 'reports', `session_${sessionId}.md`);
  let mdContent = '';
  if (fs.existsSync(mdReportPath)) {
    mdContent = fs.readFileSync(mdReportPath, 'utf-8');
  }

  const sessionData = {
    session_id: sessionId,
    role: 'HR',
    total_planned: 4,
    capturedTurns: [],
    serverEvents,
    report: reportReadyEvent,
    report_markdown: mdContent
  };

  fs.writeFileSync(path.join(outputDir, 'session_c_data.json'), JSON.stringify(sessionData, null, 2));
  fs.writeFileSync(path.join(outputDir, 'session_c_report.md'), mdContent);
  console.log(`[Session C] Saved session data and report markdown to data/audit_runs/`);

  await context.close();
  return sessionData;
}

async function main() {
  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream']
  });

  try {
    await runSessionA(browser);
    await new Promise(r => setTimeout(r, 4000));
    await runSessionB(browser);
    await new Promise(r => setTimeout(r, 4000));
    await runSessionC(browser);
    console.log('\n[Audit] ALL 3 AUDIT SESSIONS COMPLETED SUCCESSFULLY.');
  } finally {
    await browser.close();
  }
}

main().catch(err => {
  console.error('[Audit FATAL Error]', err);
  process.exit(1);
});
