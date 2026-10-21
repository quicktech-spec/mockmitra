import { chromium } from 'playwright';

async function testTask1() {
  console.log('Starting Task 1 Playwright WebSocket test...');

  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: [
      '--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream'
    ]
  });

  const context = await browser.newContext({
    permissions: ['microphone']
  });
  const page = await context.newPage();

  const consoleErrors = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      console.error(`[Browser Console Error] ${msg.text()}`);
      consoleErrors.push(msg.text());
    }
  });
  page.on('pageerror', (err) => {
    console.error(`[Browser Page Error] ${err.message}`);
    consoleErrors.push(err.message);
  });

  let serverWs = null;
  const receivedClientMessages = [];

  // Mock WebSocket using Playwright routeWebSocket
  await page.routeWebSocket('**/ws/interview/**', (ws) => {
    serverWs = ws;
    console.log('[Mock WS] Client connected to mock WebSocket');

    // On connect, server sends initial idle state
    ws.send(JSON.stringify({ type: 'state_change', state: 'idle' }));

    ws.onMessage((message) => {
      console.log('[Mock WS] Received from client:', message);
      try {
        const parsed = JSON.parse(message);
        receivedClientMessages.push(parsed);
      } catch (e) {
        receivedClientMessages.push(message);
      }
    });
  });

  // 1. Navigate to the frontend
  console.log('Navigating to frontend...');
  await page.goto('http://localhost:5173/?wsUrl=ws://localhost:8000&mock=1');
  await page.waitForLoadState('networkidle');

  // 2. Setup Screen: Consent & Start
  console.log('Checking consent checkbox...');
  await page.check('#consent-check');

  console.log('Clicking Start Practice Interview...');
  await page.click('button:has-text("Start Practice Interview")');

  // Wait for interview stage
  await page.waitForSelector('.interview-stage', { timeout: 5000 });
  console.log('Entered interview stage successfully.');

  // Give WS a moment to establish
  await page.waitForTimeout(500);

  if (!serverWs) {
    throw new Error('WebSocket connection was not routed or created!');
  }

  // 3. Verify start_session message was received by mock server
  const startMsg = receivedClientMessages.find((m) => m.type === 'start_session');
  if (!startMsg) {
    throw new Error('Server did not receive start_session payload!');
  }
  console.log('[PASS] Server received start_session:', startMsg);

  // Helper to assert UI state label
  const assertStateLabel = async (expectedText, expectedColorRgb) => {
    const labelElem = page.locator('.state-label-banner');
    await labelElem.waitFor({ state: 'visible' });
    const text = await labelElem.textContent();
    if (!text.includes(expectedText)) {
      throw new Error(`Expected state label "${expectedText}", but got "${text}"`);
    }
    console.log(`[PASS] State verified: "${expectedText}"`);
  };

  // 4. Test Event: state_change -> speaking
  console.log('\n--- Test Event 1: state_change (speaking) ---');
  serverWs.send(JSON.stringify({ type: 'state_change', state: 'speaking' }));
  await page.waitForTimeout(300);
  await assertStateLabel('Speaking');

  // 5. Test Event: question_meta
  console.log('\n--- Test Event 2: question_meta ---');
  serverWs.send(JSON.stringify({
    type: 'question_meta',
    question_no: 1,
    total_questions: 5,
    difficulty: 2
  }));
  await page.waitForTimeout(300);
  const questionPill = await page.locator('.question-num-pill').textContent();
  if (!questionPill.includes('Question 1 of 5')) {
    throw new Error(`Expected "Question 1 of 5", got "${questionPill}"`);
  }
  console.log('[PASS] Question pill verified: "Question 1 of 5"');

  // 6. Test Event: interviewer_caption
  console.log('\n--- Test Event 3: interviewer_caption ---');
  const testQuestionText = 'Tell me about yourself and your background in software engineering.';
  serverWs.send(JSON.stringify({
    type: 'interviewer_caption',
    text: testQuestionText,
    final: true
  }));
  await page.waitForTimeout(300);
  const qHeading = await page.locator('.current-question-text').textContent();
  if (!qHeading.includes(testQuestionText)) {
    throw new Error(`Expected question heading "${testQuestionText}", got "${qHeading}"`);
  }
  console.log('[PASS] Interviewer caption displayed:', qHeading);

  // 7. Test Event: state_change -> listening
  console.log('\n--- Test Event 4: state_change (listening) ---');
  serverWs.send(JSON.stringify({ type: 'state_change', state: 'listening' }));
  await page.waitForTimeout(300);
  await assertStateLabel('Listening');

  // 8. Test Event: candidate_caption
  console.log('\n--- Test Event 5: candidate_caption ---');
  const candidateText = 'I am a backend engineer with 3 years experience in Python and FastAPI.';
  serverWs.send(JSON.stringify({
    type: 'candidate_caption',
    text: candidateText,
    final: true
  }));
  await page.waitForTimeout(300);
  const candidateTranscriptBox = await page.locator('.transcript-row:has(.speaker-tag.candidate) .speaker-content').textContent();
  if (!candidateTranscriptBox.includes(candidateText)) {
    throw new Error(`Expected candidate transcript "${candidateText}", got "${candidateTranscriptBox}"`);
  }
  console.log('[PASS] Candidate transcript verified:', candidateTranscriptBox);

  // 9. Test Event: state_change -> thinking
  console.log('\n--- Test Event 6: state_change (thinking) ---');
  serverWs.send(JSON.stringify({ type: 'state_change', state: 'thinking' }));
  await page.waitForTimeout(300);
  await assertStateLabel('Thinking');

  // 10. Test Event: wait_notice (calm notice without crashing)
  console.log('\n--- Test Event 7: wait_notice (calm banner) ---');
  const waitMessage = 'AI evaluator is finalizing analysis... please wait a moment.';
  serverWs.send(JSON.stringify({
    type: 'wait_notice',
    message: waitMessage,
    retry_in_s: 3
  }));
  await page.waitForTimeout(300);
  const bannerText = await page.locator('.wait-notice-banner').textContent();
  if (!bannerText.includes(waitMessage)) {
    throw new Error(`Expected wait notice banner "${waitMessage}", got "${bannerText}"`);
  }
  console.log('[PASS] Calm wait notice banner displayed:', bannerText.trim());

  // 11. Test Event: rate-limit error (handled calmly, not as crash)
  console.log('\n--- Test Event 8: rate-limit error handling ---');
  const rateLimitMsg = 'Rate limit reached on AI model. Pacing requests...';
  serverWs.send(JSON.stringify({
    type: 'error',
    code: 'RATE_LIMIT_WAIT',
    message: rateLimitMsg,
    retry_in_s: 5
  }));
  await page.waitForTimeout(300);
  const rateBanner = await page.locator('.wait-notice-banner').textContent();
  if (!rateBanner.includes(rateLimitMsg)) {
    throw new Error(`Expected rate-limit wait notice "${rateLimitMsg}", got "${rateBanner}"`);
  }
  console.log('[PASS] Calm rate limit wait banner displayed without crashing');

  // 12. Test Event: state_change -> error
  console.log('\n--- Test Event 9: state_change (error) ---');
  serverWs.send(JSON.stringify({ type: 'state_change', state: 'error' }));
  await page.waitForTimeout(300);
  await assertStateLabel('Microphone Error');

  // 13. Verify Zero Console Errors
  console.log('\n--- Verification: Console Errors ---');
  if (consoleErrors.length > 0) {
    throw new Error(`Observed browser console errors during test: ${consoleErrors.join('; ')}`);
  }
  console.log('[PASS] Zero console errors observed throughout all state transitions!');

  await browser.close();
  console.log('\n============================================================');
  console.log('TASK 1 PLAYWRIGHT WEBSOCKET & STATE LOGIC AUDIT PASSED!');
  console.log('============================================================\n');
}

testTask1().catch((err) => {
  console.error('[FAIL] Task 1 test failed:', err);
  process.exit(1);
});
