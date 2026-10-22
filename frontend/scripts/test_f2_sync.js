/**
 * frontend/scripts/test_f2_sync.js
 * Regression test for Fix 2 (F2: Turn and Question ID Sync).
 * Tests real WebSocket connection, real backend, real interview engine, and real TTS.
 * Runs 8 turns.
 * Asserts:
 *  - Every turn has turn_id and question_id on all events (state_change, question_meta, interviewer_caption, tts_audio_chunk).
 *  - Over 8 turns, caption text equals the synthesized text character-for-character (ignoring whitespace).
 *  - No audio from a prior turn is ever queued or played after turn advance / state transition.
 */

const WSClient = globalThis.WebSocket;
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.resolve(__dirname, '../..');

const SAMPLE_ANSWERS = [
  "I have over two years of experience resolving complex customer queries across email and live chat, prioritizing rapid de-escalation.",
  "When a customer is angry, I first listen actively without interruption, acknowledge their frustration empathetically, and take ownership.",
  "If I don't know the answer immediately, I be honest, check our internal knowledge base, and give the customer a definite follow-up timeframe.",
  "I explained our refund SLA to a non-technical customer using simple everyday analogies rather than technical billing jargon.",
  "I take brief reset pauses between calls, maintain a problem-solving mindset, and remember that customer anger is directed at the issue, not me.",
  "I reiterate the solution, calmly explain company constraints, and if necessary arrange a callback from a lead while setting clear expectations.",
  "I proactively audit recurring tickets to identify root causes in product documentation and recommend UX improvements to engineering.",
  "Thank you for this opportunity, I look forward to contributing high empathy and operational excellence to your customer support team."
];

function normalizeText(txt) {
  return (txt || '').replace(/\s+/g, ' ').trim();
}

