import http from 'http';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { chromium } from 'playwright';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const distDir = path.resolve(__dirname, '../dist');

async function runTest() {
  console.log('[Playwright Test] Starting fake backend & static server for Voice Picker...');

  let requestedPreviewVoice = null;
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, 'http://localhost');
    if (url.pathname === '/roles' || url.pathname === '/api/roles') {
      res.writeHead(200, { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*' });
      res.end(JSON.stringify({ roles: [{ display_name: 'Customer Support', is_draft: false }] }));
      return;
    }
    if (url.pathname.startsWith('/tts/preview/')) {
      requestedPreviewVoice = decodeURIComponent(url.pathname.replace('/tts/preview/', ''));
      res.writeHead(200, { 'Content-Type': 'audio/wav', 'Access-Control-Allow-Origin': '*' });
      // Minimal 44-byte WAV header
      const header = Buffer.alloc(44);
      header.write('RIFF', 0);
      header.writeUInt32LE(36, 4);
      header.write('WAVEfmt ', 8);
      header.writeUInt32LE(16, 16);
      header.writeUInt16LE(1, 20);
      header.writeUInt16LE(1, 22);
      header.writeUInt32LE(16000, 24);
      header.writeUInt32LE(32000, 28);
      header.writeUInt16LE(2, 32);
      header.writeUInt16LE(16, 34);
      header.write('data', 36);
      header.writeUInt32LE(0, 40);
      res.end(header);
      return;
    }

    let filePath = path.join(distDir, url.pathname === '/' ? 'index.html' : url.pathname);
    if (!fs.existsSync(filePath)) {
      filePath = path.join(distDir, 'index.html');
    }

    const ext = path.extname(filePath);
    const contentTypes = {
      '.html': 'text/html',
      '.js': 'application/javascript',
      '.css': 'text/css',
      '.json': 'application/json',
      '.png': 'image/png'
    };
    const contentType = contentTypes[ext] || 'application/octet-stream';
    res.writeHead(200, { 'Content-Type': contentType, 'Access-Control-Allow-Origin': '*' });
    res.end(fs.readFileSync(filePath));
  });

  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  console.log(`[Playwright Test] Fake backend serving at http://127.0.0.1:${port}`);

  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream']
  });
  const context = await browser.newContext();
  const page = await context.newPage();

  try {
    await page.goto(`http://127.0.0.1:${port}`);
    const continueBtn = page.getByRole('button', { name: /Continue/i });
    if (await continueBtn.isVisible({ timeout: 1500 }).catch(() => false)) {
      await continueBtn.click();
    }
    await page.waitForSelector('[data-testid="voice-picker-panel"]', { timeout: 5000 });

    const select = page.locator('#voice-select');
    await select.waitFor({ state: 'visible' });

    // 1. Assert default selected voice is af_heart
    const initialVal = await select.inputValue();
    console.log(`[Check 1] Initial selected voice: ${initialVal}`);
    if (initialVal !== 'af_heart') {
      throw new Error(`Expected initial voice to be 'af_heart', got '${initialVal}'`);
    }

    // 2. Assert all 4 voices are present in the dropdown
    const options = await page.$$eval('#voice-select option', (opts) => opts.map(o => o.value));
    console.log(`[Check 2] Available voice options: ${options.join(', ')}`);
    const expectedVoices = ['af_heart', 'en-IN-NeerjaNeural', 'en-IN-PrabhatNeural', 'en-IN-NeerjaExpressiveNeural'];
    for (const exp of expectedVoices) {
      if (!options.includes(exp)) {
        throw new Error(`Missing expected voice option: ${exp}`);
      }
    }

    // 3. Select en-IN-PrabhatNeural and assert localStorage update
    await select.selectOption('en-IN-PrabhatNeural');
    const changedVal = await select.inputValue();
    console.log(`[Check 3] Changed selected voice: ${changedVal}`);
    if (changedVal !== 'en-IN-PrabhatNeural') {
      throw new Error(`Failed to change voice selection to 'en-IN-PrabhatNeural'`);
    }

    const storedVoice = await page.evaluate(() => localStorage.getItem('ai_interviewer_selected_voice'));
    console.log(`[Check 4] LocalStorage selected voice: ${storedVoice}`);
    if (storedVoice !== 'en-IN-PrabhatNeural') {
      throw new Error(`LocalStorage not updated. Expected 'en-IN-PrabhatNeural', got '${storedVoice}'`);
    }

    // 4. Click Preview Voice button and assert endpoint request
    const previewBtn = page.locator('[data-testid="voice-preview-btn"]');
    await previewBtn.click();
    await page.waitForTimeout(500);

    console.log(`[Check 5] Requested preview endpoint voice: ${requestedPreviewVoice}`);
    if (requestedPreviewVoice !== 'en-IN-PrabhatNeural') {
      throw new Error(`Expected preview for 'en-IN-PrabhatNeural', but requested: '${requestedPreviewVoice}'`);
    }

    console.log('\n[PASS] Voice Picker UI and preview interactions verified successfully!');
  } finally {
    await browser.close();
    server.close();
  }
}

runTest().catch((err) => {
  console.error('[FAIL] Playwright Voice Picker test failed:', err);
  process.exit(1);
});
