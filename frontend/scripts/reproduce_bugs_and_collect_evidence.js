import { chromium } from 'playwright';
import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const PROJECT_ROOT = path.resolve(__dirname, '../../');

async function reproduceBugs() {
  console.log('='.repeat(80));
  console.log('STEP 0: LIVE REPRODUCTION OF BUGS B1, B2, B3, B4, B5');
  console.log('Target: Customer Support, 1-3 years, English, 5 minutes');
  console.log('='.repeat(80));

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

  // Track WebSocket frames
  const sentFrames = [];
  const receivedFrames = [];
  let wsUrl = null;

  page.on('websocket', (ws) => {
    wsUrl = ws.url();
    console.log(`[WS Connected] ${wsUrl}`);
    ws.on('framesent', (event) => {
      sentFrames.push(event.payload);
      try {
        const parsed = JSON.parse(event.payload);
        console.log(`[WS Sent] Type: ${parsed.type}`, parsed);
      } catch (e) {
        console.log(`[WS Sent (Binary/Raw)] ${typeof event.payload === 'string' ? event.payload.slice(0, 50) : 'bytes'}`);
      }
    });
    ws.on('framereceived', (event) => {
      receivedFrames.push(event.payload);
      try {
        const parsed = JSON.parse(event.payload);
        if (parsed.type === 'tts_audio_chunk') {
          // just log chunk
        } else {
          console.log(`[WS Received] Type: ${parsed.type}`, parsed);
        }
      } catch (e) {}
    });
  });

  // Track speech synthesis calls in window
  await page.addInitScript(() => {
    window.__spokenUtterances = [];
    if ('speechSynthesis' in window) {
      const origSpeak = window.speechSynthesis.speak.bind(window.speechSynthesis);
      window.speechSynthesis.speak = function(utterance) {
        window.__spokenUtterances.push({
          text: utterance.text,
          lang: utterance.lang,
          voice: utterance.voice ? utterance.voice.name : 'default',
          rate: utterance.rate,
          pitch: utterance.pitch,
          timestamp: Date.now()
        });
        return origSpeak(utterance);
      };
    }
  });

  // 1. Navigate to frontend
  console.log('1. Navigating to http://localhost:5173/ ...');
  await page.goto('http://localhost:5173/');
  await page.waitForLoadState('networkidle');

  // Fill in exact user configuration: Customer Support, 1-3 years, English
  console.log('2. Entering role "Customer Support", level "1-3 years", English, 5 minutes...');
  await page.fill('#role-input', 'Customer Support');
  await page.selectOption('#level-select', '1-3 years');
  await page.selectOption('#lang-select', 'English');
  await page.selectOption('#duration-select', '5 minutes');
  await page.check('#consent-check');

  // 2. Click Start Practice Interview
  console.log('3. Clicking Start Practice Interview...');
  await page.click('button:has-text("Start Practice Interview")');

  await page.waitForSelector('.interview-stage', { timeout: 15000 });
  console.log('[STATE] Entered interview stage.');

  // Wait 4 seconds for initial question to arrive and play
  await page.waitForTimeout(4000);

  // Inspect on-screen question
  const onScreenQuestionText = await page.textContent('.current-question-text');
  const interviewerStatusText = await page.textContent('.speaker-content');
  console.log(`\n[B1/B2 Evidence] On-Screen Question: "${onScreenQuestionText ? onScreenQuestionText.trim() : ''}"`);
  console.log(`[B1/B2 Evidence] Status Box: "${interviewerStatusText ? interviewerStatusText.trim() : ''}"`);

  // Inspect window.__spokenUtterances
  const spokenUtterances = await page.evaluate(() => window.__spokenUtterances || []);
  console.log('[B2/B4 Evidence] Browser SpeechSynthesis Utterances:', JSON.stringify(spokenUtterances, null, 2));

  // 3. Test Bug B3: Click "Done" (mic button in listening mode)
  console.log('\n4. Testing Bug B3: Clicking mic / Done button without speaking...');
  const micButton = page.locator('.mic-action-btn');
  const micLabel = page.locator('.mic-btn-label');
  const buttonTextBefore = await micLabel.textContent();
  console.log(`Mic button text before click: "${buttonTextBefore.trim()}"`);

  const currentBadgeState = await page.textContent('.state-label-banner');
  console.log(`Current visual state banner: "${currentBadgeState.trim()}"`);

  // Tap button to toggle speaking/listening
  await micButton.click();
  await page.waitForTimeout(1000);

  const buttonTextAfter = await micLabel.textContent();
  const badgeStateAfter = await page.textContent('.state-label-banner');
  console.log(`After click 1 -> Button: "${buttonTextAfter.trim()}", State: "${badgeStateAfter.trim()}"`);

  // If now listening, click Done to accept answer
  if (buttonTextAfter.includes('Done') || badgeStateAfter.toLowerCase().includes('listening')) {
    console.log('Now in LISTENING mode. Clicking "Done"...');
    await micButton.click();
    await page.waitForTimeout(2500);
    const onScreenQuestionAfterDone = await page.textContent('.current-question-text');
    console.log(`[B3 Evidence] On-Screen Question After Done: "${onScreenQuestionAfterDone.trim()}"`);
    console.log(`Did on-screen question change? ${onScreenQuestionText.trim() !== onScreenQuestionAfterDone.trim()}`);
  }

  // 4. Test Bug B5: End interview with zero spoken answers
  console.log('\n5. Testing Bug B5: Clicking End Interview to inspect Results screen...');
  await page.click('button:has-text("End Interview")');

  await page.waitForSelector('.end-title', { timeout: 15000 });
  console.log('[STATE] Results screen rendered.');

  const resultsOverallScore = await page.textContent('.overall-score-num');
  const coverageNote = await page.textContent('.coverage-note');
  console.log(`\n[B5 Evidence] Results Overall Score: "${resultsOverallScore.trim()}"`);
  console.log(`[B5 Evidence] Coverage Note: "${coverageNote.trim()}"`);

  // Read dimension scores
  const dimensionCards = await page.$$eval('.dimension-card', cards =>
    cards.map(c => ({
      name: c.querySelector('.dimension-name')?.textContent.trim(),
      score: c.querySelector('.dimension-score-row span')?.textContent.trim()
    }))
  );
  console.log('[B5 Evidence] Dimension Cards:', dimensionCards);

  // Take screenshot
  const screenshotPath = path.join(PROJECT_ROOT, 'docs', 'screenshots', 'bug_reproduction_results.png');
  await page.screenshot({ path: screenshotPath, fullPage: true });
  console.log(`Saved screenshot to: ${screenshotPath}`);

  // Dump captured WS data to temp json for reporting
  const capturedData = {
    wsUrl,
    sentFrames: sentFrames.map(f => {
      try { return JSON.parse(f); } catch (e) { return f; }
    }),
    receivedFrames: receivedFrames.map(f => {
      try { return JSON.parse(f); } catch (e) { return 'binary'; }
    }),
    spokenUtterances,
    onScreenQuestionText,
    resultsOverallScore,
    coverageNote,
    dimensionCards
  };

  const dumpPath = path.join(PROJECT_ROOT, 'docs', 'bug_reproduction_data.json');
  fs.writeFileSync(dumpPath, JSON.stringify(capturedData, null, 2), 'utf-8');
  console.log(`Saved reproduction data dump to: ${dumpPath}`);

  await browser.close();
}

reproduceBugs().catch(err => {
  console.error('Error reproducing bugs:', err);
  process.exit(1);
});
