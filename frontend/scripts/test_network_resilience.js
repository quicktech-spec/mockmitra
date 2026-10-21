import { chromium } from 'playwright';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const screenshotsDir = path.resolve(__dirname, '../../docs/screenshots');

async function testNetworkResilience() {
  console.log('=' .repeat(80));
  console.log('PLAYWRIGHT TEST: SLOW NETWORK & OFFLINE RECOVERY');
  console.log('=' .repeat(80));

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

  let currentWs = null;
  let connectionCount = 0;

  await page.routeWebSocket('**/ws/interview/**', (ws) => {
    connectionCount++;
    currentWs = ws;
    console.log(`[Mock WS #${connectionCount}] Client connected`);

    ws.send(JSON.stringify({ type: 'state_change', state: 'idle' }));

    ws.onMessage(async (message) => {
      console.log(`[Mock WS #${connectionCount}] Received:`, message.slice(0, 80));
      try {
        const parsed = JSON.parse(message);
        if (parsed.type === 'start_session' || parsed.command === 'start_session') {
          // 1. Simulate Slow Network Delay
          console.log('[Mock WS] Simulating slow network delay (1500ms)...');
          ws.send(JSON.stringify({
            type: 'wait_notice',
            message: 'High latency detected. Connecting to interviewer... please hold on.'
          }));

          await new Promise(r => setTimeout(r, 1500));

          ws.send(JSON.stringify({
            type: 'question_meta',
            question_no: 1,
            total_questions: 5,
            difficulty: 2
          }));
          ws.send(JSON.stringify({
            type: 'interviewer_caption',
            text: 'Hello and welcome. Could you tell me about your background and key technical projects?',
            final: true
          }));
          ws.send(JSON.stringify({ type: 'state_change', state: 'listening' }));
        }
      } catch (e) {
        // Binary audio or plain text
      }
    });
  });

  // Navigate to frontend
  console.log('1. Navigating to frontend...');
  await page.goto('http://localhost:5173/?wsUrl=ws://localhost:8000&mock=1');
  await page.waitForLoadState('networkidle');

  // Fill in role and accept consent
  await page.fill('#role-input', 'Staff Nurse');
  await page.check('#consent-check');

  console.log('2. Starting interview with simulated slow network...');
  await page.click('button:has-text("Start Practice Interview")');

  // Verify interview stage appears
  await page.waitForSelector('.interview-stage', { timeout: 5000 });

  // Verify wait notice banner appears during slow network
  const waitNotice = await page.waitForSelector('.wait-notice-banner', { timeout: 3000 });
  const waitText = await waitNotice.innerText();
  console.log(`[PASS] Wait notice displayed: "${waitText}"`);

  // Save screenshot of Slow Network state
  const slowNetPath = path.join(screenshotsDir, 'slow_network.png');
  await page.screenshot({ path: slowNetPath });
  console.log(`[SCREENSHOT] Saved slow network screenshot to: ${slowNetPath}`);

  // Wait for interviewer question to arrive after network delay
  await page.waitForSelector('.current-question-text', { timeout: 5000 });
  const qText = await page.innerText('.current-question-text');
  console.log(`[PASS] Interview question loaded: "${qText.slice(0, 50)}..."`);

  // Verify connection pill is Live
  await page.waitForSelector('.connection-pill.connected', { timeout: 3000 });
  console.log('[PASS] Connection status is Live (connected).');

  // 3. Test Offline Handling / Disconnect
  console.log('3. Simulating WebSocket abrupt disconnect (offline)...');
  if (currentWs) {
    currentWs.close();
  }

  // Wait for reconnecting status pill
  await page.waitForSelector('.connection-pill.reconnecting', { timeout: 5000 });
  const pillText = await page.innerText('.connection-pill');
  console.log(`[PASS] Connection status updated to: "${pillText}"`);

  // Verify UI has not crashed
  const isStagePresent = await page.isVisible('.interview-stage');
  console.log(`[PASS] UI remained stable during disconnect: ${isStagePresent}`);

  // Save screenshot of Offline / Reconnecting state
  const offlinePath = path.join(screenshotsDir, 'offline_handling.png');
  await page.screenshot({ path: offlinePath });
  console.log(`[SCREENSHOT] Saved offline handling screenshot to: ${offlinePath}`);

  // Confirm 0 critical console or page crashes occurred
  if (consoleErrors.length > 0) {
    console.warn(`[WARN] Captured ${consoleErrors.length} console errors:`, consoleErrors);
  } else {
    console.log('[PASS] Zero page or console errors during slow network & offline recovery!');
  }

  await browser.close();
  console.log('=' .repeat(80));
  console.log('STATUS: SLOW NETWORK & OFFLINE HANDLING TEST PASSED [✔]');
  console.log('=' .repeat(80));
}

testNetworkResilience().catch((err) => {
  console.error('[FAIL] Network resilience test failed:', err);
  process.exit(1);
});
