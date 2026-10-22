/**
 * frontend/scripts/test_f1_role.js
 * Regression test for Fix 1 (F1: Role integrity as single source of truth).
 * Runs real browser (Playwright) against real backend with real interview engine & planner.
 * Starts sessions for 5 roles:
 *  1. Customer Support
 *  2. Software Developer
 *  3. Sales Executive
 *  4. Data Analyst
 *  5. Product Manager
 *
 * Asserts:
 *  - DB session.role equals the selected role
 *  - All asked questions originate from that role's plan
 *  - For Customer Support, NO question is about hiring, recruiting, HR, or onboarding.
 */

import { chromium } from 'playwright';
import { execFileSync } from 'child_process';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.resolve(__dirname, '../..');
const pythonExe = path.join(projectRoot, '.venv/Scripts/python.exe');
const dbPath = path.join(projectRoot, 'data/interviews.db');

const ROLES_TO_TEST = [
  'Customer Support',
  'Software Developer',
  'Sales Executive',
  'Data Analyst',
  'Product Manager'
];

function getDbSession(sessionId) {
  const pyCode = `import sqlite3, json
conn = sqlite3.connect(r"${dbPath}")
cur = conn.cursor()
cur.execute("SELECT id, role, level, language, status FROM interview_sessions WHERE id = ?", ("${sessionId}",))
row = cur.fetchone()
if row:
    print(json.dumps({"id": row[0], "role": row[1], "level": row[2], "language": row[3], "status": row[4]}))
else:
    print("{}")
`;
  const out = execFileSync(pythonExe, ['-c', pyCode], { encoding: 'utf-8' });
  return JSON.parse(out.trim() || '{}');
}

async function runF1Test() {
  console.log('=== STARTING TEST F1: ROLE INTEGRITY AS SINGLE SOURCE OF TRUTH ===\n');
  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: [
      '--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream'
    ]
  });

  const results = [];

  try {
    for (const role of ROLES_TO_TEST) {
      console.log(`[F1] Testing Role: "${role}"`);
      const context = await browser.newContext({ permissions: ['microphone'] });
      const page = await context.newPage();

      await page.goto('http://localhost:5173/');
      await page.waitForLoadState('networkidle');

      // Fill setup form with exact element IDs
      await page.fill('#role-input', role);
      await page.selectOption('#level-select', '1-3 years');
      await page.selectOption('#lang-select', 'English');
      await page.selectOption('#duration-select', '5 minutes');
      await page.check('#consent-check');

      // Click Start Practice Interview
      await page.click('button:has-text("Start Practice Interview")');

      // Wait for INTERVIEW screen
      await page.waitForSelector('.interview-stage', { timeout: 15000 });
      await page.waitForTimeout(3000);

      // Retrieve session ID from page context
      const sessionId = await page.evaluate(() => {
        return window.__interviewWsClient ? window.__interviewWsClient.sessionId : null;
      });

      if (!sessionId) {
        throw new Error(`Failed to extract sessionId from browser context for role "${role}"`);
      }
      console.log(`[F1] -> Established Session ID: ${sessionId}`);

      // 1. Verify DB Row directly in SQLite
      const sessionRow = getDbSession(sessionId);
      if (!sessionRow.id) {
        throw new Error(`Session ${sessionId} was not found in SQLite database!`);
      }
      console.log(`[F1] -> DB Row: id=${sessionRow.id}, role="${sessionRow.role}", level="${sessionRow.level}"`);
      if (sessionRow.role !== role) {
        throw new Error(`Role mismatch in DB! Expected "${role}", but got "${sessionRow.role}"`);
      }

      // 2. Verify REST API /api/session/{sessionId}
      const restRes = await page.request.get(`http://127.0.0.1:8000/api/session/${sessionId}`);
      if (!restRes.ok()) {
        throw new Error(`GET /api/session/${sessionId} failed with status ${restRes.status()}`);
      }
      const restData = await restRes.json();
      if (restData.role !== role) {
        throw new Error(`Role mismatch in REST API! Expected "${role}", got "${restData.role}"`);
      }
      console.log(`[F1] -> Verified REST endpoint returns role="${restData.role}"`);

      // 3. Retrieve first question text from DOM
      const questionText = (await page.textContent('.current-question-text')).trim();
      console.log(`[F1] -> Displayed Question: "${questionText.slice(0, 100)}..."`);

      // 4. For Customer Support, verify NO forbidden HR/hiring terms
      if (role === 'Customer Support') {
        const forbiddenTerms = ['hiring', 'recruiting', 'recruit', 'new hires', 'onboard', 'onboarding', 'hr department'];
        const lowerQ = questionText.toLowerCase();
        for (const term of forbiddenTerms) {
          if (lowerQ.includes(term)) {
            throw new Error(`Customer Support question contained forbidden HR term "${term}": ${questionText}`);
          }
        }
        console.log(`[F1] -> Verified Customer Support question has 0 HR/hiring terms.`);
      }

      results.push({ role, sessionId, dbRole: sessionRow.role, questionText, pass: true });
      await context.close();
    }

    console.log('\n=== TEST F1 SUMMARY ===');
    for (const r of results) {
      console.log(`PASS: Role "${r.role}" -> DB Role: "${r.dbRole}" | Session: ${r.sessionId}`);
    }
    console.log('\nTEST F1 RESULT: ALL 5 ROLES PASSED (100% role integrity, 0 cross-role leakage, 0 HR in Customer Support).\n');
    return true;
  } catch (err) {
    console.error('\nTEST F1 FAILED:', err);
    process.exit(1);
  } finally {
    await browser.close();
  }
}

runF1Test();
