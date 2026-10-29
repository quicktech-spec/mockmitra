const { chromium } = require('../../frontend/node_modules/playwright');

(async () => {
  const browser = await chromium.launch({
    headless: true,
    executablePath: 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
  });
  const page = await browser.newPage();
  const consoleMessages = [];
  page.on('console', msg => consoleMessages.push(msg.text()));
  page.on('pageerror', err => consoleMessages.push('PAGEERROR: ' + err.message));

  console.log('Navigating to http://127.0.0.1:5173 ...');
  await page.goto('http://127.0.0.1:5173');
  await page.waitForTimeout(2000);
  console.log('Page title:', await page.title());
  
  // Check consent checkbox
  const consent = await page.$('#consent-check');
  if (consent) {
    await consent.check();
    console.log('Consent checked.');
  } else {
    console.log('Consent checkbox not found!');
  }

  // Click Start Practice Interview
  const startBtn = await page.$('button.btn-primary');
  if (startBtn) {
    const isDis = await startBtn.isDisabled();
    console.log('Start button disabled:', isDis);
    await startBtn.click();
    console.log('Start button clicked.');
  }

  // Wait 7 seconds to see what happens
  await page.waitForTimeout(7000);
  
  // Check active state, caption, or error
  const stage = await page.$('.interview-stage');
  console.log('In interview stage:', !!stage);
  
  const errorBanner = await page.$('.error-banner');
  if (errorBanner) {
    console.log('Error banner text:', await errorBanner.innerText());
  }

  const captions = await page.$$eval('.interviewer-caption, .caption, [class*="caption"], .status-badge, .current-question-box', els => els.map(e => `${e.className}: ${e.innerText}`));
  console.log('Visible elements on stage:', captions);

  console.log('Recent console messages:');
  console.log(consoleMessages.slice(-20).join('\n'));

  await browser.close();
})();
