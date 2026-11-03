/**
 * Central state machine and color constants for the Voice Interview interface.
 * Decoupled from rendering components for easy backend integration.
 */

export const INTERVIEW_STATES = {
  IDLE: 'IDLE',
  LISTENING: 'LISTENING',
  THINKING: 'THINKING',
  SPEAKING: 'SPEAKING',
  ERROR: 'ERROR'
};

export const STATE_METADATA = {
  [INTERVIEW_STATES.IDLE]: {
    label: 'Idle',
    colorHex: '#94A3B8',
    colorRgb: [148, 163, 184],
    glow: 'rgba(148, 163, 184, 0.25)',
    description: 'Waiting for interview to begin'
  },
  [INTERVIEW_STATES.LISTENING]: {
    label: 'Listening',
    colorHex: '#2DD4BF',
    colorRgb: [45, 212, 191],
    glow: 'rgba(45, 212, 191, 0.35)',
    description: 'Listening to candidate voice'
  },
  [INTERVIEW_STATES.THINKING]: {
    label: 'Thinking',
    colorHex: '#A78BFA',
    colorRgb: [167, 139, 250],
    glow: 'rgba(167, 139, 250, 0.35)',
    description: 'Processing candidate answer'
  },
  [INTERVIEW_STATES.SPEAKING]: {
    label: 'Speaking',
    colorHex: '#FB923C',
    colorRgb: [251, 146, 60],
    glow: 'rgba(251, 146, 60, 0.35)',
    description: 'Interviewer asking question or speaking'
  },
  [INTERVIEW_STATES.ERROR]: {
    label: 'Microphone Error',
    colorHex: '#F87171',
    colorRgb: [248, 113, 113],
    glow: 'rgba(248, 113, 113, 0.35)',
    description: 'Error or microphone unavailable'
  }
};

// Allowed state transitions
export const ALLOWED_TRANSITIONS = {
  [INTERVIEW_STATES.IDLE]: [INTERVIEW_STATES.LISTENING, INTERVIEW_STATES.SPEAKING, INTERVIEW_STATES.ERROR, INTERVIEW_STATES.THINKING],
  [INTERVIEW_STATES.LISTENING]: [INTERVIEW_STATES.THINKING, INTERVIEW_STATES.SPEAKING, INTERVIEW_STATES.IDLE, INTERVIEW_STATES.ERROR],
  [INTERVIEW_STATES.THINKING]: [INTERVIEW_STATES.SPEAKING, INTERVIEW_STATES.LISTENING, INTERVIEW_STATES.IDLE, INTERVIEW_STATES.ERROR],
  [INTERVIEW_STATES.SPEAKING]: [INTERVIEW_STATES.LISTENING, INTERVIEW_STATES.THINKING, INTERVIEW_STATES.IDLE, INTERVIEW_STATES.ERROR],
  [INTERVIEW_STATES.ERROR]: [INTERVIEW_STATES.IDLE, INTERVIEW_STATES.LISTENING, INTERVIEW_STATES.SPEAKING]
};

export function canTransition(fromState, toState) {
  if (fromState === toState) return true;
  const allowed = ALLOWED_TRANSITIONS[fromState];
  return Array.isArray(allowed) && allowed.includes(toState);
}

export function validateStateTransition(currentState, nextState) {
  if (!canTransition(currentState, nextState)) {
    console.warn(`[State Transition Warning] Invalid transition requested from ${currentState} to ${nextState}`);
    return false;
  }
  return true;
}
