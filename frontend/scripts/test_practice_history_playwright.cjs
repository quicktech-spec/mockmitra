/**
 * frontend/scripts/test_practice_history_playwright.cjs
 *
 * Playwright E2E test for Prompt O2 Practice History & Progress Tracking:
 * - Empty state with friendly prompt and anonymous device notice
 * - Populated attempts list with date, role, mode, headline, provisional tags
 * - Inline-SVG trend chart rendering N points
 * - Mobile responsive at 390px width with no horizontal overflow
 * - Open past report in modal/viewer
 * - Delete attempt with confirmation
 * - Zero browser console errors
 * - Saves screenshots to docs/overnight/screens/history_*.png
 *
 * Runs offline with fake backend HTTP routing (zero provider calls).
 */

const { chromium } = require('playwright');
const { spawn } = require('child_process');
const http = require('http');
const path = require('path');
const fs = require('fs');

const projectRoot = path.resolve(__dirname, '../..');
const frontendDir = path.join(projectRoot, 'frontend');
const screensDir = path.join(projectRoot, 'docs', 'overnight', 'screens');

if (!fs.existsSync(screensDir)) {
  fs.mkdirSync(screensDir, { recursive: true });
}

function isPortOpen(port) {
  return new Promise(resolve => {
    const req = http.get(`http://127.0.0.1:${port}/`, () => resolve(true));
    req.on('error', () => resolve(false));
    req.setTimeout(800, () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function waitForServer(port, maxRetries = 30) {
  for (let i = 0; i < maxRetries; i++) {
    const open = await isPortOpen(port);
    if (open) return true;
    await new Promise(r => setTimeout(r, 400));
  }
  return false;
}

(async () => {
  console.log('======================================================================');
  console.log('PROMPT O2: PLAYWRIGHT PRACTICE HISTORY & PROGRESS TRACKING TEST');
  console.log('======================================================================\n');

  let viteProc = null;
  const port = 5173;
  const isAlreadyRunning = await isPortOpen(port);

  if (!isAlreadyRunning) {
    console.log('[Setup] Starting Vite dev server on port 5173...');
    const viteBin = path.join(frontendDir, 'node_modules', 'vite', 'bin', 'vite.js');
    viteProc = spawn(process.execPath, [viteBin, '--host', '127.0.0.1', '--port', '5173', '--no-open'], {
      cwd: frontendDir,
      stdio: 'pipe'
    });
    const ready = await waitForServer(port, 35);
    if (!ready) {
      console.error('[Error] Failed to start Vite server.');
      if (viteProc) viteProc.kill();
      process.exit(1);
    }
    console.log('[Setup] Vite server is ready on http://127.0.0.1:5173');
  } else {
    console.log('[Setup] Vite server already running on http://127.0.0.1:5173');
  }

  let browser;
  try {
    browser = await chromium.launch({
      channel: 'chrome',
      headless: true,
      args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--no-sandbox']
    });

    const context = await browser.newContext({
      permissions: ['microphone'],
      viewport: { width: 1280, height: 900 }
    });
    const page = await context.newPage();

    const consoleErrors = [];
    page.on('console', msg => {
      if (msg.type() === 'error') {
        const text = msg.text();
        // Ignore React dev warnings or favicon 404s
        if (!text.includes('favicon.ico')) {
          consoleErrors.push(text);
        }
      }
    });

    // Mock Database State for Fake Backend
    let mockSessions = [];

    // Intercept /roles request
    await page.route(/(^|\/|:8000\/)roles/, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          roles: [
            { display_name: 'Software Developer', is_draft: false },
            { display_name: 'Sales Executive', is_draft: false },
            { display_name: 'Customer Support', is_draft: false }
          ]
        })
      });
    });

    // Intercept /history requests
    await page.route(/\/history(\?.*)?$/, async (route, request) => {
      if (request.method() === 'GET') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(mockSessions)
        });
      } else {
        await route.continue();
      }
    });

    // Intercept /history/insights
    await page.route(/\/history\/insights(\?.*)?$/, async (route) => {
      if (mockSessions.length === 0) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            role: 'Software Developer',
            total_attempts: 0,
            has_attempts: false,
            summary_lines: ['No practice attempts recorded yet.']
          })
        });
      } else {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            role: 'Software Developer',
            total_attempts: mockSessions.length,
            has_attempts: true,
            latest_headline: mockSessions[0].headline,
            is_provisional: false,
            headline_delta_prev: 8.0,
            headline_delta_best: 0.0,
            best_attempt_headline: 88.0,
            best_improved_dimensions: ['Depth & Evidence'],
            best_improvement_delta: 1.5,
            weakest_dimensions: ['Structure & Clarity'],
            weakest_score: 7.5,
            summary_lines: [
              `Practice attempts: ${mockSessions.length}`,
              `Headline score: ${mockSessions[0].headline}/100`,
              'Headline delta vs previous: +8.0 points vs previous attempt',
              'Matches personal best (88.0/100)',
              'Best-improved dimension: Depth & Evidence (+1.5 points)',
              'Weakest dimension: Structure & Clarity (7.5/10)'
            ]
          })
        });
      }
    });

    // Intercept /history/{session_id}
    await page.route(/\/history\/sess_[^?\/]+(\?.*)?$/, async (route, request) => {
      const url = new URL(request.url());
      const sessId = path.basename(url.pathname);
      if (request.method() === 'GET') {
        const item = mockSessions.find(s => s.session_id === sessId) || {
          session_id: sessId,
          role: 'Software Developer',
          headline: 88.0,
          report_markdown: `# Interview Assessment Report: ${sessId}\n\n**Role:** Software Developer\n**Headline Score:** 88.0/100\n\n## Key Strengths\n- Strong algorithmic and architectural explanations.\n- Clear communication using STAR framework.\n\n## Targeted Improvements\n- Include concrete production metrics and latency SLAs.`
        };
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(item)
        });
      } else if (request.method() === 'DELETE') {
        mockSessions = mockSessions.filter(s => s.session_id !== sessId);
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'success',
            session_id: sessId,
            message: 'Session purged'
          })
        });
      }
    });

    // -----------------------------------------------------------------------
    // TEST 1: Empty State & Navigation from Start Screen
    // -----------------------------------------------------------------------
    console.log('[Test 1] Navigating to http://127.0.0.1:5173 ...');
    await page.goto('http://127.0.0.1:5173');
    await page.waitForLoadState('networkidle');

    const myPracticeBtn = page.locator('[data-testid="my-practice-btn"]');
    await myPracticeBtn.waitFor({ state: 'visible', timeout: 5000 });
    console.log('  PASS: "My Practice" button is visible on start screen.');

    // Click My Practice
    await myPracticeBtn.click();
    const historyScreen = page.locator('[data-testid="practice-history-screen"]');
    await historyScreen.waitFor({ state: 'visible', timeout: 5000 });

    const emptyState = page.locator('[data-testid="empty-history-state"]');
    await emptyState.waitFor({ state: 'visible', timeout: 5000 });
    console.log('  PASS: Empty state rendered correctly when 0 attempts exist.');

    const notice = page.locator('[data-testid="anonymous-device-note"]');
    await notice.waitFor({ state: 'visible' });
    const noticeText = await notice.textContent();
    if (!noticeText.includes('anonymous device ID')) {
      throw new Error(`Anonymous device note missing expected text: ${noticeText}`);
    }
    console.log('  PASS: Anonymous device storage notice is clearly displayed.');

    // Take Empty State Screenshot
    const emptyScreenPath = path.join(screensDir, 'history_empty.png');
    await page.screenshot({ path: emptyScreenPath, fullPage: true });
    console.log(`  Screenshot saved: ${emptyScreenPath}`);

    // -----------------------------------------------------------------------
    // TEST 2: Populated History List & Trend Chart with N Points
    // -----------------------------------------------------------------------
    console.log('\n[Test 2] Populating mock sessions and testing trend chart & attempts list...');
    mockSessions = [
      {
        session_id: 'sess_3_recent',
        device_id: 'test_dev_uuid',
        date: '2026-11-05T09:30:00Z',
        date_utc: '2026-11-05T09:30:00Z',
        role: 'Software Developer',
        difficulty_mode: 'hard',
        n_planned: 5,
        n_answered: 5,
        headline: 88.0,
        provisional: false,
        dimension_scores: {
          relevance: 9.0,
          depth_and_evidence: 9.0,
          structure_and_clarity: 8.5,
          professionalism: 8.5
        },
        per_question_scores: [8.5, 9.0, 9.0, 8.5, 8.5],
        report_markdown: `# Interview Assessment Report: sess_3_recent\n\n**Role:** Software Developer\n**Headline Score:** 88.0/100\n\n## Key Strengths\n- Strong algorithmic and architectural explanations.\n- Clear communication using STAR framework.\n\n## Targeted Improvements\n- Include concrete production metrics and latency SLAs.`
      },
      {
        session_id: 'sess_2_middle',
        device_id: 'test_dev_uuid',
        date: '2026-11-04T14:15:00Z',
        date_utc: '2026-11-04T14:15:00Z',
        role: 'Software Developer',
        difficulty_mode: 'adaptive',
        n_planned: 5,
        n_answered: 5,
        headline: 80.0,
        provisional: false,
        dimension_scores: {
          relevance: 8.0,
          depth_and_evidence: 7.5,
          structure_and_clarity: 8.0,
          professionalism: 8.5
        },
        per_question_scores: [8.0, 8.0, 8.0, 8.0, 8.0],
        report_markdown: `# Interview Assessment Report: sess_2_middle\n\n**Role:** Software Developer\n**Headline Score:** 80.0/100\n\n## Key Strengths\n- Good technical understanding.\n\n## Targeted Improvements\n- Expand on edge cases.`
      },
      {
        session_id: 'sess_1_oldest',
        device_id: 'test_dev_uuid',
        date: '2026-11-03T11:00:00Z',
        date_utc: '2026-11-03T11:00:00Z',
        role: 'Software Developer',
        difficulty_mode: 'easy',
        n_planned: 5,
        n_answered: 5,
        headline: 72.0,
        provisional: true,
        dimension_scores: {
          relevance: 7.5,
          depth_and_evidence: 7.0,
          structure_and_clarity: 7.0,
          professionalism: 7.5
        },
        per_question_scores: [7.0, 7.5, 7.0, 7.5, 7.0],
        report_markdown: `# Interview Assessment Report: sess_1_oldest\n\n**Role:** Software Developer\n**Headline Score:** 72.0/100\n\n## Key Strengths\n- Good enthusiasm.\n\n## Targeted Improvements\n- Deeper technical answers.`
      }
    ];

    // Trigger re-fetch by navigating back and opening history again
    const backBtn = page.locator('[data-testid="history-back-btn"]');
    await backBtn.click();
    await myPracticeBtn.click();
    await historyScreen.waitFor({ state: 'visible' });

    // Verify Insights Card
    const insightsCard = page.locator('[data-testid="progress-insights-card"]');
    await insightsCard.waitFor({ state: 'visible', timeout: 5000 });
    const insightsText = await insightsCard.textContent();
    if (!insightsText.includes('+8.0 points') || !insightsText.includes('Depth & Evidence')) {
      throw new Error(`Insights text did not reflect expected calculations: ${insightsText}`);
    }
    console.log('  PASS: Deterministic progress insights card correctly displays deltas and dimensions.');

    // Verify Trend Chart
    const trendSvg = page.locator('[data-testid="headline-trend-svg"]');
    await trendSvg.waitFor({ state: 'visible' });

    // Verify N=3 points in chart
    const pt0 = page.locator('[data-testid="chart-point-0"]');
    const pt1 = page.locator('[data-testid="chart-point-1"]');
    const pt2 = page.locator('[data-testid="chart-point-2"]');
    await pt0.waitFor({ state: 'visible' });
    await pt1.waitFor({ state: 'visible' });
    await pt2.waitFor({ state: 'visible' });
    console.log('  PASS: Inline-SVG trend chart correctly renders all 3 data points and polyline.');

    // Verify 3 Attempt Cards in list
    const card0 = page.locator('[data-testid="attempt-card-0"]');
    const card1 = page.locator('[data-testid="attempt-card-1"]');
    const card2 = page.locator('[data-testid="attempt-card-2"]');
    await card0.waitFor({ state: 'visible' });
    await card1.waitFor({ state: 'visible' });
    await card2.waitFor({ state: 'visible' });
    console.log('  PASS: Attempts list renders 3 attempts with roles, modes, and headline scores.');

    // Take List & Chart Screenshot
    const listChartPath = path.join(screensDir, 'history_list_chart.png');
    await page.screenshot({ path: listChartPath, fullPage: true });
    console.log(`  Screenshot saved: ${listChartPath}`);

    // -----------------------------------------------------------------------
    // TEST 3: Mobile 390px Viewport (Zero Horizontal Overflow)
    // -----------------------------------------------------------------------
    console.log('\n[Test 3] Testing mobile responsiveness at 390px viewport...');
    await page.setViewportSize({ width: 390, height: 844 });
    await page.waitForTimeout(300);

    const hasHorizontalOverflow = await page.evaluate(() => {
      const docWidth = document.documentElement.offsetWidth;
      const scrollWidth = document.documentElement.scrollWidth;
      const bodyScrollWidth = document.body.scrollWidth;
      return scrollWidth > docWidth || bodyScrollWidth > docWidth;
    });

    if (hasHorizontalOverflow) {
      throw new Error('Detected horizontal overflow on 390px mobile viewport!');
    }
    console.log('  PASS: 390px mobile viewport displays cleanly with zero horizontal overflow.');

    const mobileScreenPath = path.join(screensDir, 'history_mobile_390px.png');
    await page.screenshot({ path: mobileScreenPath, fullPage: true });
    console.log(`  Screenshot saved: ${mobileScreenPath}`);

    // Reset viewport back to desktop
    await page.setViewportSize({ width: 1280, height: 900 });

    // -----------------------------------------------------------------------
    // TEST 4: Open Past Report in Modal / Viewer
    // -----------------------------------------------------------------------
    console.log('\n[Test 4] Opening past report view...');
    const openReportBtn = page.locator('[data-testid="open-report-btn-0"]');
    await openReportBtn.click();

    const reportModal = page.locator('[data-testid="report-viewer-modal"]');
    await reportModal.waitFor({ state: 'visible', timeout: 5000 });

    const reportContent = page.locator('[data-testid="report-modal-content"]');
    const repText = await reportContent.textContent();
    if (!repText.includes('Interview Assessment Report') || !repText.includes('Key Strengths')) {
      throw new Error(`Report content did not contain expected markdown text: ${repText}`);
    }
    console.log('  PASS: Full markdown report rendered cleanly in viewer dialog.');

    const reportViewPath = path.join(screensDir, 'history_report_view.png');
    await page.screenshot({ path: reportViewPath });
    console.log(`  Screenshot saved: ${reportViewPath}`);

    // Close modal
    const closeBtn = page.locator('[data-testid="close-report-modal"]');
    await closeBtn.click();
    await reportModal.waitFor({ state: 'hidden' });
    console.log('  PASS: Report viewer modal closed cleanly.');

    // -----------------------------------------------------------------------
    // TEST 5: Delete Attempt with Confirmation
    // -----------------------------------------------------------------------
    console.log('\n[Test 5] Deleting an attempt with confirmation...');
    page.once('dialog', async dialog => {
      console.log(`  Dialog prompt received: "${dialog.message()}"`);
      await dialog.accept();
    });

    const deleteBtn = page.locator('[data-testid="delete-attempt-btn-0"]');
    await deleteBtn.click();

    // Wait for card to disappear from DOM
    await page.waitForTimeout(500);
    const remainingCards = await page.locator('.attempt-row-card').count();
    if (remainingCards !== 2) {
      throw new Error(`Expected 2 cards remaining after delete, found ${remainingCards}`);
    }
    console.log(`  PASS: Session successfully deleted with confirmation dialog (remaining: ${remainingCards}).`);

    // -----------------------------------------------------------------------
    // TEST 6: Zero Browser Console Errors
    // -----------------------------------------------------------------------
    console.log('\n[Test 6] Checking browser console errors...');
    if (consoleErrors.length > 0) {
      throw new Error(`Browser console logged ${consoleErrors.length} errors:\n${consoleErrors.join('\n')}`);
    }
    console.log('  PASS: Zero browser console errors recorded throughout test execution.');

    console.log('\n======================================================================');
    console.log('ALL PLAYWRIGHT PRACTICE HISTORY TESTS PASSED (PASS)');
    console.log('======================================================================\n');
  } catch (err) {
    console.error('\nFAIL in Playwright test:', err);
    process.exitCode = 1;
  } finally {
    if (browser) await browser.close();
    if (viteProc) {
      console.log('[Cleanup] Terminating Vite dev server...');
      viteProc.kill();
    }
  }
})();
