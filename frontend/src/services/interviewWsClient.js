/**
 * Interview WebSocket Client
 * Implements the full client-side protocol documented in docs/protocol.md.
 * Manages WebSocket connection, message dispatching, state mapping, reconnection,
 * and calm error/rate-limit handling.
 */

import { INTERVIEW_STATES, validateStateTransition } from '../interviewState';

export function mapServerStateToUi(serverState) {
  if (!serverState) return INTERVIEW_STATES.IDLE;
  const upper = serverState.toUpperCase();
  if (INTERVIEW_STATES[upper]) {
    return INTERVIEW_STATES[upper];
  }
  return INTERVIEW_STATES.IDLE;
}

export class InterviewWsClient {
  constructor(options = {}) {
    this.ws = null;
    this.sessionId = null;
    this.baseUrl = options.baseUrl || 'ws://localhost:8000';
    this.maxReconnectAttempts = options.maxReconnectAttempts || 5;
    this.reconnectAttempt = 0;
    this.reconnectTimer = null;
    this.isExplicitlyClosed = false;
    this.queuedChunks = [];
    this.events = [];
    this.latencies = [];
    this.pendingTurnMetrics = null;
    if (typeof window !== 'undefined') {
      window.__interviewServerEvents = this.events;
      window.__interviewLatencies = this.latencies;
    }

    // Callbacks
    this.onStateChange = options.onStateChange || (() => {});
    this.onQuestionMeta = options.onQuestionMeta || (() => {});
    this.onInterviewerCaption = options.onInterviewerCaption || (() => {});
    this.onCandidateCaption = options.onCandidateCaption || (() => {});
    this.onTTSAudioChunk = options.onTTSAudioChunk || (() => {});
    this.onReportReady = options.onReportReady || (() => {});
    this.onEosConfirmed = options.onEosConfirmed || (() => {});
    this.onDataDeleted = options.onDataDeleted || (() => {});
    this.onError = options.onError || (() => {});
    this.onWaitNotice = options.onWaitNotice || (() => {});
    this.onConnectionChange = options.onConnectionChange || (() => {});
    this.onVadPause = options.onVadPause || (() => {});
    this.onVadResume = options.onVadResume || (() => {});
  }

  connect(sessionId, customWsUrl = null) {
    if (this.ws && (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING)) {
      return;
    }

    this.sessionId = sessionId;
    this.isExplicitlyClosed = false;
    let url = customWsUrl || this.baseUrl;
    if (!url.includes('/ws/interview/')) {
      url = `${url.replace(/\/$/, '')}/ws/interview/${sessionId}`;
    }

    this.onConnectionChange({ status: 'connecting', attempt: this.reconnectAttempt });

    try {
      this.ws = new WebSocket(url);
    } catch (err) {
      console.error('[WS Error] Failed to create WebSocket:', err);
      this._handleCloseOrError(err);
      return;
    }

    this.ws.onopen = () => {
      this.reconnectAttempt = 0;
      this.onConnectionChange({ status: 'connected', attempt: 0 });
      this.onWaitNotice(null); // Clear any wait notice

      // Flush queued binary or text chunks
      while (this.queuedChunks.length > 0) {
        const item = this.queuedChunks.shift();
        this.sendRaw(item);
      }
    };

    this.ws.onmessage = (event) => {
      this._handleMessage(event.data);
    };

    this.ws.onerror = (err) => {
      console.warn('[WS] WebSocket error observed:', err);
      this.onError({ code: 'WS_ERROR', message: 'WebSocket network error.' });
    };

    this.ws.onclose = (event) => {
      this._handleCloseOrError(event);
    };
  }

  _handleCloseOrError(event) {
    if (this.isExplicitlyClosed) {
      this.onConnectionChange({ status: 'disconnected', attempt: 0 });
      return;
    }

    this.onConnectionChange({ status: 'reconnecting', attempt: this.reconnectAttempt + 1 });

    if (this.reconnectAttempt < this.maxReconnectAttempts) {
      const delay = Math.min(1000 * Math.pow(2, this.reconnectAttempt), 10000);
      this.reconnectAttempt++;
      console.info(`[WS] Reconnecting in ${delay}ms (attempt ${this.reconnectAttempt}/${this.maxReconnectAttempts})...`);
      
      this.onWaitNotice({
        message: 'Reconnecting to interview server... please hold on.',
        canRetry: true
      });

      this.reconnectTimer = setTimeout(() => {
        if (!this.isExplicitlyClosed && this.sessionId) {
          this.connect(this.sessionId);
        }
      }, delay);
    } else {
      this.onConnectionChange({ status: 'failed', attempt: this.reconnectAttempt });
      this.onStateChange(INTERVIEW_STATES.ERROR);
      this.onError({
        code: 'CONNECTION_LOST',
        message: 'Unable to reach the interview server. Please check your network connection and reload.'
      });
    }
  }