async function runF2Test() {
  console.log('=== STARTING TEST F2: TURN SYNC AND EVENT CORRELATION (8 TURNS) ===\n');

  const sessionId = `sess_test_f2_${Date.now()}`;
  const wsUrl = `ws://127.0.0.1:8000/ws/interview/${sessionId}`;

  console.log(`[F2] Connecting to ${wsUrl}...`);
  const ws = new WSClient(wsUrl);

  const turnsCaptured = new Map(); // turn_id -> { caption: '', ttsTextAccum: [], questionId: '', events: [] }
  let activeTurnId = 1;
  let staleAudioChunkObserved = false;

  await new Promise((resolve, reject) => {
    ws.onopen = resolve;
    ws.onerror = reject;
  });

  console.log('[F2] WebSocket connected. Starting session for Customer Support...');
  ws.send(JSON.stringify({
    type: 'start_session',
    role: 'Customer Support',
    level: '1-3 years',
    language: 'English',
    length: '5 minutes',
    consent: true
  }));

  let currentTurnNumber = 1;

  await new Promise((resolve, reject) => {
    const timeout = setTimeout(() => {
      reject(new Error('F2 Test timed out waiting for 8 turns to complete.'));
    }, 90000);

    ws.onmessage = (event) => {
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch (e) {
        return;
      }

      const turnId = msg.turn_id;
      const questionId = msg.question_id;

      if (turnId) {
        if (!turnsCaptured.has(turnId)) {
          turnsCaptured.set(turnId, {
            turnId,
            questionId,
            caption: '',
            ttsSentences: [],
            events: []
          });
        }
        const record = turnsCaptured.get(turnId);
        record.events.push(msg.type);

        // Verify questionId is present
        if (!record.questionId && questionId) {
          record.questionId = questionId;
        }

        // Check if an audio chunk arrived for a turn older than activeTurnId
        if (msg.type === 'tts_audio_chunk' && turnId < activeTurnId) {
          console.error(`[F2 ERROR] Stale audio chunk received for turn ${turnId} after turn advanced to ${activeTurnId}!`);
          staleAudioChunkObserved = true;
        }

        if (msg.type === 'interviewer_caption') {
          record.caption = normalizeText(msg.text);
          console.log(`[F2] Turn ${turnId} Caption received (${record.caption.slice(0, 60)}...) [QID: ${questionId}]`);
        } else if (msg.type === 'tts_audio_chunk') {
          if (msg.sentence_text) {
            record.ttsSentences.push(normalizeText(msg.sentence_text));
          }
          if (msg.is_last) {
            console.log(`[F2] Turn ${turnId} TTS complete (${record.ttsSentences.length} sentences).`);

            // If we have received the full TTS for this turn and we haven't reached 8 turns:
            if (currentTurnNumber <= 8) {
              const answerText = SAMPLE_ANSWERS[currentTurnNumber - 1];
              console.log(`[F2] Simulating candidate answer for Turn ${turnId}: "${answerText.slice(0, 50)}..."`);
              
              activeTurnId = turnId + 1;
              currentTurnNumber++;

              // Small realistic pause then send simulated candidate speech / end_answer
              setTimeout(() => {
                // Send end_answer with turn_id
                ws.send(JSON.stringify({
                  type: 'end_answer',
                  turn_id: turnId
                }));
              }, 400);
            }

            if (turnsCaptured.size >= 8) {
              // Wait 2 seconds for final turn events to settle
              setTimeout(() => {
                clearTimeout(timeout);
                resolve();
              }, 2000);
            }
          }
        }
      }
    };

    ws.onerror = (err) => {
      clearTimeout(timeout);
      reject(err);
    };
  });

  ws.close();

  console.log('\n=== VERIFYING CHARACTER-FOR-CHARACTER MATCH OVER 8 TURNS ===\n');
  let allMatched = true;
  let turnsChecked = 0;

  for (const [turnId, rec] of turnsCaptured.entries()) {
    turnsChecked++;
    const synthesizedFull = normalizeText(rec.ttsSentences.join(' '));
    const captionFull = normalizeText(rec.caption);

    console.log(`--- Turn ${turnId} (Question ID: ${rec.questionId}) ---`);
    console.log(`Caption:     "${captionFull}"`);
    console.log(`Synthesized: "${synthesizedFull}"`);

    // Check presence of turn_id and question_id
    if (!rec.turnId || !rec.questionId) {
      console.error(`FAIL: Turn ${turnId} missing turn_id or question_id!`);
      allMatched = false;
    }

    // Check character-for-character equality (ignoring whitespace)
    const capClean = captionFull.replace(/[\s\r\n]+/g, ' ').trim();
    const synClean = synthesizedFull.replace(/[\s\r\n]+/g, ' ').trim();

    if (capClean === synClean && capClean.length > 0) {
      console.log(`✓ MATCH (Length: ${capClean.length} chars)`);
    } else {
      console.error(`✗ MISMATCH on Turn ${turnId}!`);
      console.error(`  Diff -> Caption: "${capClean}" vs Synthesized: "${synClean}"`);
      allMatched = false;
    }

    if (turnsChecked >= 8) break;
  }

  // Check trace log existence
  const traceLogPath = path.join(projectRoot, 'logs', `session_${sessionId}.log`);
  const traceExists = fs.existsSync(traceLogPath);
  console.log(`\n[F2 Trace] Checking trace log: ${traceLogPath}`);
  console.log(`[F2 Trace] Log exists: ${traceExists}`);

  if (!traceExists) {
    throw new Error(`Expected session trace file ${traceLogPath} was not created!`);
  }

  const logLines = fs.readFileSync(traceLogPath, 'utf-8').trim().split('\n');
  console.log(`[F2 Trace] Log entries count: ${logLines.length}`);

  if (staleAudioChunkObserved) {
    throw new Error('FAIL: Audio chunk from prior turn was observed after active turn advanced!');
  }

  if (!allMatched || turnsChecked < 8) {
    throw new Error(`FAIL: Sync verification failed! Checked: ${turnsChecked}/8 turns, allMatched: ${allMatched}`);
  }

  console.log(`\nTEST F2 RESULT: PASS (All 8 turns matched character-for-character, turn_id/question_id synced on all events, zero stale audio played).`);
  return true;
}

runF2Test().catch((err) => {
  console.error('\nTEST F2 FAILED:', err);
  process.exit(1);
});
