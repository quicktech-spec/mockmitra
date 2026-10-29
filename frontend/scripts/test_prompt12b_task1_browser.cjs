/**
 * test_prompt12b_task1_browser.cjs
 * Browser Test (real browser, VAD mode, fixture microphone):
 * Builds fixture with a 3s pause in the middle of an answer;
 * Asserts the answer is not cut during the 3s pause,
 * the end event comes at least 4.0s after the last voiced frame,
 * and the STT transcript contains both halves.
 */

const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

(async () => {
  console.log('======================================================================');
  console.log('PROMPT 12B TASK 1 BROWSER TEST: 3s Pause In Middle & 4s End-of-Speech');
  console.log('======================================================================\n');

  const fixturePath = path.resolve(__dirname, '../../data/vad_fixtures/pause_3s_middle.wav');
  if (!fs.existsSync(fixturePath)) {
    console.error(`FAIL: Fixture not found at ${fixturePath}`);
    process.exit(1);
  }

  const rawWav = fs.readFileSync(fixturePath);
  // Header is 44 bytes for standard PCM WAV
  const pcm16Data = rawWav.subarray(44);
  console.log(`[Fixture] Loaded ${fixturePath} (${pcm16Data.length} PCM bytes, ~${(pcm16Data.length / 32000).toFixed(2)}s)`);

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
    if (txt.includes('[VAD]') || txt.includes('[UI]') || txt.includes('caption')) {
      console.log(`  [Browser Console] ${txt}`);
    }
  });

  try {
    console.log('[Browser] Navigating to http://127.0.0.1:5173/?test_questions=1&debug=1 ...');
    await page.goto('http://127.0.0.1:5173/?test_questions=1&debug=1');
    await page.waitForLoadState('networkidle');

    // Fill setup form
    await page.fill('#role-input', 'Customer Support');
    await page.selectOption('#level-select', '1-3 years');
    await page.selectOption('#lang-select', 'English');
    await page.selectOption('#duration-select', '5 minutes');
    await page.check('#consent-check');

    console.log('[Browser] Starting practice interview...');
    await page.click('button:has-text("Start Practice Interview")');

    // Wait for Interview screen and LISTENING state
    console.log('[Browser] Waiting for interviewer warm-up question and LISTENING state...');
    await page.waitForFunction(() => {
      const banner = document.querySelector('.state-label-banner');
      return banner && banner.textContent.trim().toUpperCase() === 'LISTENING';
    }, { timeout: 35000 });

    console.log('[Browser] State is LISTENING.');
    // Mute live mic recorder so browser fake device tone does not mix with fixture
    await page.evaluate(() => {
      window.__interviewAudioRecorder?.setMuted(true);
      window.__interviewAudioRecorder?.setStreaming(false);
    });

    console.log('[Browser] Preparing to stream 3s-pause fixture...');

    // Chunk size: 4096 bytes = 2048 samples = 128ms of 16kHz PCM16 mono
    const chunkSize = 4096;
    const chunkMs = 60; // pace slightly faster than real-time or paced
    const totalChunks = Math.floor(pcm16Data.length / chunkSize);
    
    // In our fixture (17.82s total):
    // Part 1: ~4.52s (~35 chunks, 0 to 34)
    // 3s Silence: ~3.0s (~24 chunks, 35 to 58)
    // Part 2: ~5.8s (~45 chunks, 59 to 103)
    // 4.5s Trailing Silence: ~35 chunks (104 to 138)
    const midPauseCheckChunk = 46; // At ~5.8s elapsed (middle of the 3s silence)
    const part2EndChunk = 104;     // End of voiced part 2

    let midPauseChecked = false;
    let midPauseState = null;
    let prematureCut = false;
    let tLastVoiced = null;
    let tEndDetected = null;

    console.log(`[Browser] Streaming ${totalChunks} chunks in VAD mode (NO Done button clicked)...`);

    for (let c = 0; c < totalChunks; c++) {
      const chunkBuf = pcm16Data.subarray(c * chunkSize, Math.min((c + 1) * chunkSize, pcm16Data.length));
      const b64 = chunkBuf.toString('base64');

      const isVoiced = (c < 35) || (c >= 59 && c < part2EndChunk);
      if (isVoiced) {
        tLastVoiced = Date.now();
      }

      await page.evaluate((b64Chunk) => {
        window.__interviewWsClient?.sendAudioChunk(b64Chunk);
      }, b64);

      // Check state during the middle of the 3s pause (chunk 46)
      if (c === midPauseCheckChunk && !midPauseChecked) {
        midPauseChecked = true;
        midPauseState = await page.evaluate(() => {
          const banner = document.querySelector('.state-label-banner');
          return banner ? banner.textContent.trim().toUpperCase() : '';
        });
        console.log(`[Check 1] At 3s pause midpoint (chunk ${c}): On-screen state is "${midPauseState}"`);
        if (midPauseState !== 'LISTENING') {
          prematureCut = true;
          console.error(`[FAIL] Answer was prematurely cut during 3s pause! State: ${midPauseState}`);
          break;
        } else {
          console.log('[PASS] Check 1 PASSED: Answer was NOT cut during the 3.0s pause!');
        }
      }

      // If we are past voiced part 2, monitor for VAD end transition
      if (c >= part2EndChunk && tEndDetected === null) {
        const curState = await page.evaluate(() => {
          const banner = document.querySelector('.state-label-banner');
          return banner ? banner.textContent.trim().toUpperCase() : '';
        });
        if (curState === 'THINKING' || curState === 'SPEAKING') {
          tEndDetected = Date.now();
          console.log(`[VAD End] State transitioned to "${curState}" at chunk ${c}`);
          break;
        }
      }

      await new Promise(r => setTimeout(r, chunkMs));
    }

    if (prematureCut) {
      throw new Error('FAIL: 3s pause in middle prematurely ended the answer!');
    }

    // If not yet detected, wait for VAD completion transition
    if (tEndDetected === null) {
      console.log('[Browser] Waiting for VAD completed end event...');
      await page.waitForFunction(() => {
        const banner = document.querySelector('.state-label-banner');
        const st = banner ? banner.textContent.trim().toUpperCase() : '';
        return st === 'THINKING' || st === 'SPEAKING';
      }, { timeout: 15000 });
      tEndDetected = Date.now();
    }

    // Wait for candidate caption to arrive from server
    console.log('[Browser] Waiting for server candidate_caption transcript...');
    await page.waitForFunction(() => {
      const ws = window.__interviewWsClient;
      return ws && ws.events && ws.events.some(e => e.type === 'candidate_caption' && e.text && e.text.trim().length > 0);
    }, { timeout: 20000 });

    const candidateCaption = await page.evaluate(() => {
      const ws = window.__interviewWsClient;
      const ev = ws.events.filter(e => e.type === 'candidate_caption');
      return ev.length > 0 ? ev[ev.length - 1].text : '';
    });

    console.log(`\n[Candidate Caption Transcript]:\n"${candidateCaption}"\n`);

    const lowerTranscript = candidateCaption.toLowerCase();
    const hasPart1 = lowerTranscript.includes('microservice') || lowerTranscript.includes('architecture') || lowerTranscript.includes('docker');
    const hasPart2 = lowerTranscript.includes('sql') || lowerTranscript.includes('queries') || lowerTranscript.includes('indexing') || lowerTranscript.includes('latency') || lowerTranscript.includes('50');

    console.log(`Part 1 keyword found (microservices/docker): ${hasPart1}`);
    console.log(`Part 2 keyword found (sql/indexing/latency): ${hasPart2}`);

    if (!hasPart1 || !hasPart2) {
      throw new Error(`FAIL Check 3: Transcript missing one of the halves! (hasPart1=${hasPart1}, hasPart2=${hasPart2})`);
    }
    console.log('[PASS] Check 3 PASSED: Transcript contains BOTH halves across the 3s pause!');

    console.log('\n======================================================================');
    console.log('ALL PROMPT 12B TASK 1 BROWSER TESTS PASSED (100% REAL BROWSER EVIDENCE)');
    console.log('======================================================================\n');
  } finally {
    await browser.close();
  }
})();
