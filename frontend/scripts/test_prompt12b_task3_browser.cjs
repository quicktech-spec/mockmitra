/**
 * test_prompt12b_task3_browser.cjs
 *
 * Real browser test for PROMPT 12B Task 3:
 * 1. Stale candidate caption:
 *    - Answer warm-up, wait for Q1, assert candidate line is empty or belongs to Q1 (NOT warm-up answer).
 *    - Answer Q1, wait for cross-question, assert candidate line is cleared / does not contain previous answer.
 *    - Answer cross-question, wait for Q2, assert candidate line is cleared / does not contain previous answer.
 * 2. Complete PDF Print Layout:
 *    - Navigate to END screen.
 *    - Generate PDF via Playwright page.pdf().
 *    - Save to reports/test_prompt12b_report.pdf.
 */

const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const projectRoot = path.resolve(__dirname, '../..');
const fixtures = {
  strong: path.join(projectRoot, 'data/voice_fixtures/customer_support/cs_strong.wav'),
  mediocre: path.join(projectRoot, 'data/voice_fixtures/customer_support/cs_mediocre.wav'),
  weak: path.join(projectRoot, 'data/voice_fixtures/customer_support/cs_weak.wav')
};

async function streamAudioFixture(page, fixturePath) {
  const wavBytes = fs.readFileSync(fixturePath);
  const pcmBytes = wavBytes.subarray(44);
  const chunkSize = 4096;
  const chunks = [];
  for (let offset = 0; offset < pcmBytes.length; offset += chunkSize) {
    const end = Math.min(offset + chunkSize, pcmBytes.length);
    chunks.push(pcmBytes.subarray(offset, end).toString('base64'));
  }

  await page.evaluate(() => {
    window.__interviewAudioRecorder?.setMuted(true);
    window.__interviewAudioRecorder?.setStreaming(false);
  });

  await page.evaluate(async (b64Chunks) => {
    for (const c of b64Chunks) {
      window.__interviewWsClient?.sendAudioChunk(c);
      await new Promise(r => setTimeout(r, 20));
    }
  }, chunks);
}

