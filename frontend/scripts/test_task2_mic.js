import { chromium } from 'playwright';

async function testTask2() {
  console.log('============================================================');
  console.log('STARTING TASK 2: MICROPHONE CAPTURE & STREAMING TEST');
  console.log('============================================================');

  // ---------------------------------------------------------------------------
  // TEST PART 1: Microphone Capture, Resampling & Streaming to WebSocket
  // ---------------------------------------------------------------------------
  console.log('\n--- PART 1: Capture & Streaming over WebSocket with Fake Mic ---');
  const browser1 = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: [
      '--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream'
    ]
  });

  const context1 = await browser1.newContext({
    permissions: ['microphone']
  });
  const page1 = await context1.newPage();

  let serverWs = null;
  const receivedAudioChunks = [];

  await page1.routeWebSocket('**/ws/interview/**', (ws) => {
    serverWs = ws;
    console.log('[Mock WS] Connected for mic streaming test');
    ws.send(JSON.stringify({ type: 'state_change', state: 'idle' }));

    ws.onMessage((message) => {
      if (typeof message !== 'string' || message instanceof Buffer || message instanceof ArrayBuffer) {
        receivedAudioChunks.push(message);
      } else {
        try {
          const parsed = JSON.parse(message);
          if (parsed.type === 'audio_chunk') {
            receivedAudioChunks.push(parsed.data);
          }
        } catch (e) {}
      }
    });
  });

  await page1.goto('http://localhost:5173/?wsUrl=ws://localhost:8000&mock=1');
  await page1.waitForLoadState('networkidle');

  // Check consent and start
  await page1.check('#consent-check');
  await page1.click('button:has-text("Start Practice Interview")');
  await page1.waitForSelector('.interview-stage', { timeout: 5000 });
  await page1.waitForTimeout(400);

  // Transition server to LISTENING
  console.log('Transitioning server state to "listening"...');
  serverWs.send(JSON.stringify({ type: 'state_change', state: 'listening' }));

  // Wait 1.5 seconds for fake mic audio frames to stream into WebSocket
  console.log('Awaiting streamed audio frames from fake mic...');
  await page1.waitForTimeout(1600);

  console.log(`[PASS] Server received ${receivedAudioChunks.length} audio chunks!`);
  if (receivedAudioChunks.length === 0) {
    throw new Error('Server received 0 audio chunks while in LISTENING state!');
  }

  // Check visualizer canvas is active
  const canvas = page1.locator('.voice-visualizer-canvas');
  await canvas.waitFor({ state: 'visible' });
  console.log('[PASS] Voice visualizer canvas rendered and active during speech capture.');

  await browser1.close();

  // ---------------------------------------------------------------------------
  // TEST PART 2: Permission Denied Handling -> ERROR State & Clear Message
  // ---------------------------------------------------------------------------
  console.log('\n--- PART 2: Permission Denied Handling ---');
  const browser2 = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: []
  });

  // Create context with NO microphone permission
  const context2 = await browser2.newContext({
    permissions: []
  });
  const page2 = await context2.newPage();

  // Override getUserMedia to explicitly reject with NotAllowedError
  await page2.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = () => {
      const err = new Error('Permission denied by user');
      err.name = 'NotAllowedError';
      return Promise.reject(err);
    };
  });

  let serverWs2 = null;
  await page2.routeWebSocket('**/ws/interview/**', (ws) => {
    serverWs2 = ws;
    ws.send(JSON.stringify({ type: 'state_change', state: 'idle' }));
  });

  await page2.goto('http://localhost:5173/?wsUrl=ws://localhost:8000&mock=1');
  await page2.waitForLoadState('networkidle');

  await page2.check('#consent-check');
  await page2.click('button:has-text("Start Practice Interview")');
  await page2.waitForSelector('.interview-stage', { timeout: 5000 });
  await page2.waitForTimeout(400);

  // Transition to listening to trigger mic open
  console.log('Transitioning to listening with denied permission...');
  serverWs2.send(JSON.stringify({ type: 'state_change', state: 'listening' }));
  await page2.waitForTimeout(600);

  // Verify UI moved to ERROR state
  const stateLabel = await page2.locator('.state-label-banner').textContent();
  console.log(`[PASS] State label upon permission denial: "${stateLabel.trim()}"`);
  if (!stateLabel.includes('Microphone Error')) {
    throw new Error(`Expected state label "Microphone Error", got "${stateLabel}"`);
  }

  // Verify clear error message is shown to user
  const errorBanner = await page2.locator('.error-banner');
  await errorBanner.waitFor({ state: 'visible', timeout: 3000 });
  const errorText = await errorBanner.textContent();
  console.log(`[PASS] Error banner message: "${errorText.trim()}"`);
  if (!errorText.toLowerCase().includes('permission') && !errorText.toLowerCase().includes('denied')) {
    throw new Error(`Expected permission denied text in banner, got "${errorText}"`);
  }

  await browser2.close();

  console.log('\n============================================================');
  console.log('TASK 2 MICROPHONE CAPTURE & STREAMING AUDIT PASSED!');
  console.log('============================================================\n');
}

testTask2().catch((err) => {
  console.error('[FAIL] Task 2 test failed:', err);
  process.exit(1);
});
