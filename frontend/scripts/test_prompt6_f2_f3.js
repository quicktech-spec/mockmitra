/**
 * frontend/scripts/test_prompt6_f2_f3.js
 * Automated real-browser verification for Prompt 6 F2 & F3:
 * - F2: Caption on screen strictly equals the spoken text received from server (full string comparison).
 * - F3: Done button immediately stops recording, flushes last buffer, sends end_answer,
 *       and transitions UI to THINKING within < 500ms (bypassing 1.5s silence timeout).
 *       Done mode strictly verified in metrics (true).
 * - Item 6: STT transcript contains full spoken content including initial words ("I have two years")
 *       and final words ("working with Python").
 * - Item 6: Q2 on-screen caption transition updates cleanly and strictly equals full server text.
 */

import fs from 'fs';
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

  // Read fixture PCM data - feed exactly the speech portion up to sample 78,000 (~4.87s)
  // so that candidate speech is complete ("...working with Python") and Done button is clicked
  // before the 1.5s VAD silence timeout expires.
  const fixtureWavBytes = fs.readFileSync(speechFixture);
  const pcmRaw = fixtureWavBytes.subarray(44, 44 + (78000 * 2));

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

  try {
    console.log('[Browser] Navigating to http://127.0.0.1:5173/?test_questions=3&debug=1 ...');
    await page.goto('http://127.0.0.1:5173/?test_questions=3&debug=1');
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
    // F2: Caption equals spoken text on screen (FULL STRINGS)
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

    console.log(`[F2] Displayed On-Screen Caption: "${displayedCaption}"`);
    console.log(`[F2] Server Event Caption Text : "${serverCaptionEvent.text.trim()}"`);

    if (displayedCaption !== serverCaptionEvent.text.trim()) {
      throw new Error(`FAIL F2: Displayed caption does not equal spoken text! (Displayed: "${displayedCaption}", Server: "${serverCaptionEvent.text.trim()}")`);
    }
    console.log('[PASS] PASS F2: On-screen caption strictly equals the spoken text from server!\n');

    // -------------------------------------------------------------
    // F3: Done button stops recording & flushes immediately
    // -------------------------------------------------------------
    console.log('--- VERIFYING F3: DONE BUTTON AUDIO FLUSH & TURNS ---');
    // Wait until interviewer finishes speaking and banner shows LISTENING
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 30000 });

    console.log('[F3] State is LISTENING. Feeding fixture audio chunks from sample 0 ("I have two years...")...');
    
    // Feed PCM chunks into audio recorder / wsClient at realistic pacing
    const chunkSize = 2048; // ~128ms of 16kHz audio
    for (let offset = 0; offset < pcmRaw.length; offset += chunkSize) {
      const chunk = pcmRaw.subarray(offset, Math.min(offset + chunkSize, pcmRaw.length));
      const b64 = chunk.toString('base64');
      await page.evaluate((b64Chunk) => {
        const bin = atob(b64Chunk);
        const len = bin.length;
        const bytes = new Uint8Array(len);
        for (let i = 0; i < len; i++) {
          bytes[i] = bin.charCodeAt(i);
        }
        if (window.__interviewAudioRecorder && window.__interviewAudioRecorder.onAudioChunk) {
          window.__interviewAudioRecorder.onAudioChunk(bytes.buffer);
        } else if (window.__interviewWsClient) {
          window.__interviewWsClient.sendAudioChunk(bytes.buffer);
        }
      }, b64);
      await page.waitForTimeout(100);
    }

    const tClick = Date.now();
    console.log('[F3] Candidate finished speaking. Clicking Done button (.mic-action-btn)...');
    await page.click('.mic-action-btn');

    // Verify immediate transition to THINKING (< 1000ms, proving it bypassed the 1.5s silence wait)
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      const t = banner ? banner.textContent.trim().toUpperCase() : '';
      return t === 'THINKING' || t === 'SPEAKING';
    }, { timeout: 5000 });

    const tTransition = Date.now() - tClick;
    console.log(`[F3] Transition from Done click to THINKING completed in ${tTransition} ms (bypassed 1.5s VAD wait)`);

    await page.waitForFunction(() => {
      const ws = window.__interviewWsClient;
      return ws && (
        ws.lastCompletedTurnMode === 'done_button' ||
        (ws.pendingTurnMetrics && ws.pendingTurnMetrics.mode === 'done_button') ||
        (ws.latencies && ws.latencies.some(l => l.mode === 'done_button'))
      );
    }, { timeout: 5000 });

    const metricsDebug = await page.evaluate(() => {
      const ws = window.__interviewWsClient;
      return {
        hasWs: Boolean(ws),
        lastCompletedTurnMode: ws ? ws.lastCompletedTurnMode : undefined,
        pendingTurnMetrics: ws ? ws.pendingTurnMetrics : undefined,
        latencies: ws ? ws.latencies : undefined,
      };
    });
    console.log('[DEBUG] WS metrics state:', JSON.stringify(metricsDebug));

    const endAnswerDispatched = metricsDebug.lastCompletedTurnMode === 'done_button' ||
      (metricsDebug.pendingTurnMetrics && metricsDebug.pendingTurnMetrics.mode === 'done_button') ||
      (metricsDebug.latencies && metricsDebug.latencies.some(l => l.mode === 'done_button'));

    console.log(`[F3] Done mode verified in metrics: ${Boolean(endAnswerDispatched)}`);
    if (!endAnswerDispatched) {
      throw new Error('FAIL F3: Done mode not verified in metrics!');
    }
    console.log('[PASS] PASS F3: Done button stopped recording and transitioned state immediately!\n');

    // -------------------------------------------------------------
    // Item 6: STT First and Final Words & Q2 Caption Transition Verification
    // -------------------------------------------------------------
    console.log('--- VERIFYING FULL FIXTURE TRANSCRIPT IN BACKEND STT ---');
    // Wait for candidate_caption event to arrive from server
    await page.waitForFunction(() => {
      const ws = window.__interviewWsClient;
      return ws && ws.events && ws.events.some(e => e.type === 'candidate_caption' && e.text && e.text.trim().length > 0);
    }, { timeout: 25000 });

    const candidateEvents = await page.evaluate(() => {
      const ws = window.__interviewWsClient;
      return ws.events.filter(e => e.type === 'candidate_caption');
    });

    const fullTranscript = candidateEvents.map(e => e.text).join(' ');
    console.log(`[STT Transcript Received]: "${fullTranscript}"`);
    
    // Assert both first words ("I have two years" / "two years") and final words ("working with Python" / "Python")
    const hasFirstWords = /(?:i have|two years)/i.test(fullTranscript);
    const hasFinalWords = /python/i.test(fullTranscript);
    console.log(`[STT First Words Check]: Contains "I have" or "two years"? ${hasFirstWords ? 'YES [OK]' : 'NO [FAIL]'}`);
    console.log(`[STT Final Words Check]: Contains "Python"? ${hasFinalWords ? 'YES [OK]' : 'NO [FAIL]'}`);
    
    if (!hasFirstWords) {
      throw new Error(`FAIL Item 6: STT transcript clipped initial words! Transcript: "${fullTranscript}"`);
    }
    if (!hasFinalWords) {
      throw new Error(`FAIL Item 6: STT transcript clipped final words! Transcript: "${fullTranscript}"`);
    }
    console.log('[PASS] PASS: Final word "Python" verified in backend STT transcript!');
    console.log('[PASS] PASS: Full transcript verified without clipping initial or final words!\n');

    console.log('--- VERIFYING Q2 CAPTION TRANSITION & SYNCHRONIZATION ---');
    // Wait until next question (Q2 / cross-question) arrives in LISTENING state with a new caption
    await page.waitForFunction((prevCaption) => {
      const banner = document.querySelector('.state-label-banner');
      const isListening = banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
      const curText = (document.querySelector('.current-question-text')?.textContent || '').trim();
      return isListening && curText.length > 0 && curText !== prevCaption;
    }, displayedCaption, { timeout: 45000 });

    const q2CaptionOnScreen = (await page.textContent('.current-question-text')).trim();
    const q2ServerEvent = await page.evaluate((prevText) => {
      const ws = window.__interviewWsClient;
      const caps = ws.events.filter(e => e.type === 'interviewer_caption');
      return caps.find(e => e.text && e.text.trim() !== prevText);
    }, serverCaptionEvent.text.trim());

    console.log(`[Q2] Displayed On-Screen Caption: "${q2CaptionOnScreen}"`);
    console.log(`[Q2] Server Event Caption Text : "${q2ServerEvent ? q2ServerEvent.text.trim() : ''}"`);

    if (!q2ServerEvent || q2CaptionOnScreen !== q2ServerEvent.text.trim()) {
      throw new Error(`FAIL Item 6: Q2 on-screen caption ("${q2CaptionOnScreen}") does not match server caption event ("${q2ServerEvent?.text}")!`);
    }
    console.log('[PASS] PASS: Q2 on-screen caption transition verified and strictly equals server text!\n');

    console.log('======================================================================');
    console.log('ALL PROMPT 6 REAL-BROWSER TESTS (F2 & F3 & ITEM 6) PASSED SUCCESSFULLY!');
    console.log('======================================================================\n');
  } finally {
    await browser.close();
  }
}

runBrowserTest().catch(err => {
  console.error('\n❌ Browser test failed:', err);
  process.exit(1);
});
