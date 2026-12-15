import React, { useState, useEffect, useRef, useCallback } from 'react';
import VoiceVisualizer from './VoiceVisualizer';
import {
  INTERVIEW_STATES,
  STATE_METADATA,
  validateStateTransition
} from './interviewState';
import { getQuestionsForInterview } from './questionBank';
import { InterviewWsClient } from './services/interviewWsClient';
import { AudioRecorder } from './services/audioRecorder';
import { AudioPlayer } from './services/audioPlayer';
import PracticeHistoryView, { getDeviceId } from './PracticeHistoryView';
import LoginView from './LoginView';
import DashboardView from './DashboardView';
import ResumeUploadView from './ResumeUploadView';

const AVAILABLE_VOICES = [
  { id: 'af_heart', label: 'Heart (Default, Kokoro)', engine: 'kokoro' },
  { id: 'en-IN-NeerjaNeural', label: 'Neerja (Female, Indian English)', engine: 'edge' },
  { id: 'en-IN-PrabhatNeural', label: 'Prabhat (Male, Indian English)', engine: 'edge' },
  { id: 'en-IN-NeerjaExpressiveNeural', label: 'Neerja Expressive (Female, Indian English)', engine: 'edge' }
];

const IS_LOCAL = typeof window !== 'undefined' && (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1');
const API_BASE = import.meta.env.VITE_API_URL || (IS_LOCAL ? 'http://localhost:8000' : 'https://mockmitra-backend.onrender.com');
const WS_BASE = import.meta.env.VITE_WS_URL || (IS_LOCAL ? 'ws://localhost:8000' : 'wss://mockmitra-backend.onrender.com');

const DIFFICULTY_MODES = [
  {
    id: 'adaptive',
    label: 'Adaptive',
    helperText: 'Dynamically adapts question difficulty based on candidate responses.'
  },
  {
    id: 'easy',
    label: 'Easy',
    helperText: 'Pins all main questions to foundational / fresher level concepts.'
  },
  {
    id: 'standard',
    label: 'Standard',
    helperText: 'Pins all main questions to intermediate (1-3 years) industry problems.'
  },
  {
    id: 'challenging',
    label: 'Challenging',
    helperText: 'Pins all main questions to advanced / senior architectural scenarios.'
  }
];

const ROLES = [
  { id: 'accountant',        label: 'Accountant',        emoji: '💼' },
  { id: 'software_engineer', label: 'Software Developer', emoji: '💻' },
  { id: 'data_analyst',      label: 'Data Analyst',       emoji: '📊' },
  { id: 'product_manager',   label: 'Product Manager',    emoji: '🎯' },
  { id: 'hr_manager',        label: 'HR Manager',         emoji: '👥' },
  { id: 'marketing',         label: 'Marketing',          emoji: '📢' },
  { id: 'sales_executive',   label: 'Sales Executive',    emoji: '💰' },
  { id: 'operations',        label: 'Operations',         emoji: '⚙️' },
  { id: 'finance',           label: 'Finance',            emoji: '📈' },
  { id: 'business_analyst',  label: 'Business Analyst',   emoji: '🔍' },
  { id: 'customer_support',  label: 'Customer Support',   emoji: '🎧' },
];

export default function App() {
  // Navigation / Screen state: 'START' | 'INTERVIEW' | 'END'
  const [screen, setScreen] = useState('ROLE_SELECT');

  useEffect(() => {
    if (screen === 'END' || screen === 'REPORT') {
      setIsEndingInterview(false);
    }
  }, [screen]);
  const [authToken, setAuthToken] = useState(() => {
    try {
      return localStorage.getItem('auth_token') || null;
    } catch {
      return null;
    }
  });
  const [isPersonalized, setIsPersonalized] = useState(false);
  const [currentUser, setCurrentUser] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem('user_info')) || null;
    } catch {
      return null;
    }
  });

  // Verify auth token on initial load
  useEffect(() => {
    if (authToken) {
      fetch('/auth/me', {
        headers: { 'Authorization': `Bearer ${authToken}` }
      })
        .then(res => {
          if (res.ok) return res.json();
          throw new Error('Invalid token');
        })
        .then(userData => {
          setCurrentUser(userData);
          localStorage.setItem('user_info', JSON.stringify(userData));
        })
        .catch(() => {
          setAuthToken(null);
          setCurrentUser(null);
          localStorage.removeItem('auth_token');
          localStorage.removeItem('user_info');
        });
    }
  }, [authToken]);

  const handleLogout = async () => {
    try {
      await fetch('/auth/logout', { method: 'POST' });
    } catch {}
    setAuthToken(null);
    setCurrentUser(null);
    localStorage.removeItem('auth_token');
    localStorage.removeItem('user_info');
    setScreen('ROLE_SELECT');
  };

  // Setup form choices
  const [role, setRole] = useState('Sales Executive');
  const [selectedRole, setSelectedRole] = useState('sales_executive');
  const [selectedDifficulty, setSelectedDifficulty] = useState('standard');
  const [level, setLevel] = useState('1-3 years');
  const [language, setLanguage] = useState(() => {
    try {
      return localStorage.getItem('interview_language') || 'English';
    } catch (e) {
      return 'English';
    }
  });

  const handleSelectLanguage = (lang) => {
    setLanguage(lang);
    try {
      localStorage.setItem('interview_language', lang);
    } catch (e) {}
  };

  const isHinglish = language.toLowerCase() === 'hinglish' || language.toLowerCase() === 'hi';
  const [duration, setDuration] = useState('10 minutes');
  const [difficultyMode, setDifficultyMode] = useState('adaptive');
  const [hasConsented, setHasConsented] = useState(false);
  const [jobDescription, setJobDescription] = useState('');
  const [resumeText, setResumeText] = useState('');
  const [isPersonaliseOpen, setIsPersonaliseOpen] = useState(false);
  const [selectedVoice, setSelectedVoice] = useState(() => {
    try {
      return localStorage.getItem('ai_interviewer_selected_voice') || 'af_heart';
    } catch {
      return 'af_heart';
    }
  });
  const [previewPlaying, setPreviewPlaying] = useState(false);
  const previewAudioRef = useRef(null);

  const handlePreviewVoice = (voiceId) => {
    if (previewAudioRef.current) {
      previewAudioRef.current.pause();
      previewAudioRef.current = null;
    }
    const targetVoice = voiceId || selectedVoice;
    const audio = new Audio(`/tts/preview/${targetVoice}`);
    previewAudioRef.current = audio;
    setPreviewPlaying(targetVoice);
    audio.onended = () => setPreviewPlaying(false);
    audio.onerror = () => {
      const fallbackAudio = new Audio(`${API_BASE}/tts/preview/${targetVoice}`);
      previewAudioRef.current = fallbackAudio;
      fallbackAudio.onended = () => setPreviewPlaying(false);
      fallbackAudio.onerror = () => setPreviewPlaying(false);
      fallbackAudio.play().catch(() => setPreviewPlaying(false));
    };
    audio.play().catch(() => setPreviewPlaying(false));
  };

  const handleSelectVoice = (vId) => {
    setSelectedVoice(vId);
    try {
      localStorage.setItem('ai_interviewer_selected_voice', vId);
    } catch {}
  };
  const [supportedRoles, setSupportedRoles] = useState([
    { name: 'Software Developer', isDraft: false },
    { name: 'Sales Executive', isDraft: false },
    { name: 'Customer Support', isDraft: false },
    { name: 'Bank PO', isDraft: true },
    { name: 'Staff Nurse', isDraft: true },
    { name: 'Teacher', isDraft: true }
  ]);

  useEffect(() => {
    const fetchRoles = async () => {
      try {
        const res = await fetch('/roles');
        if (res.ok) {
          const data = await res.json();
          if (data && data.roles && Array.isArray(data.roles)) {
            setSupportedRoles(data.roles.map(r => ({ name: r.display_name, isDraft: Boolean(r.is_draft || r.status === 'draft') })));
            return;
          }
        }
      } catch {}
      try {
        const res2 = await fetch(`${API_BASE}/roles`);
        if (res2.ok) {
          const data2 = await res2.json();
          if (data2 && data2.roles && Array.isArray(data2.roles)) {
            setSupportedRoles(data2.roles.map(r => r.display_name));
          }
        }
      } catch {}
    };
    fetchRoles();
  }, []);

  // WebSocket session & backend state
  const [sessionId, setSessionId] = useState('');
  const [serverTotalQuestions, setServerTotalQuestions] = useState(5);
  const [difficulty, setDifficulty] = useState(2);
  const [waitNotice, setWaitNotice] = useState(null);
  const [serverError, setServerError] = useState('');
  const [connectionStatus, setConnectionStatus] = useState('idle');
  const [evaluationReport, setEvaluationReport] = useState(null);
  const [deleteNotice, setDeleteNotice] = useState('');
  const [activeQuestionCaption, setActiveQuestionCaption] = useState('');
  const wsClientRef = useRef(null);
  const audioRecorderRef = useRef(null);
  const audioPlayerRef = useRef(null);
  const interviewStateRef = useRef(INTERVIEW_STATES.IDLE);
  const bargeInTimerRef = useRef(null);
  const activeTurnIdRef = useRef(0);
  const [reportLoading, setReportLoading] = useState(false);
  const [reportError, setReportError] = useState(null);

  // Active interview state & question management
  const [interviewState, setInterviewState] = useState(INTERVIEW_STATES.IDLE);
  const [audioLevel, setAudioLevel] = useState(0);
  const [timerSeconds, setTimerSeconds] = useState(0);

  // Question bank and active question index (1-based: 1 to totalQuestions)
  const [questionsList, setQuestionsList] = useState([]);
  const isDebugMode = typeof window !== 'undefined' && (
    window.location.search.includes('debug=1') ||
    window.location.search.includes('test_mode=1') ||
    window.location.search.includes('test_questions=') ||
    Boolean(window.__TEST_MODE__)
  );
  const [closingText, setClosingText] = useState('');
  const [questionIndex, setQuestionIndex] = useState(1);
  const [isFollowup, setIsFollowup] = useState(false);
  const [isFlashingQuestion, setIsFlashingQuestion] = useState(false);
  const [isAccepted, setIsAccepted] = useState(false);

  // Live Captions & Transcription
  const [showCaptions, setShowCaptions] = useState(true);
  const [interviewerStatus, setInterviewerStatus] = useState(
    'Ready for your answer. Tap the microphone when you are ready to speak.'
  );
  const [candidateTranscript, setCandidateTranscript] = useState('');
  const [stillListeningHint, setStillListeningHint] = useState(false);
  const [silenceCountdown, setSilenceCountdown] = useState(null);
  const [isEndingInterview, setIsEndingInterview] = useState(false);
  const countdownIntervalRef = useRef(null);
  const isFollowupRef = useRef(false);
  const crossQuestionGraceUntilRef = useRef(0);

  const startSilenceCountdown = useCallback((initialSeconds = 3) => {
    if (countdownIntervalRef.current) {
      clearInterval(countdownIntervalRef.current);
    }
    setSilenceCountdown(initialSeconds);
    countdownIntervalRef.current = setInterval(() => {
      setSilenceCountdown((prev) => {
        if (prev === null || prev <= 1) {
          clearInterval(countdownIntervalRef.current);
          countdownIntervalRef.current = null;
          return null;
        }
        return prev - 1;
      });
    }, 1000);
  }, []);

  const clearSilenceCountdown = useCallback(() => {
    if (countdownIntervalRef.current) {
      clearInterval(countdownIntervalRef.current);
      countdownIntervalRef.current = null;
    }
    setSilenceCountdown(null);
  }, []);

  useEffect(() => {
    window.__triggerVadPause = () => {
      setStillListeningHint(true);
      startSilenceCountdown(3);
    };
    window.__triggerVadResume = () => {
      clearSilenceCountdown();
      setStillListeningHint(false);
    };
    return () => {
      delete window.__triggerVadPause;
      delete window.__triggerVadResume;
      if (countdownIntervalRef.current) {
        clearInterval(countdownIntervalRef.current);
      }
    };
  }, [startSilenceCountdown, clearSilenceCountdown]);

  const [recordedTurns, setRecordedTurns] = useState([]);

  // Microphone pre-check
  const [isMicChecking, setIsMicChecking] = useState(false);
  const [micCheckLevel, setMicCheckLevel] = useState(0);
  const [micError, setMicError] = useState('');

  // Web Audio & API refs
  const micStreamRef = useRef(null);
  const audioCtxRef = useRef(null);
  const analyserRef = useRef(null);
  const meterAnimRef = useRef(null);
  const sampleAudioRef = useRef(null);
  const sourceNodeRef = useRef(null);
  const recognitionRef = useRef(null);
  const speechSynthIntervalRef = useRef(null);
  const thinkTimeoutRef = useRef(null);

  // Demo & Mock UI state check (?demo=1, ?mock_state=...)
  const isDemo = new URLSearchParams(window.location.search).get('demo') === '1';
  const mockStateParam = new URLSearchParams(window.location.search).get('mock_state') || '';
  const [mockState, setMockState] = useState(mockStateParam);
  const [isLoadingSession, setIsLoadingSession] = useState(mockStateParam === 'loading');
  const [isMicDenied, setIsMicDenied] = useState(mockStateParam === 'mic_denied');
  const [showEndConfirmation, setShowEndConfirmation] = useState(mockStateParam === 'end_confirmation');
  const [providerNotice, setProviderNotice] = useState(
    mockStateParam === 'provider_failure'
      ? 'Our AI evaluation provider is experiencing high traffic. Your interview is continuing safely with offline fallback or will retry momentarily.'
      : ''
  );
  const [demoSliderLevel, setDemoSliderLevel] = useState(0.4);
  const [demoActive, setDemoActive] = useState(false);
  const [isDemoCollapsed, setIsDemoCollapsed] = useState(false);

  const totalQuestions = serverTotalQuestions || questionsList.length || 5;
  const currentQuestionText =
    activeQuestionCaption ||
    questionsList[questionIndex - 1] ||
    'Hello! Welcome to the interview. Could you briefly summarize your background and key projects?';

  // Expose window.__setUIState for test harnesses
  useEffect(() => {
    window.__setUIState = (st) => {
      if (st === 'setup') {
        setScreen('START');
        return;
      }
      if (st === 'language_select') {
        setScreen('LANGUAGE_SELECT');
        return;
      }
      setMockState(st);
      if (st === 'loading') {
        setIsLoadingSession(true);
        setIsMicDenied(false);
        setShowEndConfirmation(false);
        setProviderNotice('');
      } else if (st === 'mic_denied') {
        setIsLoadingSession(false);
        setIsMicDenied(true);
        setShowEndConfirmation(false);
        setProviderNotice('');
      } else if (st === 'ws_disconnected') {
        setIsLoadingSession(false);
        setIsMicDenied(false);
        setShowEndConfirmation(false);
        setProviderNotice('');
        setScreen('INTERVIEW');
        setConnectionStatus('disconnected');
      } else if (st === 'provider_failure') {
        setIsLoadingSession(false);
        setIsMicDenied(false);
        setShowEndConfirmation(false);
        setScreen('INTERVIEW');
        setProviderNotice('Our AI evaluation provider is experiencing high traffic. Your interview is continuing safely with offline fallback or will retry momentarily.');
      } else if (st === 'end_confirmation') {
        setIsLoadingSession(false);
        setIsMicDenied(false);
        setScreen('INTERVIEW');
        setShowEndConfirmation(true);
        setProviderNotice('');
      } else if (st === 'report_loading') {
        setIsLoadingSession(false);
        setIsMicDenied(false);
        setShowEndConfirmation(false);
        setScreen('END');
        setReportLoading(true);
      } else if (st === 'report_empty') {
        setIsLoadingSession(false);
        setIsMicDenied(false);
        setShowEndConfirmation(false);
        setScreen('END');
        setReportLoading(false);
        setEvaluationReport(null);
      } else if (st === 'interview_listening') {
        setIsLoadingSession(false);
        setIsMicDenied(false);
        setShowEndConfirmation(false);
        setScreen('INTERVIEW');
        setInterviewState(INTERVIEW_STATES.LISTENING);
        setStillListeningHint(true);
        startSilenceCountdown(3);
      } else if (st === 'start') {
        setIsLoadingSession(false);
        setIsMicDenied(false);
        setShowEndConfirmation(false);
        setProviderNotice('');
        setScreen('ROLE_SELECT');
      } else if (st === 'report_completed') {
        setIsLoadingSession(false);
        setIsMicDenied(false);
        setShowEndConfirmation(false);
        setScreen('END');
        setReportLoading(false);
        setEvaluationReport({
          scores: { relevance: 4.2, depth_and_evidence: 4.0, structure_and_clarity: 4.1, professionalism: 4.5, overall: 84.5 },
          scores_10: { relevance: 8.0, depth_and_evidence: 7.5, structure_and_clarity: 7.8, professionalism: 8.8 },
          answered_count: 5,
          total_planned_questions: 5,
          answered_average_10: 8.0,
          scored_turns_count: 5,
          coverage_summary: 'Score based on 5 of 5 candidate responses',
          turns_summary: [
            { question: 'Could you introduce yourself and your background?', status: 'Scored', candidate_text: 'I have 2 years of experience...', score: 8.2 },
            { question: 'How do you handle system outages and prioritize tasks?', status: 'Scored', candidate_text: 'I triage based on severity...', score: 7.8 },
            { question: 'Tell me about a challenging bug you fixed.', status: 'Scored', candidate_text: 'I used tracing tools...', score: 8.5 },
            { question: 'How do you manage client expectations?', status: 'Scored', candidate_text: 'I communicate early and often...', score: 8.0 },
            { question: 'Where do you see yourself in three years?', status: 'Scored', candidate_text: 'Leading architectural design...', score: 8.8 }
          ],
          delivery_summary: [
            {
              question_number: 1,
              question_label: 'Q1',
              speech_seconds: 45.2,
              total_seconds: 48.0,
              word_count: 102,
              thinking_time_s: 2.1,
              longest_pause_s: 1.2,
              words_per_minute: 135.4,
              filler_rate: 1.8,
              pace_label: 'Good',
              duration_label: 'Good',
              pause_label: 'Normal',
              is_cross: false
            },
            {
              question_number: 2,
              question_label: 'Q2',
              speech_seconds: 18.0,
              total_seconds: 19.5,
              word_count: 52,
              thinking_time_s: 1.4,
              longest_pause_s: 0.8,
              words_per_minute: 173.3,
              filler_rate: 4.2,
              pace_label: 'Fast',
              duration_label: 'Short',
              pause_label: 'Normal',
              is_cross: false
            },
            {
              question_number: 3,
              question_label: 'Q3',
              speech_seconds: null,
              total_seconds: null,
              word_count: null,
              thinking_time_s: null,
              longest_pause_s: null,
              words_per_minute: null,
              filler_rate: null,
              pace_label: 'n/a',
              duration_label: 'n/a',
              pause_label: 'n/a',
              is_cross: false
            }
          ],
          delivery_coaching: [
            'Your pace was fast in Q2 (173 wpm); try slowing down slightly to let key points sink in.'
          ]
        });
      }
    };

    if (mockStateParam) {
      window.__setUIState(mockStateParam);
    }
  }, [mockStateParam]);

  // ---------------------------------------------------------------------------
  // Web Audio Utilities & Resource Cleanup
  // ---------------------------------------------------------------------------

  const stopAllAudioResources = () => {
    if (meterAnimRef.current) {
      cancelAnimationFrame(meterAnimRef.current);
      meterAnimRef.current = null;
    }
    if (speechSynthIntervalRef.current) {
      clearInterval(speechSynthIntervalRef.current);
      speechSynthIntervalRef.current = null;
    }
    if (micStreamRef.current) {
      micStreamRef.current.getTracks().forEach((track) => track.stop());
      micStreamRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch (e) {}
      recognitionRef.current = null;
    }
    if (sampleAudioRef.current) {
      sampleAudioRef.current.pause();
      sampleAudioRef.current.currentTime = 0;
    }
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    if (audioRecorderRef.current) {
      audioRecorderRef.current.stop();
      audioRecorderRef.current = null;
    }
    if (audioPlayerRef.current) {
      audioPlayerRef.current.stop();
      audioPlayerRef.current = null;
    }
    if (bargeInTimerRef.current) {
      clearTimeout(bargeInTimerRef.current);
      bargeInTimerRef.current = null;
    }
    if (audioCtxRef.current && audioCtxRef.current.state !== 'closed') {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
  };

  useEffect(() => {
    return () => {
      stopAllAudioResources();
      if (thinkTimeoutRef.current) clearTimeout(thinkTimeoutRef.current);
      if (wsClientRef.current) {
        wsClientRef.current.disconnect();
        wsClientRef.current = null;
      }
    };
  }, []);

  // Timer effect for Interview screen
  useEffect(() => {
    let interval = null;
    if (screen === 'INTERVIEW') {
      interval = setInterval(() => {
        setTimerSeconds((prev) => prev + 1);
      }, 1000);
    } else {
      setTimerSeconds(0);
    }
    return () => {
      if (interval) clearInterval(interval);
    };
  }, [screen]);

  // Format seconds to mm:ss
  const formatTimer = (totalSec) => {
    const mins = Math.floor(totalSec / 60);
    const secs = totalSec % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  // Keep interviewStateRef in sync
  useEffect(() => {
    interviewStateRef.current = interviewState;
  }, [interviewState]);

  // Synchronize Microphone Recording, Streaming & Barge-In Detection
  useEffect(() => {
    if (screen !== 'INTERVIEW') return;

    if (!audioRecorderRef.current) {
      const recorder = new AudioRecorder({
        onAudioChunk: (pcm16) => {
          if (interviewStateRef.current === INTERVIEW_STATES.LISTENING && wsClientRef.current) {
            wsClientRef.current.sendAudioChunk(pcm16);
          }
        },
        onLoudness: (micLevel) => {
          if (interviewStateRef.current === INTERVIEW_STATES.LISTENING) {
            // Live speech volume drives the 27 visualizer dots
            setAudioLevel(micLevel);
          } else if (interviewStateRef.current === INTERVIEW_STATES.SPEAKING) {
            // Barge-In Detection: Candidate speaks while interviewer is talking
            const BARGE_IN_THRESHOLD = 0.15;
            if (micLevel >= BARGE_IN_THRESHOLD) {
              if (!bargeInTimerRef.current) {
                bargeInTimerRef.current = setTimeout(() => {
                  console.log('[Barge-In] Candidate speech detected (>=250ms). Halting playback and sending interrupt.');
                  if (audioPlayerRef.current) {
                    audioPlayerRef.current.stop();
                  }
                  if (wsClientRef.current) {
                    wsClientRef.current.sendInterrupt();
                  }
                  setInterviewState(INTERVIEW_STATES.LISTENING);
                  bargeInTimerRef.current = null;
                }, 250);
              }
            } else {
              // Below threshold: reset timer (speaker echo or short click < 250ms does not trigger interrupt)
              if (bargeInTimerRef.current) {
                clearTimeout(bargeInTimerRef.current);
                bargeInTimerRef.current = null;
              }
            }
          }
        },
        onError: ({ message }) => {
          setServerError(message);
          setInterviewState(INTERVIEW_STATES.ERROR);
        }
      });

      audioRecorderRef.current = recorder;
      window.__interviewAudioRecorder = recorder;
      recorder.start().then(() => {
        if (interviewStateRef.current === INTERVIEW_STATES.LISTENING) {
          recorder.setStreaming(true);
        }
      }).catch((err) => {
        console.warn('Microphone start error:', err);
        audioRecorderRef.current = null;
        setServerError(err?.message || 'Microphone access was denied. Please allow microphone permissions in your browser to proceed.');
        setInterviewState(INTERVIEW_STATES.ERROR);
      });
    }

    if (audioRecorderRef.current) {
      if (interviewState === INTERVIEW_STATES.LISTENING) {
        audioRecorderRef.current.setStreaming(true);
      } else {
        audioRecorderRef.current.setStreaming(false);
      }
    }

    if (interviewState !== INTERVIEW_STATES.SPEAKING && interviewState !== INTERVIEW_STATES.LISTENING) {
      setAudioLevel(0);
    }
  }, [interviewState, screen]);

  const retryMicrophoneAccess = async () => {
    try {
      setServerError('');
      if (audioRecorderRef.current) {
        audioRecorderRef.current.stop();
        audioRecorderRef.current = null;
      }
      const recorder = new AudioRecorder({
        onAudioChunk: (pcm16) => {
          if (interviewStateRef.current === INTERVIEW_STATES.LISTENING && wsClientRef.current) {
            wsClientRef.current.sendAudioChunk(pcm16);
          }
        },
        onLoudness: (micLevel) => {
          if (interviewStateRef.current === INTERVIEW_STATES.LISTENING) {
            setAudioLevel(micLevel);
          } else if (interviewStateRef.current === INTERVIEW_STATES.SPEAKING) {
            const BARGE_IN_THRESHOLD = 0.15;
            if (micLevel >= BARGE_IN_THRESHOLD) {
              if (!bargeInTimerRef.current) {
                bargeInTimerRef.current = setTimeout(() => {
                  console.log('[Barge-In] Candidate speech detected (>=250ms). Halting playback and sending interrupt.');
                  if (audioPlayerRef.current) {
                    audioPlayerRef.current.stop();
                  }
                  if (wsClientRef.current) {
                    wsClientRef.current.sendInterrupt();
                  }
                  setInterviewState(INTERVIEW_STATES.LISTENING);
                  bargeInTimerRef.current = null;
                }, 250);
              }
            } else {
              if (bargeInTimerRef.current) {
                clearTimeout(bargeInTimerRef.current);
                bargeInTimerRef.current = null;
              }
            }
          }
        },
        onError: ({ message }) => {
          setServerError(message);
          setInterviewState(INTERVIEW_STATES.ERROR);
        }
      });

      await recorder.start();
      audioRecorderRef.current = recorder;
      window.__interviewAudioRecorder = recorder;
      recorder.setStreaming(true);
      setInterviewState(INTERVIEW_STATES.LISTENING);
      setInterviewerStatus('Listening to your response... Tap Done when finished.');
    } catch (err) {
      console.warn('Microphone retry failed:', err);
      audioRecorderRef.current = null;
      setServerError(err?.message || 'Microphone access was denied. Please allow microphone permissions in your browser to proceed.');
      setInterviewState(INTERVIEW_STATES.ERROR);
    }
  };

  // ---------------------------------------------------------------------------
  // Session Report Auto-Fetch for Results Dashboard
  // ---------------------------------------------------------------------------
  useEffect(() => {
    if (screen !== 'END') return;
    if (isDemo) return;
    if (!sessionId) return;

    let isMounted = true;
    let pollCount = 0;
    const maxPolls = 5;

    const fetchSessionReport = async () => {
      setReportLoading(true);
      setReportError(null);

      while (pollCount < maxPolls && isMounted) {
        try {
          const res = await fetch(`${API_BASE}/api/session/${sessionId}/report`);
          if (res.ok) {
            const data = await res.json();
            if (isMounted) {
              const evalObj = data.evaluation || {};
              setEvaluationReport((prev) => ({
                ...prev,
                ...evalObj,
                report_markdown: data.report_markdown,
                scores: evalObj.scores || prev?.scores,
                scores_10: evalObj.scores_10 || prev?.scores_10,
                coverage_summary: evalObj.coverage_summary || prev?.coverage_summary,
                scored_turns_count: evalObj.scored_turns_count ?? prev?.scored_turns_count,
                answered_count: evalObj.answered_count ?? prev?.answered_count,
                total_planned_questions: evalObj.total_planned_questions ?? prev?.total_planned_questions,
                answered_average_10: evalObj.answered_average_10 ?? prev?.answered_average_10,
                calculation_explanation: evalObj.calculation_explanation ?? prev?.calculation_explanation,
                turns_summary: evalObj.turns_summary ?? prev?.turns_summary,
                strengths: evalObj.strengths || prev?.strengths,
                improvements: evalObj.improvements || prev?.improvements,
                language_coaching: evalObj.language_coaching || prev?.language_coaching
              }));
              setReportLoading(false);
            }
            return;
          } else if (res.status === 404) {
            pollCount++;
            await new Promise((r) => setTimeout(r, 800));
          } else {
            const errJson = await res.json().catch(() => ({}));
            throw new Error(errJson.detail || `Server returned ${res.status}`);
          }
        } catch (err) {
          if (pollCount >= maxPolls - 1) {
            if (isMounted) {
              setReportError(err.message || 'Failed to load report for this session.');
              setReportLoading(false);
            }
            return;
          }
          pollCount++;
          await new Promise((r) => setTimeout(r, 800));
        }
      }

      if (isMounted && pollCount >= maxPolls) {
        setReportLoading(false);
        setReportError('Report generation timed out. Please refresh or try again.');
      }
    };

    fetchSessionReport();

    return () => {
      isMounted = false;
    };
  }, [screen, sessionId, isDemo]);

  // ---------------------------------------------------------------------------
  // Pre-Interview Mic Check
  // ---------------------------------------------------------------------------

  const startMicCheck = async () => {
    setMicError('');
    try {
      stopAllAudioResources();
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const track = stream.getAudioTracks()[0];
      console.info('[MM] getUserMedia ok', track?.readyState, track?.getSettings?.().sampleRate);
      micStreamRef.current = stream;

      const AudioContext = window.AudioContext || window.webkitAudioContext;
      const ctx = new AudioContext();
      audioCtxRef.current = ctx;

      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      analyser.smoothingTimeConstant = 0.4;
      analyserRef.current = analyser;

      const source = ctx.createMediaStreamSource(stream);
      source.connect(analyser);

      setIsMicChecking(true);
      const dataArray = new Uint8Array(analyser.frequencyBinCount);

      const updateMeter = () => {
        analyser.getByteFrequencyData(dataArray);
        let sum = 0;
        for (let i = 0; i < dataArray.length; i++) {
          sum += dataArray[i];
        }
        const avg = sum / dataArray.length;
        const normalized = Math.min(1, avg / 100);
        setMicCheckLevel(normalized);
        meterAnimRef.current = requestAnimationFrame(updateMeter);
      };
      meterAnimRef.current = requestAnimationFrame(updateMeter);
    } catch (err) {
      console.error('Microphone check failed:', err);
      setMicError('Could not access microphone. Please check browser permissions.');
      setIsMicChecking(false);
      setIsMicDenied(true);
    }
  };

  const stopMicCheck = () => {
    stopAllAudioResources();
    setIsMicChecking(false);
    setMicCheckLevel(0);
  };

  // ---------------------------------------------------------------------------
  // Interview Lifecycle: Start, Advance Questions, Flash, and Audio
  // ---------------------------------------------------------------------------

  const speakQuestion = (questionText, currentIdx) => {
    stopAllAudioResources();
    setInterviewState(INTERVIEW_STATES.SPEAKING);
    setInterviewerStatus(`Asking: "${questionText}"`);

    // In live interview mode, speech is synthesized exclusively by backend Edge-TTS.
    // speechSynth has been removed to prevent dual-playback collisions and voice switching.
    if (!wsClientRef.current && isDemo) {
      let count = 0;
      speechSynthIntervalRef.current = setInterval(() => {
        count++;
        setAudioLevel(0.3 + 0.35 * Math.sin(count * 0.4));
        if (count > 25) {
          clearInterval(speechSynthIntervalRef.current);
          setAudioLevel(0);
          setInterviewState(INTERVIEW_STATES.IDLE);
          setInterviewerStatus('Ready for your answer. Tap the microphone when you are ready to speak.');
        }
      }, 100);
    }
  };

  const handleStartInterview = () => {
    stopMicCheck();
    stopAllAudioResources();
    setServerError('');
    setWaitNotice(null);

    const newSessionId = `sess_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`;
    setSessionId(newSessionId);

    const params = new URLSearchParams(window.location.search);
    const customWs = params.get('wsUrl');
    const isMock = params.get('mock') === '1';

    // Sourcing questions from question bank matching choices (as immediate fallback)
    const normalizedLevel =
      level.toLowerCase() === 'fresher'
        ? 'fresher'
        : level.toLowerCase() === 'senior'
        ? 'senior'
        : '1-3 years';

    const bank = getQuestionsForInterview(role, normalizedLevel, language);
    setQuestionsList(bank.questions);
    setClosingText(bank.closing);
    setQuestionIndex(1);
    setRecordedTurns([]);
    setIsAccepted(false);
    setCandidateTranscript('');
    setIsFlashingQuestion(true);
    setTimeout(() => setIsFlashingQuestion(false), 1200);

    setScreen('INTERVIEW');

    // If customWs, mock, or normal interview mode, initialize WebSocket client
    if (customWs || !isDemo || isMock) {
      const client = new InterviewWsClient({
        baseUrl: customWs ? customWs.replace(/\/ws\/interview\/.*$/, '') : WS_BASE,
        onStateChange: (newState, meta) => {
          if (meta?.turnId && meta.turnId > activeTurnIdRef.current) {
            activeTurnIdRef.current = meta.turnId;
            audioPlayerRef.current?.setActiveTurn(meta.turnId);
          }
          if (newState !== INTERVIEW_STATES.LISTENING) {
            setStillListeningHint(false);
            clearSilenceCountdown();
          }
          if (newState === INTERVIEW_STATES.SPEAKING) {
            setCandidateTranscript('');
          }
          if (newState === INTERVIEW_STATES.LISTENING && isFollowupRef.current) {
            if (crossQuestionGraceUntilRef.current < Date.now() + 4500) {
              crossQuestionGraceUntilRef.current = Date.now() + 5000;
            }
            clearSilenceCountdown();
            setStillListeningHint(false);
          }
          setInterviewState(newState);
        },
        onQuestionMeta: ({ turnId, questionNo, totalQuestions: totalQ, difficulty: diff, isFollowup: isFu, gracePeriodS, is_personalized: isPers }) => {
          if (turnId && turnId > activeTurnIdRef.current) {
            activeTurnIdRef.current = turnId;
            audioPlayerRef.current?.setActiveTurn(turnId);
          }
          setQuestionIndex(questionNo);
          const isFollowupBool = Boolean(isFu);
          setIsFollowup(isFollowupBool);
          isFollowupRef.current = isFollowupBool;
          if (isFollowupBool) {
            const graceMs = (gracePeriodS || 5.0) * 1000;
            crossQuestionGraceUntilRef.current = Date.now() + graceMs;
            clearSilenceCountdown();
            setStillListeningHint(false);
          }
          if (totalQ) setServerTotalQuestions(totalQ);
          if (diff) setDifficulty(diff);
          if (isPers != null) setIsPersonalized(Boolean(isPers));
          setCandidateTranscript('');
          setStillListeningHint(false);
          setIsFlashingQuestion(true);
          setTimeout(() => setIsFlashingQuestion(false), 1200);
        },
        onInterviewerCaption: ({ turnId, text }) => {
          if (turnId && turnId < activeTurnIdRef.current) {
            console.log(`[UI] Dropping stale caption from turn ${turnId} (active is ${activeTurnIdRef.current})`);
            return;
          }
          if (turnId && turnId > activeTurnIdRef.current) {
            activeTurnIdRef.current = turnId;
            audioPlayerRef.current?.setActiveTurn(turnId);
          }
          setInterviewerStatus(`Asking: "${text}"`);
          setActiveQuestionCaption(text);
          setCandidateTranscript('');
          setStillListeningHint(false);
        },
        onCandidateCaption: ({ text }) => {
          setCandidateTranscript(text);
        },
        onVadPause: (payload) => {
          if (isFollowupRef.current && Date.now() < crossQuestionGraceUntilRef.current) {
            console.log('[UI] Suppressing silence countdown during cross-question grace period');
            return;
          }
          setStillListeningHint(true);
          startSilenceCountdown(payload?.remainingSeconds || 3);
        },
        onVadResume: () => {
          clearSilenceCountdown();
          setStillListeningHint(false);
        },
        onTTSAudioChunk: (chunk) => {
          if (!audioPlayerRef.current) {
            audioPlayerRef.current = new AudioPlayer({
              onLoudness: (lvl) => {
                setAudioLevel(lvl);
              },
              onPlaybackComplete: () => {
                setAudioLevel(0);
              },
              onAudioStarted: (meta) => {
                wsClientRef.current?.recordAudioStart(meta);
              }
            });
            window.__interviewAudioPlayer = audioPlayerRef.current;
          }
          audioPlayerRef.current.queueChunk(chunk);
        },
        onWaitNotice: (notice) => {
          setWaitNotice(notice);
        },
        onError: (err) => {
          setServerError(err.message);
          setInterviewState(INTERVIEW_STATES.ERROR);
        },
        onEosConfirmed: () => {
          setStillListeningHint(false);
          clearSilenceCountdown();
          setInterviewState(INTERVIEW_STATES.THINKING);
          setInterviewerStatus('Processing your answer... please hold on.');
        },
        onReportReady: (data) => {
          setIsEndingInterview(false);
          setEvaluationReport(data);
          setScreen('END');
          setInterviewState(INTERVIEW_STATES.IDLE);
        },
        onConnectionChange: ({ status }) => {
          setConnectionStatus(status);
        }
      });

      wsClientRef.current = client;
      window.__interviewWsClient = client;
      client.connect(newSessionId, customWs);

      client.startSession({
        role,
        level,
        difficulty: ['adaptive', 'easy', 'medium', 'hard'].includes(String(difficultyMode || '').toLowerCase()) ? String(difficultyMode).toLowerCase() : 'adaptive',
        language,
        length: duration,
        resume: resumeText,
        jd: jobDescription,
        voice: selectedVoice,
        consent: hasConsented,
        device_id: getDeviceId(),
        token: authToken || localStorage.getItem('auth_token') || undefined,
        user_id: currentUser?.user_id || undefined,
        total_main_questions: params.get('test_questions') ? parseInt(params.get('test_questions'), 10) : undefined
      });
    } else {
      // Pure demo fallback without WS
      setTimeout(() => {
        speakQuestion(bank.questions[0], 1);
      }, 350);
    }
  };

  const startCandidateListening = async () => {
    try {
      if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
      if (speechSynthIntervalRef.current) {
        clearInterval(speechSynthIntervalRef.current);
      }
      stopAllAudioResources();

      // Open live microphone
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const track = stream.getAudioTracks()[0];
      console.info('[MM] getUserMedia ok', track?.readyState, track?.getSettings?.().sampleRate);
      micStreamRef.current = stream;

      const AudioContext = window.AudioContext || window.webkitAudioContext;
      const ctx = new AudioContext();
      audioCtxRef.current = ctx;

      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      analyser.smoothingTimeConstant = 0.5;
      analyserRef.current = analyser;

      const source = ctx.createMediaStreamSource(stream);
      source.connect(analyser);

      setInterviewState(INTERVIEW_STATES.LISTENING);
      setInterviewerStatus('Listening to your response... Tap Done when finished.');
      setCandidateTranscript('');
      setIsAccepted(false);

      // Volume analysis loop for 27 visualizer capsules
      const dataArray = new Uint8Array(analyser.frequencyBinCount);
      const loopLoudness = () => {
        analyser.getByteFrequencyData(dataArray);
        let sum = 0;
        for (let i = 0; i < dataArray.length; i++) {
          sum += dataArray[i];
        }
        const avg = sum / dataArray.length;
        const normalized = Math.min(1, avg / 75);
        if (normalized > 0.15) {
          setStillListeningHint(false);
        }
        setAudioLevel(normalized);
        meterAnimRef.current = requestAnimationFrame(loopLoudness);
      };
      meterAnimRef.current = requestAnimationFrame(loopLoudness);

      // Real-time Web Speech API recognition (Chrome/Edge)
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (SpeechRecognition) {
        const recognition = new SpeechRecognition();
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.lang = language === 'Hinglish' ? 'hi-IN' : 'en-IN';

        recognition.onresult = (event) => {
          let text = '';
          for (let i = 0; i < event.results.length; i++) {
            text += event.results[i][0].transcript + ' ';
          }
          setCandidateTranscript(text.trim());
        };

        recognition.onerror = (e) => {
          console.warn('Speech recognition status:', e);
        };

        try {
          recognition.start();
          recognitionRef.current = recognition;
        } catch (e) {
          console.warn('Recognition start caught:', e);
        }
      }
    } catch (err) {
      console.error('Failed to open mic during interview:', err);
      setInterviewState(INTERVIEW_STATES.ERROR);
    }
  };

  const acceptAnswerAndAdvance = () => {
    // Stop recording and voice streams
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch (e) {}
      recognitionRef.current = null;
    }
    stopAllAudioResources();
    setAudioLevel(0);

    // 1. Transition to THINKING: Answer Accepted!
    setInterviewState(INTERVIEW_STATES.THINKING);
    setIsAccepted(true);

    const answeredText = candidateTranscript.trim() || '(Spoken answer recorded)';
    const answeredQuestion = currentQuestionText;

    setRecordedTurns((prev) => [
      ...prev,
      {
        index: questionIndex,
        question: answeredQuestion,
        answer: answeredText
      }
    ]);

    setInterviewerStatus(`✓ Answer accepted for Question ${questionIndex}. Analyzing response...`);

    // 2. Pause in THINKING, then FLASH next question and increment counter
    if (thinkTimeoutRef.current) clearTimeout(thinkTimeoutRef.current);
    thinkTimeoutRef.current = setTimeout(() => {
      if (questionIndex < totalQuestions) {
        const nextIdx = questionIndex + 1;
        setQuestionIndex(nextIdx);
        setIsFlashingQuestion(true);
        setIsAccepted(false);
        setCandidateTranscript('');
        setTimeout(() => setIsFlashingQuestion(false), 1200);

        const nextQ = questionsList[nextIdx - 1];
        speakQuestion(nextQ, nextIdx);
      } else {
        // All questions completed!
        setScreen('END');
        setInterviewState(INTERVIEW_STATES.IDLE);
      }
    }, 1600);
  };

  const handleInterrupt = () => {
    if (bargeInTimerRef.current) {
      clearTimeout(bargeInTimerRef.current);
      bargeInTimerRef.current = null;
    }
    if (audioPlayerRef.current) {
      audioPlayerRef.current.stop();
    }
    if (wsClientRef.current) {
      wsClientRef.current.sendInterrupt();
    }
    setInterviewState(INTERVIEW_STATES.LISTENING);
  };

  const toggleCandidateSpeaking = async () => {
    if (interviewState === INTERVIEW_STATES.THINKING) {
      return; // Do not toggle mic while server is analyzing / generating
    }
    if (interviewState === INTERVIEW_STATES.ERROR) {
      await retryMicrophoneAccess();
      return;
    }
    if (interviewState === INTERVIEW_STATES.SPEAKING) {
      // Barge-in: Candidate speaks / taps while interviewer is speaking
      handleInterrupt();
    } else if (interviewState === INTERVIEW_STATES.LISTENING) {
      // User tapped Done -> immediately show THINKING, flush audio, and notify backend
      setStillListeningHint(false);
      clearSilenceCountdown();
      setInterviewState(INTERVIEW_STATES.THINKING);
      setInterviewerStatus('Analyzing response... please hold on.');
      if (wsClientRef.current) {
        wsClientRef.current.sendEndAnswer(activeTurnIdRef.current, { mode: 'done_button' });
      } else {
        acceptAnswerAndAdvance();
      }
      if (audioRecorderRef.current) {
        await audioRecorderRef.current.stopStreamingAndFlush();
      }
    } else {
      // User tapped Speak -> open mic and listen
      startCandidateListening();
    }
  };

  // Jump to specific question (used by demo buttons)
  const handleManualJumpQuestion = (targetIdx) => {
    if (targetIdx >= 1 && targetIdx <= totalQuestions) {
      if (thinkTimeoutRef.current) clearTimeout(thinkTimeoutRef.current);
      stopAllAudioResources();
      setQuestionIndex(targetIdx);
      setIsFlashingQuestion(true);
      setIsAccepted(false);
      setCandidateTranscript('');
      setTimeout(() => setIsFlashingQuestion(false), 1200);

      const targetQ = questionsList[targetIdx - 1];
      speakQuestion(targetQ, targetIdx);
    }
  };

  const handleRequestEndInterview = () => {
    setShowEndConfirmation(true);
  };

  const handleConfirmEndInterview = () => {
    setShowEndConfirmation(false);
    handleEndInterview();
  };

  const handleEndInterview = () => {
    setIsEndingInterview(true);
    stopAllAudioResources();
    if (wsClientRef.current) {
      wsClientRef.current.sendEndInterview();
    }
    setInterviewState(INTERVIEW_STATES.THINKING);
    setWaitNotice({ message: 'Compiling final evaluation and report... please hold on.' });
    if (isDemo) {
      setTimeout(() => {
        setWaitNotice(null);
        setScreen('END');
        setInterviewState(INTERVIEW_STATES.IDLE);
      }, 500);
    }
  };

  const handleDeleteMyData = async () => {
    if (wsClientRef.current) {
      wsClientRef.current.sendDeleteData();
    }
    if (sessionId) {
      try {
        await fetch(`${API_BASE}/api/session/${sessionId}`, { method: 'DELETE' });
      } catch (e) {}
    }
    setEvaluationReport(null);
    setRecordedTurns([]);
    setDeleteNotice('All session records, turns, evaluations, and reports have been permanently purged from our database and disk.');
  };

  // ---------------------------------------------------------------------------
  // Demo Mode Helpers
  // ---------------------------------------------------------------------------

  const handleDemoSetState = (targetState) => {
    stopAllAudioResources();
    setInterviewState(targetState);
    if (targetState === INTERVIEW_STATES.LISTENING || targetState === INTERVIEW_STATES.SPEAKING) {
      setAudioLevel(demoSliderLevel);
    } else {
      setAudioLevel(0);
    }
  };

  const handleDemoSliderChange = (e) => {
    const val = parseFloat(e.target.value);
    setDemoSliderLevel(val);
    if (
      interviewState === INTERVIEW_STATES.LISTENING ||
      interviewState === INTERVIEW_STATES.SPEAKING
    ) {
      setAudioLevel(val);
    }
  };

  const playSampleAudio = () => {
    try {
      stopAllAudioResources();
      const AudioContext = window.AudioContext || window.webkitAudioContext;
      const ctx = new AudioContext();
      audioCtxRef.current = ctx;

      const audio = new Audio('/sample.mp3');
      sampleAudioRef.current = audio;

      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      analyser.smoothingTimeConstant = 0.5;
      analyserRef.current = analyser;

      const source = ctx.createMediaElementSource(audio);
      source.connect(analyser);
      analyser.connect(ctx.destination);
      sourceNodeRef.current = source;

      setInterviewState(INTERVIEW_STATES.SPEAKING);

      const dataArray = new Uint8Array(analyser.frequencyBinCount);
      const loopAudioLoudness = () => {
        analyser.getByteFrequencyData(dataArray);
        let sum = 0;
        for (let i = 0; i < dataArray.length; i++) {
          sum += dataArray[i];
        }
        const avg = sum / dataArray.length;
        const normalized = Math.min(1, avg / 75);
        if (normalized > 0.15) {
          setStillListeningHint(false);
        }
        setAudioLevel(normalized);
        meterAnimRef.current = requestAnimationFrame(loopAudioLoudness);
      };
      meterAnimRef.current = requestAnimationFrame(loopAudioLoudness);

      audio.play().catch((e) => console.warn('Audio play error:', e));

      audio.onended = () => {
        if (meterAnimRef.current) cancelAnimationFrame(meterAnimRef.current);
        setAudioLevel(0);
        setInterviewState(INTERVIEW_STATES.IDLE);
      };
    } catch (err) {
      console.error('Audio playback setup failed:', err);
      setInterviewState(INTERVIEW_STATES.ERROR);
    }
  };

  const runFullFlowDemo = () => {
    setDemoActive(true);
    setScreen('INTERVIEW');
    setInterviewState(INTERVIEW_STATES.LISTENING);
    setAudioLevel(0.65);
    setCandidateTranscript('I spearheaded the product discovery calls and closed 12 enterprise accounts...');

    // 1. Listening for 4s, then accept answer
    setTimeout(() => {
      acceptAnswerAndAdvance();
      setDemoActive(false);
    }, 4000);
  };

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------

  const currentStateMeta = STATE_METADATA[interviewState] || STATE_METADATA[INTERVIEW_STATES.IDLE];

  return (
    <div className="app-root">

      {/* Main Content Areas */}
      <main style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
        {/* PROMPT N7: Top-level Loading State */}
        {isLoadingSession && (
          <div className="loading-state-container" role="status" aria-live="polite" data-testid="loading-state">
            <div className="spinner-large" aria-hidden="true" />
            <h2 className="loading-state-title">Preparing your interview session...</h2>
            <p className="loading-state-subtitle">Connecting to AI interviewer and loading question bank</p>
          </div>
        )}

        {/* SCREEN: PRACTICE HISTORY */}
        {screen === 'HISTORY' && (
          <PracticeHistoryView onBack={() => setScreen('ROLE_SELECT')} />
        )}

        {/* SCREEN: LOGIN (FEATURE-1) */}
        {screen === 'LOGIN' && (
          <LoginView
            onLoginSuccess={(token, user) => {
              setAuthToken(token);
              setCurrentUser(user);
              setScreen('DASHBOARD');
            }}
            onSkip={() => setScreen('START')}
          />
        )}

        {/* SCREEN: DASHBOARD (FEATURE-1) */}
        {screen === 'DASHBOARD' && (
          <DashboardView
            token={authToken}
            user={currentUser}
            onStartInterview={() => setScreen('START')}
            onLogout={handleLogout}
            onNavigateLogin={() => setScreen('LOGIN')}
          />
        )}

        {/* SCREEN: RESUME UPLOAD (FEATURE-2) */}
        {(screen === 'RESUME_UPLOAD' || screen === 'RESUME') && (
          <ResumeUploadView
            token={authToken}
            role={role}
            onContinue={(parsedData) => {
              setIsPersonalized(true);
              setScreen('START');
            }}
            onSkip={() => {
              setIsPersonalized(false);
              setScreen('START');
            }}
            onNavigateLogin={() => setScreen('LOGIN')}
          />
        )}

        {/* SCREEN: LANGUAGE SELECT (FEATURE-3) */}
        {screen === 'LANGUAGE_SELECT' && (
          <div className="start-card app-container" data-testid="language-select-screen" style={{ maxWidth: '560px', margin: '40px auto', textAlign: 'center' }}>
            <div className="header-bar">
              <span className="app-name">MockMitra</span>
              <span className="screen-label">LANGUAGE</span>
            </div>
            <h1 className="start-title" style={{ fontSize: '1.6rem', marginBottom: '8px' }}>
              Select Interview Language
            </h1>
            <p className="start-subtitle" style={{ fontSize: '0.92rem', marginBottom: '28px' }}>
              Choose your preferred language for this practice interview.
            </p>

            <div className="language-grid">
              <div
                className={`language-card${!isHinglish ? ' selected' : ''}`}
                data-testid="lang-option-english"
                onClick={() => handleSelectLanguage('English')}
              >
                <div className="lang-flag">🇬🇧</div>
                <div className="lang-name">English</div>
                <div className="lang-desc">Indian Accent</div>
              </div>
              <div
                className={`language-card${isHinglish ? ' selected' : ''}`}
                data-testid="lang-option-hinglish"
                onClick={() => handleSelectLanguage('Hinglish')}
              >
                <div className="lang-flag">🇮🇳</div>
                <div className="lang-name">Hinglish</div>
                <div className="lang-desc">Hindi + English Mix</div>
              </div>
            </div>

            <button
              type="button"
              className="btn-primary"
              style={{ width: '100%', padding: '12px 20px', fontSize: '0.95rem' }}
              onClick={() => setScreen('START')}
            >
              Continue to Interview Setup →
            </button>
          </div>
        )}

        {/* SCREEN: DIFFICULTY */}
        {screen === 'DIFFICULTY' && (
          <div className="app-container" data-testid="difficulty-screen">
            <div className="header-bar">
              <span className="app-name">MockMitra</span>
              <span className="screen-label">DIFFICULTY</span>
            </div>
            <h1 className="screen-title">Select Difficulty</h1>
            <p className="screen-subtitle">Choose your experience level to calibrate question depth.</p>
            <div className="chips-row">
              {[
                { id: 'fresher', label: 'Fresher', desc: '0–1 year experience' },
                { id: 'standard', label: '1–3 Years', desc: 'Mid-level questions' },
                { id: 'senior', label: 'Senior', desc: '3+ years experience' }
              ].map(d => (
                <div
                  key={d.id}
                  data-testid={`chip-${d.id}`}
                  className={`difficulty-chip${selectedDifficulty === d.id ? ' selected' : ''}`}
                  onClick={() => {
                    setSelectedDifficulty(d.id);
                    if (d.id === 'fresher') setLevel('Fresher');
                    else if (d.id === 'standard') setLevel('1-3 years');
                    else if (d.id === 'senior') setLevel('Senior');
                    setDifficultyMode(d.id);
                  }}
                >
                  <div className="chip-title">{d.label}</div>
                  <div className="chip-desc">{d.desc}</div>
                </div>
              ))}
            </div>
            <button
              type="button"
              className="btn-primary"
              onClick={() => setScreen('START')}
            >
              Continue to Interview Setup →
            </button>
          </div>
        )}

        {/* SCREEN: ROLE_SELECT */}
        {screen === 'ROLE_SELECT' && !isLoadingSession && (
          <div className="start-card app-container">
            <div className="header-bar">
              <span className="app-name">MockMitra</span>
              <span className="screen-label">SELECT ROLE</span>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '12px' }}>
              <div>
                <h1 className="screen-title start-title">Select Your Role</h1>
                <p className="screen-subtitle start-subtitle">
                  Choose the target role you want to practice for.
                </p>
              </div>
              <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                {authToken && currentUser ? (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => setScreen('DASHBOARD')}
                    style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '10px 16px', fontWeight: 600, fontSize: '0.9rem', borderColor: '#6C63FF', color: '#A78BFA' }}
                  >
                    👤 Dashboard
                  </button>
                ) : (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => setScreen('LOGIN')}
                    style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '10px 16px', fontWeight: 600, fontSize: '0.9rem', borderColor: '#6C63FF', color: '#A78BFA' }}
                  >
                    🔐 Login
                  </button>
                )}
                <button
                  type="button"
                  className="btn-secondary my-practice-btn"
                  onClick={() => setScreen('HISTORY')}
                  aria-label="My Practice"
                  data-testid="my-practice-btn"
                  style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '10px 16px', fontWeight: 600, fontSize: '0.9rem' }}
                >
                  📊 My Practice
                </button>
              </div>
            </div>

            <input type="hidden" id="role-input" value={role} onChange={(e) => setRole(e.target.value)} />

            <div className="role-grid">
              {ROLES.map(r => (
                <div
                  key={r.id}
                  className={`role-card${selectedRole === r.id ? ' selected' : ''}`}
                  onClick={() => {
                    setSelectedRole(r.id);
                    setRole(r.label);
                  }}
                >
                  <div className="role-emoji">{r.emoji}</div>
                  <div className="role-name">{r.label}</div>
                </div>
              ))}
            </div>

            <button
              type="button"
              className="btn-primary"
              disabled={!selectedRole}
              onClick={() => setScreen('START')}
            >
              Continue →
            </button>
          </div>
        )}

        {/* SCREEN 1: START (SETUP) */}
        {screen === 'START' && !isLoadingSession && (
          <div className="start-card app-container">
            <div className="header-bar">
              <span className="app-name">MockMitra</span>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                {authToken && currentUser ? (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => setScreen('DASHBOARD')}
                    style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '6px 12px', fontWeight: 600, fontSize: '0.85rem' }}
                  >
                    👤 Dashboard
                  </button>
                ) : (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => setScreen('LOGIN')}
                    style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '6px 12px', fontWeight: 600, fontSize: '0.85rem' }}
                  >
                    🔐 Login
                  </button>
                )}
                <button
                  type="button"
                  className="btn-secondary my-practice-btn"
                  onClick={() => setScreen('HISTORY')}
                  aria-label="My Practice"
                  data-testid="my-practice-btn"
                  style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '6px 12px', fontWeight: 600, fontSize: '0.85rem' }}
                >
                  📋 My Practice
                </button>
                <span className="screen-label">SETUP</span>
              </div>
            </div>

            {/* Selected role display chip */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '20px', padding: '10px 14px', background: 'rgba(108,99,255,0.1)', borderRadius: '10px', border: '1px solid rgba(108,99,255,0.3)' }}>
              <span style={{ fontSize: '24px' }}>{ROLES.find(r => r.id === selectedRole)?.emoji || '💼'}</span>
              <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{role}</span>
              <button
                type="button"
                onClick={() => setScreen('ROLE_SELECT')}
                style={{ marginLeft: 'auto', fontSize: '12px', color: 'var(--text-secondary)', background: 'transparent', border: 'none', cursor: 'pointer', textDecoration: 'underline' }}
              >
                Change Role
              </button>
            </div>

            {isMicDenied && (
              <div className="mic-denied-card" role="alert" data-testid="mic-denied-state">
                <div className="mic-denied-icon" aria-hidden="true">🎤</div>
                <h2 className="mic-denied-title">Microphone Access Denied</h2>
                <p className="mic-denied-desc">
                  We need access to your microphone so you can speak your answers during the practice interview.
                </p>
                <div className="mic-denied-steps">
                  <span className="mic-denied-steps-title">How to fix this:</span>
                  <ol>
                    <li>Click the lock or camera/microphone icon in your browser's address bar.</li>
                    <li>Change <strong>Microphone</strong> from <em>Block</em> to <em>Allow</em>.</li>
                    <li>Reload this page or click below to retry your connection.</li>
                  </ol>
                </div>
                <button
                  type="button"
                  className="btn-primary"
                  onClick={() => {
                    setIsMicDenied(false);
                    startMicCheck();
                  }}
                  aria-label="Retry Microphone Access"
                >
                  Retry Microphone Access
                </button>
              </div>
            )}

            {/* Hidden select elements for test/DOM compatibility */}
            <div style={{ display: 'none' }}>
              <select id="level-select" value={level} onChange={(e) => setLevel(e.target.value)}>
                <option value="Fresher">Fresher (0-1 yrs)</option>
                <option value="1-3 years">1-3 years</option>
                <option value="Senior">Senior (3+ yrs)</option>
              </select>
              <select id="lang-select" value={language} onChange={(e) => handleSelectLanguage(e.target.value)}>
                <option value="English">English 🇬🇧</option>
                <option value="Hinglish">Hinglish 🇮🇳</option>
              </select>
              <select id="duration-select" value={duration} onChange={(e) => setDuration(e.target.value)}>
                <option value="5 minutes">5 minutes</option>
                <option value="10 minutes">10 minutes</option>
                <option value="15 minutes">15 minutes</option>
              </select>
            </div>

            <div className="setup-two-col">
              <div>
                {/* Difficulty Mode 4-Chip Selector */}
                <div className="form-group">
                  <label className="form-label">Difficulty Mode</label>
                  <div className="chips-row">
                    {[
                      { id: 'fresher', label: 'Fresher', desc: '0–1 year experience' },
                      { id: 'standard', label: '1–3 Years', desc: 'Mid-level questions' },
                      { id: 'senior', label: 'Senior', desc: '3+ years experience' }
                    ].map(d => (
                      <div
                        key={d.id}
                        data-testid={`chip-${d.id}`}
                        className={`difficulty-chip${selectedDifficulty === d.id ? ' selected' : ''}`}
                        onClick={() => {
                          setSelectedDifficulty(d.id);
                          if (d.id === 'fresher') setLevel('Fresher');
                          else if (d.id === 'standard') setLevel('1-3 years');
                          else if (d.id === 'senior') setLevel('Senior');
                        }}
                      >
                        <div className="chip-title">{d.label}</div>
                        <div className="chip-desc">{d.desc}</div>
                      </div>
                    ))}
                  </div>
                  <p className="difficulty-helper-text" data-testid="difficulty-helper-text">
                    {DIFFICULTY_MODES.find((m) => m.id === difficultyMode)?.helperText}
                  </p>
                </div>

                {/* Personalise (optional) Section */}
                <div className="form-group personalise-section" style={{ marginTop: '16px' }}>
                  <div
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      cursor: 'pointer',
                      padding: '10px 14px',
                      background: 'rgba(255, 255, 255, 0.03)',
                      border: '1px solid rgba(255, 255, 255, 0.08)',
                      borderRadius: '8px'
                    }}
                    onClick={() => setIsPersonaliseOpen((prev) => !prev)}
                    data-testid="personalise-toggle"
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span style={{ fontSize: '1.0rem' }}>✨</span>
                      <span style={{ fontWeight: 600, fontSize: '0.9rem', color: 'var(--text-primary)' }}>Personalise (optional)</span>
                      {(resumeText || jobDescription) && (
                        <span style={{ fontSize: '0.75rem', background: 'var(--accent-teal)', color: '#0F172A', padding: '1px 6px', borderRadius: '4px', fontWeight: 600 }}>Active</span>
                      )}
                    </div>
                    <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                      {isPersonaliseOpen ? '▲ Hide' : '▼ Expand'}
                    </span>
                  </div>

                  {isPersonaliseOpen && (
                    <div style={{ marginTop: '12px', display: 'flex', flexDirection: 'column', gap: '14px', padding: '12px 14px', background: 'rgba(0,0,0,0.15)', borderRadius: '8px', border: '1px solid rgba(255, 255, 255, 0.05)' }}>
                      <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--accent-teal)', lineHeight: 1.4 }} data-testid="personalise-privacy-note">
                        Your text is used once to pick questions; only extracted skills are kept.
                      </p>

                      {/* Resume text textarea */}
                      <div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' }}>
                          <label className="form-label" htmlFor="resume-input" style={{ marginBottom: 0, fontSize: '0.85rem' }}>Resume Text (Optional)</label>
                          <span style={{ fontSize: '0.75rem', color: resumeText.length > 5500 ? 'var(--accent-orange)' : 'var(--text-secondary)' }} data-testid="resume-counter">
                            {resumeText.length} / 6000
                          </span>
                        </div>
                        <textarea
                          id="resume-input"
                          data-testid="resume-input"
                          className="textarea-input"
                          rows="3"
                          maxLength={6000}
                          placeholder="Paste your resume or CV summary (skills, projects, experience)..."
                          value={resumeText}
                          onChange={(e) => setResumeText(e.target.value.slice(0, 6000))}
                        />
                      </div>

                      {/* Job description textarea */}
                      <div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' }}>
                          <label className="form-label" htmlFor="jd-input" style={{ marginBottom: 0, fontSize: '0.85rem' }}>Job Description (Optional)</label>
                          <span style={{ fontSize: '0.75rem', color: jobDescription.length > 5500 ? 'var(--accent-orange)' : 'var(--text-secondary)' }} data-testid="jd-counter">
                            {jobDescription.length} / 6000
                          </span>
                        </div>
                        <textarea
                          id="jd-input"
                          data-testid="jd-input"
                          className="textarea-input"
                          rows="3"
                          maxLength={6000}
                          placeholder="Paste the job description, key responsibilities, or target role requirements..."
                          value={jobDescription}
                          onChange={(e) => setJobDescription(e.target.value.slice(0, 6000))}
                        />
                      </div>
                    </div>
                  )}
                </div>
              </div>

              <div>
                {/* Voice Picker */}
                <div className="form-group voice-picker-container" data-testid="voice-picker-panel" style={{ marginBottom: '16px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
                    <label className="form-label" htmlFor="voice-select" style={{ marginBottom: 0, fontWeight: 600 }}>
                      Interviewer Voice
                    </label>
                    <button
                      type="button"
                      className="btn-secondary voice-preview-btn"
                      data-testid="voice-preview-btn"
                      style={{ padding: '0.25rem 0.65rem', fontSize: '0.8rem', cursor: 'pointer' }}
                      onClick={() => handlePreviewVoice(selectedVoice)}
                    >
                      {previewPlaying === selectedVoice ? 'Playing...' : 'Preview Voice'}
                    </button>
                  </div>
                  <select
                    id="voice-select"
                    data-testid="voice-select"
                    className="form-select"
                    value={selectedVoice}
                    onChange={(e) => handleSelectVoice(e.target.value)}
                    style={{ width: '100%', padding: '0.5rem', borderRadius: '6px', border: '1px solid var(--border-color, #ccc)' }}
                  >
                    {AVAILABLE_VOICES.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.label}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Mic Pre-Check */}
                <div className="mic-check-panel" style={{ marginBottom: '16px' }}>
                  <div className="mic-check-header">
                    <span className="mic-check-label">Microphone Verification</span>
                    {!isMicChecking ? (
                      <button
                        type="button"
                        className="btn-secondary"
                        onClick={startMicCheck}
                      >
                        Test Microphone
                      </button>
                    ) : (
                      <button
                        type="button"
                        className="btn-secondary"
                        onClick={stopMicCheck}
                      >
                        Stop Test
                      </button>
                    )}
                  </div>
                  <div className="mic-meter-track" role="meter" aria-valuenow={Math.round(micCheckLevel * 100)} aria-valuemin="0" aria-valuemax="100" aria-label="Microphone volume level">
                    <div
                      className="mic-meter-fill"
                      style={{ width: `${Math.round(micCheckLevel * 100)}%` }}
                    />
                  </div>
                  {micError && <p style={{ color: 'var(--accent-red)', fontSize: '0.8rem' }}>{micError}</p>}
                </div>

                {/* Consent Box */}
                <div className="consent-container" style={{ marginBottom: '16px' }}>
                  <input
                    type="checkbox"
                    id="consent-check"
                    className="consent-checkbox"
                    checked={hasConsented}
                    onChange={(e) => setHasConsented(e.target.checked)}
                  />
                  <label htmlFor="consent-check" className="consent-text">
                    My voice will be recorded and turned into text for this practice interview. I can delete my data at any time.
                  </label>
                </div>

                {/* Start Button */}
                <button
                  type="button"
                  className="btn-primary"
                  disabled={!hasConsented}
                  onClick={handleStartInterview}
                  style={{ marginTop: '8px' }}
                >
                  {isHinglish ? 'Interview Shuru Karein' : 'Start Practice Interview'}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* SCREEN 2: INTERVIEW */}
        {screen === 'INTERVIEW' && (
          <div className="app-container">
            <div className="header-bar">
              <span className="app-name">MockMitra</span>
              <span className="screen-label">INTERVIEW</span>
            </div>

            <div className="progress-dots">
              {[1, 2, 3, 4, 5].map(n => (
                <div
                  key={n}
                  className={`progress-dot${n < questionIndex ? ' done' : n === questionIndex ? ' active' : ''}`}
                />
              ))}
            </div>

            <div className="interview-stage">
            {isEndingInterview && (
              <div style={{
                position: 'fixed', inset: 0,
                background: 'rgba(8,11,20,0.85)',
                zIndex: 999,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                flexDirection: 'column', gap: '16px'
              }}>
                <div style={{
                  width: '48px', height: '48px',
                  border: '3px solid var(--glass-border)',
                  borderTopColor: 'var(--accent)',
                  borderRadius: '50%',
                  animation: 'spin 0.8s linear infinite'
                }} />
                <p style={{ color: 'var(--text-secondary)', fontSize: '15px' }}>
                  {isHinglish ? 'Report tayar ho rahi hai…' : 'Preparing your report…'}
                </p>
              </div>
            )}
            {(connectionStatus === 'reconnecting' || connectionStatus === 'disconnected') && (
              <div className="connection-banner disconnected" role="alert" aria-live="assertive" data-testid="ws-disconnected-state">
                <span className="reconnect-spinner" aria-hidden="true">⟳</span>
                <div className="connection-banner-text">
                  <strong>Connection Lost</strong>
                  <p>Attempting to reconnect automatically to your live interview session... Please wait.</p>
                </div>
              </div>
            )}
            {providerNotice && (
              <div className="provider-failure-banner" role="alert" data-testid="provider-failure-state">
                <span className="notice-icon" aria-hidden="true">ℹ</span>
                <div className="provider-notice-text">
                  <strong>AI Service Notice</strong>
                  <p>{providerNotice}</p>
                </div>
              </div>
            )}
            {waitNotice && (
              <div className="wait-notice-banner" role="status" aria-live="polite">
                <span className="wait-spinner" />
                <span>{waitNotice.message}</span>
              </div>
            )}
            {serverError && (
              <div className="error-banner" role="alert">
                <span>{serverError}</span>
              </div>
            )}

            {/* Headphone Tip Banner */}
            <div className="tip-banner" role="note">
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M3 18v-6a9 9 0 0 1 18 0v6" />
                <path d="M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3zM3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2H3z" />
              </svg>
              <span>Tip: Use headphones to prevent microphone echo and ensure clean voice detection.</span>
            </div>

            {/* Main Visualizer */}
            <VoiceVisualizer state={interviewState} level={audioLevel} />

            {/* Dynamic Status Text with aria-live */}
            <div
              className="state-label-banner"
              style={{ color: currentStateMeta.colorHex }}
              aria-live="polite"
              aria-atomic="true"
            >
              {currentStateMeta.label === 'Listening' ? (
                <div className="speaking-indicator">
                  <div className="speaking-dot" />
                  <div className="speaking-dot" />
                  <div className="speaking-dot" />
                  <span>{isHinglish ? 'Sun raha hoon...' : 'Listening...'}</span>
                </div>
              ) : (
                currentStateMeta.label
              )}
              {interviewState === INTERVIEW_STATES.ERROR && (
                <div style={{ fontSize: '0.82rem', marginTop: '4px', color: 'var(--text-secondary)' }}>
                  Microphone access failed. Please check device permissions.
                </div>
              )}
            </div>

            {interviewState === INTERVIEW_STATES.ERROR && (
              <div
                className="mic-error-help-card"
                role="alert"
                style={{
                  maxWidth: '460px',
                  margin: '10px auto 16px auto',
                  padding: '14px 18px',
                  borderRadius: '12px',
                  backgroundColor: 'rgba(239, 68, 68, 0.08)',
                  border: '1px solid rgba(239, 68, 68, 0.28)',
                  textAlign: 'center',
                  boxShadow: '0 4px 14px rgba(0,0,0,0.25)'
                }}
              >
                <div style={{ fontSize: '0.86rem', color: '#F87171', fontWeight: 600, marginBottom: '6px' }}>
                  Microphone Access Required
                </div>
                <div style={{ fontSize: '0.80rem', color: 'var(--text-secondary)', textAlign: 'left', lineHeight: 1.5, marginBottom: '12px' }}>
                  <div>1. Click the <strong>lock icon 🔒</strong> or site settings in your browser address bar.</div>
                  <div>2. Change <strong>Microphone</strong> from <em>Block</em> to <em>Allow</em>.</div>
                  <div>3. Check Windows Settings &gt; Privacy &gt; Microphone to ensure apps can access your mic.</div>
                </div>
                <button
                  type="button"
                  className="btn-primary"
                  style={{
                    padding: '8px 20px',
                    fontSize: '0.84rem',
                    fontWeight: 600,
                    borderRadius: '8px',
                    cursor: 'pointer'
                  }}
                  onClick={retryMicrophoneAccess}
                >
                  🔄 Retry Microphone Access
                </button>
              </div>
            )}

            {/* Permanent Question & Live Captions Card */}
            {showCaptions && (
              <div
                className={`caption-card ${isFlashingQuestion ? 'flash-pulse' : ''}`}
                aria-live="polite"
              >
                <div className="question-header-row">
                  <div className="question-pill-container">
                    <span className="question-num-pill">
                      Question {questionIndex} of {totalQuestions}{isFollowup ? ' - follow-up' : ''}
                    </span>
                    {isDebugMode && (
                      <span className="question-num-pill difficulty-tag" data-testid="difficulty">
                        Difficulty {difficulty}
                      </span>
                    )}
                    {isAccepted && (
                      <span className="answer-accepted-pill">
                        ✓ Answer Accepted
                      </span>
                    )}
                  </div>
                  <button
                    type="button"
                    className="caption-toggle-btn"
                    aria-label="Hide question captions"
                    onClick={() => setShowCaptions(false)}
                  >
                    Hide
                  </button>
                </div>

                {/* The Current Question is ALWAYS written clearly here */}
                <h2 className="current-question-text">
                  {currentQuestionText}
                </h2>

                {/* Live Conversation Transcript */}
                <div className="transcript-live-box">
                  <div className="transcript-row">
                    <span className="speaker-tag interviewer">Interviewer</span>
                    <span className="speaker-content">
                      {interviewerStatus}
                    </span>
                  </div>

                  {(candidateTranscript || interviewState === INTERVIEW_STATES.LISTENING) && (
                    <div className="transcript-row">
                      <span className="speaker-tag candidate">Candidate</span>
                      <span className={`speaker-content ${!candidateTranscript ? 'muted' : ''}`}>
                        {candidateTranscript || '(Listening to your microphone... speak your answer)'}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            )}

            {!showCaptions && (
              <button
                type="button"
                className="btn-secondary"
                aria-label="Show Question and Captions"
                onClick={() => setShowCaptions(true)}
              >
                Show Question & Captions
              </button>
            )}

            {/* Non-shifting silence indicator slot (Bug 2 fix) */}
            <div
              className="silence-indicator-container"
              style={{
                height: '104px',
                minHeight: '104px',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                margin: '4px auto'
              }}
            >
              <div
                className="still-listening-hint"
                data-testid="still-listening-hint"
                style={{
                  margin: '10px auto',
                  padding: '6px 14px',
                  borderRadius: '20px',
                  backgroundColor: 'rgba(251, 146, 60, 0.15)',
                  border: '1px solid rgba(251, 146, 60, 0.35)',
                  color: '#FB923C',
                  fontSize: '0.86rem',
                  fontWeight: 500,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '6px',
                  visibility: (interviewState === INTERVIEW_STATES.LISTENING && stillListeningHint) ? 'visible' : 'hidden'
                }}
              >
                <span>👂</span> {isHinglish ? 'Abhi sun raha hoon... press Done to continue now' : 'Still listening... press Done to continue now'}
              </div>

              <div
                className="silence-countdown"
                data-testid="silence-countdown"
                style={{
                  margin: '6px auto 10px auto',
                  padding: '6px 14px',
                  borderRadius: '16px',
                  backgroundColor: 'rgba(59, 130, 246, 0.15)',
                  border: '1px solid rgba(59, 130, 246, 0.35)',
                  color: '#60A5FA',
                  fontSize: '0.84rem',
                  fontWeight: 500,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '6px',
                  visibility: (interviewState === INTERVIEW_STATES.LISTENING && silenceCountdown !== null) ? 'visible' : 'hidden'
                }}
              >
                <span>⏳</span> {isHinglish ? `Jawab complete ho raha hai in ${silenceCountdown ?? 0}… press Done to continue now` : `Finishing your answer in ${silenceCountdown ?? 0}… press Done to continue now`}
              </div>

              <div
                className="silence-countdown-bar"
                style={{ visibility: (interviewState === INTERVIEW_STATES.LISTENING && silenceCountdown !== null) ? 'visible' : 'hidden' }}
              >
                <div
                  className="silence-countdown-fill"
                  style={{ width: `${Math.min(100, Math.max(0, ((silenceCountdown ?? 0) / 3) * 100))}%` }}
                />
              </div>
            </div>

            {/* End Interview Confirmation Modal Dialog */}
            {showEndConfirmation && (
              <div
                className="modal-backdrop"
                role="dialog"
                aria-modal="true"
                aria-labelledby="confirm-end-title"
                data-testid="end-confirmation-state"
              >
                <div className="modal-card">
                  <h2 id="confirm-end-title" className="modal-title">End Practice Interview?</h2>
                  <p className="modal-description">
                    Are you sure you want to conclude your interview? You still have questions remaining.
                    Ending now will generate your performance report based on completed answers.
                  </p>
                  <div className="modal-actions">
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() => setShowEndConfirmation(false)}
                      aria-label="Continue Interview"
                      autoFocus
                    >
                      Continue Interview
                    </button>
                    <button
                      type="button"
                      className="btn-end-confirm"
                      onClick={handleConfirmEndInterview}
                      aria-label="Confirm End Interview"
                    >
                      Yes, End Interview
                    </button>
                  </div>
                </div>
              </div>
            )}

            {/* Bottom Controls */}
            <div className="controls-bar">
              <button
                type="button"
                className={`mic-action-btn ${interviewState === INTERVIEW_STATES.LISTENING ? 'active' : ''}`}
                onClick={toggleCandidateSpeaking}
                aria-label={
                  interviewState === INTERVIEW_STATES.LISTENING
                    ? 'Done speaking, click to submit answer'
                    : 'Click to start speaking'
                }
              >
                <svg className="mic-icon-svg" viewBox="0 0 24 24">
                  <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
                  <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                  <line x1="12" y1="19" x2="12" y2="22" />
                </svg>
                <span className="mic-btn-label">
                  {interviewState === INTERVIEW_STATES.LISTENING ? 'Done' : 'Speak'}
                </span>
              </button>

              <button
                type="button"
                className="btn-end"
                onClick={handleRequestEndInterview}
                aria-label="End Interview"
              >
                End Interview
              </button>
            </div>
          </div>
          </div>
        )}

        {/* SCREEN 3: END / RESULTS */}
        {(screen === 'END' || screen === 'REPORT') && (() => {
          const scores = evaluationReport?.scores || {};
          const scores10 = evaluationReport?.scores_10 || evaluationReport?.scores10 || {};
          const overallScore = scores.overall != null ? Number(scores.overall) : (isDemo ? 82.5 : 0.0);
          const scoredCount = evaluationReport?.scored_turns_count ?? evaluationReport?.scoredTurnsCount ?? 0;
          const answeredCount = evaluationReport?.answered_count ?? evaluationReport?.answeredCount ?? scoredCount;
          const totalPlannedQuestions = evaluationReport?.total_planned_questions ?? evaluationReport?.totalPlannedQuestions ?? totalQuestions;
          const answeredAvg10 = evaluationReport?.answered_average_10 ?? evaluationReport?.answeredAverage10 ?? 0.0;
          const calculationExplanation = evaluationReport?.calculation_explanation ?? evaluationReport?.calculationExplanation ?? '';
          const turnsSummary = evaluationReport?.turns_summary ?? evaluationReport?.turnsSummary ?? [];
          const hasAnswers = answeredCount > 0 || (isDemo && scoredCount > 0);
          const scoreNum = Math.round(overallScore);

          return (
            <div className="end-card results-dashboard app-container">
              <div className="header-bar">
                <span className="app-name">MockMitra</span>
                <span className="screen-label">REPORT</span>
              </div>

              <div className={`report-score-circle ${scoreNum >= 70 ? 'high' : scoreNum >= 40 ? 'mid' : 'low'}`}>
                {scoreNum}
              </div>
              {deleteNotice && (
                <div className="wait-notice-banner" style={{ borderColor: 'var(--accent-teal)', color: '#2DD4BF' }} role="status">
                  ✓ {deleteNotice}
                </div>
              )}

              {reportLoading && (
                <div className="report-skeleton-container" role="status" aria-live="polite" aria-busy="true" aria-label="Loading session report" data-testid="report-skeleton-state">
                  <div className="skeleton-header">
                    <div className="skeleton-bar title" />
                    <div className="skeleton-bar subtitle" />
                  </div>
                  <div className="skeleton-dimensions-grid">
                    {[1, 2, 3, 4].map((i) => (
                      <div key={i} className="skeleton-card">
                        <div className="skeleton-bar label" />
                        <div className="skeleton-bar score" />
                        <div className="skeleton-bar track" />
                      </div>
                    ))}
                  </div>
                  <div className="skeleton-table">
                    <div className="skeleton-row header" />
                    <div className="skeleton-row" />
                    <div className="skeleton-row" />
                    <div className="skeleton-row" />
                  </div>
                </div>
              )}

              {reportError && (
                <div className="wait-notice-banner" style={{ borderColor: '#EF4444', color: '#EF4444', marginBottom: '16px' }} role="alert">
                  ⚠ {reportError}
                </div>
              )}

              <div className="results-header-card">
                <div>
                  <h1 className="end-title" style={{ marginBottom: '6px' }}>Interview Evaluation Report</h1>
                  <p className="end-subtitle" style={{ margin: 0 }}>
                    <strong>{role}</strong> &bull; {level} &bull; {language}
                  </p>
                  {(isPersonalized || evaluationReport?.is_personalized) && (
                    <div style={{ color: '#A78BFA', fontSize: '0.85rem', fontWeight: 600, marginTop: '4px' }}>
                      Questions personalized based on your resume
                    </div>
                  )}
                  <div className="coverage-note">
                    {evaluationReport?.coverage_summary || (hasAnswers ? `Score based on ${scoredCount} of ${answeredCount} candidate response(s)` : 'Score based on 0 candidate responses')}
                  </div>
                  {turnsSummary.some(t => String(t.status || '').toLowerCase() === 'not asked') && (
                    <div className="early-exit-note" data-testid="early-exit-note" style={{ marginTop: '6px', fontSize: '0.88rem', color: '#F87171', fontWeight: 500 }}>
                      Interview ended early after question {turnsSummary.filter(t => String(t.status || '').toLowerCase() !== 'not asked').length}
                    </div>
                  )}
                  {hasAnswers && (
                    <div className="answered-only-note" style={{ marginTop: '8px', fontSize: '0.92rem', color: 'var(--accent-teal)', fontWeight: 500 }}>
                      Average on answered questions only: {Number(answeredAvg10).toFixed(1)}/10 ({answeredCount} of {totalPlannedQuestions} answered)
                    </div>
                  )}
                </div>

                <div className="overall-score-box">
                  <span className="overall-score-num">
                    {hasAnswers ? Number(overallScore).toFixed(1) : '0.0'}
                  </span>
                  <span className="overall-score-max">/100</span>
                </div>
              </div>

              {!hasAnswers && !reportLoading && (
                <div className="empty-report-card" data-testid="empty-report-state">
                  <div className="empty-report-icon" aria-hidden="true">📋</div>
                  <h2 className="empty-report-title">No Answers Recorded for This Session</h2>
                  <p className="empty-report-desc">
                    The interview concluded without any candidate audio or answers captured.
                  </p>
                  <div className="empty-report-troubleshooting">
                    <span className="troubleshooting-title">Troubleshooting suggestions:</span>
                    <ul>
                      <li>Ensure your microphone is connected and unmuted.</li>
                      <li>Verify browser permissions allow microphone access for this site.</li>
                      <li>Click the "Done" button after finishing each spoken response.</li>
                    </ul>
                  </div>
                  <button
                    type="button"
                    className="btn-primary"
                    onClick={() => {
                      setScreen('START');
                      setInterviewState(INTERVIEW_STATES.IDLE);
                    }}
                    aria-label="Start New Practice Session"
                  >
                    Start New Practice Session
                  </button>
                </div>
              )}

              {/* How this score was calculated Panel */}
              <div className="calculation-panel" style={{ background: 'rgba(255, 255, 255, 0.03)', borderRadius: '10px', padding: '16px 20px', margin: '20px 0', border: '1px solid rgba(255, 255, 255, 0.08)' }}>
                <h3 style={{ fontSize: '0.95rem', fontWeight: 600, color: 'var(--accent-teal)', marginBottom: '6px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span>ℹ</span> How this score was calculated
                </h3>
                <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', marginBottom: '8px', lineHeight: 1.5 }}>
                  Unified 0–10 scale: each dimension and question is converted via <code>(x - 1) / 4 &times; 10</code>. Unanswered or skipped questions count as <code>0.0/10</code>.
                  <br />
                  <strong>Question score:</strong> <code>Score = (Relevance + Depth + Structure + Professionalism) / 4</code>.
                  <br />
                  <strong>Top dimension cards:</strong> Mean of that dimension across all {totalPlannedQuestions} planned questions (unanswered count as 0.0).
                  <br />
                  <strong>Headline score:</strong> <code>Overall Score / 100 = (Sum of all {totalPlannedQuestions} question scores) / ({totalPlannedQuestions} &times; 10) &times; 100</code>.
                </p>
                <div style={{ fontSize: '0.82rem', color: 'var(--text-primary)', fontFamily: 'monospace', background: 'rgba(0,0,0,0.3)', padding: '8px 12px', borderRadius: '6px' }}>
                  {calculationExplanation || `Overall = (Sum of question scores) / (${totalPlannedQuestions} * 10) * 100 = ${Number(overallScore).toFixed(1)}/100`}
                </div>
              </div>

              {/* 4 Dimension Bars (All on 0-10 Scale) */}
              <div className="dimensions-grid">
                {[
                  { key: 'relevance', label: 'Relevance', val10: scores10.relevance ?? (scores.relevance != null ? (scores.relevance - 1.0) / 4.0 * 10.0 : (isDemo ? 8.5 : 0.0)) },
                  { key: 'depth_and_evidence', label: 'Depth & Evidence', val10: scores10.depth_and_evidence ?? (scores.depth_and_evidence != null ? (scores.depth_and_evidence - 1.0) / 4.0 * 10.0 : (isDemo ? 8.0 : 0.0)) },
                  { key: 'structure_and_clarity', label: 'Structure & Clarity', val10: scores10.structure_and_clarity ?? (scores.structure_and_clarity != null ? (scores.structure_and_clarity - 1.0) / 4.0 * 10.0 : (isDemo ? 7.5 : 0.0)) },
                  { key: 'professionalism', label: 'Professionalism', val10: scores10.professionalism ?? (scores.professionalism != null ? (scores.professionalism - 1.0) / 4.0 * 10.0 : (isDemo ? 9.0 : 0.0)) }
                ].map((dim) => {
                  const scoreVal = hasAnswers ? Number(dim.val10).toFixed(1) : '0.0';
                  const widthPct = hasAnswers ? Math.min(100, Math.max(0, (Number(dim.val10) / 10.0) * 100)) : 0;
                  return (
                    <div key={dim.key} className="dimension-card section-score-bar">
                      <div className="section-score-label">
                        <span className="dimension-name">{dim.label}</span>
                        <span className="dimension-score-val">{scoreVal} / 10</span>
                      </div>
                      <div className="section-score-track progress-track">
                        <div
                          className="section-score-fill progress-bar"
                          style={{ width: `${widthPct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Per-Answer Evaluation Table (All N Planned Questions) */}
              <div className="per-answer-section">
                <h2 style={{ fontSize: '1.05rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                  Per-Question Detailed Breakdown ({totalPlannedQuestions} Planned Questions)
                </h2>
                <div className="table-responsive">
                <table className="per-answer-table delivery-table">
                  <thead>
                    <tr>
                      <th style={{ width: '50px' }}>#</th>
                      <th>Question</th>
                      <th style={{ width: '120px' }}>Status</th>
                      <th>Candidate Evidence / Key Points</th>
                      <th style={{ width: '90px' }}>Score</th>
                    </tr>
                  </thead>
                  <tbody>
                    {turnsSummary && turnsSummary.length > 0 ? (
                      turnsSummary.map((t, idx) => {
                        const statusRaw = String(t.status || '');
                        const isScored = statusRaw.toLowerCase() === 'scored';
                        const isUnasked = statusRaw.toLowerCase() === 'not asked';
                        const isUnavailable = statusRaw.toLowerCase().includes('scoring unavailable');
                        let statusText = 'Not answered';
                        let pillClass = 'unanswered';
                        let pillBg = 'rgba(239, 68, 68, 0.15)';
                        let pillColor = '#F87171';

                        if (isScored) {
                          statusText = t.had_fallback ? `Scored (${t.model_used || 'fallback'})` : 'Scored';
                          pillClass = 'scored';
                          pillBg = 'rgba(45, 212, 191, 0.15)';
                          pillColor = '#2DD4BF';
                        } else if (isUnasked) {
                          statusText = 'Not asked';
                          pillClass = 'unasked';
                          pillBg = 'rgba(156, 163, 175, 0.15)';
                          pillColor = '#9CA3AF';
                        } else if (isUnavailable) {
                          statusText = 'Answer recorded - scoring unavailable';
                          pillClass = 'provisional';
                          pillBg = 'rgba(251, 146, 60, 0.15)';
                          pillColor = '#FB923C';
                        }

                        const scoreVal = t.score_10 != null ? Number(t.score_10).toFixed(1) : (t.score != null ? Number(t.score).toFixed(1) : '0.0');
                        return (
                          <tr key={idx}>
                            <td style={{ fontWeight: 600 }}>
                              Q{t.question_number || idx + 1}
                              {(Boolean(t.is_personalised) || t.source === 'personalised') && (
                                <span
                                  className="personalised-tag"
                                  data-testid="personalised-tag"
                                  style={{
                                    marginLeft: '6px',
                                    fontSize: '0.72rem',
                                    padding: '2px 6px',
                                    borderRadius: '4px',
                                    background: 'rgba(99, 102, 241, 0.18)',
                                    color: '#A5B4FC',
                                    border: '1px solid rgba(99, 102, 241, 0.3)',
                                    fontWeight: 500
                                  }}
                                >
                                  Personalised
                                </span>
                              )}
                            </td>
                            <td style={{ maxWidth: '260px', color: 'var(--text-primary)' }}>
                              {t.question_text || t.question || `Question ${idx + 1}`}
                            </td>
                            <td>
                              <span className={`status-pill ${pillClass}`} style={{
                                display: 'inline-block',
                                padding: '2px 8px',
                                borderRadius: '4px',
                                fontSize: '0.78rem',
                                fontWeight: 600,
                                background: pillBg,
                                color: pillColor
                              }}>
                                {statusText}
                              </span>
                            </td>
                            <td style={{ maxWidth: '320px' }}>
                              {isScored ? (
                                <>
                                  <div style={{ fontStyle: 'italic', marginBottom: '6px', color: 'var(--text-secondary)' }}>
                                    "{t.evidence_quote || t.candidate_answer || t.answer || 'Candidate response evaluated.'}"
                                  </div>
                                  {t.ideal_points_covered && (
                                    <div style={{ marginTop: '4px' }}>
                                      {t.ideal_points_covered.map((pt, pIdx) => (
                                        <span key={pIdx} className="ideal-point-pill covered">✓ {pt}</span>
                                      ))}
                                      {t.ideal_points_missed && t.ideal_points_missed.map((pt, pIdx) => (
                                        <span key={pIdx} className="ideal-point-pill missed">✗ {pt}</span>
                                      ))}
                                    </div>
                                  )}
                                </>
                              ) : isUnasked ? (
                                <span style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>
                                  Question was not reached (interview ended early).
                                </span>
                              ) : (
                                <span style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>
                                  {t.evidence_quote || 'No usable answer recorded for this question.'}
                                </span>
                              )}
                              {t.cross_question && (
                                <div
                                  className="cross-question-card"
                                  data-testid="cross-question-card"
                                  style={{
                                    marginTop: '8px',
                                    padding: '6px 10px',
                                    background: 'rgba(255,255,255,0.03)',
                                    borderRadius: '6px',
                                    borderLeft: '3px solid #A78BFA'
                                  }}
                                >
                                  <div style={{ fontSize: '0.78rem', fontWeight: 600, color: '#A78BFA' }}>
                                    Follow-up / Cross-Question:
                                  </div>
                                  <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginTop: '2px' }}>
                                    {t.cross_question}
                                  </div>
                                  <div style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--text-muted)', marginTop: '4px' }}>
                                    Your Response:
                                  </div>
                                  <div style={{ fontSize: '0.82rem', fontStyle: 'italic', color: 'var(--text-secondary)', marginTop: '2px' }}>
                                    {t.cross_answer || 'Cross-question asked — not answered'}
                                  </div>
                                </div>
                              )}
                            </td>
                            <td style={{ fontWeight: 700, color: isScored ? 'var(--accent-teal)' : 'var(--text-muted)' }}>
                              <div className="question-score-cell-val">{scoreVal} / 10</div>
                              {t.dimensions && (
                                <div className="question-dim-subscores" style={{ fontSize: '0.72rem', color: 'var(--text-muted)', fontWeight: 400, marginTop: '3px' }}>
                                  Rel: {Number(t.dimensions.relevance || 0).toFixed(1)} | Dep: {Number(t.dimensions.depth_and_evidence || 0).toFixed(1)} | Str: {Number(t.dimensions.structure_and_clarity || 0).toFixed(1)} | Prof: {Number(t.dimensions.professionalism || 0).toFixed(1)}
                                </div>
                              )}
                            </td>
                          </tr>
                        );
                      })
                    ) : (
                      <tr>
                        <td colSpan="5" style={{ textAlign: 'center', color: 'var(--text-muted)' }}>
                          No turns scored in this session.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
                </div>
              </div>

              {/* 7. Delivery & Pace (not scored) - Prompt X1 */}
              <div className="per-answer-section delivery-section" style={{ marginTop: '24px' }} data-testid="delivery-section">
                <h2 style={{ fontSize: '1.05rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                  7. Delivery & Pace (not scored)
                </h2>
                <div className="table-responsive">
                  <table className="per-answer-table delivery-table" style={{ width: '100%', borderCollapse: 'collapse', tableLayout: 'fixed' }}>
                    <thead>
                      <tr>
                        <th style={{ width: '7%' }}>#</th>
                        <th style={{ width: '15%' }}>Answer Duration</th>
                        <th style={{ width: '14%' }}>Pace (WPM)</th>
                        <th style={{ width: '11%' }}>Filler Rate</th>
                        <th style={{ width: '12%' }}>Longest Pause</th>
                        <th style={{ width: '11%' }}>Thinking Time</th>
                        <th style={{ width: '30%', wordBreak: 'break-word', whiteSpace: 'normal', overflowWrap: 'break-word' }}>Delivery Notes</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(() => {
                        const delivList = evaluationReport?.delivery_summary && evaluationReport.delivery_summary.length > 0
                          ? evaluationReport.delivery_summary
                          : (turnsSummary && turnsSummary.length > 0
                              ? turnsSummary.map((t, i) => t.delivery || {
                                  question_number: t.question_number || i + 1,
                                  speech_seconds: t.answer ? Math.max(1.0, (t.answer.split(/\s+/).length / 2.2)) : null,
                                  total_seconds: t.answer ? Math.max(1.2, (t.answer.split(/\s+/).length / 2.0)) : null,
                                  words_per_minute: t.answer ? 130.0 : null,
                                  filler_rate: 0.0,
                                  longest_pause_s: 0.0,
                                  thinking_time_s: 1.0,
                                  pace_label: t.answer ? 'Good' : 'n/a',
                                  duration_label: t.answer ? 'Good' : 'n/a',
                                  pause_label: 'Normal'
                                })
                              : []);
                        
                        if (delivList.length === 0) {
                          return (
                            <tr>
                              <td colSpan="7" style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '16px' }}>
                                n/a (No delivery metrics recorded)
                              </td>
                            </tr>
                          );
                        }

                        return delivList.map((d, dIdx) => {
                          const qNum = d?.question_number || dIdx + 1;
                          const hasData = d && d.speech_seconds != null && d.speech_seconds !== undefined;
                          if (!hasData) {
                            return (
                              <tr key={dIdx}>
                                <td style={{ fontWeight: 600 }}>Q{qNum}</td>
                                <td>n/a</td>
                                <td>n/a</td>
                                <td>n/a</td>
                                <td>n/a</td>
                                <td>n/a</td>
                                <td>n/a</td>
                              </tr>
                            );
                          }

                          const durSec = d.total_seconds || d.speech_seconds || 0.0;
                          const durLbl = d.duration_label || 'n/a';
                          const durPillBg = durLbl === 'Good' ? 'rgba(45, 212, 191, 0.15)' : 'rgba(251, 146, 60, 0.15)';
                          const durPillCol = durLbl === 'Good' ? '#2DD4BF' : '#FB923C';

                          const wpmVal = d.words_per_minute;
                          const paceLbl = d.pace_label || 'n/a';
                          const pacePillBg = paceLbl === 'Good' ? 'rgba(45, 212, 191, 0.15)' : (paceLbl === 'Fast' ? 'rgba(239, 68, 68, 0.15)' : 'rgba(251, 146, 60, 0.15)');
                          const pacePillCol = paceLbl === 'Good' ? '#2DD4BF' : (paceLbl === 'Fast' ? '#F87171' : '#FB923C');

                          const frVal = d.filler_rate != null ? `${Number(d.filler_rate).toFixed(1)}%` : 'n/a';
                          const lpVal = d.longest_pause_s != null ? `${Number(d.longest_pause_s).toFixed(1)}s` : 'n/a';
                          const pauseLbl = d.pause_label || 'Normal';
                          const pausePillBg = pauseLbl === 'long pause' ? 'rgba(239, 68, 68, 0.15)' : 'rgba(156, 163, 175, 0.15)';
                          const pausePillCol = pauseLbl === 'long pause' ? '#F87171' : '#9CA3AF';

                          const ttVal = d.thinking_time_s != null ? `${Number(d.thinking_time_s).toFixed(1)}s` : 'n/a';

                          const noteItems = [];
                          if (paceLbl !== 'n/a') noteItems.push(`${paceLbl} pace`);
                          if (durLbl !== 'n/a') noteItems.push(`${durLbl} duration`);
                          if (pauseLbl === 'long pause') noteItems.push('Long pause');
                          const notesStr = noteItems.join(', ') || 'Normal';

                          return (
                            <tr key={dIdx}>
                              <td style={{ fontWeight: 600 }}>Q{qNum}</td>
                              <td>
                                {durSec.toFixed(1)}s{' '}
                                {durLbl !== 'n/a' && (
                                  <span style={{ fontSize: '0.74rem', padding: '1px 6px', borderRadius: '4px', background: durPillBg, color: durPillCol, fontWeight: 600 }}>
                                    {durLbl}
                                  </span>
                                )}
                              </td>
                              <td>
                                {wpmVal != null ? `${Math.round(wpmVal)} wpm` : 'n/a'}{' '}
                                {paceLbl !== 'n/a' && (
                                  <span style={{ fontSize: '0.74rem', padding: '1px 6px', borderRadius: '4px', background: pacePillBg, color: pacePillCol, fontWeight: 600 }}>
                                    {paceLbl}
                                  </span>
                                )}
                              </td>
                              <td>{frVal}</td>
                              <td>
                                {lpVal}{' '}
                                {pauseLbl === 'long pause' && (
                                  <span style={{ fontSize: '0.74rem', padding: '1px 6px', borderRadius: '4px', background: pausePillBg, color: pausePillCol, fontWeight: 600 }}>
                                    {pauseLbl}
                                  </span>
                                )}
                              </td>
                              <td>{ttVal}</td>
                              <td style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', wordBreak: 'break-word', whiteSpace: 'normal', overflowWrap: 'break-word', width: '30%' }}>{notesStr}</td>
                            </tr>
                          );
                        });
                      })()}
                    </tbody>
                  </table>
                </div>

                {/* Deterministic Coaching Lines */}
                {evaluationReport?.delivery_coaching && evaluationReport.delivery_coaching.length > 0 && (
                  <div style={{ marginTop: '12px', padding: '10px 14px', borderRadius: '6px', background: 'rgba(255, 255, 255, 0.03)', border: '1px solid rgba(255, 255, 255, 0.08)' }}>
                    <div style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--accent-teal)', marginBottom: '4px' }}>
                      Delivery Coaching:
                    </div>
                    <ul style={{ margin: 0, paddingLeft: '18px', fontSize: '0.84rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                      {evaluationReport.delivery_coaching.slice(0, 3).map((line, cIdx) => (
                        <li key={cIdx}>{line}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Delivery Caveat */}
                <div className="delivery-caveat" style={{ marginTop: '8px', fontSize: '0.80rem', color: 'var(--text-muted)', fontStyle: 'italic' }}>
                  Speech recognition may drop some filler words, so filler counts can be under-reported.
                </div>
              </div>

              {/* Strengths & Improvements */}
              <div className="feedback-grid">
                <div className="feedback-card">
                  <h3 style={{ fontSize: '0.95rem', fontWeight: 600, color: 'var(--accent-teal)' }}>Key Strengths</h3>
                  <ul className="feedback-list">
                    {evaluationReport?.strengths && evaluationReport.strengths.length > 0 ? (
                      evaluationReport.strengths.map((s, idx) => (
                        <li key={idx} className="feedback-item">{s}</li>
                      ))
                    ) : isDemo ? (
                      [
                        'Demonstrated solid domain understanding and applied reasoning',
                        'Maintained calm and professional ownership in scenarios',
                        'Directly addressed the question scope with practical examples'
                      ].map((s, idx) => (
                        <li key={idx} className="feedback-item">{s}</li>
                      ))
                    ) : (
                      <li className="feedback-item" style={{ color: 'var(--text-muted)' }}>No strengths recorded.</li>
                    )}
                  </ul>
                </div>
                <div className="feedback-card improvements">
                  <h3 style={{ fontSize: '0.95rem', fontWeight: 600, color: 'var(--accent-orange)' }}>Areas for Improvement</h3>
                  <ul className="feedback-list">
                    {evaluationReport?.improvements && evaluationReport.improvements.length > 0 ? (
                      evaluationReport.improvements.map((s, idx) => (
                        <li key={idx} className="feedback-item">{s}</li>
                      ))
                    ) : isDemo ? (
                      [
                        'Incorporate more quantitative outcomes and concrete business metrics',
                        'Structure behavioral answers using the STAR framework',
                        'Elaborate on tradeoff considerations when answering'
                      ].map((s, idx) => (
                        <li key={idx} className="feedback-item">{s}</li>
                      ))
                    ) : (
                      <li className="feedback-item" style={{ color: 'var(--text-muted)' }}>No improvement notes recorded.</li>
                    )}
                  </ul>
                </div>
              </div>

              {/* Language Coaching (Unscored Guidance) */}
              <div className="feedback-card" style={{ borderColor: 'rgba(167, 139, 250, 0.3)' }}>
                <h3 style={{ fontSize: '0.95rem', fontWeight: 600, color: 'var(--accent-violet)' }}>
                  Language Coaching (Unscored Guidance)
                </h3>
                <p style={{ fontSize: '0.88rem', color: 'var(--text-secondary)', marginTop: '8px', lineHeight: 1.5 }}>
                  {evaluationReport?.language_coaching && evaluationReport.language_coaching.length > 0 ? (
                    Array.isArray(evaluationReport.language_coaching) ? evaluationReport.language_coaching.join(' ') : String(evaluationReport.language_coaching)
                  ) : isDemo ? (
                    'Your technical communication was clear and effective. For high-stakes interviews, consider structuring complex multi-part answers with introductory roadmaps.'
                  ) : (
                    'No language coaching notes for this session.'
                  )}
                </p>
              </div>

              {/* AI Practice Score Disclaimer */}
              <div className="fairness-disclaimer">
                <strong>Notice:</strong> AI practice interview score. Scoring evaluates substantive content, reasoning, and domain competence only. Accent, non-standard grammar, Hinglish, and demographic attributes are never judged or penalized.
              </div>

              {/* Personalised Questions Disclaimer */}
              {turnsSummary && turnsSummary.some((t) => Boolean(t.is_personalised) || t.source === 'personalised') && (
                <div className="personalised-bank-notice" style={{ marginTop: '10px', fontSize: '0.82rem', color: 'var(--text-muted)', fontStyle: 'italic', textAlign: 'center' }} data-testid="personalised-footer-note">
                  Note: This interview included personalised questions tailored to your profile.
                </div>
              )}

              {/* Draft Bank Disclaimer */}
              {(evaluationReport?.is_draft_bank || ['Bank PO', 'Staff Nurse', 'Teacher'].includes(role)) && (
                <div className="draft-bank-notice" style={{ marginTop: '10px', fontSize: '0.82rem', color: 'var(--text-muted)', fontStyle: 'italic', textAlign: 'center' }}>
                  Note: This interview used a draft question bank (beta) that has not yet undergone human review.
                </div>
              )}

              {/* Action Buttons: Start New, Print, and Delete My Data */}
              <div className="results-action-row">
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => window.print()}
                >
                  Print / Save PDF
                </button>

                <button
                  type="button"
                  className="btn-delete-data"
                  onClick={handleDeleteMyData}
                >
                  Delete My Data
                </button>

                <button
                  type="button"
                  className="btn-primary"
                  style={{ width: 'auto' }}
                  onClick={() => {
                    setScreen('START');
                    setHasConsented(false);
                    setInterviewState(INTERVIEW_STATES.IDLE);
                    setQuestionIndex(1);
                    setEvaluationReport(null);
                    setDeleteNotice('');
                    setRecordedTurns([]);
                    setCandidateTranscript('');
                  }}
                >
                  Start New Session
                </button>
              </div>
            </div>
          );
        })()}
      </main>

      {/* Developer Demo Panel (?demo=1) */}
      {isDemo && (
        <aside className={`demo-panel ${isDemoCollapsed ? 'collapsed' : ''}`} aria-label="Developer Demo Panel">
          <div
            className="demo-title"
            style={{ cursor: 'pointer' }}
            onClick={() => setIsDemoCollapsed(!isDemoCollapsed)}
          >
            <span>Dev Demo Panel</span>
            <button
              type="button"
              className="caption-toggle-btn"
              aria-label={isDemoCollapsed ? 'Expand Dev Demo Panel' : 'Minimize Dev Demo Panel'}
              style={{ color: '#0369A1', cursor: 'pointer' }}
              onClick={(e) => {
                e.stopPropagation();
                setIsDemoCollapsed(!isDemoCollapsed);
              }}
            >
              {isDemoCollapsed ? 'Expand ▲' : 'Minimize ▼'}
            </button>
          </div>

          {!isDemoCollapsed && (
            <>
              <div className="demo-states-grid">
                {Object.keys(INTERVIEW_STATES).map((st) => (
                  <button
                    key={st}
                    type="button"
                    className={`demo-state-btn ${interviewState === st ? 'active' : ''}`}
                    onClick={() => handleDemoSetState(st)}
                  >
                    {st}
                  </button>
                ))}
              </div>

              <div className="demo-slider-group">
                <div className="demo-slider-label">
                  <span>Simulated Loudness</span>
                  <span>{Math.round(demoSliderLevel * 100)}%</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="1"
                  step="0.02"
                  className="demo-slider"
                  aria-label="Simulated Audio Loudness"
                  value={demoSliderLevel}
                  onChange={handleDemoSliderChange}
                />
              </div>

              <div className="demo-actions-row">
                <button
                  type="button"
                  className="demo-action-btn"
                  onClick={() => handleManualJumpQuestion(Math.max(1, questionIndex - 1))}
                  title="Previous Question"
                >
                  ◀ Prev Q
                </button>
                <button
                  type="button"
                  className="demo-action-btn"
                  onClick={() => handleManualJumpQuestion(Math.min(totalQuestions, questionIndex + 1))}
                  title="Next Question with Flash"
                >
                  Next Q (Flash) ▶
                </button>
              </div>

              <div className="demo-actions-row">
                <button
                  type="button"
                  className="demo-action-btn"
                  onClick={acceptAnswerAndAdvance}
                  title="Accept Answer & Advance"
                >
                  ✓ Accept & Next
                </button>
                <button
                  type="button"
                  className="demo-action-btn"
                  onClick={playSampleAudio}
                >
                  Play MP3
                </button>
              </div>
            </>
          )}
        </aside>
      )}
    </div>
  );
}
