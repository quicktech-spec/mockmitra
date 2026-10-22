import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';

let chromium;
try {
  ({ chromium } = await import('playwright'));
} catch {
  ({ chromium } = await import('../frontend/node_modules/playwright/index.mjs'));
}

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.resolve(__dirname, '..');
const htmlPath = path.join(projectRoot, 'data', 'tts_samples', 'listen.html');

async function testListenSheet() {
  console.log('=== TESTING BLIND LISTENING SHEET (data/tts_samples/listen.html) ===\n');

  if (!fs.existsSync(htmlPath)) {
    throw new Error(`listen.html not found at: ${htmlPath}`);
  }

  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true
  });
  const context = await browser.newContext({ acceptDownloads: true });
  const page = await context.newPage();

  try {
    const fileUrl = `file://${htmlPath.replace(/\\/g, '/')}`;
    console.log(`Navigating to ${fileUrl}...`);
    await page.goto(fileUrl);
    await page.waitForLoadState('domcontentloaded');

    // 1. Select rating 5 for Voice A
    console.log('Selecting rating 5 for Voice A...');
    await page.check('input[name="rate_Voice_A"][value="5"]');

    // 2. Add qualitative note
    console.log('Adding qualitative note for Voice A...');
    const noteText = 'Very natural cadence and clean pronunciation.';
    await page.fill('#note_Voice_A', noteText);

    // 3. Click "Export My Ratings" and capture downloaded file
    console.log('Clicking "Export My Ratings" button...');
    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.click('#exportBtn')
    ]);

    const downloadPath = path.join(projectRoot, 'data', 'tts_samples', 'test_downloaded_ratings.json');
    await download.saveAs(downloadPath);
    console.log(`Captured downloaded ratings file: ${downloadPath}`);

    // 4. Verify downloaded JSON
    const fileContent = fs.readFileSync(downloadPath, 'utf-8');
    const parsed = JSON.parse(fileContent);
    console.log('Downloaded JSON content:', JSON.stringify(parsed, null, 2));

    if (!parsed.evaluator || parsed.evaluator !== 'human') {
      throw new Error(`Expected evaluator to be 'human', got ${parsed.evaluator}`);
    }
    if (!parsed.ratings || !parsed.ratings['Voice A']) {
      throw new Error("Missing 'Voice A' in ratings payload!");
    }
    if (parsed.ratings['Voice A'].score !== 5) {
      throw new Error(`Expected Voice A score to be 5, got ${parsed.ratings['Voice A'].score}`);
    }
    if (parsed.ratings['Voice A'].note !== noteText) {
      throw new Error(`Expected Voice A note to match '${noteText}', got '${parsed.ratings['Voice A'].note}'`);
    }

    console.log('\n✓ VERIFICATION SUCCESSFUL: Exported ratings.json accurately records rating and note.');

    // Clean up temporary downloaded file
    fs.unlinkSync(downloadPath);
  } finally {
    await browser.close();
  }
}

testListenSheet().catch(err => {
  console.error('\n❌ TEST FAILED:', err);
  process.exit(1);
});
