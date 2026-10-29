const path = require('path');
const { chromium } = require(path.join(__dirname, '../../frontend/node_modules/playwright'));

async function runRoleSmoke(roleName) {
  const browser = await chromium.launch({
    headless: true,
    executablePath: 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--no-sandbox']
  });
  const context = await browser.newContext({ permissions: ['microphone'] });
  const page = await context.newPage();

  try {
    console.log(`\n=== Running Browser Smoke for Role: "${roleName}" ===`);
    await page.goto('http://127.0.0.1:5173/?test_questions=4&debug=1');
    await page.waitForLoadState('networkidle');

    // Fill form
    await page.fill('#role-input', roleName);
    await page.selectOption('#level-select', '1-3 years');
    await page.check('#consent-check');

    // Start interview
    await page.click('button:has-text("Start Practice Interview")');
    await page.waitForSelector('.interview-stage', { timeout: 20000 });

    const sessionId = await page.evaluate(() => window.__interviewWsClient?.sessionId);
    console.log(`[Browser Smoke] Session ID: ${sessionId}`);

    // Wait for warmup question to appear
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      const text = (document.querySelector('.current-question-text')?.textContent || '').trim();
      return banner && text.length > 0;
    }, { timeout: 30000 });

    const warmupText = (await page.textContent('.current-question-text')).trim();
    console.log(`[Browser Smoke] Warm-up Question: "${warmupText.substring(0, 80)}..."`);

    // Advance to Question 1: Answer nothing by clicking Done when listening
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 45000 });

    console.log('[Browser Smoke] Answering nothing on warm-up (clicking Done)...');
    await page.click('.mic-action-btn');

    // Wait for Turn 1 (First Main Question)
    await page.waitForFunction((prev) => {
      const banner = document.querySelector('.state-label-banner');
      const text = (document.querySelector('.current-question-text')?.textContent || '').trim();
      const meta = window.__interviewWsClient?.lastQuestionMeta;
      return text.length > 0 && text !== prev && (meta?.question_no === 1 || meta?.question_id === 'q_1');
    }, warmupText, { timeout: 45000 });

    const firstMainQ = (await page.textContent('.current-question-text')).trim();
    const meta = await page.evaluate(() => window.__interviewWsClient?.lastQuestionMeta || {});
    const bankSource = meta.bank_source || 'unknown';

    console.log(`[Browser Smoke] First Main Question: "${firstMainQ}"`);
    console.log(`[Browser Smoke] Bank Source: ${bankSource}`);

    return {
      role: roleName,
      firstMainQuestion: firstMainQ,
      bankSource: bankSource
    };
  } finally {
    await browser.close();
  }
}

async function main() {
  const results = [];
  results.push(await runRoleSmoke('Sales'));
  results.push(await runRoleSmoke('Customer Support'));

  console.log('\n================ BROWSER SMOKE RESULTS ================');
  for (const r of results) {
    console.log(`Role: ${r.role}`);
    console.log(`First Main Question: "${r.firstMainQuestion}"`);
    console.log(`Bank Source: ${r.bankSource}`);
    console.log('------------------------------------------------------');
  }
}

main().catch(err => {
  console.error('[Browser Smoke] Failed:', err);
  process.exit(1);
});