  _handleMessage(rawData) {
    let payload;
    try {
      payload = JSON.parse(rawData);
    } catch (e) {
      console.warn('[WS] Received non-JSON frame:', rawData);
      return;
    }

    const now = performance.now();
    this.events.push({ ...payload, receivedAt: Date.now() });
    if (payload.turn_id !== undefined) this.turnId = payload.turn_id;
    if (payload.question_id !== undefined) this.questionId = payload.question_id;

    if (payload.type === 'tts_audio_chunk') {
      if (this.pendingTurnMetrics) {
        const sText = (payload.sentence_text || '').trim();
        const isAck = Boolean(payload.is_ack);

        if (isAck) {
          if (!this.pendingTurnMetrics.ackTime) {
            this.pendingTurnMetrics.ackTime = now;
            this.pendingTurnMetrics.ackLatency = Number(((now - this.pendingTurnMetrics.tDone) / 1000.0).toFixed(3));
            this.pendingTurnMetrics.ackText = sText;
          }
        } else {
          if (!this.pendingTurnMetrics.headlineTime) {
            this.pendingTurnMetrics.headlineTime = now;
            this.pendingTurnMetrics.headlineLatency = Number(((now - this.pendingTurnMetrics.tDone) / 1000.0).toFixed(3));
            this.pendingTurnMetrics.headlineText = sText;
            try {
              this.sendJson({
                type: 'client_turn_metrics',
                turn_id: payload.turn_id,
                t_first_audio_scheduled: Number(now.toFixed(2)),
                headline_latency: this.pendingTurnMetrics.headlineLatency
              });
            } catch (e) {
              // ignore
            }
          }
        }
      }
    }

    if (payload.type === 'state_change' && payload.state === 'thinking') {
      if (!this.pendingTurnMetrics) {
        // VAD triggered turn end on the server after silence wait (default 4.0s)
        const waitMs = (this.endOfSpeechSilenceS || 4.0) * 1000;
        const measuredLastVoiced = (typeof window !== 'undefined' && window.__lastVoicedFrameTime) ? window.__lastVoicedFrameTime : (now - waitMs);
        this.pendingTurnMetrics = {
          turnId: payload.turn_id,
          tDone: now,
          mode: 'vad_end',
          lastVoicedFrameTime: measuredLastVoiced,
          vadWaitMs: now - measuredLastVoiced,
          ackTime: null,
          ackLatency: null,
          ackPhysicalTime: null,
          ackPhysicalLatency: null,
          ackText: null,
          headlineTime: null,
          headlineLatency: null,
          headlinePhysicalTime: null,
          headlinePhysicalLatency: null,
          headlineText: null
        };
      }
    }

    if (payload.type === 'state_change' && payload.state === 'listening') {
      if (this.pendingTurnMetrics) {
        this.latencies.push({ ...this.pendingTurnMetrics });
        this.pendingTurnMetrics = null;
      }
    }

    const { type } = payload;

    switch (type) {
      case 'state_change': {
        const uiState = mapServerStateToUi(payload.state);
        this.onStateChange(uiState, {
          turnId: payload.turn_id,
          questionId: payload.question_id,
          rawState: payload.state
        });
        break;
      }
      case 'question_meta': {
        this.lastQuestionMeta = payload;
        this.onQuestionMeta({
          turnId: payload.turn_id,
          questionId: payload.question_id,
          questionNo: payload.question_no,
          totalQuestions: payload.total_questions,
          difficulty: payload.difficulty,
          isFollowup: !!payload.is_followup,
          gracePeriodS: payload.grace_period_s || (payload.is_followup ? 5.0 : 0.0),
          bankSource: payload.bank_source || 'generated'
        });
        break;
      }
      case 'interviewer_caption': {
        this.onInterviewerCaption({
          turnId: payload.turn_id,
          questionId: payload.question_id,
          text: payload.text || '',
          final: !!payload.final
        });
        break;
      }
      case 'candidate_caption': {
        this.onCandidateCaption({
          turnId: payload.turn_id,
          questionId: payload.question_id,
          text: payload.text || '',
          final: !!payload.final
        });
        break;
      }
      case 'tts_audio_chunk': {
        this.onTTSAudioChunk({
          turnId: payload.turn_id,
          questionId: payload.question_id,
          voice: payload.voice,
          audioBase64: payload.audio_base64,
          sentenceIdx: payload.sentence_idx,
          sentenceText: payload.sentence_text,
          isAck: Boolean(payload.is_ack),
          isLast: !!payload.is_last
        });
        break;
      }
      case 'report_ready': {
        this.onReportReady({
          sessionId: payload.session_id,
          reportPath: payload.report_path,
          scores: payload.scores || {},
          scores10: payload.scores_10 || {},
          coverageSummary: payload.coverage_summary,
          scoredTurnsCount: payload.scored_turns_count,
          answeredCount: payload.answered_count,
          totalPlannedQuestions: payload.total_planned_questions,
          answeredAverage10: payload.answered_average_10,
          calculationExplanation: payload.calculation_explanation,
          turnsSummary: payload.turns_summary || [],
          strengths: payload.strengths || [],
          improvements: payload.improvements || [],
          languageCoaching: payload.language_coaching || []
        });
        break;
      }
      case 'eos_confirmed': {
        if (this.onEosConfirmed) {
          this.onEosConfirmed(payload);
        }
        break;
      }
      case 'data_deleted': {
        this.onDataDeleted(payload.details || {});
        break;
      }
      case 'vad_pause': {
        this.onVadPause({
          turnId: payload.turn_id,
          hint: payload.hint || 'Still listening... press Done to continue now'
        });
        break;
      }
      case 'vad_resume': {
        this.onVadResume({
          turnId: payload.turn_id
        });
        break;
      }
      case 'wait_notice':
      case 'rate_limit': {
        // Calm wait message without crashing
        this.onWaitNotice({
          message: payload.message || 'AI evaluator is finalizing analysis... please wait a moment.',
          retryIn: payload.retry_in_s || 5
        });
        break;
      }
      case 'error': {
        if (payload.code === 'RATE_LIMIT' || payload.code === 'RATE_LIMIT_WAIT') {
          this.onWaitNotice({
            message: payload.message || 'AI model rate limit reached. Waiting for next token window...',
            retryIn: payload.retry_in_s || 5
          });
        } else if (payload.code === 'CONSENT_REQUIRED') {
          this.onStateChange(INTERVIEW_STATES.ERROR);
          this.onError({
            code: 'CONSENT_REQUIRED',
            message: 'Candidate consent is required to start the interview session.'
          });
        } else {
          this.onError({
            code: payload.code || 'SERVER_ERROR',
            message: payload.message || 'An error occurred during turn processing.'
          });
        }
        break;
      }
      default:
        console.info('[WS] Unhandled message type:', type, payload);
    }
  }