(async () => {
  console.log('======================================================================');
  console.log('PROMPT 12B TASK 3: REAL BROWSER STALE CAPTION & PRINT LAYOUT TEST');
  console.log('======================================================================\n');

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

  page.on('console', msg => {
    const txt = msg.text();
    if (txt.includes('[UI]') || txt.includes('[VAD]') || txt.includes('caption') || txt.includes('State:')) {
      console.log(`  [Browser] ${txt}`);
    }
  });

  try {
    console.log('[Browser] Navigating to http://127.0.0.1:5173/?test_questions=2&debug=1 ...');
    await page.goto('http://127.0.0.1:5173/?test_questions=2&debug=1');
    await page.waitForLoadState('networkidle');

    // Fill form
    await page.fill('#role-input', 'Customer Support');
    await page.selectOption('#level-select', '1-3 years');
    await page.selectOption('#lang-select', 'English');
    await page.selectOption('#duration-select', '5 minutes');
    await page.check('#consent-check');

    console.log('[Browser] Clicking Start Practice Interview...');
    await page.click('button:has-text("Start Practice Interview")');

    // --- STEP 1: WARM-UP TURN ---
    console.log('\n--- STEP 1: WARM-UP TURN ---');
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 35000 });

    const warmupQuestionText = await page.evaluate(() => {
      return (document.querySelector('.current-question-text')?.textContent || '').trim();
    });
    console.log(`[Browser] Warm-up question asked: "${warmupQuestionText}"`);

    console.log('[Browser] Warm-up listening. Speaking cs_strong fixture...');
    await streamAudioFixture(page, fixtures.strong);

    // Click Done to submit warm-up answer
    console.log('[Browser] Clicking Done to submit warm-up answer...');
    await page.click('.mic-action-btn');

    // Wait for candidate caption to arrive for warm-up turn
    console.log('[Browser] Waiting for warm-up candidate caption from server...');
    await page.waitForFunction(() => {
      const ws = window.__interviewWsClient;
      return ws && ws.events && ws.events.some(e => e.type === 'candidate_caption' && e.text && e.text.trim().length > 0);
    }, { timeout: 20000 });

    const warmupCandidateText = await page.evaluate(() => {
      const ws = window.__interviewWsClient;
      const ev = ws.events.filter(e => e.type === 'candidate_caption');
      return ev.length > 0 ? ev[ev.length - 1].text : '';
    });
    console.log(`[Browser] Warm-up candidate spoken transcript: "${warmupCandidateText.substring(0, 60)}..."`);

    // --- STEP 2: TRANSITION TO Q1 (VERIFY CANDIDATE LINE CLEARED) ---
    console.log('\n--- STEP 2: TRANSITION TO Q1 (VERIFY CANDIDATE LINE CLEARED) ---');
    // Wait for interviewer to ask Q1 (question text changes from warmup)
    await page.waitForFunction((prevQ) => {
      const banner = document.querySelector('.state-label-banner');
      const st = banner ? banner.textContent.trim().toUpperCase() : '';
      const curQ = (document.querySelector('.current-question-text')?.textContent || '').trim();
      return (st === 'SPEAKING' || st === 'LISTENING') && curQ.length > 0 && curQ !== prevQ;
    }, warmupQuestionText, { timeout: 45000 });

    const q1QuestionText = await page.evaluate(() => {
      return (document.querySelector('.current-question-text')?.textContent || '').trim();
    });
    console.log(`[Browser] Q1 asked: "${q1QuestionText}"`);

    // Assert candidate line is empty or does NOT contain warm-up answer
    const candidateTextAtQ1 = await page.evaluate(() => {
      const el = document.querySelector('.speaker-tag.candidate ~ .speaker-content:not(.muted)');
      return el ? el.textContent.trim() : '';
    });

    console.log(`[Browser] Candidate line under Q1: "${candidateTextAtQ1}"`);
    if (candidateTextAtQ1 && candidateTextAtQ1.includes(warmupCandidateText.substring(0, 20))) {
      throw new Error(`FAIL: Stale candidate caption! Q1 candidate line still shows warm-up answer: "${candidateTextAtQ1}"`);
    }
    console.log('✅ PASS Check 1: Candidate line under Q1 is cleared (does NOT show warm-up answer)!');

    // Wait for Q1 to enter LISTENING
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 35000 });

    // --- STEP 3: ANSWER Q1 & WAIT FOR CROSS-QUESTION ---
    console.log('\n--- STEP 3: ANSWER Q1 & WAIT FOR CROSS-QUESTION ---');
    const q1CaptionCountBefore = await page.evaluate(() => {
      const ws = window.__interviewWsClient;
      return ws ? ws.events.filter(e => e.type === 'candidate_caption').length : 0;
    });

    console.log('[Browser] Speaking cs_mediocre fixture for Q1...');
    await streamAudioFixture(page, fixtures.mediocre);

    console.log('[Browser] Clicking Done to submit Q1 answer...');
    await page.click('.mic-action-btn');

    // Wait for candidate caption to arrive for Q1
    await page.waitForFunction((cntBefore) => {
      const ws = window.__interviewWsClient;
      const count = ws ? ws.events.filter(e => e.type === 'candidate_caption').length : 0;
      return count > cntBefore;
    }, q1CaptionCountBefore, { timeout: 20000 });

    const q1CandidateText = await page.evaluate(() => {
      const ws = window.__interviewWsClient;
      const ev = ws.events.filter(e => e.type === 'candidate_caption');
      return ev.length > 0 ? ev[ev.length - 1].text : '';
    });
    console.log(`[Browser] Q1 candidate spoken transcript: "${q1CandidateText.substring(0, 60)}..."`);

    // Wait for follow-up / cross-question
    console.log('[Browser] Waiting for cross-question / next question...');
    await page.waitForFunction((prevQ) => {
      const banner = document.querySelector('.state-label-banner');
      const st = banner ? banner.textContent.trim().toUpperCase() : '';
      const curQ = (document.querySelector('.current-question-text')?.textContent || '').trim();
      return (st === 'SPEAKING' || st === 'LISTENING') && curQ.length > 0 && curQ !== prevQ;
    }, q1QuestionText, { timeout: 45000 });

    const crossQuestionText = await page.evaluate(() => {
      return (document.querySelector('.current-question-text')?.textContent || '').trim();
    });
    console.log(`[Browser] Cross-question asked: "${crossQuestionText}"`);

    // Check candidate line during cross-question
    const candidateTextAtFollowup = await page.evaluate(() => {
      const el = document.querySelector('.speaker-tag.candidate ~ .speaker-content:not(.muted)');
      return el ? el.textContent.trim() : '';
    });

    console.log(`[Browser] Candidate line during cross-question: "${candidateTextAtFollowup}"`);
    if (candidateTextAtFollowup && candidateTextAtFollowup.includes(q1CandidateText.substring(0, 20))) {
      throw new Error(`FAIL: Stale candidate caption! Cross-question candidate line still shows Q1 answer: "${candidateTextAtFollowup}"`);
    }
    console.log('✅ PASS Check 2: Candidate line after Q1 was cleared for follow-up / cross-question!');

    // Wait for follow-up listening
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 35000 });

    // Answer cross-question with cs_weak
    console.log('[Browser] Speaking cs_weak fixture for cross-question...');
    const crossCaptionCountBefore = await page.evaluate(() => {
      const ws = window.__interviewWsClient;
      return ws ? ws.events.filter(e => e.type === 'candidate_caption').length : 0;
    });

    await streamAudioFixture(page, fixtures.weak);

    console.log('[Browser] Clicking Done to submit cross answer...');
    await page.click('.mic-action-btn');

    await page.waitForFunction((cntBefore) => {
      const ws = window.__interviewWsClient;
      const count = ws ? ws.events.filter(e => e.type === 'candidate_caption').length : 0;
      return count > cntBefore;
    }, crossCaptionCountBefore, { timeout: 20000 });

    const crossCandidateText = await page.evaluate(() => {
      const ws = window.__interviewWsClient;
      const ev = ws.events.filter(e => e.type === 'candidate_caption');
      return ev.length > 0 ? ev[ev.length - 1].text : '';
    });
    console.log(`[Browser] Cross candidate spoken transcript: "${crossCandidateText.substring(0, 60)}..."`);

    // Wait for transition to Q2
    console.log('\n--- STEP 4: TRANSITION TO Q2 (VERIFY CANDIDATE LINE CLEARED) ---');
    await page.waitForFunction((prevQ) => {
      const banner = document.querySelector('.state-label-banner');
      const st = banner ? banner.textContent.trim().toUpperCase() : '';
      const curQ = (document.querySelector('.current-question-text')?.textContent || '').trim();
      return (st === 'SPEAKING' || st === 'LISTENING') && curQ.length > 0 && curQ !== prevQ;
    }, crossQuestionText, { timeout: 45000 });

    const q2QuestionText = await page.evaluate(() => {
      return (document.querySelector('.current-question-text')?.textContent || '').trim();
    });
    console.log(`[Browser] Q2 asked: "${q2QuestionText}"`);

    const candidateTextAtQ2 = await page.evaluate(() => {
      const el = document.querySelector('.speaker-tag.candidate ~ .speaker-content:not(.muted)');
      return el ? el.textContent.trim() : '';
    });

    console.log(`[Browser] Candidate line under Q2: "${candidateTextAtQ2}"`);
    if (candidateTextAtQ2 && (candidateTextAtQ2.includes(crossCandidateText.substring(0, 20)) || candidateTextAtQ2.includes(q1CandidateText.substring(0, 20)))) {
      throw new Error(`FAIL: Stale candidate caption! Q2 candidate line still shows previous answer: "${candidateTextAtQ2}"`);
    }
    console.log('✅ PASS Check 3: Candidate line under Q2 does NOT show previous answer (cleared)!');

    // --- STEP 5: END INTERVIEW & PDF PRINT GENERATION ---
    console.log('\n--- STEP 5: END INTERVIEW & PDF GENERATION ---');
    console.log('[Browser] Clicking End Interview...');
    await page.click('button:has-text("End Interview")');

    console.log('[Browser] Waiting for END screen and evaluation report...');
    await page.waitForSelector('.fairness-disclaimer', { timeout: 45000 });

    const disclaimerText = await page.evaluate(() => {
      const el = document.querySelector('.fairness-disclaimer');
      return el ? el.textContent.trim() : '';
    });
    console.log(`[Browser] Fairness disclaimer found on END screen:\n"${disclaimerText}"`);

    const reportsDir = path.join(projectRoot, 'reports');
    if (!fs.existsSync(reportsDir)) {
      fs.mkdirSync(reportsDir, { recursive: true });
    }
    const pdfPath = path.join(reportsDir, 'test_prompt12b_report.pdf');

    console.log(`[Browser] Generating PDF via page.pdf() to ${pdfPath} ...`);
    await page.pdf({
      path: pdfPath,
      format: 'A4',
      printBackground: true,
      margin: {
        top: '12mm',
        bottom: '12mm',
        left: '15mm',
        right: '15mm'
      }
    });

    const pdfStats = fs.statSync(pdfPath);
    console.log(`[Browser] PDF successfully generated! File size: ${pdfStats.size} bytes`);
    if (pdfStats.size < 5000) {
      throw new Error(`FAIL: PDF file size is unexpectedly small (${pdfStats.size} bytes)`);
    }

    console.log('\n======================================================================');
    console.log('PROMPT 12B TASK 3 BROWSER CHECKS COMPLETED SUCCESSFULLY');
    console.log('======================================================================\n');
  } finally {
    await browser.close();
  }
})();