  sendJson(obj) {
    const raw = JSON.stringify(obj);
    this.sendRaw(raw);
  }

  sendRaw(data) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(data);
    } else {
      this.queuedChunks.push(data);
    }
  }

  startSession(options = {}) {
    this.sendJson({
      type: 'start_session',
      role: options.role || 'Software Developer',
      level: options.level || '1-3 years',
      difficulty: options.difficulty || 'adaptive',
      language: options.language || 'English',
      length: options.length || '5 minutes',
      resume: options.resume || '',
      jd: options.jd || '',
      voice: options.voice || undefined,
      consent: !!options.consent,
      device_id: options.device_id || (typeof window !== 'undefined' && window.localStorage?.getItem('ai_interviewer_device_id')) || undefined,
      total_main_questions: options.total_main_questions
    });
  }

  sendAudioChunk(pcm16ArrayBufferOrBase64) {
    if (typeof pcm16ArrayBufferOrBase64 === 'string') {
      this.sendJson({
        type: 'audio_chunk',
        data: pcm16ArrayBufferOrBase64
      });
    } else {
      this.sendRaw(pcm16ArrayBufferOrBase64);
    }
  }

  sendInterrupt() {
    this.sendJson({ type: 'interrupt' });
  }

  sendEndAnswer(turnId = null, extra = {}) {
    const tDone = performance.now();
    this.lastCompletedTurnMode = extra.mode || 'done_button';
    this.pendingTurnMetrics = {
      turnId,
      tDone,
      mode: extra.mode || 'done_button',
      lastVoicedFrameTime: extra.lastVoicedFrameTime || tDone,
      vadWaitMs: extra.vadWaitMs || 0,
      ackTime: null,
      ackLatency: null,
      ackPhysicalTime: null,
      ackPhysicalLatency: null,
      ackText: null,
      headlineTime: null,
      headlineLatency: null,
      headlinePhysicalTime: null,
      headlinePhysicalLatency: null,
      headlineText: null
    };
    this.sendJson({ type: 'end_answer', turn_id: turnId });
  }

  recordAudioStart({ turnId, sentenceIdx, isAck, physicalStartTime }) {
    if (!this.pendingTurnMetrics) return;
    const now = physicalStartTime || performance.now();
    if (isAck) {
      if (!this.pendingTurnMetrics.ackPhysicalTime) {
        this.pendingTurnMetrics.ackPhysicalTime = now;
        this.pendingTurnMetrics.ackPhysicalLatency = Number(((now - this.pendingTurnMetrics.tDone) / 1000.0).toFixed(3));
      }
    } else {
      if (!this.pendingTurnMetrics.headlinePhysicalTime) {
        this.pendingTurnMetrics.headlinePhysicalTime = now;
        this.pendingTurnMetrics.headlinePhysicalLatency = Number(((now - this.pendingTurnMetrics.tDone) / 1000.0).toFixed(3));
      }
    }
  }

  sendEndInterview() {
    this.sendJson({ type: 'end_interview' });
  }

  sendDeleteData() {
    this.sendJson({ type: 'delete-my-data' });
  }

  disconnect() {
    this.isExplicitlyClosed = true;
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.ws) {
      try {
        this.ws.close();
      } catch (e) {}
      this.ws = null;
    }
    this.queuedChunks = [];
    this.events = [];
    this.latencies = [];
    this.pendingTurnMetrics = null;
    if (typeof window !== 'undefined') {
      window.__interviewServerEvents = this.events;
      window.__interviewLatencies = this.latencies;
    }
  }
}
